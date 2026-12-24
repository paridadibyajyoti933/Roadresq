# RoadResQ 2.0: developer guide (SIMULATED DEMO)

**Road-crash coordination prototype: every step after an SOS gets an owner, a time limit and an escalation, and a person makes every decision.**

![Operator console during the demo](screens/operator.jpg)

> **No real service is contacted or dispatched.** All data is synthetic and every external system is a simulated adapter. In a real emergency dial **112**.

Built for the Road Safety Innovation Challenge 2027 (PanIIT Odisha), Theme 3 "Emergency Care that Saves Crash Victims".

## What RoadResQ is, and is not

**It is** a coordination layer: after a crash is reported it tracks who responds, whether they acknowledge, how old their position is, which facility can receive the patient and whether the handover is complete. It keeps an append-only timeline of every step.

**It is not** a replacement for **112** (ERSS), **108** (ambulance) or **1033** (NHAI highway helpline). It is connected to none of them, does not triage with AI and does not dispatch anyone. Software advises; humans decide.

## 60-second quickstart

Needs Python 3.11+, Node.js 22.12+ and Git. Windows PowerShell, in the project folder:

```powershell
Set-ExecutionPolicy -Scope Process Bypass   # this window only
.\scripts\setup.ps1     # Python and npm packages, .env (needs internet, about 3 min the first time)
.\scripts\demo.ps1      # fresh demo database, both servers, scripted scenarios
```

Linux, macOS or Git Bash: `bash scripts/setup.sh` then `bash scripts/demo.sh`.

Open <http://localhost:5173>, click **Operator (demo)** and watch. Ctrl+C stops the servers.

### All entry points

Every script exists as `.ps1` and `.sh` in `scripts/`:

| Script | Does |
|---|---|
| `setup` | Creates `.venv`, installs packages, copies `.env.example` to `.env` |
| `seed` | **Deletes** the data in `roadresq.db` and loads the demo data |
| `dev` | Starts the API (127.0.0.1:8000) and the web app (localhost:5173) |
| `demo` | Fresh `demo.db`, both servers, scenarios 1, 2, 5 and 8 (about 5 min). Stop `dev` first. Options: scenario numbers, `--speed`, `--pause`, `--delay`, `--exit` |
| `test` | Backend tests, then type check and build of the web app |
| `experiment` | Batch simulation; writes to `simulator/results/` |
| `sim_sensitivity` | Simulation at four silent-crew rates, 30 seeds each; writes `results/sensitivity.csv` and `docs/simulation_sensitivity.md` |
| `run_scenarios` | Four calibrated corridor scenarios, 30 seeds each; writes `results/scenarios.csv` and `docs/simulation.md` |
| `build_graph` | Rebuilds the road graph from OpenStreetMap (not needed: the graph is in the repository) |
| `fetch_clips` | Downloads the two open-licence demo camera clips (optional: without them the camera page shows a labelled placeholder) |

Python only, run with the `.venv` interpreter: `scripts/backup.py` (back up, verify, restore), `scripts/load_test.py` (load and soak), `scripts/failure_tests.py`, `scripts/export_openapi.py`. The tests use their own servers and databases.

To play one scenario into a running `dev`: `.\.venv\Scripts\python.exe simulator\scenario_runner\runner.py 3`.

## Built, simulated, planned

| Area | Built | Simulated | Planned, not built |
|---|---|---|---|
| Intake | Public SOS form, operator entry, idempotency, duplicate flag with human review | Crash sensor, AIS-140 and 112 messages | Real feeds |
| Accounts | Login with four roles, role landing pages, route guards on API and UI, one-time stream tickets, demo-mode guard | Demo accounts | Single sign-on |
| Priority | Transparent rule as a suggestion; a person decides and gives a reason | | |
| Unit choice | Filters, road ETA, score, "why" and "why not", override with a reason | The units and their capabilities | Coverage-aware ranking |
| Routing | Shortest path on an OpenStreetMap road graph (SciPy, KD-tree snapping), routes follow road bends, 10-minute reach area per unit ("no traffic, approximate") | | Live traffic |
| Dispatch | Separate sent, delivered, acknowledged states; timers, escalation, reassignment | Message delivery, loss and retry | Real push or SMS |
| Team alerts | One alert service: simulated channel (default), Twilio WhatsApp sandbox (optional); allowlist, "[DEMO]" prefix, hourly cap, kill switch, fallback | Default channel writes to the admin alerts log only | Twilio SMS (code present, off: Indian SMS needs DLT registration, which takes weeks) |
| Tracking | Fix age and freshness always shown, stale state, reroute suggestion; a crew phone can report its unit's GPS (needs HTTPS, see tunnel note) | GPS positions of other units | Dedicated vehicle trackers |
| Crew app | Works offline, replays stored steps safely | | Arrival at the hospital as its own step |
| Hospital | Referral, accept or reject, MIST card, team ready, handover | The hospital desks; capabilities are sample data | Live capacity |
| Closure | Blocked until every required step is done, or an exception is justified | | |
| Shift report | Counts and medians for a period from the append-only record, CSV and PDF; export of the record for admins | | Reports by mail |
| Backup | Backup of the running system, verification by hash chain, restore into an empty folder | | Scheduled backups |
| Analytics | Time per stage, limits met, latency; batch experiment | The incidents | Field evaluation |
| Admin | Read-only panel (units, facilities, users, config, audit log, latency, alerts) and audited edits of facilities, unit status and config within safe ranges; escalation cannot be switched off | | |
| Push | | | Web Push (VAPID): planned, not built |
| Map 3D | 3D button on the full map: tilt, rotate, building extrusion from OpenFreeMap vector tiles (OSM data), loaded only while on | | Offline building tiles |
| Offline tools | `scripts/refresh_facilities` (OSM hospitals for review, run by hand) | | Offline camera detector (`simulator/camera_detect`): planned |
| Weather | Rain, wind, visibility and temperature near a case or camera from Open-Meteo (CC BY 4.0), advice only; STALE or unavailable when a fetch fails; recorded sample for offline demos (`WEATHER_MODE=recorded`) | | |
| Camera feeds | Camera page, map layer, leads that a person opens or dismisses, admin detection log | Every camera: demo cameras playing recorded open-licence clips; detections are pre-computed synthetic labels | Real camera integration (needs written permission from the owning authority) |
| Help | In-app manuals per role, "How humans decide here" | | Official citizen guidance text |
| Citizen SOS v2 | One SOS button, 5 s cancel, offline queue with replay, status page (no live position), injured count, up to 3 photos (re-encoded, metadata removed) and a 30 s voice note; staff-only media access, typed transcript, retention and delete | Reports are synthetic | Audio re-encoding (no encoder in the project) |

Current state of every feature and every measured number: [STATUS.md](../STATUS.md).

## Architecture

```
 Browser (React)                     API process (FastAPI)                     Storage
 operator / crew / hospital /  REST  role checks -> services: state machine,   SQLite (WAL),
 admin pages, crew outbox  -------->  allocation, referral, closure, routing -> append-only events
 (IndexedDB)               <--------  event bus (after commit)                 OSM road graph file
                            SSE        background jobs: timers, messages, GPS
                                       SIMULATED adapters: sensor, AIS-140, 112, messages
 Scenario runner  --REST, as each role-->
```

Details and diagram: [docs/architecture.md](architecture.md). Choices and reasons: [docs/decisions.md](decisions.md).

## Demo accounts

Quick-login buttons appear only when `DEMO_MODE=true` (default). Password: `demo1234` unless you changed `DEMO_PASSWORD`.

| Account | Role | Lands on |
|---|---|---|
| `operator1` | Operator: verifies, prioritises, assigns, refers, closes | Dashboard |
| `responder1`, `resp-<unit>` e.g. `resp-nhai-amb-01` | Crew, any unit or one unit | My assignments |
| `hospital1`, `hosp-<facility>` e.g. `hosp-f-capital` | Hospital desk, any facility or one | Incoming referrals |
| `admin1` | Admin: everything | Admin panel |

## Honest results

From `scripts/experiment` (SimPy, 100 synthetic incidents, 4 seeds). **A simulation with assumed delays and failure rates, not field data.**

| Over 4 seeds (simulation) | RoadResQ | Baselines |
|---|---|---|
| Incidents stuck without an owner, of 100 | 0 | 10 to 23 |
| Acknowledged within 5 min | 93 to 98% | 77 to 87% |
| Responding unit has the required capability | 97 to 99% | 82 to 87% |

RoadResQ is **not faster**: the median acknowledgement is 5 to 10 s slower and the median arrival is about the same or slower. The first row follows from the design, because the baselines have no timeout. Method and limits: [docs/metrics_method.md](metrics_method.md).

Sensitivity (`scripts/sim_sensitivity`, 30 seeds per setting, [simulation_sensitivity.md](simulation_sensitivity.md)): at the 15% silent rate the baselines leave a median of 14 to 15 incidents without an owner (8 to 24 across seeds) and RoadResQ 0; median acknowledgement +4.8 s, median arrival +115 s for RoadResQ. With no silent crews nobody is left without an owner and RoadResQ is still slower to arrive.

Measured on one Windows 11 laptop (see [STATUS.md](../STATUS.md)): API p50 11 ms, p95 64 ms in a demo run; POST to SSE event 10 to 46 ms; uncached route search p50 161 ms, p95 192 ms.

## Security checks (2026-12-24)

| Check | Result |
|---|---|
| Every endpoint and screen against every role (`backend/tests/test_access_matrix.py`) | A new endpoint or a changed role fails the tests until the matrix lists it |
| Public SOS endpoints (`backend/tests/test_public_input.py`) | Limits on rate, size, characters and fields; no body is read above 4 MB |
| `npm audit` | 0 known vulnerabilities |
| `pip-audit` on the installed packages | 1: Pillow 13.0.0, CVE-2026-137940, no fixed version yet. A crafted TIFF can crash a program that uses `ImageMath`. The app does not use `ImageMath` and refuses TIFF files, so it is not affected. Update when a fix appears |
| `gitleaks`, all commits and the source folders | 1 finding, a false alarm: an invented idempotency key in `backend/tests/test_core.py` |

Known gaps: no limit on login attempts, login token in the browser's local storage, HTTP only, shared demo accounts, crew and hospital accounts can read every case through the API ([privacy.md](privacy.md)).

## API overview

Interactive documentation while the API runs: <http://127.0.0.1:8000/docs>. Summary: [docs/api.md](api.md). Main groups: `/api/auth`, `/api/incidents`, `/api/public/sos`, `/api/resources`, `/api/assignments`, `/api/tasks`, `/api/referrals`, `/api/routes`, `/api/analytics`, `/api/admin`, `/api/stream` (server-sent events, opened with a one-time ticket).

## Environment variables

Set in `.env`. All have a default.

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `roadresq.db` in the project folder | SQLite database |
| `DEMO_MODE` | `true` | Shows demo quick-login buttons. `false` refuses to start while the default secret or passwords work |
| `WEATHER_MODE` | `live` | `recorded` serves a labelled recorded weather sample (offline demo); weather is advice only |
| `SECRET_KEY` | `change-me-demo-only` | Signs login tokens. Change it before anyone else can reach the server |
| `DEMO_PASSWORD` | `demo1234` | Password of all demo accounts; used when seeding |
| `TOKEN_TTL_S` | `43200` | Login lifetime in seconds |
| `ROUTING_PROVIDER` | `auto` | `auto` (road graph, else straight line), `osm`, `haversine` |
| `GRAPH_PATH` | `data/graph/bbsr_ctc.json.gz` | Road graph file |
| `SOS_RATE_LIMIT_PER_MIN` | `5` | Public reports per minute and address |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed web origins, comma-separated |
| `START_WORKERS` | `true` | Background jobs: timers, messages, simulated GPS |
| `MEDIA_DIR`, `MEDIA_RETENTION_DAYS`, `UPLOAD_RATE_LIMIT_PER_MIN` | `uploads/`, `7`, `10` | Citizen media storage (outside the web root), demo retention, upload rate per address. ERSS 2.0 values (1 year live, 3 years archive) are a documented reference only, not a compliance claim |
| `ALERT_CHANNEL`, `ALERT_ALLOWLIST`, `ALERT_MAX_PER_HOUR`, `ALERT_LINK_BASE`, `ALERT_SMS_ENABLED`, `TWILIO_*` | `simulated`, empty, `20`, `http://localhost:5173`, `false`, empty | Team alerts; see "Team alerts" below and `.env.example` |

Limits, weights, checklists and speeds are in `config/*.yaml`. They are reference defaults, not official policy.

## Testing on a phone (HTTPS tunnel)

Phone browsers allow location and the microphone only over HTTPS (or on `localhost`). To try the SOS page, voice notes or the crew page on a real phone, run `dev` and expose the web app through a tunnel, for example `cloudflared tunnel --url http://localhost:5173` or `ngrok http 5173`, then open the printed `https://` address on the phone. Add that address to `CORS_ORIGINS` if you call the API directly. Anyone with the link can reach the demo while the tunnel runs: use synthetic data only and stop it afterwards.

## Team alerts (optional Twilio)

Alerts are team notifications for the demo, not emergency dispatch. With the default `ALERT_CHANNEL=simulated` nothing leaves the computer and no credentials are needed; the admin panel shows the log. To try WhatsApp, each team phone joins the Twilio sandbox (steps in the in-app Admin manual), then set `ALERT_CHANNEL=whatsapp`, `ALERT_ALLOWLIST` and the Twilio keys in `.env` (never commit it). Every text is only `[DEMO] RoadResQ case #<id>: <link>`. **SMS stays disabled:** sending SMS in India requires DLT registration, which takes weeks.

## Scenarios

JSON files in `data/scenarios/`, played through the real HTTP API as each role. A run stops with an error if a step does not end as expected.

| No. | Story |
|---|---|
| 1 | Report to closure |
| 2 | Crew does not acknowledge: escalation and reassignment |
| 3 | Unit with stale GPS is penalised |
| 4 | Crew rejects with a reason |
| 5 | Hospital rejects, the second one accepts |
| 6 | Two reports of one crash |
| 7 | Two patients, two ambulances |
| 8 | Case stays open because a task is not done |
| 9 | Crew phone loses the connection, then replays |
| 10 | Unit leaves its route, reroute suggestion |

Choose with `.\scripts\demo.ps1 7 9 10`. Options: `--speed`, `--pause`, `--delay`, `--exit`. The timed two-minute story is in [docs/demo_script.md](demo_script.md).

## Tests

`.\scripts\test.ps1` runs the backend tests, including every scenario with a frozen clock and every role boundary, and builds the web app. There are no automated browser tests.

## Limitations

- Not production-ready: no HTTPS, no limit on login attempts, token in browser storage, in-memory rate limiter and ticket store (run one API process only).
- No live traffic; ETAs use static road speeds and say so. Map tiles need internet and come from openstreetmap.org.
- Use synthetic data only. Do not enter details of real people.

Full list and what a real integration would need: [docs/limitations.md](limitations.md).

## Fonts and credits
Chakra Petch and Inter, SIL Open Font License 1.1, self-hosted (licences in `frontend/public/licenses/`). Camera clips: see `data/cameras/LICENSES.md`. Map data © OpenStreetMap contributors (ODbL). Weather data: Open-Meteo.com, CC BY 4.0.

## References

- **Roads and map:** © OpenStreetMap contributors, [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). `data/graph/bbsr_ctc.json.gz` is a database derived from OpenStreetMap and stays under the ODbL. Map tiles come from openstreetmap.org.
- **Hospitals:** names from public listings, positions approximate and unverified. Capabilities and scheme flags are **invented**. They say nothing about the real hospitals.
- **Ambulances, crews, incidents:** invented.
- **Time limits:** NHAI service levels as reported in August 2026, not verified; the others are demo defaults. The source is shown next to each limit.

More: [data/DATA_NOTES.md](../data/DATA_NOTES.md).

## Attribution and licence

Map data © OpenStreetMap contributors (ODbL 1.0); the derived graph file stays under the ODbL. Code: written for the challenge by the RoadResQ team; MIT licence, see [LICENSE](../LICENSE). Libraries keep their own licences (FastAPI, SQLAlchemy, React, MapLibre GL, SimPy, Matplotlib).
