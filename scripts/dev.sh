#!/usr/bin/env bash
# Start the API (http://127.0.0.1:8000, docs at /docs) and the web app (http://localhost:5173).
set -euo pipefail
source "$(dirname "$0")/_env.sh"
(cd "$ROOT/backend" && "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload) &
API=$!
trap 'kill $API 2>/dev/null' EXIT
cd "$ROOT/frontend" && npm run dev
