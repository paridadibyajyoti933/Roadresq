#!/usr/bin/env bash
# Reset the database and load synthetic demo data.
set -euo pipefail
source "$(dirname "$0")/_env.sh"
cd "$ROOT/backend" && "$PY" -m app.seed --reset
