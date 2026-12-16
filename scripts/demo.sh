#!/usr/bin/env bash
# Play the SIMULATED demo story on a fresh demo database. Options: see scripts/demo.py --help.
set -euo pipefail
source "$(dirname "$0")/_env.sh"
exec "$PY" "$ROOT/scripts/demo.py" "$@"
