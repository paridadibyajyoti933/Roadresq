#!/usr/bin/env bash
# Calibrated SIMULATION scenarios; writes results/scenarios.csv and docs/simulation.md. Option: --workers.
set -euo pipefail
source "$(dirname "$0")/_env.sh"
exec "$PY" "$ROOT/simulator/experiment/scenarios.py" "$@"
