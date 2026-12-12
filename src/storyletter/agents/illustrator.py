"""Illustrator (block B): hero reference sheet and chapter illustrations. Nano Banana.

Consistency rules (details in docs/coherence-visuelle.md):
- every character, place and object is designed once and frozen in the visual bible;
- each image receives the reference sheets of exactly what it shows;
- each image is checked against those sheets and redrawn alone if it drifts.

`Illustration.resemblance_score` is the weakest of the character and style scores.
"""

import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .. import config, storage
from ..costs import CostTracker
from ..models import ChapterPlan, CriterionScore, Illustration, Story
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
) -> list[Illustration]:
    """One image per plan.illustration_moments. On a retry, `previous` holds the last images:
    redraw only those the remarks point at."""
    client = client or default_client()
    bible = casting.open_bible(story)
    casting.describe_cast(story, bible, client, costs)
    planned = shots.plan_shots(story, plan, bible, client, costs)
    vb.save(story.id, bible)

    used = {n for s in planned for n in [*s.characters, *s.objects, s.place] if n}
    casting.draw_assets(story, bible, [bible.find(n) for n in sorted(used)], client, costs)
    _record_reference(story, bible.find(story.hero.first_name).sheet)

    if previous and len(previous) != len(planned):
        previous = None
    redraw = _to_redraw(previous, remarks) if previous else set(range(len(planned)))
    correction = " ".join(r.remark for r in remarks or [])
    chapter = story.current_chapter + 1
    results: list[Illustration | None] = [None if i in redraw else previous[i] for i in range(len(planned))]

    # Shots in the same place are drawn in order so each can follow the one before;
    # different places are independent and run in parallel.
    chains: dict[str, list[int]] = {}
    for index, shot in enumerate(planned):
        chains.setdefault(shot.place or f"shot-{index}", []).append(index)

    def run_chain(indexes: list[int]) -> None:
        last = _earlier_view(story.id, bible, planned[indexes[0]].place, chapter)
        for i in indexes:
            if i in redraw:
                path, prompt, score = scene.draw_shot(
                    bible, planned[i], out_dir / f"image{i + 1}", client, costs, previous=last,
                    correction=correction,
                )
                results[i] = Illustration(path=vb.relative(path), moment=plan.illustration_moments[i],
                                          prompt=prompt, resemblance_score=score)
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


def _to_redraw(previous: list[Illustration], remarks: list[CriterionScore] | None) -> set[int]:
    """Images named in the remarks («image 2»), else those below the threshold, else the weakest."""
    text = " ".join(r.remark for r in remarks or [])
    named = {int(n) - 1 for n in re.findall(r"(?:image|illustration)\s*(?:n°\s*)?(\d+)", text, re.I)}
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
    if story.hero.reference_image != sheet:
        story.hero.reference_image = sheet
        storage.save_story(story)
