# Shared by the .ps1 scripts: repo root and venv python.
$Root = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $Root ".venv\Scripts\python.exe"
