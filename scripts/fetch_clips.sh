#!/usr/bin/env bash
# Download the open-licence demo camera clips (needs internet). Credits: data/cameras/LICENSES.md.
set -euo pipefail
source "$(dirname "$0")/_env.sh"
"$PY" "$ROOT/scripts/fetch_clips.py"
