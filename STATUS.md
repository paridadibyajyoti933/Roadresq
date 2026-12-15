# STATUS

Updated: 2026-12-15. Everything is a SIMULATED DEMO with SYNTHETIC DATA; nothing is dispatched.

| Milestone | State |
|-----------|-------|
| M1 Core engine | DONE: gate passed |
| M2 Live console | DONE: gate passed |
| M3 Routing and ranking | DONE: gate passed |
| M4 Closed loop | next |
| M5–M9 | not started |

## M1 Core engine: what works
- Models: incidents, incident_events, resources, resource_assignments, facilities, facility_referrals, tasks, escalations, notifications, users, metrics.
- Config loading from `config/*.yaml` (reference defaults, not official policy).
- Auth: signed-token login, roles operator/responder/hospital/admin, role check on every endpoint.
- Incidents API: create (idempotency key), list with filters, get, patch (reason required), verify, prioritise (human sets; rule-based suggestion shown), cancel, dedup review, close (closure guard lists missing steps), timeline.
- Public SOS: UNVERIFIED incident, idempotency key required, rate limited (5/min per IP).
- State machine as a transition table; illegal moves return 409 and change nothing.
- incident_events append-only (ORM guard + SQLite triggers).
- Duplicate detection flags, never merges.
- Seed: 13 synthetic resources, 8 facilities (names from public listings, capability SYNTHETIC), demo users.
- Gate: duplicate POST returns one record; illegal transition 409; timeline lists every change; tests green.

## M2 Live console: what works
- `GET /api/stream` SSE (incident.updated, task.updated, resource.updated; escalation.created arrives with M4). Keepalive every 15 s.
- React + Vite + TypeScript app (`frontend/`): login with role switcher, persistent SIMULATED banner and "Dial 112" footer, live-connection badge with last event delay.
- Dashboard: MapLibre map (OSM raster, attribution), incident list with priority, state, UNVERIFIED and duplicate flags, SLA countdown chip, live upsert from SSE.
- Incident page: details, rule-based suggestion (labelled aid only), verify and prioritise forms (reason required), cancel, missing-before-closure list, append-only timeline.
- Public SOS form: location (typed or browser geolocation), landmark, injured count; idempotent resubmit.
- Gate: incident created by curl / API appears in the dashboard list and map without refresh. Measured in Chrome: 83–97 ms from POST to row in list (3 runs). `scripts/sse_check.py`: 10–26 ms POST-to-SSE event.

## M3 Routing and ranking: what works
- `OsmGraphProvider`: one Dijkstra from the incident on the reversed graph gives the ETA of every unit; 60 s cache; snap distance reported; search time logged and stored as a metric. `HaversineFallbackProvider` ("rough estimate") is used when the graph file is missing or the incident is more than 3 km from a mapped road.
- Resources API: list with freshness, `PATCH /location` (late fixes ignored, future fixes refused), `PATCH /availability`. Crews can update only their own unit.
- `GET /incidents/{id}/candidates`: ranked units with "why", excluded units with "why not".
- `POST /incidents/{id}/assign`: a reason is required for any unit not ranked first and for every replacement. Busy, off-duty and non-ambulance units cannot be assigned at all. Writes events and a route record.
- `POST /routes/compute` and `/routes/matrix`. Every ETA carries provider, computed_at and "static road speeds, no live traffic".
- UI: comparison table, excluded list, override reason, route line, assigned-unit card, dashboard unit markers coloured by freshness. Freshness ages on screen even if live updates stop.
- Gate (checked in Chrome and in `tests/test_routing.py`, on a P1 incident created through the API at 20.36, 85.885): 6 ranked candidates, NHAI-AMB-04 flagged STALE, 108-AMB-03 excluded as off duty, each with a reason; assign and replace both wrote events.

## Simulated
- GPS: a background worker gives seeded units a new fix about every 15–20 s (`ok`), 200 s late (`stale`) or never (`none`). Units do not move yet (M6).
- All intake is synthetic; no real 112/ERSS, NHAI, 108, police or hospital connection.

## Stubbed or missing (planned in later milestones)
- Assigning records a decision only: no dispatch notification, no crew tasks or SLA timers yet (M4).
- The RESOURCE_UNAVAILABLE state is never entered automatically; with no eligible unit the UI says so and allows an override.
- Notifications, responder actions, escalation worker and panel (M4). Only the metrics and simulated GPS workers run today.
- Facilities/referrals/handover UI, intake adapters, dedup review UI (M5). The dedup review API exists.
- Scenario runner, demo script, `scripts/demo` and `scripts/experiment` (M6, M7).
- README is minimal until M9.

## Known issues
- Map tiles need internet.
- The route line joins mapped junctions (the graph file has no road geometry), so it cuts across bends. Distances and ETAs use true road lengths.
- ETAs exclude the gap between a point and its nearest mapped road; the gap is shown and scored.
- Frontend bundle is 1.3 MB (MapLibre); no code splitting yet.
- SSE token is passed in the URL and shows in the API access log (see docs/decisions.md #4).
- Rate limiter and SSE bus are in-process; run one API process only.

## Measured numbers (this prototype, local machine)
- POST incident API time: ~15 ms (curl). SSE delivery: 10–26 ms. POST to dashboard row: 83–97 ms.
- Route search, 13 targets, 36k-node graph (40 random origins): p50 161 ms, p95 192 ms uncached; about 2 ms cached. Graph load at startup: about 1 s.
