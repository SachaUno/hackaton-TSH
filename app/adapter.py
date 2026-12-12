"""Lecture des générations enregistrées, isolée du reste de l'écran.

Le format JSON définitif est fixé par le bloc C. Tant qu'il n'est pas dans le
dépôt, l'écran lit l'exemple factice de `app/fixtures/`. Si le format du bloc C
diffère, seule la fonction `normalise()` est à adapter.

Ordre de recherche d'un chapitre :
1. `data/stories/<id>/` (ou le dossier de la variable DATA_DIR) : sorties du bloc C ;
2. `app/.factice/stories/<id>/` : générations du mode factice ;
3. `app/fixtures/stories/<id>/` : exemples livrés avec l'écran.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
REPO_DIR = APP_DIR.parent
DATA_DIR = Path(os.environ.get("DATA_DIR", REPO_DIR / "data" / "stories"))
FACTICE_DIR = APP_DIR / ".factice" / "stories"
FIXTURES_DIR = APP_DIR / "fixtures" / "stories"
SEARCH_DIRS = [DATA_DIR, FACTICE_DIR, FIXTURES_DIR]

# Les 6 critères du relecteur (HAC-3) et leur poids dans la moyenne.
CRITERES = [
    ("envie", "Envie de lire la suite", 2),
    ("choix", "Respect du choix de l'enfant", 1),
    ("coherence", "Cohérence avec l'histoire", 2),
    ("niveau", "Niveau de lecture", 1),
    ("age", "Contenu adapté à l'âge", 1),
    ("heros", "Héros reconnaissable, style respecté", 1),
]
AGENTS = [
    ("scenariste", "Scénariste", "🧭"),
    ("redacteur", "Rédacteur", "✍️"),
    ("adaptateur", "Adaptateur", "📏"),
    ("dessinateur", "Dessinateur", "🎨"),
    ("relecteur", "Relecteur", "🔍"),
    ("gestionnaire", "Gestionnaire", "📬"),
]
COUT_VIDE = {"input_tokens": 0, "output_tokens": 0, "images": 0, "calls": 0, "eur": 0.0}


@dataclass
class Iteration:
    n: int
    scores: dict[str, float]
    remarks: dict[str, str]
    agents: list[str] = field(default_factory=list)
    end_t: float | None = None  # instant de la note du relecteur

    def moyenne(self) -> float:
        total = sum(self.scores.get(k, 0) * w for k, _, w in CRITERES)
        poids = sum(w for k, _, w in CRITERES if k in self.scores)
        return total / poids if poids else 0.0

    def valide(self, seuil: dict) -> bool:
        if not self.scores:
            return False
        return self.moyenne() >= seuil["average"] and min(self.scores.values()) >= seuil["min"]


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
    hero: dict
    child_choice: str
    status: str
    thresholds: dict
    iterations: list[Iteration]
    events: list[Event]
    options: list[dict]
    source: Path

    @property
    def duree(self) -> float:
        return self.events[-1].t if self.events else 0.0


def normalise(raw: dict, source: Path) -> Generation:
    """Traduit le JSON du bloc C vers le modèle de l'écran. Point unique à adapter."""
    seuil = {"average": 4, "min": 3, "max_iterations": 3} | (raw.get("thresholds") or {})
    events = [
        Event(
            t=float(e.get("t", i)),
            agent=e.get("agent", "?"),
            iteration=int(e.get("iteration", 1)),
            message=e.get("message", ""),
            cost=COUT_VIDE | (e.get("cost") or {}),
        )
        for i, e in enumerate(raw.get("events") or [])
    ]
    iterations = []
    for it in raw.get("iterations") or []:
        n = int(it.get("n", len(iterations) + 1))
        fin = [e.t for e in events if e.agent == "relecteur" and e.iteration == n]
        iterations.append(
            Iteration(
                n=n,
                scores={k: float(v) for k, v in (it.get("scores") or {}).items()},
                remarks=it.get("remarks") or {},
                agents=it.get("agents") or [],
                end_t=fin[-1] if fin else None,
            )
        )
    return Generation(
        story_id=str(raw.get("story_id", source.parent.name)),
        chapter=int(raw.get("chapter", 0)),
        title=raw.get("title", ""),
        hero=raw.get("hero") or {},
        child_choice=raw.get("child_choice", ""),
        status=raw.get("status", "done"),
        thresholds=seuil,
        iterations=iterations,
        events=events,
        options=raw.get("options") or [],
        source=source,
    )


def _fichier(story_id: str, chapter: int) -> Path | None:
    for base in SEARCH_DIRS:
        for nom in (f"chapitre-{chapter:02d}.json", f"chapitre-{chapter}.json", f"chapter-{chapter}.json"):
            p = base / story_id / nom
            if p.exists():
                return p
    return None


def charger(story_id: str, chapter: int) -> Generation | None:
    p = _fichier(story_id, chapter)
    if p is None:
        return None
    try:
        return normalise(json.loads(p.read_text(encoding="utf-8")), p)
    except (json.JSONDecodeError, OSError):
        return None  # fichier en cours d'écriture : on relira au prochain tour


def lister() -> list[tuple[str, int, str]]:
    """(story_id, chapter, origine) de toutes les générations disponibles."""
    vus, out = set(), []
    for base, origine in zip(SEARCH_DIRS, ["données", "factice", "exemple"]):
        if not base.exists():
            continue
        for p in sorted(base.glob("*/*.json")):
            m = re.search(r"(\d+)\.json$", p.name)
            if not m:
                continue
            cle = (p.parent.name, int(m.group(1)))
            if cle not in vus:
                vus.add(cle)
                out.append((*cle, origine))
    return out


def etat_a(gen: Generation, t: float) -> dict:
    """État de la génération à l'instant t (pour le rejeu et le direct)."""
    passes = [e for e in gen.events if e.t <= t]
    cout = dict(COUT_VIDE)
    for e in passes:
        for k in cout:
            cout[k] += e.cost.get(k, 0)
    actif = passes[-1] if passes else None
    notees = [it for it in gen.iterations if it.end_t is None or it.end_t <= t]
    if gen.events and not passes:
        notees = []
    return {"actif": actif, "evenements": passes, "cout": cout, "iterations": notees}
