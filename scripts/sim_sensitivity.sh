#!/usr/bin/env bash
# SIMULATION sensitivity to the silent-crew rate; writes results/sensitivity.csv and docs/simulation.md. Option: --workers.
set -euo pipefail
source "$(dirname "$0")/_env.sh"
exec "$PY" "$ROOT/simulator/experiment/sensitivity.py" "$@"
