"""Back office local du gestionnaire.

    python backoffice/server.py            # http://127.0.0.1:8600

Bibliothèque standard seulement. Trois sources, dans cet ordre :
1. le jeu fictif (`demo_data.py`) ;
2. les actions du gestionnaire (`.state.json`, supprimable pour repartir de zéro) ;
3. les générations de la chaîne d'agents (`data/stories/<id>/chapters/<n>.json`,
   puis les générations simulées de l'écran de démo).
Aucun fichier de l'équipe n'est modifié.
"""

from __future__ import annotations

import argparse
import copy
import json
import mimetypes
import threading
import time
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

import demo_data as demo

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
STATIC = HERE / "static"
FONTS = REPO / "assets" / "fonts"
MEDIA_DIRS = [REPO / "data", REPO / "examples", REPO / "app" / ".factice"]
RESULT_DIRS = [(REPO / "data" / "stories", "agents"), (REPO / "app" / ".factice" / "stories", "simulation")]
STATE_FILE = HERE / ".state.json"
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
mimetypes.add_type("font/woff2", ".woff2")  # inconnu sur certains postes Windows

REMINDER_AFTER_DAYS = 7
PAUSE_AFTER_REMINDERS = 3
THRESHOLD = 4.0
MIN_MARK = 3
USD_TO_EUR = 0.92
AWAITING_FAMILY = ("en_attente", "a_relancer", "en_pause")

_lock = threading.Lock()


class ActionError(ValueError):
    pass


# ---------- Sources ----------
def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_state(state: dict) -> None:
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(STATE_FILE)


def find_result(story_id: str, number: int) -> tuple[dict, str, float] | None:
    for base, origin in RESULT_DIRS:
        path = base / story_id / "chapters" / f"{number}.json"
        try:
            return json.loads(path.read_text(encoding="utf-8")), origin, path.stat().st_mtime
        except (OSError, json.JSONDecodeError):
            continue
    return None


def last_options(story_id: str, number: int) -> list[str]:
    """Choix proposés à la fin du chapitre `number`, lus dans la fiche de l'histoire."""
    try:
        story = json.loads((REPO / "data" / "stories" / story_id / "story.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return story.get("last_options", []) if story.get("current_chapter") == number else []


def media_url(path: str) -> str | None:
    target = (REPO / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
    if target.is_file() and target.suffix.lower() in IMAGE_TYPES:
        if any(target.is_relative_to(d.resolve()) for d in MEDIA_DIRS):
            return "/media?path=" + quote(target.relative_to(REPO.resolve()).as_posix())
    return None


def portrait(story_id: str, name: str) -> str | None:
    folder = REPO / "data" / "stories" / story_id / "visual"
    for suffix in ("_sheet.png", "_candidate1.png"):
        url = media_url(str(folder / f"{name.lower()}{suffix}"))
        if url:
            return url
    return None


# ---------- Chapitres ----------
def weighted(marks: dict[str, int]) -> float:
    total = sum(w for _, _, w in demo.CRITERIA)
    return round(sum(marks[key] * w for key, _, w in demo.CRITERIA) / total, 2)


def passes(marks: dict[str, int]) -> bool:
    return weighted(marks) >= THRESHOLD and min(marks.values()) >= MIN_MARK


def demo_chapter(story: dict, number: int) -> dict:
    raw = story["chapters"][number - 1]
    marks = {key: int(raw["marks"][i]) for i, (key, _, _) in enumerate(demo.CRITERIA)}
    text = demo.TEXTS.get((story["id"], number))
    remarks = (text or {}).get("remarks", {})
    score = weighted(marks)
    rounds = raw["rounds"]
    iterations = [
        {"n": i, "score": round(score - 0.5 * (rounds - i), 2), "passed": i == rounds and passes(marks)}
        for i in range(1, rounds + 1)
    ]
    return {
        "number": number,
        "title": raw["title"],
        "score": score,
        "passed": passes(marks),
        "marks": [{"key": k, "label": label, "score": marks[k], "weight": w, "remark": remarks.get(k, "")}
                  for k, label, w in demo.CRITERIA],
        "review_summary": (text or {}).get("summary", ""),
        "iterations": iterations,
        "cost_eur": round(0.17 * rounds, 2),
        "duration_s": 48 * rounds,
        "ai_calls": 5 * rounds,
        "choice": raw["choice"],
        "feedback": raw["feedback"],
        "text": None if not text else {
            "hook": text["hook"],
            "segments": text["segments"],
            "options": text["options"],
            "illustrations": [{"url": None, "moment": m} for m in text["moments"]],
        },
        "origin": "fictif",
    }


def real_chapter(result: dict, origin: str, number: int, previous_options: list[str]) -> dict:
    """GenerationResult (bloc C) vers le modèle d'affichage."""
    iterations = result["iterations"]
    best = next((i for i in iterations if i["number"] == result.get("best_iteration")), iterations[-1])
    text, review = best["text"], best["review"]
    by_key = {s["criterion"]: s for s in review["scores"]}
    request = result.get("request") or {}
    choice = request.get("choice") or {}
    index = choice.get("option_index")
    chosen = choice.get("free_idea")
    if not chosen and index:
        chosen = previous_options[index - 1] if 0 < index <= len(previous_options) else f"Option {index}"
    return {
        "number": number,
        "title": text.get("title", f"Chapitre {number}"),
        "score": round(review["weighted_average"], 2),
        "passed": bool(review["passed"]),
        "marks": [{"key": k, "label": label, "weight": w,
                   "score": by_key.get(k, {}).get("score"), "remark": by_key.get(k, {}).get("remark", "")}
                  for k, label, w in demo.CRITERIA],
        "review_summary": review.get("summary", ""),
        "iterations": [{"n": i["number"], "score": round(i["review"]["weighted_average"], 2),
                        "passed": bool(i["review"]["passed"])} for i in iterations],
        "cost_eur": round(result.get("total_cost_eur") or
                          sum(c["cost_usd"] for i in iterations for c in i.get("costs", [])) * USD_TO_EUR, 2),
        "duration_s": round(result.get("total_duration_s") or 0),
        "ai_calls": result.get("ai_calls") or 0,
        "choice": chosen,
        "feedback": None,
        "request_feedback": request.get("feedback"),
        "text": {
            "hook": text.get("hook", ""),
            "segments": text.get("segments", []),
            "options": text.get("next_options", []),
            "illustrations": [{"url": media_url(i.get("path", "")), "moment": i.get("moment", "")}
                              for i in best.get("illustrations", [])],
        },
        "origin": origin,
    }


# ---------- Histoires ----------
def family_status(status: str, reminders: int, last_contact: str | None, today: date) -> str:
    """Une lettre envoyée reste « en attente » jusqu'à la relance, puis la pause."""
    if status not in AWAITING_FAMILY:
        return status
    if reminders >= PAUSE_AFTER_REMINDERS:
        return "en_pause"
    if last_contact and (today - date.fromisoformat(last_contact)).days > REMINDER_AFTER_DAYS:
        return "a_relancer"
    return "en_attente"


def build_story(base: dict, saved: dict) -> dict:
    today = date.fromisoformat(demo.TODAY)
    status = saved.get("status", base["status"])
    number = saved.get("chapter", base["chapter"])
    last_sent = saved.get("last_sent", base["last_sent"])
    reminders = saved.get("reminders", base["reminders"])
    last_contact = max(filter(None, [last_sent, saved.get("last_reminder")]), default=None)
    status = family_status(status, reminders, last_contact, today)

    # Une génération plus récente qu'un éventuel renvoi remet la main au gestionnaire.
    target = number if status == "a_generer" else number + 1 if status in AWAITING_FAMILY else None
    if target and target <= demo.SEASON_LENGTH:
        found = find_result(base["id"], target)
        if found and found[2] > saved.get("rejected_at", 0):
            status, number = "a_relire", target

    pending = number - 1 if status == "a_generer" else number
    chapters, options = [], []
    for n in range(1, pending + 1):
        found = find_result(base["id"], n)
        chapter = None
        if found:
            try:
                chapter = real_chapter(found[0], found[1], n, options)
            except (KeyError, IndexError, TypeError):
                chapter = None  # fichier incomplet : on garde le jeu fictif
        if chapter is None:
            if n > len(base["chapters"]):
                continue
            chapter = demo_chapter(base, n)
        options = (chapter["text"] or {}).get("options", [])
        if not options and n == pending - 1:
            options = last_options(base["id"], n)

        current = n == number
        if current and status == "a_relire":
            state, sent_on = "a_relire", None
        elif current and status == "a_envoyer":
            state, sent_on = "validee", None
        else:
            state = "envoyee"
            last_number = number if status in AWAITING_FAMILY or status == "terminee" else number - 1
            sent_on = (date.fromisoformat(last_sent) - timedelta(weeks=last_number - n)).isoformat() \
                if last_sent else None
        chapter.update(state=state, sent_on=sent_on)
        chapters.append(chapter)

    scores = [c["score"] for c in chapters]
    average = round(sum(scores) / len(scores), 2) if scores else None
    trend = None
    if len(scores) >= 4:
        recent, before = scores[-3:], scores[:-3]
        delta = sum(recent) / len(recent) - sum(before) / len(before)
        trend = "hausse" if delta > 0.2 else "baisse" if delta < -0.2 else "stable"

    return {
        **{k: base[k] for k in ("id", "family", "name", "age", "school", "universe", "style", "traits", "past")},
        "status": status,
        "chapter": number,
        "season_length": demo.SEASON_LENGTH,
        "last_sent": last_sent,
        "days_silent": (today - date.fromisoformat(last_sent)).days if last_sent else None,
        "reminders": reminders,
        "comments": saved.get("comments", []),
        "score": average,
        "trend": trend,
        "cost_eur": round(sum(c["cost_eur"] for c in chapters), 2),
        "portrait": portrait(base["id"], base["name"]),
        "chapters": chapters,
    }


def portfolio() -> dict:
    state = load_state()
    return {
        "today": demo.TODAY,
        "threshold": THRESHOLD,
        "families": copy.deepcopy(demo.FAMILIES),
        "stories": [build_story(s, state.get(s["id"], {})) for s in demo.STORIES],
    }


# ---------- Actions ----------
def act(story_id: str, action: str, comment: str = "") -> None:
    base = next((s for s in demo.STORIES if s["id"] == story_id), None)
    if base is None:
        raise ActionError("Histoire inconnue.")
    with _lock:
        state = load_state()
        saved = state.get(story_id, {})
        story = build_story(base, saved)
        status = story["status"]
        saved.update(status=status, chapter=story["chapter"])
        comment = comment.strip()[:1000]

        if action == "valider" and status == "a_relire":
            saved["status"] = "a_envoyer"
        elif action == "renvoyer" and status == "a_relire":
            if not comment:
                raise ActionError("Écrivez ce qu'il faut corriger avant de renvoyer le chapitre.")
            saved["status"] = "a_generer"
            saved["rejected_at"] = time.time()
            saved.setdefault("comments", []).append(
                {"chapter": story["chapter"], "date": demo.TODAY, "text": comment})
        elif action == "envoyer" and status == "a_envoyer":
            saved.update(status="en_attente", last_sent=demo.TODAY, reminders=0, last_reminder=None)
        elif action == "relancer" and status == "a_relancer":
            saved.update(status="en_attente", reminders=story["reminders"] + 1, last_reminder=demo.TODAY)
        else:
            raise ActionError("Cette action n'est plus possible : l'histoire a changé de statut.")
        state[story_id] = saved
        save_state(state)


# ---------- HTTP ----------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silencieux
        pass

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, data: dict) -> None:
        self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _local(self) -> bool:
        """Refuse les noms d'hôte étrangers (rebinding DNS)."""
        return self.headers.get("Host", "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")

    def _file(self, root: Path, relative: str) -> None:
        target = (root / relative).resolve()
        if not target.is_relative_to(root.resolve()) or not target.is_file():
            return self._json(404, {"error": "Introuvable."})
        kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if target.suffix in (".js", ".css", ".html"):
            kind = {".js": "text/javascript", ".css": "text/css", ".html": "text/html"}[target.suffix]
            kind += "; charset=utf-8"
        self._send(200, target.read_bytes(), kind)

    def do_GET(self):
        if not self._local():
            return self._json(403, {"error": "Accès local seulement."})
        url = urlparse(self.path)
        path = unquote(url.path)
        if path == "/":
            return self._file(STATIC, "index.html")
        if path == "/api/portfolio":
            return self._json(200, portfolio())
        if path == "/media":
            wanted = parse_qs(url.query).get("path", [""])[0]
            if media_url(wanted) is None:
                return self._json(404, {"error": "Introuvable."})
            return self._file(REPO, wanted)
        if path.startswith("/fonts/"):
            return self._file(FONTS, path.removeprefix("/fonts/"))
        return self._file(STATIC, path.lstrip("/"))

    def do_POST(self):
        parts = urlparse(self.path).path.strip("/").split("/")
        # Le type JSON imposé empêche un formulaire d'un autre site d'agir ici.
        if not self._local() or not self.headers.get("Content-Type", "").startswith("application/json"):
            return self._json(403, {"error": "Requête refusée."})
        if len(parts) != 4 or parts[:2] != ["api", "stories"] or parts[3] != "actions":
            return self._json(404, {"error": "Introuvable."})
        try:
            length = min(int(self.headers.get("Content-Length", 0)), 10_000)
            body = json.loads(self.rfile.read(length) or b"{}")
            act(parts[2], str(body.get("action", "")), str(body.get("comment", "")))
        except ActionError as exc:
            return self._json(409, {"error": str(exc)})
        except (ValueError, AttributeError):
            return self._json(400, {"error": "Requête illisible."})
        return self._json(200, portfolio())


def main() -> None:
    parser = argparse.ArgumentParser(description="Back office local.")
    parser.add_argument("--port", type=int, default=8600)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Back office : http://127.0.0.1:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
