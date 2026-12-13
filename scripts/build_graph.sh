#!/usr/bin/env bash
# Rebuild data/graph/bbsr_ctc.json.gz from OpenStreetMap (needs internet). The built graph is committed.
set -euo pipefail
source "$(dirname "$0")/_env.sh"
"$PY" -m pip install -q -r "$ROOT/scripts/requirements-graph.txt"
cd "$ROOT" && "$PY" scripts/build_graph.py
