"""Block A agents plugged into the review loop, without any AI call:
llm.ask is replaced by a fake that returns Cédric's real Léo ch. 4 draft."""

import shutil
from pathlib import Path

import pytest

from storyletter import pipeline, storage
from storyletter.agents import block_a, stubs
from storyletter.models import ChapterRequest, ChildChoice, Feedback, IllustrationScene
from storyletter.readability import measure

from letter import llm
from letter.schemas import Chapter, CostEntry
from letter.text import to_draft

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = Chapter.model_validate_json(
    (ROOT / "data/stories/leo/chapters/04/text_draft.json").read_text(encoding="utf-8"))


@pytest.fixture
def calls(monkeypatch, tmp_path):
    shutil.copytree(ROOT / "data/stories/leo", tmp_path / "leo",
                    ignore=shutil.ignore_patterns("chapters", "visual", "illustrations"))
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(pipeline.config, "MAX_ITERATIONS", 3)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    seen = []

    def fake_ask(*, agent, model, system, user, output, **_):
        seen.append((agent, model, user))
        value = SAMPLE.plan if agent == "scenarist" else to_draft(SAMPLE)
        return value, CostEntry(agent=agent, model=model, input_tokens=1000, output_tokens=500, duration_s=1.0)

    monkeypatch.setattr(llm, "ask", fake_ask)
    monkeypatch.setitem(pipeline.REAL, "reviewer", stubs.review)
    monkeypatch.setitem(pipeline.REAL, "illustrator", stubs.illustrate)
    return seen


def test_loop_runs_with_block_a(calls):
    request = ChapterRequest(story_id="leo", chapter_number=4, choice=ChildChoice(option_index=1),
                             feedback=Feedback.TOO_HARD)
    result = pipeline.generate(request, stub_mode="fallback")

    first = result.iterations[0]
    assert len(first.plan.illustration_moments) == 4  # affinity 2 -> 1 after « trop dur » -> 4 images
    text = first.text
    assert len(text.illustrations) == 4  # the writer's three, completed to the number asked
    assert text.title == SAMPLE.title and text.hook == SAMPLE.hook
    assert any(s.reader == "child" and s.speaker == "Léo" for s in text.segments)
    assert text.segments[-1].text == SAMPLE.cliffhanger
    assert {"words_per_sentence", "syllables_per_word", "child_share"} <= text.readability.keys()
    assert 0 < text.readability["child_share"] < 1

    assert [c[0] for c in calls][:3] == ["scenarist", "writer", "level_adapter"]
    assert "Descendre par la trappe." in calls[0][2]  # the child's choice reaches block A as text
    costs = [c for it in result.iterations for c in it.costs if c.agent in ("scenarist", "writer", "level_adapter")]
    assert costs and all(c.cost_usd > 0 for c in costs)


def test_scenes_are_padded_and_trimmed_to_the_number_asked():
    scenes = [IllustrationScene(scene=name, after_segment=i) for i, name in enumerate("abc", start=1)]
    assert [s.scene for s in block_a.fit_scenes(scenes, ["x", "y"], 6)] == ["a", "c"]
    assert [s.scene for s in block_a.fit_scenes(scenes[:1], ["x", "y", "z"], 8)] == ["a", "y", "z"]


def test_readability_measure():
    text = block_a.draft_to_text(to_draft(SAMPLE), ["a", "b"])
    measured = measure(text, "CP")
    assert measured["words"] > 100 and measured["words_per_sentence"] < 15
