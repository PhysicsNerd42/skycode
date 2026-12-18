"""Daily warm-up: 3 quick Predict questions from lessons already finished, picked fresh each day.

XP: 3 for a first-try answer, 1 if it took more tries, and +5 for finishing all three.
"""

import random

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import game
from .db import connect
from .lessons import card_by_id, load_curriculum
from .progress import done_lessons, require_profile

router = APIRouter()
COUNT = 3
FIRST_TRY_XP, LATER_XP, BONUS_XP = 3, 1, 5
BONUS_KEY = ("_bonus", "")


class AnswerIn(BaseModel):
    lesson_id: str
    card_id: str = Field(max_length=64)
    choice: int


def todays_questions(conn, pid) -> list[tuple[str, str]]:
    data = load_curriculum()
    done = done_lessons(conn, pid)
    pool = [(lid, c["id"]) for lid in data["order"] if lid in done
            for c in data["lessons"][lid]["cards"] if c["type"] == "predict"]
    if len(pool) < COUNT:
        return []
    day = game.today().isoformat()
    return random.Random(f"{pid}:{day}").sample(pool, COUNT)


def answers(conn, pid, day) -> dict:
    rows = conn.execute("SELECT * FROM warmup_answers WHERE profile_id=? AND day=?", (pid, day)).fetchall()
    return {(r["lesson_id"], r["card_id"]): dict(r) for r in rows}


@router.get("/api/p/{pid}/warmup")
def get_warmup(pid: int):
    data = load_curriculum()
    day = game.today().isoformat()
    with connect() as conn:
        require_profile(conn, pid)
        qs = todays_questions(conn, pid)
        got = answers(conn, pid, day)
    questions = []
    for lid, card_id in qs:
        lesson = data["lessons"][lid]
        card = card_by_id(lesson, card_id)
        a = got.get((lid, card_id))
        questions.append({
            "lesson_id": lid, "card_id": card_id, "lesson_title": lesson["title"],
            "title": card.get("title"), "body": card.get("body", ""), "code": card.get("code"),
            "choices": card.get("choices"), "correct": bool(a and a["correct"]),
            "answer": card["answer"] if a and a["correct"] else None,
            "explain": card.get("explain") if a and a["correct"] else None,
        })
    return {
        "day": day,
        "available": bool(qs),
        "done": bool(qs) and all(q["correct"] for q in questions),
        "xp": sum(a["xp"] for a in got.values()),
        "questions": questions,
    }


@router.post("/api/p/{pid}/warmup/answer")
def answer(pid: int, body: AnswerIn):
    data = load_curriculum()
    day = game.today().isoformat()
    with connect() as conn:
        require_profile(conn, pid)
        qs = todays_questions(conn, pid)
        key = (body.lesson_id, body.card_id)
        if key not in qs:
            raise HTTPException(400, "That isn't one of today's warm-up questions.")
        card = card_by_id(data["lessons"][body.lesson_id], body.card_id)
        before = game.level_for(game.total_xp(conn, pid))
        conn.execute("INSERT OR IGNORE INTO warmup_answers(profile_id, day, lesson_id, card_id) VALUES (?,?,?,?)",
                     (pid, day, *key))
        row = conn.execute("SELECT * FROM warmup_answers WHERE profile_id=? AND day=? AND lesson_id=? AND card_id=?",
                           (pid, day, *key)).fetchone()
        correct = body.choice == card["answer"]
        xp = bonus = 0
        new_badges = []
        if row["correct"]:
            correct = True
        else:
            attempts = row["attempts"] + 1
            if correct:
                xp = FIRST_TRY_XP if attempts == 1 else LATER_XP
            conn.execute("UPDATE warmup_answers SET attempts=?, correct=?, xp=?, answered_at=datetime('now') "
                         "WHERE profile_id=? AND day=? AND lesson_id=? AND card_id=?",
                         (attempts, int(correct), xp, pid, day, *key))
            got = answers(conn, pid, day)
            all_done = all(got.get(q, {}).get("correct") for q in qs)
            if correct and all_done and BONUS_KEY not in got:
                bonus = BONUS_XP
                conn.execute("INSERT INTO warmup_answers(profile_id, day, lesson_id, card_id, correct, xp) "
                             "VALUES (?,?,?,?,1,?)", (pid, day, *BONUS_KEY, bonus))
                n = game.bump(conn, pid, "warmups")
                new_badges.append(game.award(conn, pid, "warmup_1"))
                if n >= 7:
                    new_badges.append(game.award(conn, pid, "warmup_7"))
        game.record_activity(conn, pid)
        new_badges += game.check_streak_badges(conn, pid)
        got = answers(conn, pid, day)
        after = game.level_for(game.total_xp(conn, pid))
    return {
        "correct": correct,
        "message": None if correct else card.get("wrong", "Not quite. Trace through the code one line at a time."),
        "answer": card["answer"] if correct else None,
        "explain": card.get("explain") if correct else None,
        "xp_awarded": xp + bonus,
        "bonus": bonus,
        "done": all(got.get(q, {}).get("correct") for q in qs),
        "new_badges": [b for b in new_badges if b],
        "level": after,
        "level_up": after["index"] > before["index"],
    }
