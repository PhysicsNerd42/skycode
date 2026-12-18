#!/usr/bin/env bash
# Run SkyCode without containers, for development: http://localhost:5173
#
# Code from lessons runs as a resource-limited process on this machine, which is not a security
# boundary. Don't expose this server to other people.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -f .env ]]; then set -a; source .env; set +a; fi

root=$PWD
python=${PYTHON:-$root/.venv/bin/python}
export PYTHONPATH="$root/backend:$root/mockapi" RUNNER_URL=http://127.0.0.1:8100 SANDBOX_MODE=local

trap 'kill $(jobs -p) 2>/dev/null' EXIT
"$python" -m uvicorn runner.main:app --app-dir runner --port 8100 --log-level warning &
"$python" -m uvicorn mockapi.main:app --port 8001 --log-level warning &
"$python" -m uvicorn app.main:app --port 8000 --reload --reload-dir backend --reload-dir lessons --reload-include '*.yaml' &
(cd frontend && npm run dev) &
wait -n
