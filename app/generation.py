"""Point d'appel unique vers la génération du chapitre suivant (bloc C).

Deux modes, choisis par la variable d'environnement GENERATION_MODE :
- "factice" (par défaut) : rejoue l'exemple de Léo en accéléré et écrit le
  chapitre suivant dans `app/.factice/`, pour la démo sans API ;
- "reel" : lance la commande du bloc C donnée par GENERATION_CMD, par exemple
  GENERATION_CMD="python -m pipeline.run --story {story_id} --chapter {chapter} --retour {retour}"
  ({retour} est le chemin du fichier JSON du retour de l'enfant).
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from adapter import APP_DIR, DATA_DIR, FACTICE_DIR, FIXTURES_DIR, REPO_DIR

RETOURS_DIR = APP_DIR / ".retours"


def mode() -> str:
    return os.environ.get("GENERATION_MODE", "factice").strip().lower()


def enregistrer_retour(story_id: str, chapter: int, retour: dict) -> Path:
    RETOURS_DIR.mkdir(parents=True, exist_ok=True)
    horodatage = datetime.now().strftime("%Y%m%d-%H%M%S")
    p = RETOURS_DIR / f"{story_id}-ch{chapter:02d}-{horodatage}.json"
    contenu = {"story_id": story_id, "chapter": chapter, "recu_le": horodatage} | retour
    p.write_text(json.dumps(contenu, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def lancer_generation(story_id: str, chapter: int, retour: dict) -> dict:
    """Lance la génération du chapitre `chapter + 1` à partir du retour de l'enfant.

    Ne bloque pas : renvoie tout de suite {"mode", "chapitre", "retour", ...}.
    """
    chemin = enregistrer_retour(story_id, chapter, retour)
    suivant = chapter + 1
    if mode() == "reel":
        modele = os.environ.get("GENERATION_CMD", "")
        if not modele:
            raise RuntimeError("GENERATION_MODE=reel mais GENERATION_CMD est vide.")
        cmd = modele.format(story_id=story_id, chapter=suivant, retour=chemin)
        log = open(RETOURS_DIR / f"{chemin.stem}.log", "w")
        proc = subprocess.Popen(shlex.split(cmd), cwd=REPO_DIR, stdout=log, stderr=subprocess.STDOUT)
        return {"mode": "reel", "chapitre": suivant, "retour": str(chemin), "pid": proc.pid, "cmd": cmd}
    threading.Thread(
        target=_generation_factice, args=(story_id, suivant, retour), daemon=True
    ).start()
    return {"mode": "factice", "chapitre": suivant, "retour": str(chemin)}


def _modele_factice(story_id: str) -> dict:
    for base in (DATA_DIR, FIXTURES_DIR):
        fichiers = sorted((base / story_id).glob("chapitre-*.json")) if (base / story_id).exists() else []
        if fichiers:
            return json.loads(fichiers[-1].read_text(encoding="utf-8"))
    return json.loads((FIXTURES_DIR / "leo" / "chapitre-04.json").read_text(encoding="utf-8"))


def _generation_factice(story_id: str, chapter: int, retour: dict, vitesse: float = 4.0) -> None:
    """Écrit le fichier au fil de l'eau, comme le ferait la vraie boucle."""
    modele = _modele_factice(story_id)
    choix = retour.get("idee") or retour.get("choix_label") or modele.get("child_choice", "")
    dest = FACTICE_DIR / story_id / f"chapitre-{chapter:02d}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    doc = modele | {
        "story_id": story_id,
        "chapter": chapter,
        "child_choice": choix,
        "status": "running",
        "events": [],
        "iterations": [],
    }
    debut = time.monotonic()
    for ev in modele.get("events", []):
        attente = ev["t"] / vitesse - (time.monotonic() - debut)
        if attente > 0:
            time.sleep(attente)
        doc["events"].append(ev | {"t": round(time.monotonic() - debut, 1)})
        if ev["agent"] == "relecteur":
            n = ev["iteration"]
            doc["iterations"] += [it for it in modele.get("iterations", []) if it.get("n") == n]
        _ecrire(dest, doc)
    doc["status"] = "done"
    _ecrire(dest, doc)


def _ecrire(dest: Path, doc: dict) -> None:
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(dest)
