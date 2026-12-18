"""The home station's 30-year climate record, included when a learner downloads the Forecast Lab.

It is downloaded once in the background and kept next to the database.
"""

import asyncio
import shutil
from pathlib import Path

from .climate import FIRST_YEAR, LAST_YEAR, build
from .config import COURSE_DATA_DIR, DB_PATH
from .location import home

NAME = "station_days.csv"
PRACTICE_STATION = "KLGA"
RETRY_SECONDS = 6 * 3600

_state = {"status": "waiting", "detail": ""}


def path() -> Path:
    return DB_PATH.parent / "course" / f"{home().id}_days.csv"


def ready() -> bool:
    return path().is_file()


def status() -> dict:
    return {"station": home().id, **({"status": "ready", "detail": ""} if ready() else _state)}


def _prepare():
    if home().id == PRACTICE_STATION:
        path().parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(COURSE_DATA_DIR / "lga_days.csv", path())
        return
    total = LAST_YEAR - FIRST_YEAR + 1

    def progress(year):
        _state.update(status="downloading", detail=f"{year - FIRST_YEAR} of {total} years")

    build(home().iem_id, path(), on_year=progress)


async def prepare_loop():
    while not ready():
        try:
            await asyncio.to_thread(_prepare)
        except Exception as e:
            _state.update(status="failed", detail=str(e))
            print("station climate record failed:", e, flush=True)
            await asyncio.sleep(RETRY_SECONDS)
