"""XP, levels, streaks, and badges."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .config import TIMEZONE
from .lessons import bonus_xp, load_curriculum, required_cards, required_lessons
from .location import home

# Every threshold is reachable without the bonus challenges.
LEVELS = [
    {"id": "Sunny", "emoji": "☀️", "name": "Sunny · Clear skies ahead", "xp": 0},
    {"id": "Cloudy", "emoji": "☁️", "name": "Cloudy · Something's building", "xp": 40},
    {"id": "Thunderstorm", "emoji": "⛈️", "name": "Thunderstorm · Lightning in a bottle", "xp": 120},
    {"id": "Supercell", "emoji": "🌩️", "name": "Supercell · Rotating updraft", "xp": 230},
    {"id": "EF0", "emoji": "🌪️", "name": "EF0 · Light damage", "xp": 330},
    {"id": "EF1", "emoji": "🌪️", "name": "EF1 · Moderate damage", "xp": 450},
    {"id": "EF2", "emoji": "🌪️", "name": "EF2 · Considerable damage", "xp": 580},
    {"id": "EF3", "emoji": "🌪️", "name": "EF3 · Severe damage", "xp": 720},
    {"id": "EF4", "emoji": "🌪️", "name": "EF4 · Devastating", "xp": 870},
    {"id": "EF5", "emoji": "🌪️", "name": "EF5 · Incredible", "xp": 1020},
    {"id": "Cat 1", "emoji": "🌀", "name": "Cat 1 Hurricane · 74–95 mph", "xp": 1200},
    {"id": "Cat 2", "emoji": "🌀", "name": "Cat 2 Hurricane · 96–110 mph", "xp": 1400},
    {"id": "Cat 3", "emoji": "🌀", "name": "Cat 3 Hurricane · Major hurricane", "xp": 1600},
    {"id": "Cat 4", "emoji": "🌀", "name": "Cat 4 Hurricane · 130–156 mph", "xp": 1800},
    {"id": "Cat 5", "emoji": "🌀", "name": "Cat 5 Hurricane · 157+ mph", "xp": 2000},
    {"id": "Perfect Storm", "emoji": "🌊", "name": "Perfect Storm · Legendary forecaster", "xp": 2400},
]

BADGES = {
    "first_run": {"name": "First Contact", "emoji": "📡", "desc": "Ran your first line of Python."},
    "first_lesson": {"name": "Cloud Formation", "emoji": "☁️", "desc": "Finished your first lesson."},
    "clear_skies": {"name": "Clear Skies", "emoji": "🌤️", "desc": "Finished a lesson without using any hints."},
    "bug_squasher": {"name": "Bug Squasher", "emoji": "🐞", "desc": "Fixed 5 broken programs."},
    "storm_lab": {"name": "Storm Lab", "emoji": "🧪", "desc": "Saved your first program in the Playground."},
    "streak_3": {"name": "Front Moving In", "emoji": "🔥", "desc": "Coded 3 days in a row."},
    "streak_7": {"name": "Blocking High", "emoji": "🏔️", "desc": "Coded 7 days in a row."},
    "challenger": {"name": "Storm Chaser", "emoji": "🌪️", "desc": "Completed 5 bonus challenges."},
    "streak_14": {"name": "Jet Stream", "emoji": "💨", "desc": "Coded 14 days in a row."},
    "streak_30": {"name": "Climate Normal", "emoji": "📅", "desc": "Coded 30 days in a row."},
    "first_project": {"name": "Mission Complete", "emoji": "🛠️", "desc": "Finished your first project."},
    "projects_3": {"name": "Field Team", "emoji": "🧰", "desc": "Finished 3 projects."},
    "projects_6": {"name": "Chief Meteorologist", "emoji": "🎖️", "desc": "Finished 6 projects."},
    "sharp_eye": {"name": "Doppler Vision", "emoji": "👁️", "desc": "Got 10 Predict cards right on the first try."},
    "persistence": {"name": "Weathered the Storm", "emoji": "⛈️", "desc": "Solved an exercise after 5 or more tries. Never give up!"},
    "high_pressure": {"name": "High Pressure", "emoji": "☀️", "desc": "Finished 5 lessons without any hints."},
    "data_logger": {"name": "Data Logger", "emoji": "📟", "desc": "Ran code 100 times."},
    "halfway": {"name": "Eye of the Storm", "emoji": "🌀", "desc": "Finished half of all the lessons."},
    "capstone": {"name": "Shipped It", "emoji": "🚀", "desc": "Finished a capstone: a real program you can run anywhere."},
    "warmup_1": {"name": "Morning Coffee", "emoji": "☕", "desc": "Finished your first daily warm-up."},
    "warmup_7": {"name": "Morning Routine", "emoji": "🌅", "desc": "Finished 7 daily warm-ups."},
    "live_wire": {"name": "Live Wire", "emoji": "⚡", "desc": f"Solved an exercise while a real thunderstorm was at {home().id}."},
    "snow_day": {"name": "Snow Day", "emoji": "☃️", "desc": f"Solved an exercise while it was snowing at {home().id}."},
    "night_owl": {"name": "Night Shift", "emoji": "🦉", "desc": f"Solved an exercise after dark at {home().id}, like the overnight forecaster."},
    "graduate": {"name": "Certified Forecaster", "emoji": "🎓", "desc": "Finished every required lesson in SkyCode."},
}


def all_badges():
    badges = dict(BADGES)
    for unit in load_curriculum()["units"]:
        b = unit.get("badge")
        if b and not unit.get("coming_soon"):
            badges[f"unit_{unit['id']}"] = {
                "name": b["name"],
                "emoji": b.get("emoji", unit.get("emoji", "🏅")),
                "desc": f"Completed the {unit['title']} unit.",
            }
    return badges


def today() -> date:
    return datetime.now(ZoneInfo(TIMEZONE)).date()


def level_for(xp: int) -> dict:
    current = LEVELS[0]
    for lvl in LEVELS:
        if xp >= lvl["xp"]:
            current = lvl
    idx = LEVELS.index(current)
    nxt = LEVELS[idx + 1] if idx + 1 < len(LEVELS) else None
    return {
        **current,
        "index": idx,
        "next_xp": nxt["xp"] if nxt else None,
        "next_name": nxt["id"] if nxt else None,
        "next_emoji": nxt["emoji"] if nxt else None,
    }


def total_xp(conn, pid) -> int:
    cards = conn.execute("SELECT COALESCE(SUM(xp),0) FROM card_progress WHERE profile_id=?", (pid,)).fetchone()[0]
    bonus = conn.execute("SELECT COALESCE(SUM(bonus_xp),0) FROM lessons_done WHERE profile_id=?", (pid,)).fetchone()[0]
    warm = conn.execute("SELECT COALESCE(SUM(xp),0) FROM warmup_answers WHERE profile_id=?", (pid,)).fetchone()[0]
    return cards + bonus + warm


def record_activity(conn, pid):
    conn.execute("INSERT OR IGNORE INTO activity(profile_id, day) VALUES (?,?)", (pid, today().isoformat()))


def streak(conn, pid) -> int:
    days = {r[0] for r in conn.execute("SELECT day FROM activity WHERE profile_id=?", (pid,))}
    d = today()
    if d.isoformat() not in days:
        d -= timedelta(days=1)  # A streak lasts until the end of the next day.
    count = 0
    while d.isoformat() in days:
        count += 1
        d -= timedelta(days=1)
    return count


def bump(conn, pid, name) -> int:
    conn.execute(
        "INSERT INTO counters(profile_id,name,value) VALUES (?,?,1) "
        "ON CONFLICT(profile_id,name) DO UPDATE SET value=value+1",
        (pid, name),
    )
    return conn.execute("SELECT value FROM counters WHERE profile_id=? AND name=?", (pid, name)).fetchone()[0]


def award(conn, pid, badge_id) -> dict | None:
    cur = conn.execute("INSERT OR IGNORE INTO badges(profile_id,badge_id) VALUES (?,?)", (pid, badge_id))
    if cur.rowcount:
        b = all_badges().get(badge_id)
        return {"id": badge_id, **b} if b else None
    return None


def check_streak_badges(conn, pid) -> list:
    s = streak(conn, pid)
    out = []
    if s >= 3:
        out.append(award(conn, pid, "streak_3"))
    if s >= 7:
        out.append(award(conn, pid, "streak_7"))
    if s >= 14:
        out.append(award(conn, pid, "streak_14"))
    if s >= 30:
        out.append(award(conn, pid, "streak_30"))
    return [b for b in out if b]


def card_xp(base: int, hints_used: int, attempts: int, card_type: str) -> int:
    factor = max(0.25, 1 - 0.3 * hints_used)
    if card_type == "predict" and attempts > 1:
        factor = min(factor, 0.5)
    return max(1, round(base * factor))


def maybe_complete_lesson(conn, pid, lesson) -> tuple[bool, int, list]:
    """If every required card is passed, mark the lesson done. Returns (newly_done, bonus, badges)."""
    bonus = bonus_xp(lesson)
    need = set(required_cards(lesson))
    passed = {
        r[0]
        for r in conn.execute(
            "SELECT card_id FROM card_progress WHERE profile_id=? AND lesson_id=? AND passed=1",
            (pid, lesson["id"]),
        )
    }
    if not need <= passed:
        return False, 0, []
    cur = conn.execute(
        "INSERT OR IGNORE INTO lessons_done(profile_id, lesson_id, bonus_xp) VALUES (?,?,?)",
        (pid, lesson["id"], bonus),
    )
    if not cur.rowcount:
        return False, 0, []

    new_badges = [award(conn, pid, "first_lesson")]
    hints = conn.execute(
        "SELECT COALESCE(SUM(hints_used),0) FROM card_progress WHERE profile_id=? AND lesson_id=?",
        (pid, lesson["id"]),
    ).fetchone()[0]
    if hints == 0:
        new_badges.append(award(conn, pid, "clear_skies"))
        if bump(conn, pid, "no_hint_lessons") >= 5:
            new_badges.append(award(conn, pid, "high_pressure"))
    if lesson.get("kind") in ("project", "capstone"):
        n = bump(conn, pid, "projects")
        new_badges.append(award(conn, pid, "first_project"))
        if n >= 3:
            new_badges.append(award(conn, pid, "projects_3"))
        if n >= 6:
            new_badges.append(award(conn, pid, "projects_6"))

    cur_data = load_curriculum()
    unit = next(u for u in cur_data["units"] if u["id"] == lesson["unit"])
    done = {r[0] for r in conn.execute("SELECT lesson_id FROM lessons_done WHERE profile_id=?", (pid,))}
    if unit.get("badge") and required_lessons(unit) <= done:
        new_badges.append(award(conn, pid, f"unit_{unit['id']}"))
    if lesson.get("kind") == "capstone":
        new_badges.append(award(conn, pid, "capstone"))
    if len(done) * 2 >= len(cur_data["order"]):
        new_badges.append(award(conn, pid, "halfway"))
    if all(lid in done or cur_data["lessons"][lid]["optional"] for lid in cur_data["order"]):
        new_badges.append(award(conn, pid, "graduate"))
    return True, bonus, [b for b in new_badges if b]
