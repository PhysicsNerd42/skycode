"""Loads the curriculum.

lessons/units.yaml lists the units in order, and each lesson is lessons/<unit>/<lesson-id>.yaml. An
admin's edits are stored in the database and take the place of the original file. The format is
described in lessons/README.md.
"""

import hashlib
from functools import lru_cache

import yaml

from .config import DB_PATH, LESSONS_DIR
from .db import connect
from .location import localize

GRADED = {"predict", "fix", "write", "challenge", "project"}
CARD_TYPES = GRADED | {"hook", "concept"}
BASE_XP = {"predict": 5, "fix": 10, "write": 15, "challenge": 20, "project": 60}
LESSON_BONUS_XP = 10
PROJECT_BONUS_XP = 25
CAPSTONE_BONUS_XP = 100


def bonus_xp(lesson):
    kind = lesson.get("kind")
    if kind == "capstone":
        return CAPSTONE_BONUS_XP
    return PROJECT_BONUS_XP if kind == "project" else LESSON_BONUS_XP


def original_source(unit_id: str, lid: str) -> str:
    return (LESSONS_DIR / unit_id / f"{lid}.yaml").read_text(encoding="utf-8")


def source_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def edited_sources() -> dict[str, str]:
    if not DB_PATH.exists():
        return {}
    with connect() as conn:
        return {r["lesson_id"]: r["source"] for r in conn.execute("SELECT lesson_id, source FROM lesson_edits")}


def parse_lesson(source: str, lid: str, unit_id: str, optional: bool = False) -> dict:
    lesson = localize(yaml.safe_load(source))
    lesson.update(id=lid, unit=unit_id)
    lesson.setdefault("kind", "lesson")
    lesson.setdefault("optional", optional)
    for i, card in enumerate(lesson["cards"]):
        card["index"] = i
        if card["type"] in GRADED:
            card.setdefault("xp", BASE_XP[card["type"]])
    return lesson


def build_curriculum(edits: dict[str, str]) -> dict:
    data = yaml.safe_load((LESSONS_DIR / "units.yaml").read_text(encoding="utf-8"))
    units = localize(data["units"])
    lessons, order = {}, []
    for unit in units:
        unit.setdefault("lessons", [])
        optional = bool(unit.get("optional"))
        for lid in unit["lessons"]:
            original = original_source(unit["id"], lid)
            try:
                lessons[lid] = parse_lesson(edits.get(lid, original), lid, unit["id"], optional)
            except Exception as e:
                if lid not in edits:
                    raise
                print(f"lesson {lid}: the edited version can't be read, using the original ({e})", flush=True)
                lessons[lid] = parse_lesson(original, lid, unit["id"], optional)
            order.append(lid)
    return {"units": units, "lessons": lessons, "order": order}


@lru_cache(maxsize=1)
def load_curriculum():
    return build_curriculum(edited_sources())


def reload():
    load_curriculum.cache_clear()
    return load_curriculum()


def required_lessons(unit) -> set[str]:
    """The lessons that finish a unit: all of them if the whole unit is optional."""
    lessons = load_curriculum()["lessons"]
    return {lid for lid in unit["lessons"] if not lessons[lid]["optional"]} or set(unit["lessons"])


def get_lesson(lid):
    return load_curriculum()["lessons"].get(lid)


def card_by_id(lesson, card_id):
    return next((c for c in lesson["cards"] if c["id"] == card_id), None)


def required_cards(lesson):
    """IDs of the graded cards that must pass for the lesson to count as complete."""
    return [c["id"] for c in lesson["cards"] if c["type"] in GRADED and c["type"] != "challenge"]


def public_card(card):
    """What the browser may see: no answers, solutions, or hidden tests."""
    out = {
        "id": card["id"],
        "index": card["index"],
        "type": card["type"],
        "title": card.get("title"),
        "body": card.get("body", ""),
        "emoji": card.get("emoji"),
        "code": card.get("code"),
        "starter": card.get("starter"),
        "choices": card.get("choices"),
        "xp": card.get("xp"),
        "hint_count": len(card.get("hints") or []),
        "tests": [t.get("name", "") for t in card.get("tests") or []],
        "runnable": card.get("runnable", card["type"] == "concept" and bool(card.get("code"))),
        "continues": card.get("continues"),
        "download": card.get("download"),
        "milestone": card.get("milestone"),
    }
    return {k: v for k, v in out.items() if v is not None}


def public_lesson(lesson):
    return {
        "id": lesson["id"],
        "unit": lesson["unit"],
        "kind": lesson.get("kind", "lesson"),
        "title": lesson["title"],
        "summary": lesson.get("summary", ""),
        "minutes": lesson.get("minutes", 6),
        "optional": lesson["optional"],
        "exportable": bool(lesson.get("export")),
        "cards": [public_card(c) for c in lesson["cards"]],
    }
