"""Reviewer (block C): scores text and images. OpenAI, another family than the writer.

The model only gives scores, remarks and who must fix what. The code computes
the weighted average and the pass/fail decision, so the threshold stays in config.
"""

from __future__ import annotations

import base64
import json
import mimetypes
from pathlib import Path
from typing import Literal

from openai import OpenAI, OpenAIError
from pydantic import BaseModel, ValidationError

from .. import config
from ..costs import CostTracker, timer
from ..errors import AgentUnavailable
from ..models import ChapterRequest, ChapterText, Criterion, CriterionScore, Illustration, Review, Story

CRITERIA: list[Criterion] = list(config.CRITERION_WEIGHTS)

# Who fixes a criterion when the model does not say.
DEFAULT_TARGET: dict[str, str] = {
    "envie_de_lire": "scenarist",
    "respect_du_choix": "scenarist",
    "coherence": "scenarist",
    "niveau_de_lecture": "level_adapter",
    "adapte_a_l_age": "writer",
    "visuel": "illustrator",
}

GRID = """\
Note chaque critère de 1 (très mauvais) à 5 (excellent). Sois exigeant : 5 = rien à corriger.

1. envie_de_lire : l'accroche donne envie dès la première phrase, le chapitre finit sur un vrai suspense, l'enfant veut la suite.
2. respect_du_choix : le chapitre suit le choix de l'enfant (option choisie ou idée libre), dès le début et pour de vrai.
3. coherence : rien ne contredit la bible (personnages, lieux, objets, mystères ouverts, résumés). Les proches gardent leur rôle.
4. niveau_de_lecture : les répliques lues par l'enfant (reader="child") sont à sa portée : mots courts et fréquents, phrases courtes. Appuie-toi sur les mesures fournies.
5. adapte_a_l_age : ni violence, ni peur excessive, ni sujet adulte ; ton bienveillant ; vocabulaire du parent lisible à voix haute.
6. visuel : le héros est reconnaissable d'une image à l'autre (apparence de la fiche), le style graphique demandé est respecté, chaque image montre le moment prévu et concorde avec le passage du texte qu'elle accompagne (mêmes personnages, mêmes objets, même lieu, rien qui contredise le texte). Cite l'image fautive sous la forme « image 2 ». Sans image, juge seulement si les moments à illustrer sont clairs et dessinables.

Pour chaque critère : une remarque courte et concrète (quoi changer, où). Si la note est sous 5, indique l'agent qui doit corriger :
- scenarist : ce qui se passe, le choix de l'enfant, la cohérence, le suspense ;
- writer : la façon d'écrire, le ton, les dialogues ;
- level_adapter : la longueur, le vocabulaire, la part lue par l'enfant ;
- illustrator : les images.
Si la note est 5, target_agent = null.
"""


class _Score(BaseModel):
    criterion: Literal[
        "envie_de_lire", "respect_du_choix", "coherence", "niveau_de_lecture", "adapte_a_l_age", "visuel"
    ]
    score: int
    remark: str
    target_agent: Literal["scenarist", "writer", "level_adapter", "illustrator"] | None


class _ReviewOutput(BaseModel):
    scores: list[_Score]
    summary: str


def weighted_average(scores: list[CriterionScore]) -> float:
    total = sum(config.CRITERION_WEIGHTS[s.criterion] * s.score for s in scores)
    weights = sum(config.CRITERION_WEIGHTS[s.criterion] for s in scores)
    return total / weights


def passes(scores: list[CriterionScore]) -> bool:
    return weighted_average(scores) >= config.MIN_AVERAGE and all(
        s.score >= config.MIN_PER_CRITERION for s in scores
    )


def build_review(scores: list[CriterionScore], summary: str) -> Review:
    return Review(scores=scores, weighted_average=round(weighted_average(scores), 2),
                  passed=passes(scores), summary=summary)


def _choice_text(story: Story, request: ChapterRequest) -> str:
    choice = request.choice
    if choice is None:
        return "Aucun choix reçu : l'histoire continue librement."
    parts = []
    if choice.option_index is not None:
        idx = choice.option_index - 1
        option = story.last_options[idx] if 0 <= idx < len(story.last_options) else "?"
        parts.append(f"Option {choice.option_index} choisie : « {option} »")
    if choice.free_idea:
        parts.append(f"Idée libre de l'enfant : « {choice.free_idea} »")
    return " ; ".join(parts)


def _chapter_text(text: ChapterText) -> str:
    lines = [f"TITRE : {text.title}", f"ACCROCHE : {text.hook}", ""]
    for seg in text.segments:
        who = "ENFANT" if seg.reader == "child" else "PARENT"
        speaker = f" ({seg.speaker})" if seg.speaker else ""
        lines.append(f"[{who}{speaker}] {seg.text}")
    lines += ["", "OPTIONS PROPOSÉES À LA FIN :"] + [f"{i}. {o}" for i, o in enumerate(text.next_options, 1)]
    return "\n".join(lines)


def _image_parts(illustrations: list[Illustration]) -> list[dict]:
    parts: list[dict] = []
    for i, ill in enumerate(illustrations, 1):
        path = Path(ill.path)
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[3] / path
        if not path.is_file():
            continue
        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        data = base64.b64encode(path.read_bytes()).decode()
        beside = f"\nPassage qu'elle accompagne : {ill.passage}" if ill.passage else ""
        parts.append({"type": "input_text", "text": f"Image {i}, moment prévu : {ill.moment}{beside}"})
        parts.append({"type": "input_image", "image_url": f"data:{mime};base64,{data}", "detail": "low"})
    return parts


def _prompt(story: Story, request: ChapterRequest, text: ChapterText) -> str:
    hero = story.hero
    return f"""Tu es le relecteur d'une lettre-feuilleton illustrée pour enfants. Le parent lit la narration, l'enfant lit les répliques de son héros.

HÉROS : {hero.model_dump_json(exclude={"reference_image"})}

BIBLE DE L'HISTOIRE : {story.bible.model_dump_json()}

CHAPITRE {request.chapter_number} sur {story.season_length}.
CHOIX DE L'ENFANT : {_choice_text(story, request)}
AVIS DE L'ENFANT SUR LA LETTRE PRÉCÉDENTE : {request.feedback or "aucun"}

MESURES DE LISIBILITÉ CALCULÉES PAR LE CODE : {json.dumps(text.readability, ensure_ascii=False) or "non disponibles"}

{GRID}

CHAPITRE À RELIRE :
{_chapter_text(text)}
"""


def _to_scores(raw: _ReviewOutput) -> list[CriterionScore]:
    by_criterion = {s.criterion: s for s in raw.scores}
    missing = [c for c in CRITERIA if c not in by_criterion]
    if missing:
        raise ValueError(f"Reviewer forgot criteria: {missing}")
    scores = []
    for c in CRITERIA:
        s = by_criterion[c]
        score = max(1, min(5, s.score))
        target = s.target_agent if score < 5 else None
        if score < 5 and target is None:
            target = DEFAULT_TARGET[c]
        scores.append(CriterionScore(criterion=c, score=score, remark=s.remark, target_agent=target))
    return scores


def review(
    story: Story,
    request: ChapterRequest,
    text: ChapterText,
    illustrations: list[Illustration],
    costs: CostTracker,
) -> Review:
    """Score the 6 criteria from 1 to 5, one remark each, and name the agent that must fix it."""
    try:
        client = OpenAI()
    except OpenAIError as error:  # no key: the loop's "fallback" mode takes the stand-in
        raise AgentUnavailable("OPENAI_API_KEY manquante dans .env (relecteur).") from error
    content = [{"type": "input_text", "text": _prompt(story, request, text)}, *_image_parts(illustrations)]
    last_error: Exception | None = None
    for _attempt in range(2):
        with timer() as elapsed:
            response = client.responses.parse(
                model=config.REVIEWER_MODEL,
                input=[{"role": "user", "content": content}],
                text_format=_ReviewOutput,
            )
        usage = response.usage
        costs.add_text("reviewer", config.REVIEWER_MODEL,
                       usage.input_tokens if usage else 0, usage.output_tokens if usage else 0, elapsed())
        try:
            if response.output_parsed is None:
                raise ValueError("Reviewer returned no parsed output")
            return build_review(_to_scores(response.output_parsed), response.output_parsed.summary)
        except (ValueError, ValidationError) as exc:
            last_error = exc
    raise RuntimeError(f"Reviewer failed twice: {last_error}")
