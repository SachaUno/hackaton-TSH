"""JSON files in data/stories/<id>/. No database."""

from pathlib import Path

from .models import GenerationResult, Story

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "stories"


def story_dir(story_id: str) -> Path:
    return DATA_DIR / story_id


def load_story(story_id: str) -> Story:
    return Story.model_validate_json((story_dir(story_id) / "story.json").read_text(encoding="utf-8"))


def save_story(story: Story) -> None:
    path = story_dir(story.id) / "story.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(story.model_dump_json(indent=2), encoding="utf-8")


def save_result(result: GenerationResult) -> Path:
    path = story_dir(result.request.story_id) / "chapters" / f"{result.request.chapter_number}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    return path


def load_result(story_id: str, chapter_number: int) -> GenerationResult:
    path = story_dir(story_id) / "chapters" / f"{chapter_number}.json"
    return GenerationResult.model_validate_json(path.read_text(encoding="utf-8"))
