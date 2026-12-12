"""Lecture des générations pour l'écran de démo (bloc D).

Deux sources, toutes deux ramenées au même modèle d'affichage (`Generation`) :
- le résultat final du bloc C, `GenerationResult` de `storyletter.models`,
  dans `data/stories/<id>/chapters/<n>.json` ;
- le fichier de progression écrit pendant une génération en cours par
  `generation.py` (`app/.runs/<id>-<n>.json`), à partir des `on_event` de la boucle.

Ordre de recherche d'un résultat final : `data/stories/`, puis `app/.factice/stories/`
(générations simulées), puis `app/fixtures/stories/` (exemple Léo ch. 4 pour le rejeu).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
REPO_DIR = APP_DIR.parent
DATA_DIR = Path(os.environ.get("DATA_DIR", REPO_DIR / "data" / "stories"))
FACTICE_DIR = APP_DIR / ".factice" / "stories"
FIXTURES_DIR = APP_DIR / "fixtures" / "stories"
RUNS_DIR = APP_DIR / ".runs"
RESULT_DIRS = [(DATA_DIR, "données"), (FACTICE_DIR, "factice"), (FIXTURES_DIR, "exemple")]

try:  # mêmes réglages que la boucle du bloc C
    from storyletter import config as _cfg

    POIDS = dict(_cfg.CRITERION_WEIGHTS)
    SEUIL = {"average": _cfg.MIN_AVERAGE, "min": _cfg.MIN_PER_CRITERION, "max_iterations": _cfg.MAX_ITERATIONS}
    USD_TO_EUR = _cfg.USD_TO_EUR
except Exception:  # écran utilisable même sans les dépendances du pipeline
    POIDS = {"envie_de_lire": 2, "respect_du_choix": 1, "coherence": 2,
             "niveau_de_lecture": 1, "adapte_a_l_age": 1, "visuel": 1}
    SEUIL = {"average": 4.0, "min": 3, "max_iterations": 3}
    USD_TO_EUR = 0.92

CRITERES = [
    ("envie_de_lire", "Envie de lire la suite"),
    ("respect_du_choix", "Respect du choix de l'enfant"),
    ("coherence", "Cohérence avec l'histoire"),
    ("niveau_de_lecture", "Niveau de lecture"),
    ("adapte_a_l_age", "Contenu adapté à l'âge"),
    ("visuel", "Héros reconnaissable, style respecté"),
]
AGENTS = [
    ("scenarist", "Scénariste", "🧭"),
    ("writer", "Rédacteur", "✍️"),
    ("level_adapter", "Adaptateur", "📏"),
    ("illustrator", "Dessinateur", "🎨"),
    ("reviewer", "Relecteur", "🔍"),
    ("manager", "Gestionnaire", "📬"),
]
MESSAGES = {
    "scenarist": "Plan du chapitre à partir du choix de l'enfant.",
    "writer": "Rédaction du récit à deux voix.",
    "level_adapter": "Adaptation au niveau de lecture de l'enfant.",
    "illustrator": "Illustrations avec la fiche du héros en référence.",
    "reviewer": "Relecture : 6 critères notés de 1 à 5.",
}
STATUTS = {"lettre_a_relire": "Chapitre validé, lettre prête à relire.",
           "passage_au_gestionnaire": "3 itérations atteintes : passage au gestionnaire avec le meilleur score."}
COUT_VIDE = {"input_tokens": 0, "output_tokens": 0, "images": 0, "calls": 0, "eur": 0.0}


@dataclass
class Iteration:
    n: int
    average: float
    passed: bool
    scores: dict[str, int] = field(default_factory=dict)
    remarks: dict[str, str] = field(default_factory=dict)
    targets: dict[str, str | None] = field(default_factory=dict)
    summary: str = ""
    end_t: float | None = None


@dataclass
class Event:
    t: float
    agent: str
    iteration: int
    message: str
    cost: dict


@dataclass
class Generation:
    story_id: str
    chapter: int
    title: str
    hero_name: str
    child_choice: str
    status: str  # "running" | "done" | "error"
    thresholds: dict
    iterations: list[Iteration]
    events: list[Event]
    options: list[str]
    origin: str
    started_at: str = ""

    @property
    def duree(self) -> float:
        return self.events[-1].t if self.events else 0.0


# ---------- Histoire ----------
def _story(story_id: str) -> dict:
    p = DATA_DIR / story_id / "story.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def hero_name(story_id: str) -> str:
    return (_story(story_id).get("hero") or {}).get("first_name") or story_id.capitalize()


def options_apres(story_id: str, chapter: int) -> list[str]:
    """Options proposées à la fin du chapitre `chapter` (pour le formulaire)."""
    raw, _ = _resultat_brut(story_id, chapter)
    if raw:
        best = _meilleure(raw)
        if best and best.get("text", {}).get("next_options"):
            return best["text"]["next_options"]
    story = _story(story_id)
    if story.get("current_chapter") == chapter:
        return story.get("last_options") or []
    return []


def _texte_choix(story_id: str, chapter: int, choice: dict | None) -> str:
    if not choice:
        return ""
    if choice.get("free_idea"):
        return choice["free_idea"]
    idx = choice.get("option_index")
    if idx:
        opts = options_apres(story_id, chapter - 1)
        return opts[idx - 1] if 0 < idx <= len(opts) else f"Option {idx}"
    return ""


# ---------- Résultat final (GenerationResult) ----------
def _resultat_brut(story_id: str, chapter: int, seulement: str | None = None) -> tuple[dict | None, str]:
    for base, origine in RESULT_DIRS:
        if seulement and origine != seulement:
            continue
        p = base / story_id / "chapters" / f"{chapter}.json"
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8")), origine
            except (OSError, json.JSONDecodeError):
                return None, origine
    return None, ""


def _meilleure(raw: dict) -> dict | None:
    its = raw.get("iterations") or []
    n = raw.get("best_iteration")
    return next((it for it in its if it.get("number") == n), its[-1] if its else None)


def _iteration_depuis_review(n: int, review: dict, end_t: float | None) -> Iteration:
    scores = review.get("scores") or []
    return Iteration(
        n=n,
        average=float(review.get("weighted_average", 0)),
        passed=bool(review.get("passed")),
        scores={s["criterion"]: int(s["score"]) for s in scores},
        remarks={s["criterion"]: s.get("remark", "") for s in scores},
        targets={s["criterion"]: s.get("target_agent") for s in scores},
        summary=review.get("summary", ""),
        end_t=end_t,
    )


def depuis_resultat(raw: dict, origine: str) -> Generation:
    """GenerationResult -> modèle d'affichage, avec une chronologie rebâtie
    à partir des durées des appels (pour le rejeu)."""
    req = raw.get("request") or {}
    story_id, chapter = req.get("story_id", "?"), int(req.get("chapter_number", 0))
    events, iterations, t = [], [], 0.0
    for it in raw.get("iterations") or []:
        n = int(it.get("number", len(iterations) + 1))
        review = it.get("review") or {}
        couts = it.get("costs") or [  # agents de remplacement : pas d'appel, pas de coût
            {"agent": a, "duration_s": 1.0, "calls": 0} for a in ("scenarist", "writer", "level_adapter",
                                                                   "illustrator", "reviewer")]
        for c in couts:
            agent = c.get("agent", "?")
            msg = MESSAGES.get(agent, "")
            if agent == "reviewer":
                msg = f"Moyenne {review.get('weighted_average', 0):.1f}".replace(".", ",") + f" : {review.get('summary', '')}"
            elif agent == "illustrator" and c.get("images"):
                msg = f"{c['images']} illustration(s) générée(s) avec la fiche du héros."
            cout = {"input_tokens": c.get("input_tokens", 0), "output_tokens": c.get("output_tokens", 0),
                    "images": c.get("images", 0), "calls": c.get("calls", 1), "eur": c.get("cost_usd", 0.0) * USD_TO_EUR}
            events.append(Event(round(t, 1), agent, n, msg, cout))
            t += float(c.get("duration_s", 1.0))
        iterations.append(_iteration_depuis_review(n, review, end_t=events[-1].t if events else None))
    events.append(Event(round(t, 1), "manager", iterations[-1].n if iterations else 1,
                        STATUTS.get(raw.get("status"), "Génération terminée."), dict(COUT_VIDE)))
    best = _meilleure(raw) or {}
    return Generation(
        story_id=story_id, chapter=chapter,
        title=(best.get("text") or {}).get("title", ""),
        hero_name=hero_name(story_id),
        child_choice=_texte_choix(story_id, chapter, req.get("choice")),
        status="done", thresholds=SEUIL, iterations=iterations, events=events,
        options=(best.get("text") or {}).get("next_options", []), origin=origine,
    )


# ---------- Génération en cours (fichier de progression) ----------
def depuis_progression(prog: dict) -> Generation:
    story_id, chapter = prog["story_id"], int(prog["chapter"])
    events, iterations = [], []
    for e in prog.get("events") or []:
        step, data, t = e.get("step"), e.get("data") or {}, float(e.get("t", 0))
        n = int(data.get("iteration", events[-1].iteration if events else 1))
        if step in MESSAGES:
            events.append(Event(t, step, n, MESSAGES[step], dict(COUT_VIDE) | {"calls": 1}))
        elif step == "iteration_done":
            cout = dict(COUT_VIDE) | {"eur": float(data.get("cost_usd", 0)) * USD_TO_EUR}
            if data.get("review"):
                it = _iteration_depuis_review(n, data["review"], t)
            else:
                it = Iteration(n=n, average=float(data.get("score", 0)), passed=bool(data.get("passed")), end_t=t)
            iterations.append(it)
            msg = f"Moyenne {it.average:.1f}".replace(".", ",") + (" : validé." if it.passed else " : à reprendre.")
            events.append(Event(t, "reviewer", n, msg, cout))
        elif step == "stub":
            nom = data.get("agent", "?")
            events.append(Event(t, nom, n, "Agent pas encore prêt : remplaçant sans IA.", dict(COUT_VIDE)))
        elif step == "done":
            events.append(Event(t, "manager", n, STATUTS.get(data.get("status"), "Génération terminée."), dict(COUT_VIDE)))
        elif step == "error":
            events.append(Event(t, "manager", n, f"Erreur : {data.get('message', '')}", dict(COUT_VIDE)))
    return Generation(
        story_id=story_id, chapter=chapter, title="", hero_name=hero_name(story_id),
        child_choice=_texte_choix(story_id, chapter, prog.get("choice")),
        status=prog.get("status", "running"), thresholds=SEUIL, iterations=iterations,
        events=events, options=[], origin="en cours", started_at=prog.get("started_at", ""),
    )


def _progression(story_id: str, chapter: int) -> dict | None:
    p = RUNS_DIR / f"{story_id}-{chapter}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _completer_notes(gen: Generation) -> None:
    """La boucle enregistre le résultat après chaque itération : on y prend les 6 notes
    et les remarques des itérations déjà relues (l'événement iteration_done n'a que la moyenne)."""
    raw, _ = _resultat_brut(gen.story_id, gen.chapter)
    if not raw or (raw.get("request") or {}).get("chapter_number") != gen.chapter:
        return
    if str(raw.get("started_at", ""))[:19] < gen.started_at[:19]:
        return  # résultat d'une génération précédente du même chapitre
    reviews = {it.get("number"): it.get("review") or {} for it in raw.get("iterations") or []}
    for i, it in enumerate(gen.iterations):
        if not it.scores and reviews.get(it.n):
            gen.iterations[i] = _iteration_depuis_review(it.n, reviews[it.n], it.end_t)


# ---------- Accès ----------
def charger(story_id: str, chapter: int, origine: str | None = None) -> Generation | None:
    """origine : "en cours", "données", "factice" ou "exemple" ; None = la plus récente."""
    prog = _progression(story_id, chapter) if origine in (None, "en cours") else None
    if prog and prog.get("status") in ("running", "error"):
        gen = depuis_progression(prog)
        _completer_notes(gen)
        return gen
    raw, trouve = _resultat_brut(story_id, chapter, None if origine == "en cours" else origine)
    if raw is not None:
        try:
            return depuis_resultat(raw, trouve)
        except (KeyError, TypeError, ValueError, IndexError):
            pass
    return depuis_progression(prog) if prog else None


def lister() -> list[tuple[str, int, str]]:
    """(story_id, chapter, origine) de toutes les générations disponibles."""
    vus, out = set(), []
    for base, origine in [(RUNS_DIR, "en cours")] + RESULT_DIRS:
        if not base.exists():
            continue
        fichiers = base.glob("*.json") if base == RUNS_DIR else base.glob("*/chapters/*.json")
        for p in sorted(fichiers):
            try:
                cle = (p.stem.rsplit("-", 1)[0], int(p.stem.rsplit("-", 1)[1])) if base == RUNS_DIR \
                    else (p.parent.parent.name, int(p.stem))
            except (ValueError, IndexError):
                continue
            if base == RUNS_DIR and (_progression(*cle) or {}).get("status") == "done":
                continue  # génération finie : listée avec son résultat
            if (*cle, origine) not in vus:
                vus.add((*cle, origine))
                out.append((*cle, origine))
    return out


def etat_a(gen: Generation, t: float) -> dict:
    """État de la génération à l'instant t (rejeu et direct)."""
    passes = [e for e in gen.events if e.t <= t]
    cout = dict(COUT_VIDE)
    for e in passes:
        for k in cout:
            cout[k] += e.cost.get(k, 0)
    notees = [it for it in gen.iterations if it.end_t is None or it.end_t <= t] if passes else []
    return {"actif": passes[-1] if passes else None, "evenements": passes, "cout": cout, "iterations": notees}
