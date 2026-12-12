"""Writer (block A): multi-voice chapter. Claude Sonnet."""

from ..costs import CostTracker
from ..models import ChapterPlan, ChapterText, CriterionScore, Story


def write_chapter(
    story: Story,
    plan: ChapterPlan,
    costs: CostTracker,
    remarks: list[CriterionScore] | None = None,
) -> ChapterText:
    """Parent reads the narration (reader='parent'), the child reads the hero's lines (reader='child')."""
    from . import block_a

    return block_a.write_chapter(story, plan, costs, remarks)
