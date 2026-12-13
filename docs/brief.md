# ROADRESQ 2.0 — FINAL BUILD BRIEF (source of truth for scope and milestones)

## 0. HOW YOU MUST WORK
- Goal: a FINISHED, WORKING, demo-ready platform. Not a skeleton, not a mock. Every feature listed as P0 must work end to end through the real API and UI.
- First, reply with a short plan (milestones, risks, assumptions). Then build autonomously, milestone by milestone (section 18). Do not ask me questions unless something blocks you completely; choose the simplest option that obeys section 2 and record it in docs/decisions.md.
- A milestone is DONE only when its gate passes: tests green, the feature runs through the UI or the scenario runner, and STATUS.md is updated (what works, what is stubbed, what is missing). Do not start the next milestone with a failing gate.
- Commit after every milestone with a clear message. Never leave the app in a broken state.
- Never fake results. If something is simulated, say so in the UI, code comments, README and STATUS.md.
- Priorities: P0 = must work; P1 = build if P0 is complete; P2 = only if everything else is done. If time runs short, drop P2 then P1, never P0.

## 1. WHAT WE ARE BUILDING
RoadResQ 2.0: a road-accident emergency COORDINATION platform for the Road Safety Innovation Challenge 2027 (PanIIT Odisha), Theme 3 "Emergency Care that Saves Crash Victims". It manages one incident from report to verified handover: intake, verification, prioritisation, ambulance ranking, assignment, acknowledgement, tracking, hospital coordination, handover, closure, with owners, timers, escalations and a full timeline.
Positioning: a coordination and SLA-verification layer on top of existing systems (112/ERSS, highway ambulances, 108, hospitals). It does not replace them.
One-line pitch: "RoadResQ does not stop at sending an SOS. It coordinates what happens next: who responds, whether they acknowledge, where they are, which facility can receive the patient, and whether the handover is complete."

## 2. HARD RULES (never break)
1. No claim of any real integration (ERSS/112, NHAI, 108, police, hospitals). Every external system is a clearly labelled SIMULATED adapter. Show a persistent "SIMULATED DEMO / SYNTHETIC DATA" banner in the UI and a footer "Demo only. Dial 112 in a real emergency."
2. The app never dispatches real services.
3. No diagnosis, no AI triage, no first-aid instructions. Priority is a transparent rule-based aid with a stated reason; a human confirms or overrides.
4. "Sent" is never "done": keep separate states for dispatch sent vs acknowledged, hospital notified vs accepted vs team ready, arrived vs handover confirmed.
5. Never show stale GPS as live: always show last-fix time and freshness (FRESH / DELAYED / STALE / UNAVAILABLE).
6. No invented live hospital bed data. Facility data is sample data with source and last_verified_at, labelled simulated.
7. No traffic claims. Every ETA shows provider, computed_at, and "static road speeds, no live traffic".
8. No survival-improvement or crash-detection-accuracy claims. Report only measured prototype metrics; label simulation results as simulation.
9. No secrets or real personal data in git; provide .env.example.
10. Escalation never marks the original task complete. Closure is blocked until required steps are done or a justified exception is recorded.

## 3. TECH STACK (fixed; no Docker required)
- Backend: Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2, SQLite in WAL mode via a single DATABASE_URL setting (PostgreSQL can be swapped in later), pytest.
- Realtime: Server-Sent Events. Background work: asyncio tasks started at app startup. No Redis, no Celery.
- Frontend: React + Vite + TypeScript, MapLibre GL JS (OpenStreetMap raster tiles, attribution shown), plain CSS with a small tokens file. No heavy UI kit.
- Routing: provider interface with two implementations:
  a) OsmGraphProvider: loads a saved OpenStreetMap road graph (committed under data/graph/) for the Bhubaneswar–Cuttack area, built by scripts/build_graph.py using OSMnx. Edge travel time = length / speed; speed from OSM maxspeed tag or per-road-class defaults in config/speeds.yaml. Use ONE single-source shortest-path search from the incident node on the reversed graph to get ETAs to all ambulances and facilities at once (matrix equivalent). Snap points to nearest node and report snap distance. Short TTL cache. Log search time per call.
  b) HaversineFallbackProvider: straight-line distance x road factor, labelled "rough estimate".
  The app must run fully offline once the graph file exists. If the graph download fails, build everything on the fallback first and keep the provider interface so the graph can be added after.
- Simulation: SimPy for batch experiments; a separate scenario runner plays simulated actors through the real HTTP API.
- Scripts (both .ps1 and .sh): setup, dev (starts API + web), seed, demo, test, experiment, build_graph.

## 4. REPO STRUCTURE
roadresq/
  CLAUDE.md, README.md, STATUS.md, .env.example
  backend/app/{main.py, config.py, db.py, models/, schemas/, api/, services/, workers/, adapters/, auth/}
  backend/tests/
  config/{sla.yaml, freshness.yaml, scoring.yaml, checklists.yaml, speeds.yaml, roles.yaml}
  data/{graph/, seed_resources.json, seed_facilities.json, scenarios/*.json, DATA_NOTES.md}
  frontend/src/{pages/, components/, api/, state/, styles/}
  simulator/{scenario_runner/, experiment/, results/}
  scripts/
  docs/{architecture.md, api.md, limitations.md, decisions.md, metrics_method.md, demo_script.md}

## 5. DOMAIN MODEL
Tables: incidents, incident_events (APPEND-ONLY), resources, resource_assignments, facilities, facility_referrals, tasks, escalations, notifications, route_records, users, metrics.
- incident_events: every state change, edit, override, acknowledgement and escalation writes an event (actor, role, time, previous/new values, source). The timeline is the truth; incident.workflow_state is a cached summary.
- incidents: id, idempotency_key (unique), received_at, source_type (CITIZEN_SOS | OPERATOR | SENSOR_MSD | AIS140_SOS | SIM_112 | RESPONDER), lat, lon, location_text, highway_ref (optional, e.g. "NH-16 km 342"), location_confidence, reported_injured_count, patients_count, description, verification_status, priority, priority_reason, workflow_state, dup_of_id, is_synthetic.
- resources: type (NHAI_AMBULANCE | 108_AMBULANCE | PRIVATE_AMBULANCE | PATROL | CRANE), agency, capability_tags (BLS | ALS | TRAUMA_KIT), availability, last_lat, last_lon, last_fix_at, freshness (computed), is_synthetic.
- facilities: name, lat, lon, capability_tags (TRAUMA_CENTRE | NEURO | BLOOD_BANK | ICU), scheme_designated (bool, for the cashless road-accident scheme), contact_ref, source, last_verified_at, is_synthetic.
- facility_referrals: contacted_at, response_at, status (PENDING | ACCEPTED | REJECTED), reason, team_ready_at, selected, handover_at, handover_confirmed_by, mist_card (Mechanism, Injuries, Signs, Treatment as free text).
- tasks: incident_id, owner_role, title, priority, status (PENDING | IN_PROGRESS | DONE | BLOCKED | NOT_APPLICABLE), due_at, completed_at, completion_evidence, escalation_level, sla_key.
- notifications: channel, message_type, created_at, sent_at, delivered_at, acknowledged_at, retry_count, delivery_status.
Roles: operator, responder, hospital, admin. Seeded demo users; signed-token login; every endpoint enforces role. Public SOS form creates an UNVERIFIED incident (idempotency key required, rate limited).

## 6. WORKFLOW STATE MACHINE (P0)
RECEIVED > VERIFYING > VERIFIED > PRIORITISED > RESOURCE_SEARCH > RESOURCE_ASSIGNED > DISPATCHED > ACKNOWLEDGED > EN_ROUTE > ON_SCENE > PATIENT_TRANSFER > HANDOVER > CLOSED.
Side states: CANCELLED, REJECTED, RESOURCE_UNAVAILABLE, REASSIGNMENT_REQUIRED, ESCALATED, TRACKING_STALE, HOSPITAL_REJECTED.
Implement as a transition table (allowed moves, required role, guard). Illegal moves return 409 and change nothing.
CLOSED requires: disposition recorded, resource released, handover confirmed (or operator-recorded justified exception), all required tasks DONE or NOT_APPLICABLE, operator confirmation. Otherwise the API and UI list exactly what is missing.

## 7. CONFIG DEFAULTS (all editable; label as "reference defaults, not official policy")
- sla.yaml (reference: NHAI highway ambulance service levels reported Aug 2026; verify before the pitch): alert accepted 60 s; ambulance moving 120 s; arrival 600 s for incidents within 10 km, scaled proportionally beyond; delivered to hospital 3600 s from alert acceptance. Each entry: key, seconds, source_note, owner_role, escalation_target_role, max_level. Also keep ERSS 2.0 reporting stages (call taker 5 min, dispatcher 5 min, vehicle 50 min caps) for an analytics view.
- freshness.yaml (demo defaults): FRESH < 30 s; DELAYED 30–120 s; STALE 120–300 s; UNAVAILABLE > 300 s or no fix.
- scoring.yaml: weights w1 ETA, w2 capability mismatch, w3 availability penalty, w4 location uncertainty; optional w5 coverage penalty (default 0).
- checklists.yaml: tasks per role, including "inform police within 24 h" for the cashless-treatment scheme.

## 8. ALLOCATION PIPELINE (P0)
1) drop unavailable; 2) drop missing capability; 3) drop UNAVAILABLE freshness, penalise STALE; 4) road ETA from the routing provider (single-source search); 5) score = w1*ETA + w2*capability + w3*availability + w4*uncertainty; 6) return ranked candidates, each with a plain-language "why", plus an excluded list with "why not"; 7) operator assigns or overrides with a recorded reason. Reassignment writes events.
Baselines for experiments: (A) closest idle by straight line; (B) closest idle by road ETA.
P2: coverage-aware penalty (do not strip an area of its last idle ambulance).

## 9. DESTINATION AND HANDOVER (P0)
Facility options show road ETA, capability match, scheme_designated, source, last_verified_at, side by side with the trade-off; never auto-select. Referral flow: contact > accepted/rejected(reason) > fallback facility. Responder submits a MIST card; hospital must press "Acknowledge, team ready" (separate from "Accepted"). Handover confirmation closes the loop.

## 10. INTAKE ADAPTERS AND DEDUP
All synthetic, one adapter interface, all create UNVERIFIED incidents with idempotency keys:
- SENSOR_MSD: payload modelled on an eCall-style Minimum Set of Data (timestamp, lat, lon, direction, vehicle type, occupants, trigger type).
- AIS140_SOS: device id, lat, lon, timestamp, emergency flag.
- SIM_112: push-based JSON event (push, not pull, matching ERSS 2.0 guidance).
Duplicate detection (P0): active incidents within a configurable radius and time window plus text similarity; FLAG for operator review, never auto-merge, keep both source reports.

## 11. REALTIME AND RELIABILITY
- Persist the incident first, then do routing/notifications asynchronously.
- /api/stream SSE: incident.updated, resource.updated, task.updated, escalation.created.
- Simulated notification adapter with delay, loss and retry with backoff.
- Escalation worker (asyncio, every 5 s, injectable clock): finds overdue steps, creates escalation + event, notifies target role, never completes the task.
- Responder app (PWA, P1): offline queue in IndexedDB, idempotent replay.
- Measure and store: API latency, incident persistence, matching time, routing time, notification dispatch, event-to-dashboard delay. Expose /api/metrics/latency.

## 12. API (REST under /api, role-checked, OpenAPI at /docs)
Incidents: POST, GET list (filters), GET {id}, PATCH {id}, POST {id}/verify, /prioritise, /cancel, GET {id}/timeline, GET {id}/candidates, POST {id}/assign, GET {id}/facility-options, POST {id}/referrals, POST {id}/handover, POST {id}/close.
Assignments: POST {id}/acknowledge, /reject, /depart, /arrive, /transfer.
Resources: GET list, PATCH {id}/location, PATCH {id}/availability.
Referrals: POST {id}/response, /mist, /team-ready.
Tasks: GET by incident, POST {id}/complete, POST {id}/escalate.
Routes: POST /routes/compute, POST /routes/matrix.
Adapters: POST /adapters/sensor-msd, /ais140, /sim112.
Analytics: GET /analytics/lifecycle, /analytics/sla, /analytics/waterfall/{incident_id}.
Stream: GET /stream. Metrics: GET /metrics/latency.

## 13. FRONTEND (P0 unless marked)
1. Operations dashboard: live map, incident list (state, priority, SLA countdown chip), resource markers coloured by freshness, escalation panel, simulation banner.
2. Incident page: details, verify and prioritise forms (reason required), candidate comparison table with "why", route line with provider label, role-specific checklist, event timeline, escalations.
3. Facility page: side-by-side options, referral status, MIST card, handover confirmation, closure panel listing missing steps.
4. Responder app (mobile layout): incoming assignment, accept/reject with reason, depart/arrive/transfer. Offline queue = P1.
5. Hospital panel: incoming alerts, accept/reject, "team ready", MIST view.
6. Analytics page: time-lost waterfall per incident, SLA pass rates, acknowledgement delay, stale-GPS count, incidents correctly left open, latency table.
7. Public SOS form; login with role switcher.
Style: clean, high contrast, colour-blind-safe, large tap targets, plain language, small source labels.

## 14. SEED DATA AND SCENARIOS (all marked synthetic)
About 12 resources (NHAI, 108, one private; different capabilities), about 8 facilities around Bhubaneswar/Cuttack with varied capability and scheme flags (real names only from public lists, marked "unverified").
Scenario scripts (JSON) played by the scenario runner through the real API:
1 happy path to closure; 2 no acknowledgement > escalation > reassignment; 3 stale-GPS candidate penalised or excluded; 4 responder rejects with reason; 5 hospital rejects > second facility; 6 duplicate reports from two channels; 7 multi-casualty (2 patients, 2 ambulances) [P1]; 8 case kept open because of an incomplete task; 9 connectivity loss then replay [P1]; 10 route deviation or ETA jump with a reroute suggestion [P2].
`scripts/demo` seeds data and plays scenarios 1, 2, 5 and 8 with moving ambulances for the demo video.

## 15. EVALUATION (P0, simulation)
simulator/experiment: 100 seeded incidents, two policies.
- BASELINE: closest idle by straight line, no acknowledgement timeout, static status.
- ROADRESQ: eligibility filters, road ETA, capability-aware score, acknowledgement timeout and reassignment, stale handling.
Output CSV + charts to simulator/results/: time to confirmed acknowledgement, % meeting each SLA step, incidents stuck without an owner, stale-GPS detections, cases correctly kept open, p50/p95 matching and routing latency (measured on this prototype). Fixed seeds; reproducible. Report honestly if a metric shows no gain. Explain method and limits in docs/metrics_method.md.

## 16. TESTS (must pass)
State machine legal/illegal transitions; events append-only; idempotency; dedup flags but never merges; eligibility filters; scoring order; single-source search matches point-to-point on sample pairs; freshness classification; SLA escalation timing with a fake clock; escalation never completes a task; closure guard; role permissions; fallback provider when the graph is missing; scenario runner smoke test.

## 17. QUALITY BAR
Type hints, small modules, no dead code, clear errors, input validation with Pydantic, consistent JSON errors, structured logging. UI shows loading and error states. Fresh clone must work with: scripts/setup, scripts/build_graph (or use the committed graph), scripts/seed, scripts/dev, scripts/demo.

## 18. MILESTONES (strict order; each ends with its gate)
M1 Core engine (P0): models, config loading, auth and roles, incidents API with idempotency, append-only events, state machine, timeline endpoint, seed data.
  Gate: duplicate POST with same key returns one record; illegal transition returns 409; timeline lists every change; tests green.
M2 Live console (P0): React app, login, banner, SSE, dashboard map with incident list, incident page with verify/prioritise (reason required), public SOS form.
  Gate: an incident created by curl or the SOS form appears on the map within about 1 second without refresh.
M3 Routing and ranking (P0): build_graph script and committed graph, OsmGraphProvider, fallback provider, resources API with freshness, candidates endpoint with why/why-not, assign and override, UI comparison table and route line.
  Gate: for a seeded incident the UI shows at least 3 ranked candidates, one excluded as unavailable, one flagged STALE, each with a reason; assigning writes events; ETA labels show provider and "no live traffic".
M4 Closed loop (P0): dispatch via simulated notification adapter, acknowledge/reject/depart/arrive/transfer, responder page, checklist generator, SLA engine and escalation worker, TRACKING_STALE handling, escalation panel and countdown chips.
  Gate: with the fake clock, an unacknowledged assignment escalates at the configured time and the task stays open; in the UI an escalation appears and the operator can reassign.
M5 Hospital and closure (P0): facilities API, destination options with trade-off, referral flow with fallback, MIST card, team-ready, handover, closure guard with missing-steps list, justified-exception path, intake adapters, dedup review UI.
  Gate: the happy path reaches CLOSED only after handover and tasks; the incomplete-task scenario stays open with a clear reason; hospital rejection offers the next facility.
M6 Scenario runner and demo (P0): all P0 scenarios as scripts; simulated ambulances move along real routes; scripts/demo plays the demo story.
  Gate: scripts/demo runs start to finish on a fresh database with no manual step.
M7 Analytics and experiment (P0): analytics endpoints and page (waterfall, SLA pass rates, latency table), SimPy experiment with baseline vs RoadResQ, CSV and charts, metrics_method.md.
  Gate: the experiment reproduces the same table with the same seed; the analytics page shows the waterfall for the demo incident.
M8 P1 features (only after M1–M7 gates pass): offline queue for responder PWA, multi-casualty scenario, connectivity-loss scenario, reroute suggestion.
M9 Hardening and submission (P0): fix bugs, remove dead code, final audit against section 2 (list any violation), clean-clone test, README per the checklist (overview, problem, implemented vs simulated vs planned table, architecture, setup, env vars, demo accounts, API link, scenarios, tests, metric method, data sources and OpenStreetMap ODbL attribution, security and privacy notes, limitations, future integration requirements, statement that no real services are dispatched), docs/demo_script.md (timed 2-minute story).
  Gate: a fresh clone runs end to end following only the README.

## 19. DEFINITION OF DONE
All P0 milestones pass their gates; tests green; scripts/demo runs clean; no hard-rule violation; STATUS.md is accurate; README lets a stranger run it.

## 20. FINAL REPORT FORMAT (after each milestone and at the end)
Built and verified / Simulated / Stubbed or missing / Known bugs / Measured numbers (latency) / Next milestone.
