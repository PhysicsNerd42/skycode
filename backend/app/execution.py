"""Sends code to the runner service and explains any error in plain English."""

import httpx

from .config import RUNNER_TOKEN, RUNNER_URL
from .errors import explain


async def run_code(code: str, tests: list | None = None, as_module: bool = False) -> dict:
    headers = {"X-Runner-Token": RUNNER_TOKEN} if RUNNER_TOKEN else {}
    job = {"code": code, "tests": tests or [], "as_module": as_module}
    try:
        async with httpx.AsyncClient(timeout=40) as client:
            response = await client.post(f"{RUNNER_URL}/run", json=job, headers=headers)
            response.raise_for_status()
            result = response.json()
    except (httpx.HTTPError, ValueError) as e:
        result = {"stdout": "", "images": [], "tests": [],
                  "error": {"type": "RunnerUnavailable", "message": str(e), "line": None}}
    result["error"] = explain(result.get("error"))
    for test in result.get("tests", []):
        if test.get("error"):
            test["error"] = explain(test["error"])
    return result
