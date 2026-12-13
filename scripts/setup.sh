#!/usr/bin/env bash
# Create the venv, install backend and frontend deps, copy .env.example.
set -euo pipefail
source "$(dirname "$0")/_env.sh"
cd "$ROOT"
[ -d .venv ] || python3 -m venv .venv || python -m venv .venv
source "$(dirname "$0")/_env.sh"
"$PY" -m pip install -q -r backend/requirements.txt
[ -f .env ] || cp .env.example .env
(cd frontend && npm install --no-audit --no-fund)
echo "Setup done. Next: scripts/seed.sh then scripts/dev.sh"
