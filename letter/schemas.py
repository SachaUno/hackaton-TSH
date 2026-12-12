"""Shared data format for every block (A: text, B: images, C: review loop, D: letter).

All files live in data/stories/<story_id>/ :

    hero.json                      HeroSheet      written once per story
    bible.json                     StoryBible     updated after each final chapter
    chapters/<NN>/request.json     ChapterRequest the child's answer (choice, idea, feedback)
    chapters/<NN>/iteration_<k>.json Chapter      one file per loop iteration (block C)
    chapters/<NN>/chapter.json     Chapter        the kept version (best score)

Field names are in English, text values are in French.
"""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1.0"


# --------------------------------------------------------------------------- hero


class Person(BaseModel):
    name: str
    role: str = Field(description="Lien avec le héros, ex. « maîtresse », « chat »")
    description: str = ""


class HeroSheet(BaseModel):
    """Fiche du héros. Les champs visuels servent au bloc B (image de référence)."""

    story_id: str
    first_name: str
    age: int
    grade: str = Field(description="CP, CE1, CE2, CM1, CM2")
    reading_level: str = Field(description="Description libre du niveau, tirée du brief")
    appearance: str
    personality: str
    universe: str
    art_style: str
    close_people: list[Person] = []
    reference_images: list[str] = Field(
        default=[], description="Chemins relatifs des images de référence (bloc B)"
    )


# --------------------------------------------------------------------------- bible


class Character(BaseModel):
    name: str
    description: str
    first_chapter: int


class Place(BaseModel):
    name: str
    description: str
    first_chapter: int


class StoryObject(BaseModel):
    name: str
    description: str
    holder: str | None = Field(default=None, description="Qui l'a en ce moment")
    first_chapter: int


class OpenThread(BaseModel):
    id: str
    description: str
    opened_in: int
    closed_in: int | None = None


class ChapterSummary(BaseModel):
    number: int
    title: str
    summary: str
    choice_made: str | None = Field(default=None, description="Choix qui a mené à ce chapitre")
    next_choices: list[str] = []


class StoryBible(BaseModel):
    """Ce qu'on ne doit jamais contredire. Mise à jour après chaque chapitre gardé."""

    schema_version: str = SCHEMA_VERSION
    story_id: str
    season_length: int = 12
    characters: list[Character] = []
    places: list[Place] = []
    objects: list[StoryObject] = []
    open_threads: list[OpenThread] = []
    chapters: list[ChapterSummary] = []


# --------------------------------------------------------------------------- request


class Feedback(str, Enum):
    too_easy = "trop_facile"
    perfect = "parfait"
    too_hard = "trop_dur"


class ChapterRequest(BaseModel):
    """Réponse de la famille au formulaire du QR code (bloc D)."""

    story_id: str
    chapter_number: int
    choice_id: int | None = Field(default=None, description="Numéro du choix retenu, ou None")
    choice_text: str | None = None
    free_idea: str | None = Field(default=None, description="Idée libre de l'enfant")
    feedback: Feedback | None = Field(default=None, description="Avis sur la lettre précédente")


# --------------------------------------------------------------------------- chapter


class ScenePlan(BaseModel):
    """Sortie du scénariste : ce qui se passe, avant l'écriture."""

    summary: str
    beats: list[str] = Field(description="Étapes de la scène, dans l'ordre")
    hook_idea: str
    cliffhanger_idea: str
    next_choices: list[str] = Field(min_length=2, max_length=3)
    illustration_ideas: list[str] = Field(description="Une idée de scène par illustration")


class NarrationBlock(BaseModel):
    type: Literal["narration"] = "narration"
    text: str = Field(description="Lu par le parent")


class DialogueBlock(BaseModel):
    type: Literal["dialogue"] = "dialogue"
    speaker: str
    is_hero: bool = Field(description="True : réplique lue par l'enfant, police à part")
    text: str


class IllustrationBlock(BaseModel):
    type: Literal["illustration"] = "illustration"
    id: str = Field(description="ill_1, ill_2…")
    scene: str = Field(description="Description de la scène, en français, pour le bloc B")
    characters: list[str] = []
    image_path: str | None = Field(default=None, description="Rempli par le bloc B")


Block = Annotated[NarrationBlock | DialogueBlock | IllustrationBlock, Field(discriminator="type")]


class Choice(BaseModel):
    id: int
    text: str


class ReadingMetrics(BaseModel):
    """Mesures calculées par du code (bloc A), utilisées par le relecteur (critère 4)."""

    words: int
    sentences: int
    words_per_sentence: float
    syllables_per_word: float
    rare_word_ratio: float | None = Field(
        default=None, description="Part de mots absents ou rares dans Manulex, None sans lexique"
    )
    child_word_ratio: float = Field(description="Part des mots lus par l'enfant")
    child_words_per_line: float = Field(description="Longueur moyenne d'une réplique du héros")


class CriterionScore(BaseModel):
    criterion: Literal[
        "desire_to_read",
        "choice_respected",
        "story_coherence",
        "reading_level",
        "age_appropriate",
        "hero_and_style",
    ]
    score: int = Field(ge=1, le=5)
    weight: int = Field(description="2 pour desire_to_read et story_coherence, sinon 1")
    remark: str
    target_agents: list[Literal["scenarist", "writer", "level_adapter", "illustrator"]] = Field(
        default=[], description="Agents à qui renvoyer la remarque"
    )


class Review(BaseModel):
    """Rempli par le relecteur (bloc C)."""

    reviewer_model: str
    scores: list[CriterionScore]
    weighted_average: float
    passed: bool


class CostEntry(BaseModel):
    agent: str
    model: str
    calls: int = 1
    input_tokens: int = 0
    output_tokens: int = 0
    images: int = 0
    duration_s: float = 0.0
    cost_eur: float = 0.0


class Chapter(BaseModel):
    """Le chapitre complet, tel que le lisent les blocs B, C et D."""

    schema_version: str = SCHEMA_VERSION
    story_id: str
    chapter_number: int
    iteration: int = 1
    request: ChapterRequest
    plan: ScenePlan | None = None
    title: str
    hook: str = Field(description="Phrase d'accroche, lisible en dix secondes, en gros")
    blocks: list[Block] = Field(description="Récit, répliques et illustrations, dans l'ordre de lecture")
    cliffhanger: str = Field(description="Dernière phrase, le suspense")
    next_choices: list[Choice] = Field(min_length=2, max_length=3)
    metrics: ReadingMetrics | None = None
    review: Review | None = None
    costs: list[CostEntry] = []
