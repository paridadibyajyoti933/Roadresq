# Calibrated SIMULATION scenarios; writes results/scenarios.csv and docs/simulation.md. Option: --workers.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_env.ps1"
& $Py "$Root\simulator\experiment\scenarios.py" @args
exit $LASTEXITCODE
