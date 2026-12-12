"""Bridge between Cédric's block A code (letter/, letter/schemas.py) and the
loop's contract (storyletter.models). Thin converters only: the prompts and the
metrics stay in letter/. Both formats live side by side until after the demo.

The loop's agent signatures do not carry everything block A needs (the writer
needs the request, the full ScenePlan). plan_chapter() keeps them in _CONTEXT
for the next calls of the same chapter.
"""

from __future__ import annotations

import sys
from pathlib import Path

try:  # `letter` sits at the repo root, outside the installed package.
    import letter  # noqa: F401
except ImportError:  # e.g. `streamlit run app/streamlit_app.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from letter import agents as a  # noqa: E402
from letter import llm  # noqa: E402
from letter import schemas as s  # noqa: E402
from letter.metrics import measure as letter_measure  # noqa: E402

from .. import models as m  # noqa: E402
from ..costs import CostTracker  # noqa: E402

# Last request and plan of each story, set by plan_chapter (writer needs them).
_CONTEXT: dict[str, dict] = {}


# --------------------------------------------------------------------------- inputs


def to_hero(story: m.Story) -> s.HeroSheet:
    h = story.hero
    return s.HeroSheet(
        story_id=story.id, first_name=h.first_name, age=h.age, grade=h.school_class,
        reading_level=h.reading_level, appearance=h.appearance, personality=h.personality,
        universe=h.universe, art_style=h.art_style,
        close_people=[s.Person(name=r.name, role=r.role, description=r.description) for r in h.relatives],
        reference_images=[h.reference_image] if h.reference_image else [],
    )


def to_bible(story: m.Story) -> s.StoryBible:
    b = story.bible
    known = max(story.current_chapter, 1)
    return s.StoryBible(
        story_id=story.id, season_length=story.season_length,
        characters=[s.Character(name=k, description=v, first_chapter=1) for k, v in b.characters.items()],
        places=[s.Place(name=k, description=v, first_chapter=1) for k, v in b.places.items()],
        objects=[s.StoryObject(name=k, description=v, first_chapter=1) for k, v in b.objects.items()],
        open_threads=[s.OpenThread(id=f"fil_{i}", description=t, opened_in=1)
                      for i, t in enumerate(b.open_threads, 1)],
        chapters=[s.ChapterSummary(number=min(i, known), title="", summary=t)
                  for i, t in enumerate(b.chapter_summaries, 1)],
    )


def to_request(story: m.Story, request: m.ChapterRequest) -> s.ChapterRequest:
    choice = request.choice
    choice_id = choice.option_index if choice else None
    choice_text = None
    if choice_id is not None and 0 < choice_id <= len(story.last_options):
        choice_text = story.last_options[choice_id - 1]
    return s.ChapterRequest(
        story_id=request.story_id, chapter_number=request.chapter_number,
        choice_id=choice_id, choice_text=choice_text,
        free_idea=choice.free_idea if choice else None,
        feedback=s.Feedback(request.feedback.value) if request.feedback else None,
    )


def to_remarks(remarks: list[m.CriterionScore] | None) -> list[str]:
    return [f"[{r.criterion}, note {r.score}/5] {r.remark}" for r in remarks or []]


def record_cost(costs: CostTracker, entry: s.CostEntry, model: str) -> None:
    # The requested model id, not response.model, so config prices match.
    costs.add_text(entry.agent, model, entry.input_tokens, entry.output_tokens, entry.duration_s)


def context(story: m.Story, request: m.ChapterRequest | None = None) -> dict:
    ctx = _CONTEXT.setdefault(story.id, {})
    if request is not None:
        ctx["request"] = to_request(story, request)
    if "request" not in ctx:  # writer called without the scenarist: next chapter, no choice
        ctx["request"] = s.ChapterRequest(story_id=story.id, chapter_number=story.current_chapter + 1)
    return ctx


# --------------------------------------------------------------------------- plan


def fit_moments(ideas: list[str], beats: list[str], count: int, hero: str) -> list[str]:
    """Exactly `count` illustration moments: block A picks its own count, the loop decides."""
    moments = list(ideas[:count])
    extra = [b if hero in b else f"{hero} : {b}" for b in beats]
    extra = [b for b in extra if b not in moments]
    while len(moments) < count:
        moments.append(extra.pop(0) if extra else f"{hero}, moment fort du chapitre")
    return moments


def to_plan(plan: s.ScenePlan, count: int, hero: str) -> m.ChapterPlan:
    return m.ChapterPlan(
        hook=plan.hook_idea, beats=plan.beats, cliffhanger=plan.cliffhanger_idea,
        next_options=plan.next_choices[:3],
        illustration_moments=fit_moments(plan.illustration_ideas, plan.beats, count, hero),
    )


def from_plan(plan: m.ChapterPlan) -> s.ScenePlan:
    return s.ScenePlan(
        summary=" ".join(plan.beats), beats=plan.beats, hook_idea=plan.hook,
        cliffhanger_idea=plan.cliffhanger, next_choices=plan.next_options,
        illustration_ideas=plan.illustration_moments,
    )


# --------------------------------------------------------------------------- text


def to_text(draft: a.Draft, hero: str) -> m.ChapterText:
    """Narration and other characters -> parent; hero lines -> child.
    Illustration blocks are dropped (the loop draws plan.illustration_moments).
    The cliffhanger becomes the last parent segment."""
    segments = []
    for b in draft.blocks:
        if b.kind == "narration":
            segments.append(m.Segment(reader="parent", text=b.text))
        elif b.kind == "dialogue":
            segments.append(m.Segment(reader="child" if b.is_hero else "parent",
                                      speaker=b.speaker or (hero if b.is_hero else None), text=b.text))
    segments.append(m.Segment(reader="parent", text=draft.cliffhanger))
    return m.ChapterText(title=draft.title, hook=draft.hook, segments=segments,
                         next_options=draft.next_choices[:3])


def to_draft(text: m.ChapterText) -> a.Draft:
    segments = list(text.segments)
    cliffhanger = ""
    if segments and segments[-1].reader == "parent" and not segments[-1].speaker:
        cliffhanger = segments.pop().text
    blocks = []
    for seg in segments:
        if seg.reader == "child":
            blocks.append(a.DraftBlock(kind="dialogue", speaker=seg.speaker or "", is_hero=True,
                                       text=seg.text, characters=[]))
        elif seg.speaker:
            blocks.append(a.DraftBlock(kind="dialogue", speaker=seg.speaker, is_hero=False,
                                       text=seg.text, characters=[]))
        else:
            blocks.append(a.DraftBlock(kind="narration", speaker="", is_hero=False,
                                       text=seg.text, characters=[]))
    return a.Draft(title=text.title, hook=text.hook, blocks=blocks, cliffhanger=cliffhanger,
                   next_choices=text.next_options)


def letter_metrics(text: m.ChapterText) -> s.ReadingMetrics:
    blocks = [s.DialogueBlock(speaker=seg.speaker or "", is_hero=True, text=seg.text)
              if seg.reader == "child" else s.NarrationBlock(text=seg.text)
              for seg in text.segments]
    # measure() only reads hook, blocks and cliffhanger: skip the other required fields.
    return letter_measure(s.Chapter.model_construct(hook=text.hook, blocks=blocks, cliffhanger=""))


def to_readability(metrics: s.ReadingMetrics) -> dict[str, float]:
    out = {
        "words": float(metrics.words),
        "sentences": float(metrics.sentences),
        "words_per_sentence": metrics.words_per_sentence,
        "syllables_per_word": metrics.syllables_per_word,
        "child_share": metrics.child_word_ratio,
        "child_words_per_line": metrics.child_words_per_line,
    }
    if metrics.rare_word_ratio is not None:
        out["rare_word_pct"] = round(metrics.rare_word_ratio * 100, 1)
    return out


# --------------------------------------------------------------------------- agents


def plan_chapter(story, request, illustration_count, costs, remarks=None) -> m.ChapterPlan:
    ctx = context(story, request)
    plan, cost = a.scenarist(to_hero(story), to_bible(story), ctx["request"], to_remarks(remarks))
    record_cost(costs, cost, llm.SONNET)
    result = to_plan(plan, illustration_count, story.hero.first_name)
    ctx["plan"] = (result, plan)
    return result


def write_chapter(story, plan, costs, remarks=None) -> m.ChapterText:
    ctx = context(story)
    cached = ctx.get("plan")
    scene = cached[1] if cached and cached[0] == plan else from_plan(plan)
    draft, cost = a.writer(to_hero(story), to_bible(story), ctx["request"], scene, to_remarks(remarks))
    record_cost(costs, cost, llm.SONNET)
    return to_text(draft, story.hero.first_name)


def adapt_level(story, text, child_share, costs, remarks=None) -> m.ChapterText:
    ctx = context(story)
    notes = to_remarks(remarks) + [
        f"Part du texte lue par l'enfant visée par la boucle : environ {round(child_share * 100)} %."
    ]
    adapted, cost = a.level_adapter(to_hero(story), ctx["request"], to_draft(text),
                                    letter_metrics(text), notes)
    record_cost(costs, cost, llm.HAIKU)
    out = to_text(adapted, story.hero.first_name)
    out.readability = to_readability(letter_metrics(out))
    return out
