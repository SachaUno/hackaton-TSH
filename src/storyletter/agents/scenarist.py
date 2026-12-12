"""Scenarist (block A): decides what happens. Claude Sonnet, prompts in `letter/agents.py`."""

from ..costs import CostTracker
from ..models import ChapterPlan, ChapterRequest, CriterionScore, Story
from . import block_a


def plan_chapter(
    story: Story,
    request: ChapterRequest,
    illustration_count: int,
    costs: CostTracker,
    remarks: list[CriterionScore] | None = None,
) -> ChapterPlan:
    """Follow the child's choice, never contradict the story bible.
    Return exactly `illustration_count` illustration_moments."""
    return block_a.plan_chapter(story, request, illustration_count, costs, remarks)
