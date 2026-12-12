"""The review loop (block C, Louis): a plain Python loop, no framework.

Run: uv run python -m storyletter.pipeline leo 4 --option 1 --feedback trop_dur
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable
from datetime import datetime

from . import config, storage
from .agents import illustrator, level_adapter, reviewer, scenarist, writer
from .costs import CostTracker
from .models import (
    ChapterRequest,
    ChildChoice,
    CriterionScore,
    Feedback,
    GenerationResult,
    GenerationStatus,
    Iteration,
)

# Streamlit (block D) passes a callback to show progress: on_event("writer", {...})
EventCallback = Callable[[str, dict], None]


def _remarks_for(review_scores: list[CriterionScore], agent: str) -> list[CriterionScore]:
    return [s for s in review_scores if s.target_agent == agent and s.score < 5]


def generate(request: ChapterRequest, on_event: EventCallback | None = None) -> GenerationResult:
    emit = on_event or (lambda _step, _data: None)
    story = storage.load_story(request.story_id)
    affinity = config.next_affinity(story.reading_affinity, request.feedback)
    illustration_count, child_share = config.AFFINITY_TABLE[affinity]
    illustration_count = max(illustration_count, config.MIN_ILLUSTRATIONS)
    images_dir = storage.story_dir(story.id) / "illustrations" / f"ch{request.chapter_number}"

    started_at = datetime.now()
    t0 = time.perf_counter()
    iterations: list[Iteration] = []
    previous: Iteration | None = None

    for number in range(1, config.MAX_ITERATIONS + 1):
        costs = CostTracker()
        remarks = previous.review.scores if previous else []

        # Re-run only the agents the reviewer pointed at; reuse the rest.
        redo_plan = previous is None or _remarks_for(remarks, "scenarist")
        redo_text = redo_plan or _remarks_for(remarks, "writer") or _remarks_for(remarks, "level_adapter")
        redo_images = redo_plan or _remarks_for(remarks, "illustrator")

        emit("scenarist", {"iteration": number})
        plan = (
            scenarist.plan_chapter(story, request, illustration_count, costs, _remarks_for(remarks, "scenarist"))
            if redo_plan else previous.plan
        )

        if redo_text:
            emit("writer", {"iteration": number})
            text = writer.write_chapter(story, plan, costs, _remarks_for(remarks, "writer"))
            emit("level_adapter", {"iteration": number})
            text = level_adapter.adapt_level(story, text, child_share, costs, _remarks_for(remarks, "level_adapter"))
        else:
            text = previous.text

        if redo_images:
            emit("illustrator", {"iteration": number})
            images = illustrator.illustrate(
                story, plan, images_dir / f"it{number}", costs,
                previous=None if redo_plan else previous.illustrations,
                remarks=_remarks_for(remarks, "illustrator"),
            )
        else:
            images = previous.illustrations

        emit("reviewer", {"iteration": number})
        review = reviewer.review(story, request, text, images, costs)

        iteration = Iteration(number=number, plan=plan, text=text, illustrations=images,
                              review=review, costs=costs.entries)
        iterations.append(iteration)
        emit("iteration_done", {"iteration": number, "score": review.weighted_average,
                                "passed": review.passed, "cost_usd": costs.total_usd})
        if review.passed:
            break
        previous = iteration

    best = max(iterations, key=lambda it: it.review.weighted_average)
    all_costs = [c for it in iterations for c in it.costs]
    total_usd = sum(c.cost_usd for c in all_costs)
    result = GenerationResult(
        request=request,
        status=GenerationStatus.TO_REVIEW if best.review.passed else GenerationStatus.HANDED_OVER,
        best_iteration=best.number,
        iterations=iterations,
        total_cost_usd=total_usd,
        total_cost_eur=total_usd * config.USD_TO_EUR,
        total_duration_s=time.perf_counter() - t0,
        ai_calls=len(all_costs),
        started_at=started_at,
        finished_at=datetime.now(),
    )
    storage.save_result(result)
    emit("done", {"status": result.status, "cost_eur": result.total_cost_eur})
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the next chapter of a story.")
    parser.add_argument("story_id")
    parser.add_argument("chapter", type=int)
    parser.add_argument("--option", type=int)
    parser.add_argument("--idea")
    parser.add_argument("--feedback", choices=[f.value for f in Feedback])
    args = parser.parse_args()

    choice = ChildChoice(option_index=args.option, free_idea=args.idea) if (args.option or args.idea) else None
    request = ChapterRequest(story_id=args.story_id, chapter_number=args.chapter, choice=choice,
                             feedback=Feedback(args.feedback) if args.feedback else None)
    result = generate(request, on_event=lambda step, data: print(f"[{step}] {data}"))
    print(f"{result.status} | best iteration {result.best_iteration}/{len(result.iterations)} "
          f"| {result.total_cost_eur:.2f} EUR | {result.total_duration_s:.0f}s | {result.ai_calls} AI calls")


if __name__ == "__main__":
    main()
