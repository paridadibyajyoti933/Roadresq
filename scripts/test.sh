#!/usr/bin/env bash
# Backend tests, then frontend type check and build.
set -euo pipefail
source "$(dirname "$0")/_env.sh"
(cd "$ROOT/backend" && "$PY" -m pytest -q)
(cd "$ROOT/frontend" && npm run build)
