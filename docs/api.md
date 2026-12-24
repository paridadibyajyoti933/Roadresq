# API overview

Contract for partner systems with examples and error codes: [integration.md](integration.md). Full, always current reference with all fields: <http://127.0.0.1:8000/docs> while the API runs. All paths start with `/api`.

- **Login:** `POST /auth/login` returns a token. Send it as `Authorization: Bearer <token>`. Only `GET /stream` takes a one-time `?ticket=` from `POST /stream/ticket` instead.
- **Roles:** shown below. `admin` may do everything. "any" means any signed-in user.
- **Errors:** `{"error": {"code", "message", "details"}}`. 409 means the step is not possible now; `details.missing` lists missing steps.
- **Times:** UTC, ISO 8601.

| Endpoint | Role | Purpose |
|---|---|---|
| `POST /public/sos` | public | Report a crash; creates an UNVERIFIED incident (rate limited) |
| `POST /incidents` | operator, responder | Create; the same `idempotency_key` returns the same record |
| `GET /incidents`, `GET /incidents/{id}`, `GET /incidents/{id}/timeline` | any | Read |
| `PATCH /incidents/{id}` | operator | Correct fields, reason required |
| `POST /incidents/{id}/verify`, `/prioritise`, `/cancel`, `/dedup` | operator | Decisions, reason required |
| `POST /incidents/{id}/patients` | operator | Linked case for another patient |
| `GET /incidents/{id}/candidates` | operator | Ranked units with "why", excluded ones with "why not" |
| `POST /incidents/{id}/assign` | operator | Assign or replace a unit |
| `GET /incidents/{id}/facility-options`, `POST /incidents/{id}/referrals` | operator | Compare and contact a facility |
| `POST /incidents/{id}/handover` | hospital | Confirm that the patient was received |
| `POST /incidents/{id}/close` | operator | Close; refused with the list of missing steps |
| `GET /assignments` | responder | Active assignments of the own unit |
| `POST /assignments/{id}/acknowledge`, `/depart`, `/arrive`, `/transfer`, `/reject` | responder | Crew steps. Optional `key` and `occurred_at` make a replay safe |
| `POST /assignments/{id}/reroute` | responder | Accept or decline a reroute suggestion |
| `GET /referrals` | hospital | Referrals to the own facility |
| `POST /referrals/{id}/response`, `/team-ready` | hospital | Accept or reject; team ready |
| `POST /referrals/{id}/mist` | responder | Submit the MIST card |
| `GET /incidents/{id}/tasks`, `GET /escalations` | any | Checklist and escalations |
| `POST /tasks/{id}/complete`, `/escalate` | owner of the task, operator | Finish or escalate a task |
| `GET /resources`, `GET /facilities` | any | Units with GPS freshness, sample facilities |
| `PATCH /resources/{id}/location`, `/availability` | operator, responder | GPS fix, availability |
| `POST /routes/compute`, `/routes/matrix` | any | Road ETA, static speeds |
| `POST /adapters/sensor-msd`, `/ais140`, `/sim112` | operator | SIMULATED intake |
| `GET /analytics/lifecycle`, `/analytics/sla`, `/analytics/waterfall/{id}`, `GET /metrics/latency` | operator | Measurements |
| `GET /analytics/shift`, `GET /analytics/shift/export?format=csv` or `pdf` | operator | Shift report for `from` and `to` (UTC) |
| `GET /admin/record.csv` | admin | Export of the record for `incident_id`, or `from` and `to`; logged |
| `PATCH /admin/playback` | admin | Speed of simulated units, 1 = real time |
| `POST /metrics/event-delay` | any | Delay measured by the browser |
| `GET /stream` | any | Live events: `incident.updated`, `resource.updated`, `task.updated`, `escalation.created` |
| `GET /health`, `GET /auth/demo-users` | public | State, demo accounts |
| `GET /auth/me` | any | Own account |
