"""Stand-in agents: no AI call, no cost. They let the loop run end to end
while a block is still being built (pipeline --stubs), and keep the demo alive offline.

Each stub has the same signature as the real agent it replaces.
"""

from __future__ import annotations

from pathlib import Path

from ..costs import CostTracker
from ..models import (
    ChapterPlan,
    ChapterRequest,
    ChapterText,
    CriterionScore,
    Illustration,
    Review,
    Segment,
    Story,
)
from . import reviewer as real_reviewer

_review_calls = 0


def reset() -> None:
    global _review_calls
    _review_calls = 0


def plan_chapter(story: Story, request: ChapterRequest, illustration_count: int, costs: CostTracker,
                 remarks: list[CriterionScore] | None = None) -> ChapterPlan:
    hero = story.hero.first_name
    return ChapterPlan(
        hook=f"{hero} pousse la trappe : un escalier noir descend sous le château.",
        beats=[f"{hero} et ses amis descendent l'escalier.", "Ils trouvent une porte fermée.",
               "Une voix chuchote derrière la porte."],
        cliffhanger="La poignée de la porte se met à tourner toute seule.",
        next_options=["Ouvrir la porte.", "Se cacher et attendre."],
        illustration_moments=[f"Moment {i + 1} du chapitre" for i in range(illustration_count)],
    )


def write_chapter(story: Story, plan: ChapterPlan, costs: CostTracker,
                  remarks: list[CriterionScore] | None = None, **_) -> ChapterText:
    hero = story.hero.first_name
    return ChapterText(
        title="L'escalier sous la tour",
        hook=plan.hook,
        segments=[
            Segment(reader="parent", text=" ".join(plan.beats)),
            Segment(reader="child", speaker=hero, text="Qui est là ?"),
            Segment(reader="parent", text=plan.cliffhanger),
        ],
        next_options=plan.next_options,
    )


def adapt_level(story: Story, text: ChapterText, child_share: float, costs: CostTracker,
                remarks: list[CriterionScore] | None = None, **_) -> ChapterText:
    return text.model_copy(update={"readability": {"child_share": child_share}})


def illustrate(story: Story, plan: ChapterPlan, out_dir: Path, costs: CostTracker,
               previous: list[Illustration] | None = None,
               remarks: list[CriterionScore] | None = None, **_) -> list[Illustration]:
    return [Illustration(path=str(out_dir / f"{i + 1}.png"), moment=m, prompt="(stub)")
            for i, m in enumerate(plan.illustration_moments)]


def review(story: Story, request: ChapterRequest, text: ChapterText,
           illustrations: list[Illustration], costs: CostTracker) -> Review:
    """Scores rise by one point per call, so the loop passes on the second iteration."""
    global _review_calls
    _review_calls += 1
    base = min(5, 2 + _review_calls)
    scores = [
        CriterionScore(criterion=c, score=base if c != "visuel" else min(5, base + 1),
                       remark="(stub) À améliorer." if base < 5 else "(stub) Rien à corriger.",
                       target_agent=real_reviewer.DEFAULT_TARGET[c] if base < 5 else None)
        for c in real_reviewer.CRITERIA
    ]
    return real_reviewer.build_review(scores, f"(stub) relecture n° {_review_calls}")
