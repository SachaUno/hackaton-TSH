"""Block D: the letter renders from the shared data contract."""

import json
from pathlib import Path

from storyletter.letter import build_view, feedback_url, fr_typo, render_html
from storyletter.models import GenerationResult, Story

ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / "examples" / "leo_chapter_4" / "result.json"


def _load():
    story = Story.model_validate_json((ROOT / "data/stories/leo/story.json").read_text())
    result = GenerationResult.model_validate_json(RESULT.read_text())
    return story, result


def test_feedback_url_keeps_base_query():
    assert feedback_url("leo", 4, "https://x.org/form?lang=fr") == "https://x.org/form?lang=fr&story_id=leo&chapter=4"


def test_fr_typo():
    assert fr_typo("Oui ! « Bon »") == "Oui ! « Bon »"


def test_letter_has_everything():
    story, result = _load()
    view = build_view(story, result, RESULT)
    kinds = [b.kind for b in view.blocks]
    assert kinds.count("image") == 2 and kinds[0] != "image"
    assert "child" in kinds and len(view.choices) == 2
    html = render_html(view, feedback_url("leo", 4))
    assert "Illustré avec l'aide d'une IA" in html
    assert "story_id=leo&amp;chapter=4" in html and "<svg" in html
    assert 'class="line hero-line"' in html
