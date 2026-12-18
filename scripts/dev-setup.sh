#!/usr/bin/env bash
# Set up a development environment: a Python virtual environment and the frontend packages.
set -euo pipefail
cd "$(dirname "$0")/.."

python=${PYTHON:-}
if [[ -z "$python" ]]; then
  for candidate in python3.12 python3.11 python3.13; do
    if command -v "$candidate" >/dev/null; then python=$candidate; break; fi
  done
fi
[[ -n "$python" ]] || { echo "Python 3.11, 3.12 or 3.13 is required."; exit 1; }
command -v npm >/dev/null || { echo "Node.js 22 or newer is required."; exit 1; }

[[ -d .venv ]] || "$python" -m venv .venv
.venv/bin/pip install -q -r requirements-dev.txt
(cd frontend && npm ci --no-audit --no-fund)
echo "Ready. Start everything with scripts/dev.sh"
