# Create the venv, install backend and frontend deps, copy .env.example.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_env.ps1"
Set-Location $Root
if (-not (Test-Path .venv)) { python -m venv .venv }
& $Py -m pip install -q -r backend\requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Push-Location frontend; npm install --no-audit --no-fund; Pop-Location
Write-Host "Setup done. Next: scripts\seed.ps1 then scripts\dev.ps1"
