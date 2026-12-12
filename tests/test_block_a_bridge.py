"""Block A agents plugged into the review loop, without any AI call:
llm.ask is replaced by a fake that returns Cédric's real Léo ch. 4 draft."""

import shutil
from pathlib import Path

import pytest

from storyletter.agents import block_a, stubs  # adds the repo root for `letter`
from letter import llm
from letter.schemas import Chapter, CostEntry
from letter.text import to_draft
from storyletter import pipeline, storage
from storyletter.models import ChapterRequest, ChildChoice, Feedback, Story

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = Chapter.model_validate_json((ROOT / "data/stories/leo/chapters/04/text_draft.json").read_text())


@pytest.fixture
def calls(monkeypatch, tmp_path):
    shutil.copytree(ROOT / "data/stories/leo", tmp_path / "leo", ignore=shutil.ignore_patterns("chapters"))
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(pipeline.config, "MAX_ITERATIONS", 3)
    seen = []

    def fake_ask(*, agent, model, system, user, output, **_):
        seen.append((agent, model, user))
        value = SAMPLE.plan if agent == "scenarist" else to_draft(SAMPLE)
        return value, CostEntry(agent=agent, model=model, input_tokens=1000, output_tokens=500, duration_s=1.0)

    monkeypatch.setattr(llm, "ask", fake_ask)
    monkeypatch.setitem(pipeline.REAL, "reviewer", stubs.review)
    monkeypatch.setitem(pipeline.REAL, "illustrator", stubs.illustrate)
    block_a._CONTEXT.clear()
    return seen


def test_loop_runs_with_block_a(calls):
    request = ChapterRequest(story_id="leo", chapter_number=4, choice=ChildChoice(option_index=1),
                             feedback=Feedback.TOO_HARD)
    result = pipeline.generate(request, stub_mode="fallback")

    first = result.iterations[0]
    assert len(first.plan.illustration_moments) == 4  # affinity 2 -> 1 after « trop dur » -> 4 images
    text = first.text
    assert text.title == SAMPLE.title and text.hook == SAMPLE.hook
    assert any(s.reader == "child" and s.speaker == "Léo" for s in text.segments)
    assert text.segments[-1].text == SAMPLE.cliffhanger
    assert {"words_per_sentence", "syllables_per_word", "child_share"} <= text.readability.keys()
    assert 0 < text.readability["child_share"] < 1

    agents = [c[0] for c in calls]
    assert agents[:3] == ["scenarist", "writer", "level_adapter"]
    # The child's choice reaches block A as text.
    assert "Descendre par la trappe." in calls[0][2]
    costs = [c for it in result.iterations for c in it.costs if c.agent in ("scenarist", "writer", "level_adapter")]
    assert costs and all(c.cost_usd > 0 for c in costs)


def test_round_trip_keeps_text():
    text = block_a.to_text(to_draft(SAMPLE), "Léo")
    again = block_a.to_text(block_a.to_draft(text), "Léo")
    assert again == text


def test_fit_moments_pads_and_trims():
    assert block_a.fit_moments(["a", "b", "c"], [], 2, "Léo") == ["a", "b"]
    assert block_a.fit_moments(["a"], ["x", "Léo y"], 3, "Léo") == ["a", "Léo : x", "Léo y"]


def test_readability_measure():
    from storyletter.readability import measure

    text = block_a.to_text(to_draft(SAMPLE), "Léo")
    r = measure(text, "CP")
    assert r["words"] > 100 and r["words_per_sentence"] < 15
