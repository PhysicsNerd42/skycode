"""SkyCode web API + static frontend."""

import asyncio
import io
import mimetypes
import sqlite3
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, admin, auth, backup, game, guide, sky, station_data, warmup
from .config import COURSE_DATA_DIR, MOUNT_MOCK, STATIC_DIR
from .db import connect, get_setting, init_db
from .execution import run_code
from .lessons import GRADED, card_by_id, get_lesson, load_curriculum, public_lesson, required_lessons
from .location import home
from .progress import best_streak, counted_lessons, done_lessons, lesson_states, next_required, require_profile, week_stats


@asynccontextmanager
async def lifespan(_app):
    init_db()
    load_curriculum()
    auth.announce_setup()
    tasks = [asyncio.create_task(backup.backup_loop()), asyncio.create_task(station_data.prepare_loop())]
    yield
    for task in tasks:
        task.cancel()


app = FastAPI(title="SkyCode", version=__version__, lifespan=lifespan)
app.include_router(sky.router)
app.include_router(warmup.router)
app.include_router(guide.router)
app.include_router(auth.router)
app.include_router(admin.router)
app.middleware("http")(auth.guard)
mimetypes.add_type("application/manifest+json", ".webmanifest")

AVATARS = ["🌪️", "🌀", "⛈️", "🌩️", "🌈", "❄️", "☀️", "🌧️", "🌤️", "🌊", "🛰️", "🎈"]
COLORS = ["#4f8cff", "#a66bff", "#ff6b8b", "#ffb547", "#2ec4a6", "#5fd0ff"]


# ---------------------------------------------------------------- models
class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=24)
    avatar: str = Field(min_length=1, max_length=8)
    color: str = Field(default=COLORS[0], pattern=r"^#[0-9a-fA-F]{6}$")
    pin: str | None = Field(default=None, pattern=auth.PIN_PATTERN)


class RunIn(BaseModel):
    code: str = Field(max_length=50_000)


class CheckIn(BaseModel):
    code: str | None = Field(default=None, max_length=50_000)
    choice: int | None = None


class FileIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    content: str = Field(default="", max_length=100_000)


class FileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    content: str | None = Field(default=None, max_length=100_000)


# ---------------------------------------------------------------- helpers
def require_card(lid: str, card_id: str):
    lesson = get_lesson(lid)
    if not lesson:
        raise HTTPException(404, "lesson not found")
    card = card_by_id(lesson, card_id)
    if not card:
        raise HTTPException(404, "card not found")
    return lesson, card


def require_open(conn, pid: int, lid: str) -> dict:
    """The profile, provided the lesson is unlocked for it."""
    profile = require_profile(conn, pid)
    states, _ = lesson_states(conn, pid)
    if states[lid] == "locked":
        raise HTTPException(403, "lesson is locked")
    return profile


def public_profile(row) -> dict:
    out = {k: row[k] for k in ("id", "name", "avatar", "color", "created_at")}
    return {**out, "has_pin": bool(row["pin_hash"]), "is_preview": bool(row["is_preview"])}


def summary(conn, pid):
    profile = require_profile(conn, pid)
    xp = game.total_xp(conn, pid)
    earned = {r[0]: r[1] for r in conn.execute("SELECT badge_id, earned_at FROM badges WHERE profile_id=?", (pid,))}
    badges = [
        {"id": bid, **b, "earned": bid in earned, "earned_at": earned.get(bid)}
        for bid, b in game.all_badges().items()
    ]
    _, current = lesson_states(conn, pid)
    data = load_curriculum()
    done_ids = done_lessons(conn, pid)
    counted = counted_lessons(done_ids)
    done = len(done_ids & counted)
    total = len(counted)
    projects = [lid for lid in counted if data["lessons"][lid].get("kind") in ("project", "capstone")]
    built_units = [u for u in data["units"] if set(u["lessons"]) & counted and not u.get("coming_soon")]
    return {
        "profile": public_profile(profile),
        "xp": xp,
        "level": game.level_for(xp),
        "levels": game.LEVELS,
        "streak": game.streak(conn, pid),
        "badges": badges,
        "next_lesson": current,
        "skip_to": next_required(done_ids) if current and data["lessons"][current]["optional"] else None,
        "lessons_done": done,
        "lessons_total": total,
        "progress_pct": round(100 * done / total) if total else 0,
        "projects_done": len(done_ids & set(projects)),
        "projects_total": len(projects),
        "units_done": sum(1 for u in built_units if required_lessons(u) <= done_ids),
        "units_total": len(built_units),
        "week": week_stats(conn, pid),
        "best_streak": best_streak(conn, pid),
        "active_days": conn.execute("SELECT COUNT(*) FROM activity WHERE profile_id=?", (pid,)).fetchone()[0],
        "course_complete": total > 0 and done == total,
        "completed_on": conn.execute(
            "SELECT MAX(completed_at) FROM lessons_done WHERE profile_id=?", (pid,)).fetchone()[0]
        if total > 0 and done == total else None,
        "started_on": conn.execute(
            "SELECT MIN(day) FROM activity WHERE profile_id=?", (pid,)).fetchone()[0],
        "unlock_all": bool(profile.get("unlock_all")),
    }


# ---------------------------------------------------------------- profiles
@app.get("/api/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/api/health/deep")
async def health_deep():
    """Runs a line of Python through the runner and sandbox: catches a missing sandbox image, etc."""
    result = await run_code("print(6 * 7)")
    ok = result.get("error") is None and result.get("stdout", "").strip() == "42"
    if not ok:
        raise HTTPException(503, {"ok": False, "error": result.get("error"), "stdout": result.get("stdout")})
    return {"ok": True}


@app.get("/api/options")
def options():
    with connect() as conn:
        open_signup = get_setting(conn, "open_signup", "1") == "1"
    return {"avatars": AVATARS, "colors": COLORS, "open_signup": open_signup}


@app.get("/api/site")
def site():
    """The home station, for the parts of the interface that mention it."""
    station = home()
    return {"station": station.id, "city": station.city, "state": station.state, "lat": round(station.lat, 2),
            "lon": round(station.lon, 2), "tz": station.tz, "tz_abbr": station.tz_abbr}


@app.get("/api/profiles")
def list_profiles():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM profiles WHERE is_preview=0 ORDER BY id").fetchall()
        return [{**public_profile(r), "level": game.level_for(game.total_xp(conn, r["id"]))["id"]} for r in rows]


@app.post("/api/profiles")
def create_profile(p: ProfileIn, request: Request):
    with connect() as conn:
        if get_setting(conn, "open_signup", "1") != "1" and not auth.is_admin(request):
            raise HTTPException(403, "Ask the admin to add a profile for you.")
        cur = conn.execute("INSERT INTO profiles(name, avatar, color, pin_hash) VALUES (?,?,?,?)",
                           (p.name.strip(), p.avatar, p.color, auth.hash_secret(p.pin) if p.pin else None))
        return public_profile(require_profile(conn, cur.lastrowid))


@app.get("/api/p/{pid}/summary")
def get_summary(pid: int):
    with connect() as conn:
        return summary(conn, pid)


# ---------------------------------------------------------------- curriculum
@app.get("/api/p/{pid}/curriculum")
def curriculum(pid: int):
    data = load_curriculum()
    with connect() as conn:
        require_profile(conn, pid)
        states, current = lesson_states(conn, pid)
    units = []
    for u in data["units"]:
        lessons = [
            {
                "id": lid,
                "title": data["lessons"][lid]["title"],
                "summary": data["lessons"][lid].get("summary", ""),
                "minutes": data["lessons"][lid].get("minutes", 6),
                "kind": data["lessons"][lid].get("kind", "lesson"),
                "optional": data["lessons"][lid]["optional"],
                "state": states[lid],
            }
            for lid in u["lessons"]
        ]
        units.append(
            {
                "id": u["id"],
                "title": u["title"],
                "emoji": u.get("emoji", "📘"),
                "blurb": u.get("blurb", ""),
                "coming_soon": bool(u.get("coming_soon")),
                "lessons": lessons,
            }
        )
    return {"units": units, "current": current}


@app.get("/api/p/{pid}/lessons/{lid}")
def lesson_detail(pid: int, lid: str):
    lesson = get_lesson(lid)
    if not lesson:
        raise HTTPException(404, "lesson not found")
    with connect() as conn:
        profile = require_profile(conn, pid)
        states, _ = lesson_states(conn, pid)
        done = done_lessons(conn, pid)
        rows = conn.execute(
            "SELECT * FROM card_progress WHERE profile_id=? AND lesson_id=?", (pid, lid)
        ).fetchall()
    progress = {}
    for r in rows:
        card = card_by_id(lesson, r["card_id"])
        if not card:
            continue
        hints = card.get("hints") or []
        progress[card["id"]] = {
            "passed": bool(r["passed"]),
            "attempts": r["attempts"],
            "hints": hints[: min(r["hints_used"], len(hints))],
            "solution": card.get("solution") if r["hints_used"] > len(hints) else None,
            "last_code": r["last_code"],
            "explain": card.get("explain") if r["passed"] and card["type"] == "predict" else None,
            "answer": card.get("answer") if r["passed"] and card["type"] == "predict" else None,
        }
    order = load_curriculum()["order"]
    i = order.index(lid)
    return {
        **public_lesson(lesson),
        "state": states[lid],
        "preview": bool(profile["is_preview"]),
        "skip_to": next_required(done) if lesson["optional"] and lid not in done else None,
        "progress": progress,
        "next_lesson": order[i + 1] if i + 1 < len(order) else None,
    }


# ---------------------------------------------------------------- running & grading
@app.post("/api/p/{pid}/run")
async def run(pid: int, body: RunIn):
    with connect() as conn:
        require_profile(conn, pid)
    result = await run_code(body.code)
    with connect() as conn:
        game.record_activity(conn, pid)
        new = [game.award(conn, pid, "first_run")] + game.check_streak_badges(conn, pid)
        if game.bump(conn, pid, "runs") >= 100:
            new.append(game.award(conn, pid, "data_logger"))
    result["new_badges"] = [b for b in new if b]
    return result


def _progress_row(conn, pid, lid, card_id):
    conn.execute(
        "INSERT OR IGNORE INTO card_progress(profile_id, lesson_id, card_id) VALUES (?,?,?)", (pid, lid, card_id)
    )
    return conn.execute(
        "SELECT * FROM card_progress WHERE profile_id=? AND lesson_id=? AND card_id=?", (pid, lid, card_id)
    ).fetchone()


@app.post("/api/p/{pid}/lessons/{lid}/cards/{card_id}/check")
async def check(pid: int, lid: str, card_id: str, body: CheckIn):
    lesson, card = require_card(lid, card_id)
    if card["type"] not in GRADED:
        raise HTTPException(400, "this card isn't graded")
    with connect() as conn:
        require_open(conn, pid, lid)

    response: dict = {"correct": False}
    if card["type"] == "predict":
        if body.choice is None:
            raise HTTPException(400, "choice required")
        correct = body.choice == card["answer"]
        response["correct"] = correct
        response["message"] = (
            card.get("explain") if correct else card.get("wrong", "Not quite. Trace through the code one line at a time.")
        )
        if correct:
            response["explain"] = card.get("explain")
            response["answer"] = card["answer"]
        code = None
    else:
        if body.code is None:
            raise HTTPException(400, "code required")
        result = await run_code(body.code, card.get("tests") or [], bool(card.get("as_module")))
        tests = result.get("tests", [])
        correct = result.get("error") is None and all(t["passed"] for t in tests)
        response["correct"] = correct
        response["result"] = result
        code = body.code

    sky_now = await sky.current() if correct else None
    with connect() as conn:
        before = game.level_for(game.total_xp(conn, pid))
        row = _progress_row(conn, pid, lid, card["id"])
        attempts = row["attempts"] + 1
        new_badges = []
        xp = 0
        if correct and not row["passed"]:
            hint_count = len(card.get("hints") or [])
            # One more than the number of hints means the solution was shown.
            if row["hints_used"] <= hint_count:
                xp = game.card_xp(card["xp"], row["hints_used"], attempts, card["type"])
            conn.execute(
                "UPDATE card_progress SET passed=1, attempts=?, xp=?, last_code=COALESCE(?, last_code), "
                "passed_at=datetime('now') WHERE profile_id=? AND lesson_id=? AND card_id=?",
                (attempts, xp, code, pid, lid, card["id"]),
            )
            if card["type"] == "fix" and game.bump(conn, pid, "fixes") >= 5:
                new_badges.append(game.award(conn, pid, "bug_squasher"))
            if card["type"] == "challenge" and game.bump(conn, pid, "challenges") >= 5:
                new_badges.append(game.award(conn, pid, "challenger"))
            if card["type"] == "predict" and attempts == 1 and game.bump(conn, pid, "first_try_predicts") >= 10:
                new_badges.append(game.award(conn, pid, "sharp_eye"))
            if card["type"] != "predict" and attempts >= 5:
                new_badges.append(game.award(conn, pid, "persistence"))
            if sky_now and card["type"] != "predict":
                if sky_now["scene"] == "storm":
                    new_badges.append(game.award(conn, pid, "live_wire"))
                if sky_now["scene"] == "snow":
                    new_badges.append(game.award(conn, pid, "snow_day"))
                if sky_now["night"]:
                    new_badges.append(game.award(conn, pid, "night_owl"))
        else:
            conn.execute(
                "UPDATE card_progress SET attempts=?, last_code=COALESCE(?, last_code) "
                "WHERE profile_id=? AND lesson_id=? AND card_id=?",
                (attempts, code, pid, lid, card["id"]),
            )
        game.record_activity(conn, pid)
        if code is not None:
            new_badges.append(game.award(conn, pid, "first_run"))
            if game.bump(conn, pid, "runs") >= 100:
                new_badges.append(game.award(conn, pid, "data_logger"))
        new_badges += game.check_streak_badges(conn, pid)
        lesson_done, bonus, lesson_badges = game.maybe_complete_lesson(conn, pid, lesson)
        new_badges += lesson_badges
        after_xp = game.total_xp(conn, pid)
        after = game.level_for(after_xp)

    response.update(
        xp_awarded=xp,
        lesson_complete=lesson_done,
        lesson_bonus=bonus,
        new_badges=[b for b in new_badges if b],
        total_xp=after_xp,
        level=after,
        level_up=after["index"] > before["index"],
    )
    return response


@app.post("/api/p/{pid}/lessons/{lid}/cards/{card_id}/hint")
def hint(pid: int, lid: str, card_id: str):
    _, card = require_card(lid, card_id)
    hints = card.get("hints") or []
    with connect() as conn:
        require_open(conn, pid, lid)
        row = _progress_row(conn, pid, lid, card["id"])
        used = row["hints_used"]
        if used < len(hints) and not row["passed"]:
            used += 1
            conn.execute(
                "UPDATE card_progress SET hints_used=? WHERE profile_id=? AND lesson_id=? AND card_id=?",
                (used, pid, lid, card["id"]),
            )
    return {"hints": hints[: min(used, len(hints))], "remaining": max(0, len(hints) - used)}


@app.post("/api/p/{pid}/lessons/{lid}/cards/{card_id}/solution")
def solution(pid: int, lid: str, card_id: str):
    _, card = require_card(lid, card_id)
    hints = card.get("hints") or []
    if not card.get("solution"):
        raise HTTPException(404, "no solution for this card")
    with connect() as conn:
        profile = require_open(conn, pid, lid)
        row = _progress_row(conn, pid, lid, card["id"])
        if row["hints_used"] < len(hints) and not profile["is_preview"]:
            raise HTTPException(400, "use all the hints first")
        if not row["passed"]:
            conn.execute(
                "UPDATE card_progress SET hints_used=? WHERE profile_id=? AND lesson_id=? AND card_id=?",
                (len(hints) + 1, pid, lid, card["id"]),
            )
    return {"solution": card["solution"]}


# ---------------------------------------------------------------- playground files
@app.get("/api/p/{pid}/files")
def list_files(pid: int):
    with connect() as conn:
        require_profile(conn, pid)
        rows = conn.execute(
            "SELECT id, name, content, updated_at FROM files WHERE profile_id=? ORDER BY updated_at DESC", (pid,)
        ).fetchall()
        return [dict(r) for r in rows]


@app.post("/api/p/{pid}/files")
def create_file(pid: int, f: FileIn):
    with connect() as conn:
        require_profile(conn, pid)
        try:
            cur = conn.execute(
                "INSERT INTO files(profile_id, name, content) VALUES (?,?,?)", (pid, f.name.strip(), f.content)
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "you already have a file with that name")
        badge = game.award(conn, pid, "storm_lab")
        row = conn.execute("SELECT id, name, content, updated_at FROM files WHERE id=?", (cur.lastrowid,)).fetchone()
        return {**dict(row), "new_badges": [badge] if badge else []}


@app.put("/api/p/{pid}/files/{fid}")
def update_file(pid: int, fid: int, f: FileUpdate):
    with connect() as conn:
        row = conn.execute("SELECT * FROM files WHERE id=? AND profile_id=?", (fid, pid)).fetchone()
        if not row:
            raise HTTPException(404, "file not found")
        try:
            conn.execute(
                "UPDATE files SET name=?, content=?, updated_at=datetime('now') WHERE id=?",
                (f.name.strip() if f.name else row["name"], f.content if f.content is not None else row["content"], fid),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "you already have a file with that name")
        return dict(conn.execute("SELECT id, name, content, updated_at FROM files WHERE id=?", (fid,)).fetchone())


@app.delete("/api/p/{pid}/files/{fid}")
def delete_file(pid: int, fid: int):
    with connect() as conn:
        conn.execute("DELETE FROM files WHERE id=? AND profile_id=?", (fid, pid))
    return {"ok": True}


# ---------------------------------------------------------------- downloads
def _course_file(name: str) -> Path:
    if name == station_data.NAME:
        if not station_data.ready():
            raise HTTPException(503, f"The {home().id} climate record is still downloading. Try again in a few minutes.")
        return station_data.path()
    path = (COURSE_DATA_DIR / name).resolve()
    if path.parent != COURSE_DATA_DIR.resolve() or not path.is_file():
        raise HTTPException(404, "no such data file")
    return path


@app.get("/api/data/{name}")
def data_file(name: str):
    return FileResponse(_course_file(name), filename=name)


@app.get("/api/p/{pid}/export/{lid}")
def export_project(pid: int, lid: str):
    """Zip up a learner's finished program with requirements.txt, a README, and its data files."""
    lesson = get_lesson(lid)
    if not lesson or not lesson.get("export"):
        raise HTTPException(404, "nothing to export for this lesson")
    spec = lesson["export"]
    with connect() as conn:
        require_profile(conn, pid)
        row = conn.execute(
            "SELECT last_code, passed FROM card_progress WHERE profile_id=? AND lesson_id=? AND card_id=?",
            (pid, lid, spec["card"]),
        ).fetchone()
    if not row or not row["last_code"]:
        raise HTTPException(404, "Check your code on the final step first, then download it.")
    folder = spec.get("folder", lid)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        code = row["last_code"]
        if not row["passed"]:
            code = "# NOTE: this version hadn't passed all of SkyCode's checks yet.\n\n" + code
        z.writestr(f"{folder}/{spec['filename']}", code)
        z.writestr(f"{folder}/requirements.txt", "\n".join(spec.get("requirements", [])) + "\n")
        if spec.get("readme"):
            z.writestr(f"{folder}/README.md", spec["readme"])
        for name in spec.get("data", []):
            z.write(_course_file(name), f"{folder}/{name}")
    return Response(
        buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{folder}.zip"'},
    )


# ---------------------------------------------------------------- mock API + static
if MOUNT_MOCK:
    from mockapi.main import app as mock_app  # noqa: E402

    app.mount("/mock", mock_app)

if STATIC_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "not found")
        file = (STATIC_DIR / path).resolve()
        if path and file.is_file() and STATIC_DIR.resolve() in file.parents:
            return FileResponse(file)
        return FileResponse(Path(STATIC_DIR) / "index.html")
