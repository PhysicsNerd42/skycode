import pytest
from app import lessons
from app.db import connect

LESSON = """
title: Test lesson
cards:
  - id: a
    type: hook
    title: Hello {{station}}
    body: Hi
  - id: b
    type: write
    title: Write it
    body: Do it
    starter: "todo"
    solution: "good"
    hints: ["one", "two", "three"]
    tests:
      - name: works
        check: "assert True"
"""


def test_edit_publish_and_reset(admin_client, client, learner):
    lid = lessons.load_curriculum()["order"][0]
    before = admin_client.get(f"/api/admin/lessons/{lid}").json()
    result = admin_client.put(f"/api/admin/lessons/{lid}", json={"source": LESSON}).json()
    assert result["ok"] and result["preview"]["cards"][0]["title"] == "Hello KOKC"
    assert client.get(f"/api/p/{learner()}/lessons/{lid}").json()["title"] == "Test lesson"
    after = admin_client.get(f"/api/admin/lessons/{lid}").json()
    assert after["source"] == LESSON and after["original"] == before["original"]
    admin_client.delete(f"/api/admin/lessons/{lid}")
    assert lessons.get_lesson(lid)["title"] != "Test lesson"


@pytest.mark.parametrize("old,new,problem", [
    ("solution: \"good\"", "solution: \"bad\"", "the solution doesn't pass"),
    ("starter: \"todo\"", "starter: \"good\"", "already passes"),
    ("id: b", "id: a", "already used"),
    ("id: b", "nope: b", "needs an id"),
    ("{{station}}", "{{nowhere}}", "Unknown placeholder"),
    (", \"three\"", "", "exactly 3 hints"),
    ("title: Test lesson", "title: [", "can't be read"),
    ("type: write", "type: essay", "unknown type"),
])
def test_broken_lessons_are_not_published(admin_client, old, new, problem):
    lid = lessons.load_curriculum()["order"][0]
    result = admin_client.put(f"/api/admin/lessons/{lid}", json={"source": LESSON.replace(old, new)}).json()
    assert not result["ok"] and problem in " ".join(result["problems"])
    assert admin_client.get(f"/api/admin/lessons/{lid}").json()["edited_at"] is None


def test_an_unreadable_saved_edit_falls_back_to_the_original():
    lid = lessons.load_curriculum()["order"][0]
    with connect() as conn:
        conn.execute("INSERT INTO lesson_edits(lesson_id, source, base_hash) VALUES (?, 'title: [', 'x')", (lid,))
    assert lessons.reload()["lessons"][lid]["cards"]


def test_list_flags_edits_made_from_an_older_original(admin_client):
    lid = lessons.load_curriculum()["order"][0]
    admin_client.put(f"/api/admin/lessons/{lid}", json={"source": LESSON})
    with connect() as conn:
        conn.execute("UPDATE lesson_edits SET base_hash='old'")
    listed = admin_client.get("/api/admin/lessons").json()["units"][0]["lessons"][0]
    assert listed["edited_at"] and listed["original_changed"]


def test_preview_opens_everything_and_stays_out_of_reports(admin_client, client):
    pid = admin_client.post("/api/admin/preview").json()["id"]
    assert admin_client.post("/api/admin/preview").json()["id"] == pid
    units = admin_client.get(f"/api/p/{pid}/curriculum").json()["units"]
    assert all(lesson["state"] != "locked" for unit in units for lesson in unit["lessons"])
    assert client.get(f"/api/p/{pid}/summary").status_code == 401
    assert client.get("/api/profiles").json() == []
    assert admin_client.get("/api/admin/overview").json()["profiles"] == []


def test_manage_a_learner(admin_client, client, learner):
    pid = learner()
    admin_client.patch(f"/api/admin/profiles/{pid}", json={"name": "Grace", "pin": "4321", "unlock_all": True})
    report = admin_client.get("/api/admin/overview").json()["profiles"][0]
    assert report["name"] == "Grace" and report["has_pin"] and report["unlock_all"]
    assert client.get(f"/api/p/{pid}/summary").status_code == 401
    admin_client.patch(f"/api/admin/profiles/{pid}", json={"clear_pin": True})
    assert client.get(f"/api/p/{pid}/summary").status_code == 200
    admin_client.delete(f"/api/admin/profiles/{pid}")
    assert client.get("/api/profiles").json() == []


def test_stuck_cards_are_reported(admin_client, client, learner):
    pid = learner()
    lid = lessons.load_curriculum()["order"][0]
    card = next(c for c in lessons.get_lesson(lid)["cards"] if c["type"] in ("write", "fix"))
    for _ in range(3):
        client.post(f"/api/p/{pid}/lessons/{lid}/cards/{card['id']}/check", json={"code": "bad"})
    stuck = admin_client.get("/api/admin/overview").json()["profiles"][0]["stuck"]
    assert stuck[0]["card_id"] == card["id"]
    detail = admin_client.get(f"/api/admin/card/{pid}/{lid}/{card['id']}").json()
    assert detail["last_code"] == "bad" and detail["attempts"] == 3


def test_backup(admin_client):
    assert admin_client.post("/api/admin/backup").json()["count"] >= 1
