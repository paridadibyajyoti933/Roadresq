# Backend tests, then frontend type check and build.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_env.ps1"
Push-Location "$Root\backend"; & $Py -m pytest -q; $code = $LASTEXITCODE; Pop-Location
if ($code -ne 0) { exit $code }
Push-Location "$Root\frontend"; npm run build; $code = $LASTEXITCODE; Pop-Location
exit $code
