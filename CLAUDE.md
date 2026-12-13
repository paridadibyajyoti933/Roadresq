# RoadResQ 2.0: agent guide

- Scope, hard rules and milestones: `docs/brief.md` (source of truth). Progress: `STATUS.md`. Choices: `docs/decisions.md`.
- Work milestone by milestone (brief section 18). A milestone is done only when its gate passes, tests are green and STATUS.md is updated. Commit after each milestone.
- Never break brief section 2: everything external is a labelled SIMULATED adapter; no real dispatch; no AI triage; stale GPS never shown as live; no traffic claims.

## Run
- Backend: `.venv/Scripts/python.exe -m uvicorn app.main:app --port 8000` from `backend/`. Tests: `python -m pytest -q` from `backend/`.
- Frontend: `npm run dev` from `frontend/` (Vite proxies `/api` to 127.0.0.1:8000). Build/typecheck: `npm run build`.
- Seed: `python -m app.seed --reset` from `backend/`. Scripts for all of these: `scripts/*.ps1|*.sh`.
- SSE gate check: `python scripts/sse_check.py` (API must be running).

## Conventions
- State changes go through `services/state_machine.transition`; every change writes an event via `services/events.record` (append-only, DB triggers enforce it).
- SSE messages are queued with `services/bus.enqueue` and sent only after commit.
- Config is YAML in `config/`, loaded by `app.config.policy(name)`: reference defaults, not official policy.
- On Windows use `127.0.0.1`, not `localhost`, from Python clients: `localhost` tries IPv6 first and adds ~2 s.
