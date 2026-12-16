#!/usr/bin/env bash
# Run the SIMULATION experiment; writes CSV files and charts to simulator/results. Options: --seed, --incidents, --out.
set -euo pipefail
source "$(dirname "$0")/_env.sh"
exec "$PY" "$ROOT/simulator/experiment/run.py" "$@"
