"""Point d'appel unique vers la génération du chapitre suivant (bloc C).

`lancer_generation()` ne bloque pas : la génération tourne dans un fil d'exécution
et écrit sa progression dans `app/.runs/<id>-<n>.json`, que l'écran de démo lit
en mode Direct. Deux modes, choisis par GENERATION_MODE :
- "factice" (défaut) : rejoue l'exemple Léo ch. 4 en accéléré et écrit le
  résultat dans `app/.factice/stories/<id>/chapters/<n>.json`. Aucun appel d'API.
- "reel" : appelle `storyletter.pipeline.generate()` (bloc C), qui enregistre
  le résultat dans `data/stories/<id>/chapters/<n>.json` après chaque itération.
  GENERATION_STUBS règle les agents de remplacement du bloc C :
  "fallback" (défaut : remplace les agents pas encore écrits), "real", "offline".
"""

from __future__ import annotations

import json
import os
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

from adapter import FACTICE_DIR, FIXTURES_DIR, RUNS_DIR

_verrou = threading.Lock()
_en_cours: set[tuple[str, int]] = set()


def mode() -> str:
    return os.environ.get("GENERATION_MODE", "factice").strip().lower()


def lancer_generation(story_id: str, chapter: int, option_index: int | None,
                      free_idea: str | None, feedback: str | None) -> dict:
    """Lance la génération du chapitre `chapter` (celui qui suit la lettre lue).

    feedback : "trop_facile" | "parfait" | "trop_dur" (models.Feedback).
    """
    cle = (story_id, chapter)
    with _verrou:
        if cle in _en_cours:
            return {"mode": mode(), "chapitre": chapter, "deja_en_cours": True}
        _en_cours.add(cle)
    choice = {"option_index": option_index, "free_idea": free_idea or None}
    prog = _Progression(story_id, chapter, choice, feedback)
    cible = _reel if mode() == "reel" else _factice
    threading.Thread(target=_executer, args=(cible, prog, cle), daemon=True).start()
    return {"mode": mode(), "chapitre": chapter, "progression": str(prog.path)}


class _Progression:
    """Fichier de progression lu par l'écran de démo (adapter.depuis_progression)."""

    def __init__(self, story_id: str, chapter: int, choice: dict, feedback: str | None):
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        self.path = RUNS_DIR / f"{story_id}-{chapter}.json"
        self.t0 = time.monotonic()
        self.doc = {"story_id": story_id, "chapter": chapter, "choice": choice,
                    "feedback": feedback, "status": "running", "events": [],
                    "started_at": datetime.now().isoformat(timespec="seconds")}
        self._ecrire()

    def on_event(self, step: str, data: dict) -> None:
        data = {k: (v.model_dump(mode="json") if hasattr(v, "model_dump") else
                    v.value if hasattr(v, "value") else v) for k, v in (data or {}).items()}
        self.doc["events"].append({"t": round(time.monotonic() - self.t0, 1), "step": step, "data": data})
        self._ecrire()

    def fin(self, status: str) -> None:
        self.doc["status"] = status
        self._ecrire()

    def _ecrire(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.doc, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        tmp.replace(self.path)


def _executer(cible, prog: _Progression, cle) -> None:
    try:
        cible(prog)
        prog.fin("done")
    except Exception as exc:  # la démo ne doit pas planter : l'erreur s'affiche à l'écran
        traceback.print_exc()
        prog.on_event("error", {"message": f"{type(exc).__name__}: {exc}"})
        prog.fin("error")
    finally:
        with _verrou:
            _en_cours.discard(cle)


def _reel(prog: _Progression) -> None:
    from storyletter.models import ChapterRequest, ChildChoice, Feedback
    from storyletter.pipeline import generate

    d = prog.doc
    c = d["choice"]
    choice = ChildChoice(**c) if (c.get("option_index") or c.get("free_idea")) else None
    request = ChapterRequest(story_id=d["story_id"], chapter_number=d["chapter"], choice=choice,
                             feedback=Feedback(d["feedback"]) if d["feedback"] else None)
    stubs = os.environ.get("GENERATION_STUBS", "fallback").strip().lower()
    generate(request, on_event=prog.on_event, stub_mode=stubs)


def _factice(prog: _Progression, vitesse: float = 4.0) -> None:
    """Rejoue l'exemple au rythme des durées enregistrées, divisées par `vitesse`."""
    modele = json.loads((FIXTURES_DIR / "leo" / "chapters" / "4.json").read_text(encoding="utf-8"))
    pas = {"scenarist", "writer", "level_adapter", "illustrator", "reviewer"}
    for it in modele["iterations"]:
        n = it["number"]
        for c in it["costs"]:
            if c["agent"] in pas:
                prog.on_event(c["agent"], {"iteration": n})
            time.sleep(c["duration_s"] / vitesse)
        cout = sum(c["cost_usd"] for c in it["costs"])
        prog.on_event("iteration_done", {"iteration": n, "score": it["review"]["weighted_average"],
                                         "passed": it["review"]["passed"], "cost_usd": cout,
                                         "review": it["review"]})
    d = prog.doc
    resultat = modele | {"request": {"story_id": d["story_id"], "chapter_number": d["chapter"],
                                     "choice": d["choice"], "feedback": d["feedback"]}}
    dest: Path = FACTICE_DIR / d["story_id"] / "chapters" / f"{d['chapter']}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(resultat, ensure_ascii=False, indent=2), encoding="utf-8")
    prog.on_event("done", {"status": modele["status"]})
