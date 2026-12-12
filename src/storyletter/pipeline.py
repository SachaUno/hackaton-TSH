"""The review loop (block C, Louis): a plain Python loop, no framework.

Run: uv run python -m storyletter.pipeline leo 4 --option 1 --feedback trop_dur
     add --stubs to replace agents that are not built yet by stand-ins,
     or --offline to use stand-ins everywhere (no AI call, no cost).
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable
from datetime import datetime
from typing import Literal

from . import config, storage
from .agents import block_a, illustrator, level_adapter, reviewer, scenarist, stubs, writer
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

# real: real agents only. fallback: stand-in when an agent raises NotImplementedError. offline: stand-ins only.
StubMode = Literal["real", "fallback", "offline"]

REAL = {
    "scenarist": scenarist.plan_chapter,
    "writer": writer.write_chapter,
    "level_adapter": level_adapter.adapt_level,
    "illustrator": illustrator.illustrate,
    "reviewer": reviewer.review,
}
STUB = {
    "scenarist": stubs.plan_chapter,
    "writer": stubs.write_chapter,
    "level_adapter": stubs.adapt_level,
    "illustrator": stubs.illustrate,
    "reviewer": stubs.review,
}


def _make_runner(mode: StubMode, emit: EventCallback):
    def run(agent: str, *args, **kwargs):
        if mode == "offline":
            return STUB[agent](*args, **kwargs)
        try:
            return REAL[agent](*args, **kwargs)
        except NotImplementedError:
            if mode == "real":
                raise
            emit("stub", {"agent": agent})
            return STUB[agent](*args, **kwargs)
    return run


def _remarks_for(review_scores: list[CriterionScore], agent: str) -> list[CriterionScore]:
    return [s for s in review_scores if s.target_agent == agent and s.score < 5]


def generate(request: ChapterRequest, on_event: EventCallback | None = None,
             stub_mode: StubMode = "real") -> GenerationResult:
    emit = on_event or (lambda _step, _data: None)
    run = _make_runner(stub_mode, emit)
    stubs.reset()
    # The chapter before this one is now part of the story: remember it before writing the next.
    memory_costs = CostTracker()
    if stub_mode == "offline":
        story = block_a.load_story(request.story_id)
    else:
        story = block_a.commit_previous(request.story_id, request.chapter_number, memory_costs)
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
        if number == 1:
            costs.entries.extend(memory_costs.entries)
        remarks = previous.review.scores if previous else []

        # Re-run only the agents the reviewer pointed at; reuse the rest.
        redo_plan = previous is None or _remarks_for(remarks, "scenarist")
        redo_text = redo_plan or _remarks_for(remarks, "writer") or _remarks_for(remarks, "level_adapter")
        # The images are drawn from the text: a rewritten text means they must be checked again.
        redo_images = redo_text or _remarks_for(remarks, "illustrator")

        emit("scenarist", {"iteration": number})
        plan = (
            run("scenarist", story, request, illustration_count, costs, _remarks_for(remarks, "scenarist"))
            if redo_plan else previous.plan
        )

        if redo_text:
            if redo_plan or _remarks_for(remarks, "writer"):
                emit("writer", {"iteration": number})
                text = run("writer", story, plan, costs, _remarks_for(remarks, "writer"),
                           request=request, child_share=child_share)
            else:  # only the level is wrong: adapt the same text
                text = previous.text
            emit("level_adapter", {"iteration": number})
            text = run("level_adapter", story, text, child_share, costs, _remarks_for(remarks, "level_adapter"),
                       request=request)
        else:
            text = previous.text

        if redo_images:
            emit("illustrator", {"iteration": number})
            images = run(
                "illustrator",
                story, plan, images_dir / f"it{number}", costs,
                previous=None if redo_plan else previous.illustrations,
                remarks=_remarks_for(remarks, "illustrator"),
                text=text,
            )
        else:
            images = previous.illustrations

        emit("reviewer", {"iteration": number})
        review = run("reviewer", story, request, text, images, costs)

        iteration = Iteration(number=number, plan=plan, text=text, illustrations=images,
                              review=review, costs=costs.entries)
        iterations.append(iteration)
        emit("iteration_done", {"iteration": number, "score": review.weighted_average,
                                "passed": review.passed, "cost_usd": costs.total_usd})
        # Saved after every iteration: nothing is lost if a later call fails.
        result = _result(request, iterations, started_at, t0)
        storage.save_result(result)
        if review.passed:
            break
        previous = iteration

    emit("done", {"status": result.status, "cost_eur": result.total_cost_eur})
    return result


def _result(request: ChapterRequest, iterations: list[Iteration], started_at: datetime, t0: float) -> GenerationResult:
    best = max(iterations, key=lambda it: (it.review.passed, it.review.weighted_average))
    all_costs = [c for it in iterations for c in it.costs]
    total_usd = sum(c.cost_usd for c in all_costs)
    return GenerationResult(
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the next chapter of a story.")
    parser.add_argument("story_id")
    parser.add_argument("chapter", type=int)
    parser.add_argument("--option", type=int)
    parser.add_argument("--idea")
    parser.add_argument("--feedback", choices=[f.value for f in Feedback])
    stub = parser.add_mutually_exclusive_group()
    stub.add_argument("--stubs", action="store_true", help="Stand-ins for agents not built yet.")
    stub.add_argument("--offline", action="store_true", help="Stand-ins everywhere: no AI call.")
    args = parser.parse_args()

    choice = ChildChoice(option_index=args.option, free_idea=args.idea) if (args.option or args.idea) else None
    request = ChapterRequest(story_id=args.story_id, chapter_number=args.chapter, choice=choice,
                             feedback=Feedback(args.feedback) if args.feedback else None)
    mode = "offline" if args.offline else "fallback" if args.stubs else "real"
    result = generate(request, on_event=lambda step, data: print(f"[{step}] {data}"), stub_mode=mode)
    print(f"{result.status} | best iteration {result.best_iteration}/{len(result.iterations)} "
          f"| {result.total_cost_eur:.2f} EUR | {result.total_duration_s:.0f}s | {result.ai_calls} AI calls")


if __name__ == "__main__":
    main()
