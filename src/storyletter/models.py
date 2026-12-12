"""Shared data contract between the four blocks.

Every agent reads and returns these models. Change them only after telling
the whole team: blocks A, B, C and D all depend on them.
`schemas/chapter.json` is generated from this file by `scripts/export_schemas.py`.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


# --- Inputs -----------------------------------------------------------------


class Feedback(StrEnum):
    """Child's opinion on the previous letter."""

    TOO_EASY = "trop_facile"
    PERFECT = "parfait"
    TOO_HARD = "trop_dur"


class Relative(BaseModel):
    name: str
    role: str = Field(description="Ex. « sa maîtresse », « son chat ».")
    description: str = ""


class Hero(BaseModel):
    """Hero sheet. Fictional children only."""

    first_name: str
    age: int
    school_class: Literal["CP", "CE1", "CE2", "CM1", "CM2"]
    reading_level: str = Field(description="Free text from the brief.")
    appearance: str
    personality: str
    relatives: list[Relative] = []
    universe: str = Field(description="médiéval, espace, ninja, aventure…")
    art_style: str = Field(description="BD européenne, comic US, manga…")
    reference_image: str | None = Field(
        default=None, description="Path to the hero reference sheet (block B)."
    )


class ChildChoice(BaseModel):
    option_index: int | None = Field(
        default=None, description="1-based index in the previous chapter's options."
    )
    free_idea: str | None = None


class StoryBible(BaseModel):
    """Long-term memory of the story. Updated after each validated chapter (block A)."""

    characters: dict[str, str] = Field(
        default_factory=dict, description="Name -> fixed traits and current state."
    )
    places: dict[str, str] = Field(default_factory=dict)
    objects: dict[str, str] = Field(default_factory=dict)
    open_threads: list[str] = Field(
        default_factory=list, description="Mysteries and promises not resolved yet."
    )
    chapter_summaries: list[str] = Field(
        default_factory=list, description="One summary per chapter, in order."
    )


class Story(BaseModel):
    """Stored in data/stories/<id>/story.json."""

    id: str
    hero: Hero
    bible: StoryBible = StoryBible()
    current_chapter: int = Field(description="Number of the last chapter sent (0 if none).")
    season_length: int = 12
    reading_affinity: int = Field(
        default=2, ge=1, le=5, description="Drives illustration count and child share (config.AFFINITY_TABLE)."
    )
    last_options: list[str] = Field(
        default_factory=list, description="Options offered at the end of the last chapter."
    )


class ChapterRequest(BaseModel):
    """What starts one generation."""

    story_id: str
    chapter_number: int
    choice: ChildChoice | None = None
    feedback: Feedback | None = None


# --- Agent outputs ------------------------------------------------------------


class ChapterPlan(BaseModel):
    """Scenarist output (block A)."""

    hook: str = Field(description="One big opening sentence, readable in 10 seconds.")
    beats: list[str] = Field(description="What happens, in order.")
    cliffhanger: str
    next_options: list[str] = Field(min_length=2, max_length=3)
    illustration_moments: list[str] = Field(
        description="One short scene description per illustration to draw."
    )
    summary: str = Field(default="", description="What happens in the chapter, in two or three sentences.")


class Segment(BaseModel):
    """One piece of the letter. `reader` decides the font in the printed letter."""

    reader: Literal["parent", "child"]
    speaker: str | None = Field(default=None, description="Character name for child lines.")
    text: str


class IllustrationScene(BaseModel):
    """An illustration the writer placed inside the text. Block B draws it from the text around it."""

    scene: str = Field(description="What the image shows, in French.")
    characters: list[str] = Field(default=[], description="Characters visible in the image.")
    after_segment: int = Field(default=0, ge=0, description="Number of segments read before this image.")


class ChapterText(BaseModel):
    """Writer output, then level adapter output (block A)."""

    title: str
    hook: str
    segments: list[Segment]
    next_options: list[str]
    cliffhanger: str = Field(default="", description="Last sentence of the chapter; also the last segment.")
    illustrations: list[IllustrationScene] = []
    readability: dict[str, float] = Field(
        default_factory=dict,
        description="Code-computed metrics: words_per_sentence, syllables_per_word, rare_word_pct, child_share.",
    )


class Illustration(BaseModel):
    """Illustrator output (block B)."""

    path: str
    moment: str
    prompt: str
    resemblance_score: float | None = Field(
        default=None, description="0-1, weakest of: characters vs sheets, style, image vs text."
    )
    characters: list[str] = []
    passage: str = Field(default="", description="Text of the chapter this image illustrates.")
    after_segment: int | None = Field(default=None, description="Where the image goes in the letter.")


Criterion = Literal[
    "envie_de_lire",
    "respect_du_choix",
    "coherence",
    "niveau_de_lecture",
    "adapte_a_l_age",
    "visuel",
]


class CriterionScore(BaseModel):
    criterion: Criterion
    score: int = Field(ge=1, le=5)
    remark: str
    target_agent: Literal["scenarist", "writer", "level_adapter", "illustrator"] | None = Field(
        default=None, description="Who must fix it. None if nothing to fix."
    )


class Review(BaseModel):
    """Reviewer output (block C)."""

    scores: list[CriterionScore]
    weighted_average: float
    passed: bool
    summary: str


class CostEntry(BaseModel):
    agent: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    images: int = 0
    cost_usd: float
    duration_s: float


class Iteration(BaseModel):
    number: int
    plan: ChapterPlan
    text: ChapterText
    illustrations: list[Illustration]
    review: Review
    costs: list[CostEntry]


class GenerationStatus(StrEnum):
    TO_REVIEW = "lettre_a_relire"  # passed the threshold
    HANDED_OVER = "passage_au_gestionnaire"  # max iterations reached


class GenerationResult(BaseModel):
    """Stored in data/stories/<id>/chapters/<n>.json. Read by the letter and Streamlit (block D)."""

    request: ChapterRequest
    status: GenerationStatus
    best_iteration: int
    iterations: list[Iteration]
    total_cost_usd: float
    total_cost_eur: float
    total_duration_s: float
    ai_calls: int
    started_at: datetime
    finished_at: datetime
