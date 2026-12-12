"""Reviewer (block C): scores text and images. OpenAI, another family than the writer."""

from .. import config
from ..costs import CostTracker
from ..models import ChapterRequest, ChapterText, CriterionScore, Illustration, Review, Story


def weighted_average(scores: list[CriterionScore]) -> float:
    total = sum(config.CRITERION_WEIGHTS[s.criterion] * s.score for s in scores)
    weights = sum(config.CRITERION_WEIGHTS[s.criterion] for s in scores)
    return total / weights


def passes(scores: list[CriterionScore]) -> bool:
    return weighted_average(scores) >= config.MIN_AVERAGE and all(
        s.score >= config.MIN_PER_CRITERION for s in scores
    )


def review(
    story: Story,
    request: ChapterRequest,
    text: ChapterText,
    illustrations: list[Illustration],
    costs: CostTracker,
) -> Review:
    """Score the 6 criteria from 1 to 5, one remark each, and name the agent that must fix it.
    Build the Review with weighted_average() and passes()."""
    raise NotImplementedError("Block C")
