"""Glue between the review loop and the text agents of block A (package `letter`, Cédric).

The loop speaks `storyletter.models`, block A speaks `letter.schemas`. Everything that
translates one into the other is here:

- the three text steps (plan, write, adapt), used by scenarist.py, writer.py, level_adapter.py;
- the story memory: data/stories/<id>/bible.json, written by block A, is what every agent reads,
  and it is updated once a chapter is final (when the next one is asked for).
"""

import os

from letter import agents
from letter import schemas as ls
from letter import text as block_a_text
from letter.metrics import measure

from .. import config, storage
from ..costs import CostTracker
from ..errors import AgentUnavailable
from ..models import (
    ChapterPlan,
    ChapterRequest,
    ChapterText,
    CriterionScore,
    IllustrationScene,
    Segment,
    Story,
    StoryBible,
)


def _require_claude() -> None:
    if not (os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN")):
        raise AgentUnavailable("ANTHROPIC_API_KEY manquante dans .env (agents de texte, bloc A).")


def _track(costs: CostTracker, entry: ls.CostEntry, fallback_model: str) -> None:
    model = entry.model if entry.model in config.PRICES_PER_MTOK else fallback_model
    costs.add_text(entry.agent, model, entry.input_tokens, entry.output_tokens, entry.duration_s)


def _remarks(remarks: list[CriterionScore] | None) -> list[str] | None:
    return [f"[{r.criterion}, note {r.score}/5] {r.remark}" for r in remarks or []] or None


# --- Story sheet and memory ------------------------------------------------------


def hero_sheet(story: Story) -> ls.HeroSheet:
    hero = story.hero
    return ls.HeroSheet(
        story_id=story.id, first_name=hero.first_name, age=hero.age, grade=hero.school_class,
        reading_level=hero.reading_level, appearance=hero.appearance, personality=hero.personality,
        universe=hero.universe, art_style=hero.art_style,
        close_people=[ls.Person(name=r.name, role=r.role, description=r.description) for r in hero.relatives],
        reference_images=[hero.reference_image] if hero.reference_image else [],
    )


def block_a_bible(story: Story) -> ls.StoryBible:
    """bible.json if block A has one for this story, else the story.json memory converted."""
    path = storage.story_dir(story.id) / "bible.json"
    if path.exists():
        return ls.StoryBible.model_validate_json(path.read_text(encoding="utf-8"))
    memory = story.bible
    return ls.StoryBible(
        story_id=story.id,
        season_length=story.season_length,
        characters=[ls.Character(name=n, description=d, first_chapter=1) for n, d in memory.characters.items()],
        places=[ls.Place(name=n, description=d, first_chapter=1) for n, d in memory.places.items()],
        objects=[ls.StoryObject(name=n, description=d, first_chapter=1) for n, d in memory.objects.items()],
        open_threads=[ls.OpenThread(id=f"t{i}", description=d, opened_in=1)
                      for i, d in enumerate(memory.open_threads, start=1)],
        chapters=[ls.ChapterSummary(number=i, title="", summary=s)
                  for i, s in enumerate(memory.chapter_summaries, start=1)],
    )


def shared_bible(bible: ls.StoryBible) -> StoryBible:
    return StoryBible(
        characters={c.name: c.description for c in bible.characters},
        places={p.name: p.description for p in bible.places},
        objects={o.name: o.description + (f" Détenu par {o.holder}." if o.holder else "")
                 for o in bible.objects},
        open_threads=[t.description for t in bible.open_threads if t.closed_in is None],
        chapter_summaries=[c.summary for c in sorted(bible.chapters, key=lambda c: c.number)],
    )


def load_story(story_id: str) -> Story:
    """The story as every agent must see it: with block A's bible when there is one."""
    story = storage.load_story(story_id)
    if (storage.story_dir(story_id) / "bible.json").exists():
        story.bible = shared_bible(block_a_bible(story))
    return story


def commit_previous(story_id: str, chapter_number: int, costs: CostTracker) -> Story:
    """Before chapter N is written, record the chapters before it as part of the story:
    bible, current chapter and offered options. Chapters written by stand-ins are ignored."""
    story = load_story(story_id)
    for number in range(story.current_chapter + 1, chapter_number):
        try:
            result = storage.load_result(story_id, number)
        except FileNotFoundError:
            break
        if not any(c.agent == "writer" for it in result.iterations for c in it.costs):
            break
        _remember(story, number, result, costs)
    return story


def _remember(story: Story, number: int, result, costs: CostTracker) -> None:
    best = next(it for it in result.iterations if it.number == result.best_iteration)
    directory = storage.story_dir(story.id)
    bible = block_a_bible(story)
    if not any(c.number == number for c in bible.chapters):
        if not (directory / "hero.json").exists():
            block_a_text.save_json(directory / "hero.json", hero_sheet(story))
        block_a_text.save_json(directory / "bible.json", bible)
        request = to_request(story, result.request)
        chapter = block_a_text.to_chapter(request, scene_plan(best.plan), text_to_draft(best.text), [], best.number)
        before = bible
        try:
            _require_claude()
            bible, cost = block_a_text.update_bible(directory, chapter)
            _track(costs, cost, config.SCENARIST_MODEL)
        except Exception as error:  # the next chapter must not depend on this call
            print(f"[block_a] bible updated without AI: {error}")
            bible = before.model_copy(deep=True)
        _keep_memory(bible, before)
        if not any(c.number == number for c in bible.chapters):
            bible.chapters.append(ls.ChapterSummary(
                number=number, title=best.text.title, summary=best.plan.summary or " ".join(best.plan.beats),
                choice_made=request.choice_text, next_choices=best.text.next_options,
            ))
        block_a_text.save_json(directory / "bible.json", bible)

    story.bible = shared_bible(block_a_bible(story) if (directory / "bible.json").exists() else bible)
    story.current_chapter = number
    story.last_options = list(best.text.next_options)
    storage.save_story(story)


def _keep_memory(new: ls.StoryBible, old: ls.StoryBible) -> None:
    """A character, place, object, thread or past chapter never disappears from the bible,
    and past chapters are never rewritten."""
    for field, identity in (("characters", "name"), ("places", "name"), ("objects", "name"),
                            ("open_threads", "id")):
        entries = getattr(new, field)
        present = {getattr(e, identity).casefold() for e in entries}
        entries += [e for e in getattr(old, field) if getattr(e, identity).casefold() not in present]
    past = {c.number for c in old.chapters}
    new.chapters = sorted([*old.chapters, *(c for c in new.chapters if c.number not in past)],
                          key=lambda c: c.number)


# --- Conversions -----------------------------------------------------------------


def to_request(story: Story, request: ChapterRequest | None) -> ls.ChapterRequest:
    if request is None:
        return ls.ChapterRequest(story_id=story.id, chapter_number=story.current_chapter + 1)
    index = request.choice.option_index if request.choice else None
    text = story.last_options[index - 1] if index and 0 < index <= len(story.last_options) else None
    return ls.ChapterRequest(
        story_id=story.id, chapter_number=request.chapter_number, choice_id=index, choice_text=text,
        free_idea=request.choice.free_idea if request.choice else None,
        feedback=ls.Feedback(request.feedback.value) if request.feedback else None,
    )


def scene_plan(plan: ChapterPlan) -> ls.ScenePlan:
    return ls.ScenePlan(
        summary=plan.summary or " ".join(plan.beats), beats=plan.beats, hook_idea=plan.hook,
        cliffhanger_idea=plan.cliffhanger, next_choices=plan.next_options,
        illustration_ideas=plan.illustration_moments,
    )


def draft_to_text(draft: agents.Draft, options: list[str]) -> ChapterText:
    """Block A's blocks -> segments, plus each illustration with its place in the text."""
    segments: list[Segment] = []
    scenes: list[IllustrationScene] = []
    for block in draft.blocks:
        content = block.text.strip()
        if not content:
            continue
        if block.kind == "illustration":
            scenes.append(IllustrationScene(scene=content, characters=block.characters,
                                            after_segment=len(segments)))
        elif block.kind == "dialogue":
            segments.append(Segment(reader="child" if block.is_hero else "parent",
                                    speaker=block.speaker or None, text=content))
        else:
            segments.append(Segment(reader="parent", text=content))
    cliffhanger = draft.cliffhanger.strip()
    if cliffhanger and not (segments and segments[-1].text == cliffhanger):
        segments.append(Segment(reader="parent", text=cliffhanger))
    offered = [o for o in draft.next_choices if o.strip()][:3]
    return ChapterText(title=draft.title, hook=draft.hook, segments=segments, cliffhanger=cliffhanger,
                       next_options=offered if len(offered) >= 2 else options, illustrations=scenes)


def text_to_draft(text: ChapterText) -> agents.Draft:
    segments = text.segments
    if text.cliffhanger and segments and segments[-1].text == text.cliffhanger:
        segments = segments[:-1]
    blocks: list[agents.DraftBlock] = []

    def illustrations(position: int, last: bool = False) -> None:
        for s in text.illustrations:
            if s.after_segment == position or (last and s.after_segment > position):
                blocks.append(agents.DraftBlock(kind="illustration", speaker="", is_hero=False,
                                                text=s.scene, characters=s.characters))

    for position, segment in enumerate(segments):
        illustrations(position)
        dialogue = segment.reader == "child" or bool(segment.speaker)
        blocks.append(agents.DraftBlock(
            kind="dialogue" if dialogue else "narration", speaker=segment.speaker or "",
            is_hero=segment.reader == "child", text=segment.text, characters=[],
        ))
    illustrations(len(segments), last=True)
    return agents.Draft(title=text.title, hook=text.hook, blocks=blocks,
                        cliffhanger=text.cliffhanger, next_choices=text.next_options)


def fit_scenes(scenes: list[IllustrationScene], moments: list[str], segments: int) -> list[IllustrationScene]:
    """Exactly one scene per planned illustration, in reading order."""
    wanted = len(moments)
    if len(scenes) > wanted:
        step = (len(scenes) - 1) / max(wanted - 1, 1)
        scenes = [scenes[round(i * step)] for i in range(wanted)]
    missing = [IllustrationScene(scene=moments[i], after_segment=round((i + 1) * segments / (wanted + 1)))
               for i in range(len(scenes), wanted)]
    return sorted([*scenes, *missing], key=lambda s: s.after_segment)


def measure_text(text: ChapterText, grade: str = "CP") -> dict[str, float]:
    """Block A's measures (letter/metrics.py) for a chapter in the loop's format.
    grade picks the Manulex list for rare words (CP, CE1, CE2-CM2)."""
    request = ls.ChapterRequest(story_id="-", chapter_number=1)
    m = block_a_text.to_chapter(request, None, text_to_draft(text), [], grade=grade).metrics
    values = {"words": m.words, "sentences": m.sentences, "words_per_sentence": m.words_per_sentence,
              "syllables_per_word": m.syllables_per_word, "child_share": m.child_word_ratio,
              "child_words_per_line": m.child_words_per_line}
    if m.rare_word_ratio is not None:
        values["rare_word_pct"] = round(100 * m.rare_word_ratio, 1)
    return values


def _with_readability(text: ChapterText, grade: str = "CP") -> ChapterText:
    return text.model_copy(update={"readability": measure_text(text, grade)})


# --- The three text steps --------------------------------------------------------


def plan_chapter(story: Story, request: ChapterRequest, illustration_count: int, costs: CostTracker,
                 remarks: list[CriterionScore] | None = None) -> ChapterPlan:
    _require_claude()
    plan, cost = agents.scenarist(hero_sheet(story), block_a_bible(story), to_request(story, request),
                                  _remarks(remarks), illustrations=illustration_count)
    _track(costs, cost, config.SCENARIST_MODEL)
    ideas = plan.illustration_ideas[:illustration_count]
    ideas += [plan.beats[i % len(plan.beats)] for i in range(len(ideas), illustration_count)]
    return ChapterPlan(hook=plan.hook_idea, beats=plan.beats, cliffhanger=plan.cliffhanger_idea,
                       next_options=plan.next_choices[:3], illustration_moments=ideas, summary=plan.summary)


def write_chapter(story: Story, plan: ChapterPlan, costs: CostTracker,
                  remarks: list[CriterionScore] | None = None, request: ChapterRequest | None = None,
                  child_share: float | None = None) -> ChapterText:
    _require_claude()
    asked = to_request(story, request)
    draft, cost = agents.writer(hero_sheet(story), block_a_bible(story), asked, scene_plan(plan),
                                _remarks(remarks), illustrations=len(plan.illustration_moments),
                                child_share=child_share)
    _track(costs, cost, config.WRITER_MODEL)
    text = draft_to_text(draft, plan.next_options)
    text.illustrations = fit_scenes(text.illustrations, plan.illustration_moments, len(text.segments))
    return _with_readability(text, story.hero.school_class)


def adapt_level(story: Story, text: ChapterText, child_share: float, costs: CostTracker,
                remarks: list[CriterionScore] | None = None,
                request: ChapterRequest | None = None) -> ChapterText:
    _require_claude()
    asked = to_request(story, request)
    draft = text_to_draft(text)
    metrics = measure(block_a_text.to_chapter(asked, None, draft, []), story.hero.school_class)
    adapted, cost = agents.level_adapter(hero_sheet(story), asked, draft, metrics, _remarks(remarks),
                                         illustrations=len(text.illustrations), child_share=child_share)
    _track(costs, cost, config.LEVEL_ADAPTER_MODEL)
    new = draft_to_text(adapted, text.next_options)
    if not new.segments:
        return text
    _keep_illustrations(new, text)
    return _with_readability(new, story.hero.school_class)


def _keep_illustrations(new: ChapterText, old: ChapterText) -> None:
    """The level adapter rewrites sentences, not the story: it may not drop or add an image,
    nor forget who is in it."""
    if len(new.illustrations) != len(old.illustrations):
        ratio = len(new.segments) / max(len(old.segments), 1)
        new.illustrations = [s.model_copy(update={"after_segment": min(round(s.after_segment * ratio),
                                                                       len(new.segments))})
                             for s in old.illustrations]
        return
    for adapted, original in zip(new.illustrations, old.illustrations):
        adapted.characters = adapted.characters or original.characters
