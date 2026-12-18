"""The Field Guide: cheat-sheet entries (lessons/guide.yaml) that unlock as lessons are finished."""

from functools import lru_cache

import yaml
from fastapi import APIRouter

from .config import LESSONS_DIR
from .db import connect
from .lessons import load_curriculum
from .location import localize
from .progress import done_lessons, require_profile

router = APIRouter()


@lru_cache(maxsize=1)
def load_guide():
    path = LESSONS_DIR / "guide.yaml"
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return localize(yaml.safe_load(f) or [])


@router.get("/api/p/{pid}/guide")
def guide(pid: int):
    data = load_curriculum()
    with connect() as conn:
        profile = require_profile(conn, pid)
        done = done_lessons(conn, pid)
    unlock_all = bool(profile.get("unlock_all"))
    by_lesson = {g["lesson"]: g["entries"] for g in load_guide()}
    units = []
    for u in data["units"]:
        entries, locked = [], 0
        for lid in u["lessons"]:
            for e in by_lesson.get(lid, []):
                if lid in done or unlock_all:
                    entries.append({**e, "lesson_id": lid, "lesson_title": data["lessons"][lid]["title"]})
                else:
                    locked += 1
        if entries or locked:
            units.append({"id": u["id"], "title": u["title"], "emoji": u.get("emoji", "📘"),
                          "entries": entries, "locked": locked})
    return {"units": units}
