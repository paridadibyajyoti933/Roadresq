# Rebuild data/graph/bbsr_ctc.json.gz from OpenStreetMap (needs internet). The built graph is committed.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_env.ps1"
& $Py -m pip install -q -r "$Root\scripts\requirements-graph.txt"
Push-Location $Root; & $Py scripts\build_graph.py; Pop-Location
