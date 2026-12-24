# SIMULATION sensitivity to the silent-crew rate; writes results/sensitivity.csv and docs/simulation_sensitivity.md. Option: --workers.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_env.ps1"
& $Py "$Root\simulator\experiment\sensitivity.py" @args
exit $LASTEXITCODE
