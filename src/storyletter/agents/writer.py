"""Writer (block A): multi-voice chapter. Claude Sonnet, prompts in `letter/agents.py`."""

from ..costs import CostTracker
from ..models import ChapterPlan, ChapterRequest, ChapterText, CriterionScore, Story
from . import block_a


def write_chapter(
    story: Story,
    plan: ChapterPlan,
    costs: CostTracker,
    remarks: list[CriterionScore] | None = None,
    request: ChapterRequest | None = None,
    child_share: float | None = None,
) -> ChapterText:
    """Parent reads the narration (reader='parent'), the child reads the hero's lines (reader='child').
    The illustrations are placed in the text: block B draws them from it."""
    return block_a.write_chapter(story, plan, costs, remarks, request, child_share)
