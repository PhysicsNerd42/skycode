#!/usr/bin/env python3
"""Check every lesson: the file is well formed, examples run, solutions pass, and starters don't.

    python scripts/validate_lessons.py                     all lessons
    python scripts/validate_lessons.py u2-l3 u4-l1         only these
    python scripts/validate_lessons.py --engine podman     inside the real sandbox image
    SKYCODE_ZIP=80202 python scripts/validate_lessons.py   as another location
"""

import argparse
import asyncio
import json
import os
import socket
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.lessons import build_curriculum, original_source  # noqa: E402
from app.location import home  # noqa: E402
from app.validate import check_code, check_structure  # noqa: E402

MARKER = "<<<SKYCODE_RESULT>>>"
JOBS = min(8, os.cpu_count() or 2)
TIMEOUT = 90
IMAGE = os.environ.get("SANDBOX_IMAGE", "skycode-sandbox:latest")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def command(engine: str | None) -> list[str]:
    if not engine:
        return [sys.executable, "-I", str(ROOT / "sandbox" / "harness.py")]
    return [engine, "run", "--rm", "-i", "--network", "host", "--read-only", "--tmpfs", "/tmp:rw,size=64m,mode=1777",
            "--user", "65534:65534", "--workdir", "/tmp", "--memory", "512m", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "-e", "SKYCODE_TIMEOUT=30",
            "-e", "SKYCODE_MOCKAPI_HOST=127.0.0.1", IMAGE,
            "python", "-I", "/opt/skycode/harness.py"]


def make_runner(engine: str | None, port: int):
    slots = asyncio.Semaphore(JOBS)

    async def run(code, tests, as_module):
        job = json.dumps({"code": code, "tests": tests, "as_module": as_module})
        job = job.replace("mockapi:8001", f"mockapi:{port}")
        async with slots:
            with tempfile.TemporaryDirectory(prefix="skycode-validate-") as work:
                env = dict(os.environ) if engine else {
                    "PATH": "/usr/bin:/bin", "HOME": work, "MPLBACKEND": "Agg", "OPENBLAS_NUM_THREADS": "1",
                    "SKYCODE_MOCKAPI_HOST": "127.0.0.1", "SKYCODE_TIMEOUT": "30",
                    "SKYCODE_DATA_DIR": str(ROOT / "sandbox" / "data"),
                }
                process = await asyncio.create_subprocess_exec(
                    *command(engine), cwd=work, env=env, stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                out, err = await asyncio.wait_for(process.communicate(job.encode()), TIMEOUT)
        text = out.decode()
        if MARKER not in text:
            return {"error": {"type": "HarnessError", "message": err.decode()[-500:]}, "tests": []}
        return json.loads(text[text.rfind(MARKER) + len(MARKER):])

    return run


async def start_mockapi(port: int):
    env = {**os.environ, "PYTHONPATH": f"{ROOT / 'backend'}:{ROOT / 'mockapi'}"}
    process = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "uvicorn", "mockapi.main:app", "--port", str(port), "--log-level", "warning", env=env)
    while process.returncode is None:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return process
        await asyncio.sleep(0.1)
    sys.exit("The practice API didn't start.")


async def check(lid: str, unit_id: str, run) -> list[str]:
    lesson, problems = check_structure(original_source(unit_id, lid), lid, unit_id)
    return problems if problems else await check_code(lesson, run)


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lessons", nargs="*")
    parser.add_argument("--engine", choices=["docker", "podman"])
    args = parser.parse_args()

    units = build_curriculum({})["units"]
    chosen = [(lid, u["id"]) for u in units for lid in u["lessons"] if not args.lessons or lid in args.lessons]
    port = free_port()
    mock = await start_mockapi(port)
    try:
        run = make_runner(args.engine, port)
        results = await asyncio.gather(*(check(lid, unit, run) for lid, unit in chosen))
    finally:
        mock.terminate()
        await mock.wait()
    failed = [(lid, p) for (lid, _), problems in zip(chosen, results) for p in problems]
    for lid, problem in failed:
        print(f"{lid}: {problem}")
    print(f"{home().id}: {len(chosen)} lessons, {len(failed)} problem(s)")
    sys.exit(bool(failed))


if __name__ == "__main__":
    asyncio.run(main())
