import json
import zipfile
from io import BytesIO
from pathlib import Path

from app import __version__, station_data
from app.db import connect
from app.lessons import GRADED, load_curriculum


def test_version_matches_the_frontend(client):
    package = json.loads((Path(__file__).parents[2] / "frontend" / "package.json").read_text())
    assert client.get("/api/health").json()["version"] == package["version"] == __version__


def solve(client, pid, lid):
    for card in load_curriculum()["lessons"][lid]["cards"]:
        if card["type"] in GRADED:
            body = {"choice": card["answer"]} if card["type"] == "predict" else {"code": "good"}
            result = client.post(f"/api/p/{pid}/lessons/{lid}/cards/{card['id']}/check", json=body).json()
            assert result["correct"]
    return result


def first_exercise(lid):
    return next(c for c in load_curriculum()["lessons"][lid]["cards"] if c["type"] in ("write", "fix"))


def test_finishing_a_lesson_unlocks_the_next(client, learner):
    pid = learner()
    first, second = load_curriculum()["order"][:2]
    assert client.get(f"/api/p/{pid}/lessons/{second}").json()["state"] == "locked"
    solve(client, pid, first)
    summary = client.get(f"/api/p/{pid}/summary").json()
    assert summary["lessons_done"] == 1 and summary["xp"] > 0 and summary["next_lesson"] == second


def finish(pid, *lesson_ids):
    with connect() as conn:
        conn.executemany("INSERT INTO lessons_done (profile_id, lesson_id, completed_at) VALUES (?, ?, '2026-01-01')",
                         [(pid, lid) for lid in lesson_ids])


def lesson_list(client, pid):
    units = client.get(f"/api/p/{pid}/curriculum").json()["units"]
    return {lesson["id"]: lesson for unit in units for lesson in unit["lessons"]}


def test_optional_lessons_can_be_skipped(client, learner):
    pid = learner()
    order = load_curriculum()["order"]
    finish(pid, *order[:order.index("u6-l1")])
    states = {lid: lesson["state"] for lid, lesson in lesson_list(client, pid).items()}
    assert states["u6-l1"] == states["u7-l1"] == "current"
    assert states["u6-l2"] == states["u7-l2"] == "locked"
    summary = client.get(f"/api/p/{pid}/summary").json()
    assert (summary["next_lesson"], summary["skip_to"]) == ("u6-l1", "u7-l1")
    assert client.get(f"/api/p/{pid}/lessons/u6-l1").json()["skip_to"] == "u7-l1"

    solve(client, pid, "u7-l1")
    summary = client.get(f"/api/p/{pid}/summary").json()
    assert (summary["next_lesson"], summary["skip_to"]) == ("u7-l2", None)
    assert lesson_list(client, pid)["u6-l1"]["state"] == "current"


def test_course_can_be_finished_without_the_optional_lessons(client, learner):
    pid = learner()
    data = load_curriculum()
    required = [lid for lid in data["order"] if not data["lessons"][lid]["optional"]]
    assert 0 < len(required) < len(data["order"])
    finish(pid, *required[:-1])
    assert not client.get(f"/api/p/{pid}/summary").json()["course_complete"]
    solve(client, pid, required[-1])
    summary = client.get(f"/api/p/{pid}/summary").json()
    assert summary["course_complete"] and summary["next_lesson"] is None and summary["lessons_total"] == len(required)
    assert "graduate" in {b["id"] for b in summary["badges"] if b["earned"]}

    solve(client, pid, "u6-l1")
    summary = client.get(f"/api/p/{pid}/summary").json()
    assert summary["course_complete"] and summary["lessons_total"] == len(required) + 1


def test_locked_lessons_give_nothing_away(client, learner):
    pid = learner()
    lid = "u5-l1"
    card = first_exercise(lid)
    for action, body in (("check", {"code": "good"}), ("hint", None), ("solution", None)):
        assert client.post(f"/api/p/{pid}/lessons/{lid}/cards/{card['id']}/{action}", json=body).status_code == 403


def test_solution_needs_every_hint_first(client, learner):
    pid = learner()
    lid = load_curriculum()["order"][0]
    url = f"/api/p/{pid}/lessons/{lid}/cards/{first_exercise(lid)['id']}"
    assert client.post(f"{url}/solution").status_code == 400
    for _ in range(3):
        client.post(f"{url}/hint")
    assert client.post(f"{url}/solution").json()["solution"]
    assert client.post(f"{url}/check", json={"code": "good"}).json()["xp_awarded"] == 0


def test_lesson_response_hides_answers(client, learner):
    lesson = client.get(f"/api/p/{learner()}/lessons/{load_curriculum()['order'][0]}").json()
    assert all(not {"answer", "solution", "hints", "explain"} & card.keys() for card in lesson["cards"])


def test_export_includes_the_home_station_record(client, learner, tmp_path, monkeypatch):
    pid = learner()
    with connect() as conn:
        conn.execute("UPDATE profiles SET unlock_all=1 WHERE id=?", (pid,))
    solve(client, pid, "u12-project")
    record = tmp_path / "days.csv"
    monkeypatch.setattr(station_data, "path", lambda: record)
    assert client.get(f"/api/p/{pid}/export/u12-project").status_code == 503
    record.write_text("date\n")
    archive = zipfile.ZipFile(BytesIO(client.get(f"/api/p/{pid}/export/u12-project").content))
    assert any(name.endswith("/station_days.csv") for name in archive.namelist())


def test_data_files_cant_escape_the_folder(client):
    assert client.get("/api/data/ok_tornadoes.csv").status_code == 200
    assert client.get("/api/data/..%2Fharness.py").status_code == 404


def test_warmup_appears_after_enough_questions(client, learner):
    pid = learner()
    for lid in load_curriculum()["order"][:5]:
        solve(client, pid, lid)
    warmup = client.get(f"/api/p/{pid}/warmup").json()
    assert warmup["available"]
    for q in warmup["questions"]:
        card = next(c for c in load_curriculum()["lessons"][q["lesson_id"]]["cards"] if c["id"] == q["card_id"])
        body = {"lesson_id": q["lesson_id"], "card_id": q["card_id"], "choice": card["answer"]}
        result = client.post(f"/api/p/{pid}/warmup/answer", json=body).json()
    assert result["done"] and result["bonus"]
