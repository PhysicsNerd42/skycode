import os
from pathlib import Path

from .location import home

ROOT = Path(__file__).resolve().parents[2]

DB_PATH = Path(os.environ.get("SKYCODE_DB", ROOT / "data" / "skycode.db"))
LESSONS_DIR = Path(os.environ.get("SKYCODE_LESSONS", ROOT / "lessons"))
STATIC_DIR = Path(os.environ.get("SKYCODE_STATIC", ROOT / "frontend" / "dist"))
RUNNER_URL = os.environ.get("RUNNER_URL", "http://127.0.0.1:8100")
RUNNER_TOKEN = os.environ.get("RUNNER_TOKEN", "")
ADMIN_USER = os.environ.get("SKYCODE_ADMIN_USER", "").strip() or "admin"
TIMEZONE = os.environ.get("SKYCODE_TZ", "").strip() or home().tz
# Serves the practice weather API at /mock, for development without containers.
MOUNT_MOCK = os.environ.get("SKYCODE_MOUNT_MOCK", "0") == "1"
COURSE_DATA_DIR = Path(os.environ.get("SKYCODE_COURSE_DATA", ROOT / "sandbox" / "data"))
