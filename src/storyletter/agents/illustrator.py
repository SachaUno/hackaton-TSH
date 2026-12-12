"""Illustrator (block B): hero reference sheet and chapter illustrations. Nano Banana."""

from pathlib import Path

from ..costs import CostTracker
from ..models import ChapterPlan, CriterionScore, Illustration, Story


def make_reference_sheet(story: Story, out_dir: Path, costs: CostTracker) -> str:
    """Front, profile, full body, fixed outfit and colours. Return the image path."""
    raise NotImplementedError("Block B")


def illustrate(
    story: Story,
    plan: ChapterPlan,
    out_dir: Path,
    costs: CostTracker,
    previous: list[Illustration] | None = None,
    remarks: list[CriterionScore] | None = None,
) -> list[Illustration]:
    """One image per plan.illustration_moments, with story.hero.reference_image as reference.
    On a retry, `previous` holds the last images: redraw only those the remarks point at."""
    raise NotImplementedError("Block B")
