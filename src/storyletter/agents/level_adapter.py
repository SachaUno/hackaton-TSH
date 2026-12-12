"""Level adapter (block A): adjusts length, vocabulary, child share. Claude Haiku."""

from ..costs import CostTracker
from ..models import ChapterRequest, ChapterText, CriterionScore, Story
from . import block_a


def adapt_level(
    story: Story,
    text: ChapterText,
    child_share: float,
    costs: CostTracker,
    remarks: list[CriterionScore] | None = None,
    request: ChapterRequest | None = None,
) -> ChapterText:
    """Target `child_share` of the text read by the child. Fill text.readability
    with the measures of block A (`letter/metrics.py`)."""
    return block_a.adapt_level(story, text, child_share, costs, remarks, request)
