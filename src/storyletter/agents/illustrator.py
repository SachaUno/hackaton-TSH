"""Illustrator (block B): hero reference sheet and chapter illustrations. Nano Banana.

Consistency rules (details in docs/coherence-visuelle.md):
- every character, place and object is designed once and frozen in the visual bible;
- each image is drawn from the text of the chapter, where the writer placed it;
- each image receives the reference sheets of exactly what it shows;
- each image is checked against those sheets and that text, and redrawn alone if it drifts.

`Illustration.resemblance_score` is the weakest of the character, style and text scores.
"""

import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .. import config, storage
from letter import schemas as ls

from ..costs import CostTracker
from ..models import ChapterPlan, ChapterText, CriterionScore, Illustration, Story
from ..visual import bible as vb
from ..visual import casting, scene, shots
from ..visual.fal import default_client


def make_reference_sheet(story: Story, out_dir: Path, costs: CostTracker, client=None) -> str:
    """Front, profile, full body, fixed outfit and colours. Return the image path."""
    client = client or default_client()
    bible = casting.open_bible(story)
    casting.describe_cast(story, bible, client, costs)
    vb.save(story.id, bible)
    casting.ensure_style_plate(story, bible, client, costs)
    hero = bible.find(story.hero.first_name)
    casting.draw_asset(story, bible, hero, client, costs, out_dir)
    vb.save(story.id, bible)
    _record_reference(story, hero.sheet)
    return hero.sheet


def illustrate(
    story: Story,
    plan: ChapterPlan,
    out_dir: Path,
    costs: CostTracker,
    previous: list[Illustration] | None = None,
    remarks: list[CriterionScore] | None = None,
    client=None,
    text: ChapterText | None = None,
) -> list[Illustration]:
    """One image per illustration the writer placed in `text` (per plan.illustration_moments
    without one). On a retry, `previous` holds the last images: redraw those the remarks point at
    and those that no longer match a rewritten text."""
    client = client or default_client()
    bible = casting.open_bible(story)
    scenes = _scenes(plan, text)
    chapter_text = _chapter_text(text) if text else ""
    casting.describe_cast(story, bible, client, costs,
                          names=[c for s in scenes for c in s.characters], context=chapter_text)
    planned = shots.plan_shots(story, plan, scenes, chapter_text, bible, client, costs)
    vb.save(story.id, bible)

    used = {n for s in planned for n in [*s.characters, *s.objects, s.place] if n}
    casting.draw_assets(story, bible, [bible.find(n) for n in sorted(used)], client, costs)
    _record_reference(story, bible.find(story.hero.first_name).sheet)

    if previous and (len(previous) != len(planned)
                     or not all(vb.absolute(i.path).exists() for i in previous)):
        previous = None
    redraw = set(range(len(planned)))
    changed: set[int] = set()
    if previous:
        redraw = _to_redraw(previous, remarks) if remarks else set()
        changed = {i for i, (old, new) in enumerate(zip(previous, scenes))
                   if (old.moment, old.passage) != (new.scene, new.passage)
                   or set(old.characters) != set(planned[i].characters)} - redraw
    correction = " ".join(r.remark for r in remarks or [])
    chapter = story.current_chapter + 1
    results: list[Illustration | None] = [None] * len(planned)

    # Shots in the same place are drawn in order so each can follow the one before;
    # different places are independent and run in parallel.
    chains: dict[str, list[int]] = {}
    for index, shot in enumerate(planned):
        chains.setdefault(shot.place or f"shot-{index}", []).append(index)

    def keep(i: int, score: float | None) -> Illustration:
        return previous[i].model_copy(update={
            "moment": scenes[i].scene, "passage": scenes[i].passage, "after_segment": scenes[i].after_segment,
            "characters": planned[i].characters, "resemblance_score": score,
        })

    def run_chain(indexes: list[int]) -> None:
        last = _earlier_view(story.id, bible, planned[indexes[0]].place, chapter)
        for i in indexes:
            hint = correction
            if i in changed:  # the text moved: keep the image if it still tells the same thing
                verdict = scene.check(bible, planned[i], vb.absolute(previous[i].path), client, costs,
                                      scenes[i].passage)
                score = previous[i].resemblance_score if verdict is None else verdict.overall(planned[i].characters)
                if verdict is None or score >= config.CONSISTENCY_THRESHOLD:
                    results[i] = keep(i, score)
                else:
                    hint = " ".join(filter(None, [correction, verdict.fix, verdict.contradictions]))
            elif i not in redraw:
                results[i] = keep(i, previous[i].resemblance_score)
            if results[i] is None:
                path, prompt, score = scene.draw_shot(
                    bible, planned[i], out_dir / f"image{i + 1}", client, costs, previous=last,
                    correction=hint, passage=scenes[i].passage,
                )
                results[i] = Illustration(
                    path=vb.relative(path), moment=scenes[i].scene, prompt=prompt, resemblance_score=score,
                    characters=planned[i].characters, passage=scenes[i].passage,
                    after_segment=scenes[i].after_segment,
                )
                bible.gallery.append(vb.DrawnImage(path=results[i].path, chapter=chapter,
                                                   place=planned[i].place, score=score))
            # Only a checked image may serve as the next continuity reference.
            good = (results[i].resemblance_score or 0) >= config.CONSISTENCY_THRESHOLD
            last = vb.absolute(results[i].path) if good else last

    try:
        with ThreadPoolExecutor(max_workers=config.IMAGE_CONCURRENCY) as pool:
            list(pool.map(run_chain, chains.values()))
    finally:
        vb.save(story.id, bible)
    return results


def _line(segment) -> str:
    return f"{segment.speaker} : « {segment.text} »" if segment.speaker else segment.text


def _scenes(plan: ChapterPlan, text: ChapterText | None) -> list[shots.Scene]:
    """The writer's illustrations, each with the text read since the previous one."""
    if not text or not text.illustrations:
        return [shots.Scene(scene=m) for m in plan.illustration_moments]
    result, start = [], 0
    for wanted in text.illustrations:
        end = min(wanted.after_segment, len(text.segments))
        # An image before any new line illustrates what comes next.
        passage = text.segments[start:end] or text.segments[end:end + 2]
        result.append(shots.Scene(scene=wanted.scene, characters=wanted.characters, after_segment=end,
                                  passage=" ".join(_line(s) for s in passage)))
        start = max(start, end)
    return result


def _chapter_text(text: ChapterText) -> str:
    lines = [text.title, text.hook]
    for position, segment in enumerate([*text.segments, None]):
        lines += [f"[IMAGE {n}]" for n, s in enumerate(text.illustrations, start=1)
                  if min(s.after_segment, len(text.segments)) == position]
        if segment:
            lines.append(_line(segment))
    return "\n".join(lines)


def _to_redraw(previous: list[Illustration], remarks: list[CriterionScore] | None) -> set[int]:
    """Images named in the remarks («image 2»), else those below the threshold, else the weakest."""
    text = " ".join(r.remark for r in remarks or [])
    groups = re.findall(r"(?:image|illustration)s?\s*(?:n°\s*)?(\d+(?:(?:\s*,\s*|\s+et\s+)\d+\b)*)", text, re.I)
    named = {int(n) - 1 for group in groups for n in re.findall(r"\d+", group)}
    named &= set(range(len(previous)))
    if named:
        return named
    scores = [i.resemblance_score if i.resemblance_score is not None else 1.0 for i in previous]
    weak = {i for i, s in enumerate(scores) if s < config.CONSISTENCY_THRESHOLD}
    return weak or {scores.index(min(scores))}


def _earlier_view(story_id: str, bible: vb.VisualBible, place: str | None, chapter: int) -> Path | None:
    """Latest good image of this place from a previous chapter: continuity across letters.
    Only images of the chapters actually kept count, not rejected iterations."""
    if place is None:
        return None
    for drawn in reversed(bible.gallery):
        if (drawn.place == place and drawn.chapter < chapter
                and (drawn.score or 0) >= config.CONSISTENCY_THRESHOLD and vb.absolute(drawn.path).exists()
                and drawn.path in _kept_images(story_id, bible, drawn.chapter)):
            return vb.absolute(drawn.path)
    return None


def _kept_images(story_id: str, bible: vb.VisualBible, chapter: int) -> set[str]:
    """Images of the best iteration if the chapter result is saved, else everything drawn for it."""
    try:
        result = storage.load_result(story_id, chapter)
    except FileNotFoundError:
        return {d.path for d in bible.gallery if d.chapter == chapter}
    best = result.iterations[result.best_iteration - 1]
    return {i.path for i in best.illustrations}


def _record_reference(story: Story, sheet: str) -> None:
    """Keep the hero sheet path in story.json and, when block A has one, in hero.json."""
    if story.hero.reference_image != sheet:
        story.hero.reference_image = sheet
        stored = storage.load_story(story.id)
        stored.hero.reference_image = sheet
        storage.save_story(stored)
    path = storage.story_dir(story.id) / "hero.json"
    if path.exists():
        hero = ls.HeroSheet.model_validate_json(path.read_text(encoding="utf-8"))
        if hero.reference_images != [sheet]:
            hero.reference_images = [sheet]
            path.write_text(hero.model_dump_json(indent=2) + "\n", encoding="utf-8")
