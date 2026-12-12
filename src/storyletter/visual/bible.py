"""The visual bible of a story: data/stories/<id>/visual/bible.json.

It is the long-term visual memory, next to story.bible (the narrative memory of block A).
An asset is frozen once registered: its description and images are reused as they are
in every later chapter.
"""

import re
import unicodedata
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from .. import storage

REPO_DIR = Path(__file__).resolve().parents[3]

Kind = Literal["character", "place", "object"]


def key(name: str) -> str:
    """«La Reine Dupuis», «reine dupuis» and «Reine Dupuis» are one name."""
    decomposed = unicodedata.normalize("NFKD", name.casefold().replace("’", "'"))
    plain = "".join(c for c in decomposed if not unicodedata.combining(c)).strip()
    return re.sub(r"^(?:(?:le|la|les|un|une)\s+|l')", "", plain)


class EntitySpec(BaseModel):
    """A character, place or object as described by the vision model."""

    name: str
    kind: Kind
    description: str = Field(description="Frozen visual description in English, 25-45 words.")
    marker: str = Field(default="", description="The one detail that identifies it at a glance.")
    aliases: list[str] = []


class Asset(EntitySpec):
    anchor: str | None = None  # first validated image (characters only)
    sheet: str | None = None  # image given as reference to every later generation


class Shot(BaseModel):
    """One illustration to draw, resolved against the bible."""

    action: str = Field(description="What we see, in English.")
    framing: str = ""
    staging: str = Field(
        default="",
        description="Where each one is, on what, what they touch and look at, relative sizes, in English.",
    )
    characters: list[str] = []
    place: str | None = None
    objects: list[str] = []
    must_show: list[str] = Field(default=[], description="Visible things the text requires, in English.")
    must_not_show: list[str] = Field(
        default=[], description="Things the story says are absent, lost or not yet revealed, in English."
    )


class DrawnImage(BaseModel):
    path: str
    chapter: int
    place: str | None = None
    score: float | None = None


class VisualBible(BaseModel):
    style_block: str
    universe_block: str
    style_plate: str | None = None
    assets: list[Asset] = []
    shots: dict[str, list[Shot]] = Field(
        default_factory=dict, description="Shot plan per set of moments, so a retry draws the same shots."
    )
    gallery: list[DrawnImage] = []

    def find(self, name: str) -> Asset | None:
        wanted = key(name)
        for asset in self.assets:
            if wanted in (key(n) for n in [asset.name, *asset.aliases]):
                return asset
        return None

    def register(self, spec: EntitySpec) -> Asset:
        """Add an entity, or return the existing one unchanged (never redescribe)."""
        for name in [spec.name, *spec.aliases]:
            if existing := self.find(name):
                return existing
        asset = Asset(**spec.model_dump())
        self.assets.append(asset)
        return asset


def visual_dir(story_id: str) -> Path:
    return storage.story_dir(story_id) / "visual"


def load(story_id: str) -> VisualBible | None:
    path = visual_dir(story_id) / "bible.json"
    return VisualBible.model_validate_json(path.read_text(encoding="utf-8")) if path.exists() else None


def save(story_id: str, bible: VisualBible) -> None:
    path = visual_dir(story_id) / "bible.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(bible.model_dump_json(indent=2), encoding="utf-8")
    tmp.replace(path)


def relative(path: Path) -> str:
    """Stored paths are relative to the repository root, so they work on every laptop."""
    resolved = path.resolve()
    return resolved.relative_to(REPO_DIR).as_posix() if resolved.is_relative_to(REPO_DIR) else resolved.as_posix()


def absolute(path: str) -> Path:
    return Path(path) if Path(path).is_absolute() else REPO_DIR / path
