# Start the API (http://127.0.0.1:8000, docs at /docs) and the web app (http://localhost:5173).
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_env.ps1"
$api = Start-Process -FilePath $Py -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000","--reload" -WorkingDirectory "$Root\backend" -PassThru -NoNewWindow
try { Push-Location "$Root\frontend"; npm run dev } finally { Pop-Location; Stop-Process -Id $api.Id -ErrorAction SilentlyContinue }
