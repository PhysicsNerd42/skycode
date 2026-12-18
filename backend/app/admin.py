"""The admin area: learner progress, accounts, settings, backups, and the lesson editor.

Every route here is under /api/admin, which auth.guard restricts to the admin.
"""

from datetime import timedelta

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import __version__, backup, game, station_data
from .auth import PIN_PATTERN, hash_secret
from .db import connect, get_setting, set_setting
from .execution import run_code
from .lessons import card_by_id, load_curriculum, original_source, public_lesson, reload, source_hash
from .progress import best_streak, counted_lessons, done_lessons, lesson_states, require_profile, week_stats
from .validate import check_code, check_structure

router = APIRouter(prefix="/api/admin")
STUCK_ATTEMPTS = 3
STUCK_HINTS = 2
MAX_SOURCE = 500_000


class ProfilePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=24)
    unlock_all: bool | None = None
    pin: str | None = Field(default=None, pattern=PIN_PATTERN)
    clear_pin: bool = False


class SettingsIn(BaseModel):
    open_signup: bool


class SourceIn(BaseModel):
    source: str = Field(max_length=MAX_SOURCE)


# ---------------------------------------------------------------- learners
def _card_ref(data, lid, card_id):
    lesson = data["lessons"].get(lid)
    card = lesson and card_by_id(lesson, card_id)
    if not card:
        return None, None
    unit = next(u for u in data["units"] if u["id"] == lesson["unit"])
    return card, {"lesson_id": lid, "lesson_title": lesson["title"], "unit_title": unit["title"],
                  "card_id": card_id, "card_title": card.get("title"), "type": card["type"]}


def profile_report(conn, row, data):
    pid = row["id"]
    xp = game.total_xp(conn, pid)
    states, current = lesson_states(conn, pid)
    counted = counted_lessons(done_lessons(conn, pid))
    days = {r[0] for r in conn.execute("SELECT day FROM activity WHERE profile_id=?", (pid,))}
    today = game.today()
    progress = conn.execute("SELECT * FROM card_progress WHERE profile_id=?", (pid,)).fetchall()

    stuck, toughest = [], []
    solutions = hints = 0
    for p in progress:
        card, ref = _card_ref(data, p["lesson_id"], p["card_id"])
        if not card:
            continue
        hint_count = len(card.get("hints") or [])
        saw_solution = p["hints_used"] > hint_count
        used = min(p["hints_used"], hint_count)
        solutions += saw_solution
        hints += used
        info = {**ref, "attempts": p["attempts"], "hints_used": used, "hint_count": hint_count,
                "saw_solution": saw_solution, "passed": bool(p["passed"])}
        struggled = p["attempts"] >= STUCK_ATTEMPTS or p["hints_used"] >= STUCK_HINTS
        if struggled and not p["passed"]:
            stuck.append(info)
        elif p["passed"] and (struggled or saw_solution):
            toughest.append(info)
    stuck.sort(key=lambda c: (-c["attempts"], -c["hints_used"]))
    toughest.sort(key=lambda c: (-c["saw_solution"], -c["attempts"], -c["hints_used"]))

    lesson = data["lessons"].get(current) if current else None
    unit = next((u for u in data["units"] if lesson and u["id"] == lesson["unit"]), None)
    return {
        "id": pid, "name": row["name"], "avatar": row["avatar"], "color": row["color"],
        "unlock_all": bool(row["unlock_all"]), "has_pin": bool(row["pin_hash"]),
        "xp": xp, "level": game.level_for(xp), "streak": game.streak(conn, pid),
        "best_streak": best_streak(conn, pid),
        "last_active": max(days) if days else None,
        "active_last_14": [(today - timedelta(days=13 - i)).isoformat() in days for i in range(14)],
        "lessons_done": sum(1 for lid in counted if states[lid] == "done"), "lessons_total": len(counted),
        "current": {"id": current, "title": lesson["title"], "unit": unit["title"]} if lesson else None,
        "week": week_stats(conn, pid),
        "stuck": stuck[:10],
        "toughest": toughest[:8],
        "solutions_viewed": solutions,
        "hints_used": hints,
    }


@router.get("/overview")
def overview():
    data = load_curriculum()
    with connect() as conn:
        rows = conn.execute("SELECT * FROM profiles WHERE is_preview=0 ORDER BY id").fetchall()
        return {
            "profiles": [profile_report(conn, r, data) for r in rows],
            "backups": backup.status(),
            "station_data": station_data.status(),
            "open_signup": get_setting(conn, "open_signup", "1") == "1",
            "version": __version__,
        }


@router.get("/card/{pid}/{lid}/{card_id}")
def card_detail(pid: int, lid: str, card_id: str):
    card, ref = _card_ref(load_curriculum(), lid, card_id)
    if not card:
        raise HTTPException(404, "card not found")
    with connect() as conn:
        require_profile(conn, pid)
        p = conn.execute("SELECT * FROM card_progress WHERE profile_id=? AND lesson_id=? AND card_id=?",
                         (pid, lid, card_id)).fetchone()
    return {
        **ref, "body": card.get("body", ""), "tests": [t.get("name", "") for t in card.get("tests") or []],
        "hints": card.get("hints") or [], "solution": card.get("solution"), "starter": card.get("starter"),
        "last_code": p["last_code"] if p else None, "attempts": p["attempts"] if p else 0,
        "hints_used": p["hints_used"] if p else 0, "passed": bool(p and p["passed"]),
    }


@router.patch("/profiles/{pid}")
def update_profile(pid: int, body: ProfilePatch):
    with connect() as conn:
        require_profile(conn, pid)
        if body.name is not None:
            conn.execute("UPDATE profiles SET name=? WHERE id=?", (body.name.strip(), pid))
        if body.unlock_all is not None:
            conn.execute("UPDATE profiles SET unlock_all=? WHERE id=?", (int(body.unlock_all), pid))
        if body.pin or body.clear_pin:
            conn.execute("UPDATE profiles SET pin_hash=? WHERE id=?",
                         (hash_secret(body.pin) if body.pin else None, pid))
            conn.execute("DELETE FROM sessions WHERE profile_id=?", (pid,))
    return {"ok": True}


@router.delete("/profiles/{pid}")
def delete_profile(pid: int):
    with connect() as conn:
        require_profile(conn, pid)
        conn.execute("DELETE FROM profiles WHERE id=?", (pid,))
    return {"ok": True}


@router.post("/settings")
def save_settings(body: SettingsIn):
    with connect() as conn:
        set_setting(conn, "open_signup", "1" if body.open_signup else "0")
    return {"ok": True}


@router.post("/backup")
def backup_now():
    path = backup.backup_now("manual-" + game.today().isoformat())
    return {"ok": bool(path), **backup.status()}


# ---------------------------------------------------------------- preview
@router.post("/preview")
def open_preview(reset: bool = False):
    """The admin's own profile: every lesson is open, and it never appears in reports."""
    with connect() as conn:
        if reset:
            conn.execute("DELETE FROM profiles WHERE is_preview=1")
        row = conn.execute("SELECT id FROM profiles WHERE is_preview=1").fetchone()
        if row:
            return {"id": row["id"]}
        cursor = conn.execute("INSERT INTO profiles(name, avatar, color, unlock_all, is_preview) "
                              "VALUES ('Preview', '🛰️', '#5fd0ff', 1, 1)")
        return {"id": cursor.lastrowid}


# ---------------------------------------------------------------- lesson editor
def _unit_of(lid: str) -> str:
    for unit in load_curriculum()["units"]:
        if lid in unit["lessons"]:
            return unit["id"]
    raise HTTPException(404, "lesson not found")


def _edits(conn) -> dict:
    return {r["lesson_id"]: dict(r) for r in conn.execute("SELECT * FROM lesson_edits")}


@router.get("/lessons")
def list_lessons():
    data = load_curriculum()
    with connect() as conn:
        edits = _edits(conn)
    units = []
    for unit in data["units"]:
        lessons = []
        for lid in unit["lessons"]:
            lesson, edit = data["lessons"][lid], edits.get(lid)
            lessons.append({
                "id": lid, "title": lesson["title"], "kind": lesson["kind"], "cards": len(lesson["cards"]),
                "edited_at": edit["updated_at"] if edit else None,
                "original_changed": bool(edit) and edit["base_hash"] != source_hash(original_source(unit["id"], lid)),
            })
        units.append({"id": unit["id"], "title": unit["title"], "emoji": unit.get("emoji", "📘"), "lessons": lessons})
    return {"units": units}


@router.get("/lessons/{lid}")
def lesson_source(lid: str):
    original = original_source(_unit_of(lid), lid)
    with connect() as conn:
        edit = _edits(conn).get(lid)
    return {
        "id": lid, "source": edit["source"] if edit else original, "original": original,
        "edited_at": edit["updated_at"] if edit else None,
        "original_changed": bool(edit) and edit["base_hash"] != source_hash(original),
    }


async def _check(lid: str, source: str, run: bool) -> dict:
    lesson, problems = check_structure(source, lid, _unit_of(lid))
    if lesson and run:
        problems = await check_code(lesson, run_code)
    return {"ok": not problems, "problems": problems, "preview": public_lesson(lesson) if lesson else None}


@router.post("/lessons/{lid}/check")
async def check_lesson(lid: str, body: SourceIn, run: bool = True):
    return await _check(lid, body.source, run)


@router.put("/lessons/{lid}")
async def publish_lesson(lid: str, body: SourceIn):
    result = await _check(lid, body.source, run=True)
    if result["ok"]:
        base = source_hash(original_source(_unit_of(lid), lid))
        with connect() as conn:
            conn.execute(
                "INSERT INTO lesson_edits(lesson_id, source, base_hash) VALUES (?,?,?) ON CONFLICT(lesson_id) "
                "DO UPDATE SET source=excluded.source, base_hash=excluded.base_hash, updated_at=datetime('now')",
                (lid, body.source, base))
        reload()
    return result


@router.delete("/lessons/{lid}")
def reset_lesson(lid: str):
    _unit_of(lid)
    with connect() as conn:
        conn.execute("DELETE FROM lesson_edits WHERE lesson_id=?", (lid,))
    reload()
    return {"ok": True}
