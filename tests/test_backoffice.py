"""Back office : statuts, actions du gestionnaire et lecture d'une génération."""

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backoffice"))

import server  # noqa: E402


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Ni état ni génération réelle : seul le jeu fictif, plus un dossier temporaire."""
    results = tmp_path / "stories"
    monkeypatch.setattr(server, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(server, "RESULT_DIRS", [(results, "agents")])
    return results


def story(sid):
    return next(s for s in server.portfolio()["stories"] if s["id"] == sid)


def add_result(results, sid, number):
    path = results / sid / "chapters" / f"{number}.json"
    path.parent.mkdir(parents=True)
    shutil.copy(ROOT / "app" / "fixtures" / "stories" / "leo" / "chapters" / "4.json", path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["request"].update(story_id=sid, chapter_number=number)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_the_ten_stories_of_the_brief_cover_every_status():
    statuses = {s["id"]: s["status"] for s in server.portfolio()["stories"]}
    assert len(statuses) == 10
    assert statuses["jade"] == "a_relancer"
    assert statuses["noe"] == "en_pause"
    assert statuses["hugo"] == "en_attente"
    assert set(statuses.values()) == {
        "a_generer", "a_relire", "a_envoyer", "en_attente", "a_relancer", "en_pause", "terminee"}


def test_validate_then_send():
    server.act("lou", "valider")
    assert story("lou")["status"] == "a_envoyer"
    server.act("lou", "envoyer")
    lou = story("lou")
    assert lou["status"] == "en_attente"
    assert lou["last_sent"] == server.demo.TODAY
    assert lou["chapters"][-1]["state"] == "envoyee"


def test_send_back_requires_a_comment():
    with pytest.raises(server.ActionError):
        server.act("lou", "renvoyer", "   ")
    server.act("lou", "renvoyer", "Couper la phrase.")
    lou = story("lou")
    assert lou["status"] == "a_generer"
    assert len(lou["chapters"]) == 8
    assert lou["comments"][0]["text"] == "Couper la phrase."


def test_reminder_counts_and_action_cannot_be_repeated():
    server.act("jade", "relancer")
    assert story("jade")["reminders"] == 1
    assert story("jade")["status"] == "en_attente"
    with pytest.raises(server.ActionError):
        server.act("jade", "relancer")


def test_a_new_generation_waits_for_review_and_can_be_rejected(isolated):
    add_result(isolated, "leo", 4)
    leo = story("leo")
    assert leo["status"] == "a_relire"
    chapter = leo["chapters"][-1]
    assert chapter["number"] == 4 and chapter["origin"] == "agents"
    assert len(chapter["iterations"]) == 3
    assert chapter["text"]["segments"]
    server.act("leo", "renvoyer", "Plus court.")
    assert story("leo")["status"] == "a_generer"  # le résultat rejeté ne revient pas


def test_media_stays_inside_data_folders():
    assert server.media_url(".env") is None
    assert server.media_url("data/../.env") is None
    assert server.media_url("examples/leo_chapter_4/illustrations/1-trappe.svg")
