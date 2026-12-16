# Create the venv, install backend and frontend deps, copy .env.example.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_env.ps1"
Set-Location $Root
if (-not (Test-Path $Py)) { python -m venv .venv }
if (-not (Test-Path $Py)) { throw "Could not create .venv: install Python 3.11 or newer first" }
& $Py -m pip install -q -r backend\requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Push-Location frontend; npm install --no-audit --no-fund; $code = $LASTEXITCODE; Pop-Location
if ($code -ne 0) { throw "npm install failed" }
Write-Host "Setup done. Next: scripts\seed.ps1 then scripts\dev.ps1"
