"""Shared progress helpers: profiles, lesson locks, and this week's stats."""

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from .config import TIMEZONE
from .lessons import load_curriculum


def require_profile(conn, pid: int):
    row = conn.execute("SELECT * FROM profiles WHERE id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, "profile not found")
    return dict(row)


def done_lessons(conn, pid) -> set:
    return {r[0] for r in conn.execute("SELECT lesson_id FROM lessons_done WHERE profile_id=?", (pid,))}


def lesson_states(conn, pid):
    """Each lesson is done, current (open), or locked. Returns (states, the lesson to continue with).

    An unfinished optional lesson locks only the optional lessons after it in the same unit. A profile
    with unlock_all can open every lesson.
    """
    data = load_curriculum()
    order, lessons = data["order"], data["lessons"]
    done = done_lessons(conn, pid)
    row = conn.execute("SELECT unlock_all FROM profiles WHERE id=?", (pid,)).fetchone()
    unlock_all = bool(row and row[0])
    states = {}
    required_done = True
    for unit in data["units"]:
        optional_done = True
        for lid in unit["lessons"]:
            optional = lessons[lid]["optional"]
            is_open = required_done and (optional_done or not optional)
            states[lid] = "done" if lid in done else "current" if is_open or unlock_all else "locked"
            if optional:
                optional_done = lid in done
            else:
                required_done = lid in done
    # Optional lessons that come before any finished lesson have been skipped.
    last_done = max((i for i, lid in enumerate(order) if lid in done), default=-1)
    current = next((lid for i, lid in enumerate(order)
                    if lid not in done and (i > last_done or not lessons[lid]["optional"])), None)
    return states, current


def next_required(done: set) -> str | None:
    data = load_curriculum()
    return next((lid for lid in data["order"] if lid not in done and not data["lessons"][lid]["optional"]), None)


def counted_lessons(done: set) -> set[str]:
    """The lessons progress is measured against: every required one, plus optional ones once finished."""
    lessons = load_curriculum()["lessons"]
    return {lid for lid, lesson in lessons.items() if lid in done or not lesson["optional"]}


def local_now():
    return datetime.now(ZoneInfo(TIMEZONE))


def week_start_utc_text() -> tuple[str, str]:
    """(Monday of this week as a local date, the moment it began in UTC as SQLite datetime text)."""
    now = local_now()
    monday = now.date() - timedelta(days=now.weekday())
    start = datetime.combine(monday, time(0), ZoneInfo(TIMEZONE)).astimezone(timezone.utc)
    return monday.isoformat(), start.strftime("%Y-%m-%d %H:%M:%S")


def week_stats(conn, pid) -> dict:
    monday, since = week_start_utc_text()
    xp_cards, cards = conn.execute(
        "SELECT COALESCE(SUM(xp),0), COUNT(*) FROM card_progress WHERE profile_id=? AND passed=1 AND passed_at>=?",
        (pid, since)).fetchone()
    xp_lessons, lessons = conn.execute(
        "SELECT COALESCE(SUM(bonus_xp),0), COUNT(*) FROM lessons_done WHERE profile_id=? AND completed_at>=?",
        (pid, since)).fetchone()
    xp_warm, warmups = conn.execute(
        "SELECT COALESCE(SUM(xp),0), COUNT(DISTINCT day) FROM warmup_answers WHERE profile_id=? AND day>=?",
        (pid, monday)).fetchone()
    days = conn.execute("SELECT COUNT(*) FROM activity WHERE profile_id=? AND day>=?", (pid, monday)).fetchone()[0]
    return {"since": monday, "xp": xp_cards + xp_lessons + xp_warm, "cards": cards, "lessons": lessons,
            "warmups": warmups, "active_days": days}


def best_streak(conn, pid) -> int:
    days = sorted(r[0] for r in conn.execute("SELECT day FROM activity WHERE profile_id=?", (pid,)))
    best = run = 0
    prev = None
    for d in days:
        cur = datetime.fromisoformat(d).date()
        run = run + 1 if prev and cur - prev == timedelta(days=1) else 1
        best = max(best, run)
        prev = cur
    return best
