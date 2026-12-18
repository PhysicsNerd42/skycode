"""SkyCode runner: the only service allowed to start sandboxes.

POST /run  {"code": str, "tests": [..]}  ->  harness result JSON

SANDBOX_MODE:
  container  one throwaway container per run, through the docker or podman CLI
  local      a resource-limited process on this machine, for development only (not a security boundary)
"""

import asyncio
import hmac
import json
import os
import resource
import sys
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

MARKER = "<<<SKYCODE_RESULT>>>"
HERE = Path(__file__).resolve().parent

MODE = os.environ.get("SANDBOX_MODE", "local")
ENGINE = os.environ.get("SANDBOX_ENGINE", "docker")  # or podman
IMAGE = os.environ.get("SANDBOX_IMAGE", "skycode-sandbox:latest")
NETWORK = os.environ.get("SANDBOX_NETWORK", "")
RUNTIME = os.environ.get("SANDBOX_RUNTIME", "")  # runsc for gVisor
PROXY = os.environ.get("SANDBOX_PROXY", "")
ADD_HOSTS = [h for h in os.environ.get("SANDBOX_ADD_HOSTS", "").split(",") if h]
TIMEOUT = float(os.environ.get("SANDBOX_TIMEOUT", "10"))
MEMORY = os.environ.get("SANDBOX_MEMORY", "512m")
CPUS = os.environ.get("SANDBOX_CPUS", "1")
PIDS = os.environ.get("SANDBOX_PIDS", "64")
MAX_CONCURRENT = int(os.environ.get("SANDBOX_MAX_CONCURRENT", "4"))
TOKEN = os.environ.get("RUNNER_TOKEN", "")
HARNESS = Path(os.environ.get("SANDBOX_HARNESS", HERE.parent.parent / "sandbox" / "harness.py"))
LOCAL_PYTHON = os.environ.get("SANDBOX_PYTHON", sys.executable)
MOCK_HOST = os.environ.get("SKYCODE_MOCKAPI_HOST", "127.0.0.1")
DATA_DIR = os.environ.get("SANDBOX_DATA_DIR", str(HERE.parent.parent / "sandbox" / "data"))

app = FastAPI(title="SkyCode runner")
_slots = asyncio.Semaphore(MAX_CONCURRENT)


class Test(BaseModel):
    name: str = ""
    check: str
    fail: str | None = None


class Job(BaseModel):
    code: str = Field(max_length=50_000)
    tests: list[Test] = []
    as_module: bool = False


def container_cmd(name: str) -> list[str]:
    cmd = [
        ENGINE, "run", "--rm", "-i", "--pull", "never",
        "--name", name,
        "--read-only",
        "--tmpfs", "/tmp:rw,size=64m,mode=1777",
        "--user", "65534:65534",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--memory", MEMORY, "--memory-swap", MEMORY,
        "--cpus", CPUS,
        "--pids-limit", PIDS,
        "--workdir", "/tmp",
        "--log-driver", "none",
        "--env", f"SKYCODE_TIMEOUT={TIMEOUT}",
    ]
    if RUNTIME:
        cmd += ["--runtime", RUNTIME]
    if NETWORK:
        cmd += ["--network", NETWORK]
    for host in ADD_HOSTS:
        cmd += ["--add-host", host]
    if PROXY:
        for var in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            cmd += ["--env", f"{var}={PROXY}"]
        cmd += ["--env", "NO_PROXY=mockapi", "--env", "no_proxy=mockapi"]
    cmd += [IMAGE, "python", "-I", "/opt/skycode/harness.py"]
    return cmd


def _limit_local():
    """preexec_fn for local mode: cap CPU seconds, memory, and file sizes."""
    resource.setrlimit(resource.RLIMIT_CPU, (int(TIMEOUT) + 2, int(TIMEOUT) + 3))
    two_gb = 2 * 1024**3
    resource.setrlimit(resource.RLIMIT_AS, (two_gb, two_gb))
    resource.setrlimit(resource.RLIMIT_FSIZE, (10 * 1024**2, 10 * 1024**2))
    os.setsid()


async def execute(job: Job) -> dict:
    payload = job.model_dump_json().encode()
    name = f"skycode-run-{uuid.uuid4().hex[:12]}"
    workdir = None
    if MODE == "container":
        proc = await asyncio.create_subprocess_exec(
            *container_cmd(name),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        timeout = TIMEOUT + 6  # The harness normally stops itself first.
    else:
        workdir = tempfile.mkdtemp(prefix="skycode-")
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": workdir,
            "MPLBACKEND": "Agg",
            "MPLCONFIGDIR": str(Path(tempfile.gettempdir()) / "skycode-mpl"),
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "SKYCODE_MOCKAPI_HOST": MOCK_HOST,
            "SKYCODE_TIMEOUT": str(TIMEOUT),
            "SKYCODE_DATA_DIR": DATA_DIR,
        }
        proc = await asyncio.create_subprocess_exec(
            LOCAL_PYTHON, "-I", str(HARNESS),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=workdir,
            env=env,
            preexec_fn=_limit_local,
        )
        timeout = TIMEOUT + 2  # The harness normally stops itself first.

    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(payload), timeout=timeout)
    except asyncio.TimeoutError:
        await _kill(proc, name)
        return _timeout_result()
    finally:
        if workdir:
            _rmtree(workdir)

    text = stdout.decode("utf-8", "replace")
    idx = text.rfind(MARKER)
    if idx == -1:
        # The process died without reporting: killed for memory, CPU, etc.
        if proc.returncode in (-9, 137, -24, 152):
            return _killed_result(proc.returncode)
        return {
            "stdout": text[-4000:],
            "error": {
                "type": "SandboxError",
                "message": stderr.decode("utf-8", "replace")[-2000:] or f"exit code {proc.returncode}",
                "line": None,
            },
            "images": [],
            "tests": [],
        }
    return json.loads(text[idx + len(MARKER):].strip().splitlines()[0])


async def _kill(proc, name):
    if MODE == "container":
        killer = await asyncio.create_subprocess_exec(
            ENGINE, "kill", name,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
        )
        await killer.wait()
    try:
        if MODE == "container":
            proc.kill()
        else:
            os.killpg(proc.pid, 9)
    except ProcessLookupError:
        pass
    await proc.wait()


def _rmtree(path):
    import shutil

    shutil.rmtree(path, ignore_errors=True)


def _timeout_result():
    return {
        "stdout": "",
        "error": {
            "type": "Timeout",
            "message": f"Your code ran longer than {int(TIMEOUT)} seconds and was stopped.",
            "line": None,
        },
        "images": [],
        "tests": [],
    }


def _killed_result(code):
    return {
        "stdout": "",
        "error": {
            "type": "ResourceLimit",
            "message": "Your code used too much memory or CPU and was stopped.",
            "line": None,
        },
        "images": [],
        "tests": [],
    }


@app.get("/health")
async def health():
    return {"ok": True, "mode": MODE, "engine": ENGINE if MODE == "container" else "subprocess"}


@app.post("/run")
async def run(job: Job, x_runner_token: str | None = Header(default=None)):
    if TOKEN and not hmac.compare_digest((x_runner_token or "").encode(), TOKEN.encode()):
        raise HTTPException(status_code=401, detail="bad runner token")
    async with _slots:
        return await execute(job)
