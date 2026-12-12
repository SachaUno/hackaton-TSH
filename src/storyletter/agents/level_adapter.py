"""Level adapter (block A): adjusts length, vocabulary, child share. Claude Haiku."""

from ..costs import CostTracker
from ..models import ChapterText, CriterionScore, Story


def adapt_level(
    story: Story,
    text: ChapterText,
    child_share: float,
    costs: CostTracker,
    remarks: list[CriterionScore] | None = None,
) -> ChapterText:
    """Target `child_share` of the text read by the child. Fill text.readability
    with storyletter.readability.measure()."""
    from . import block_a

    return block_a.adapt_level(story, text, child_share, costs, remarks)
