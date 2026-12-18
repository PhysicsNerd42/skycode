import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "mockapi")]
os.environ["SKYCODE_DB"] = str(Path(tempfile.mkdtemp(prefix="skycode-test-")) / "skycode.db")
for name in ("SKYCODE_ZIP", "SKYCODE_STATION", "SKYCODE_TZ", "SKYCODE_ADMIN_USER"):
    os.environ.pop(name, None)

import pytest  # noqa: E402
from app import admin, auth, lessons, main, sky  # noqa: E402
from app.config import DB_PATH  # noqa: E402
from app.db import init_db  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

PASSWORD = "correct horse battery"


async def fake_run(code, tests=None, as_module=False):
    """Stands in for the sandbox: code passes its tests if it contains the word 'good'."""
    return {"stdout": "", "images": [], "error": None,
            "tests": [{"name": t.get("name", ""), "passed": "good" in code, "message": "not good"} for t in tests or []]}


async def no_sky():
    return None


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    DB_PATH.unlink(missing_ok=True)
    init_db()
    auth._failures.clear()
    lessons.load_curriculum.cache_clear()
    monkeypatch.setattr(main, "run_code", fake_run)
    monkeypatch.setattr(admin, "run_code", fake_run)
    monkeypatch.setattr(sky, "current", no_sky)


@pytest.fixture
def new_client():
    return lambda: TestClient(main.app)


@pytest.fixture
def client(new_client):
    return new_client()


@pytest.fixture
def admin_client(new_client):
    c = new_client()
    response = c.post("/api/auth/setup", json={"code": auth.setup_code, "password": PASSWORD})
    assert response.status_code == 200
    return c


@pytest.fixture
def learner(new_client):
    def create(name="Ada", pin=None):
        body = {"name": name, "avatar": "🌀", "color": "#4f8cff", "pin": pin}
        return new_client().post("/api/profiles", json=body).json()["id"]

    return create
