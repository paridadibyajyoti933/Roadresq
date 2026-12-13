# Reset the database and load synthetic demo data.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_env.ps1"
Push-Location "$Root\backend"; & $Py -m app.seed --reset; Pop-Location
