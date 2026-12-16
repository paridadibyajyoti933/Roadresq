# RoadResQ 2.0 (SIMULATED DEMO)

Road-accident emergency **coordination** prototype for the Road Safety Innovation Challenge 2027 (PanIIT Odisha), Theme 3.
All data is synthetic and every external system is simulated. **This app never dispatches real services. In a real emergency dial 112.**

Full README arrives in milestone M9. Progress: [STATUS.md](STATUS.md). Scope: [docs/brief.md](docs/brief.md).

## Quick start
```
scripts/setup.ps1   # or scripts/setup.sh: venv, Python and npm packages, .env
scripts/seed.ps1    # synthetic demo data
scripts/dev.ps1     # API http://127.0.0.1:8000 (docs at /docs), web http://localhost:5173
scripts/test.ps1    # backend tests + frontend build
scripts/demo.ps1    # SIMULATED demo story on its own fresh database; stop scripts/dev first
```
Demo accounts: `operator1`, `admin1`, `responder1`, `hospital1` (plus per-unit and per-facility accounts), password `demo1234` (DEMO_PASSWORD).

Map data © OpenStreetMap contributors (ODbL 1.0).
