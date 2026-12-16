# Run the SIMULATION experiment; writes CSV files and charts to simulator/results. Options: --seed, --incidents, --out.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_env.ps1"
& $Py "$Root\simulator\experiment\run.py" @args
exit $LASTEXITCODE
