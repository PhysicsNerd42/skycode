#!/usr/bin/env python3
"""Fill a new database with made-up learners, for trying the admin area and taking screenshots.

    SKYCODE_DB=/tmp/demo/skycode.db python scripts/demo_data.py
"""

import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import game  # noqa: E402
from app.config import DB_PATH  # noqa: E402
from app.db import connect, init_db  # noqa: E402
from app.lessons import GRADED, load_curriculum  # noqa: E402

# name, avatar, color, lessons finished, days since starting, share of days active
LEARNERS = [
    ("Maya", "🌪️", "#4f8cff", 34, 60, 0.8),
    ("Leo", "🛰️", "#2ec4a6", 13, 25, 0.6),
    ("Nora", "🌈", "#ffb547", 5, 9, 0.9),
]


def timestamp(days_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")


def attempt(conn, rng, pid, lid, card, when, passed=True):
    hint_count = len(card.get("hints") or [])
    hints = rng.choices([0, 1, 2, 3], [70, 18, 8, 4])[0] if hint_count else 0
    tries = rng.choices([1, 2, 3, 5], [60, 25, 10, 5])[0]
    if not passed:
        hints, tries = 2, 4
    xp = game.card_xp(card["xp"], hints, tries, card["type"]) if passed else 0
    code = card.get("solution") if passed else card.get("starter")
    conn.execute(
        "INSERT INTO card_progress(profile_id, lesson_id, card_id, passed, attempts, hints_used, xp, last_code, passed_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (pid, lid, card["id"], int(passed), tries, hints, xp, code, when if passed else None))


def add_learner(conn, rng, name, avatar, color, finished, days, activity):
    data = load_curriculum()
    pid = conn.execute("INSERT INTO profiles(name, avatar, color, created_at) VALUES (?,?,?,?)",
                       (name, avatar, color, timestamp(days))).lastrowid
    for i, lid in enumerate(data["order"][:finished]):
        lesson, when = data["lessons"][lid], timestamp(days * (1 - (i + 1) / finished))
        for card in lesson["cards"]:
            if card["type"] in GRADED and (card["type"] != "challenge" or rng.random() < 0.5):
                attempt(conn, rng, pid, lid, card, when)
        game.maybe_complete_lesson(conn, pid, lesson)
        conn.execute("UPDATE lessons_done SET completed_at=? WHERE profile_id=? AND lesson_id=?", (when, pid, lid))
    current = data["order"][finished]
    graded = [c for c in data["lessons"][current]["cards"] if c["type"] in GRADED]
    exercise = next(i for i, c in enumerate(graded) if c["type"] != "predict")
    for card in graded[:exercise]:
        attempt(conn, rng, pid, current, card, timestamp(0))
    attempt(conn, rng, pid, current, graded[exercise], timestamp(0), passed=False)
    for day in range(days):
        if day < 4 or rng.random() < activity:
            conn.execute("INSERT INTO activity(profile_id, day) VALUES (?,?)",
                         (pid, (game.today() - timedelta(days=day)).isoformat()))
    for badge in ("first_run", "bug_squasher", "sharp_eye", "warmup_1", "storm_lab")[: 2 + finished // 8]:
        game.award(conn, pid, badge)
    game.check_streak_badges(conn, pid)


def main():
    if DB_PATH.exists():
        sys.exit(f"{DB_PATH} already exists. Set SKYCODE_DB to a new file.")
    init_db()
    rng = random.Random(7)
    with connect() as conn:
        for learner in LEARNERS:
            add_learner(conn, rng, *learner)
    print(f"Added {len(LEARNERS)} learners to {DB_PATH}")


if __name__ == "__main__":
    main()
