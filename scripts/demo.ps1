# Play the SIMULATED demo story on a fresh demo database. Options: see scripts/demo.py --help.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_env.ps1"
& $Py "$PSScriptRoot\demo.py" @args
exit $LASTEXITCODE
