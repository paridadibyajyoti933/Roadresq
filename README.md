# RoadResQ 2.0 (SIMULATED DEMO)

Road-accident emergency **coordination** prototype for the Road Safety Innovation Challenge 2027 (PanIIT Odisha), Theme 3 "Emergency Care that Saves Crash Victims".

> **No real service is contacted or dispatched.** All data is synthetic and every external system is a simulated adapter. In a real emergency dial **112**.

## Overview

RoadResQ does not stop at sending an SOS. It coordinates what happens next: who responds, whether they acknowledge, where they are, which facility can receive the patient, and whether the handover is complete.

It is designed as a coordination layer on top of existing systems (112/ERSS, highway ambulances, 108, hospitals), not as a replacement. This prototype is connected to none of them.

## Problem

After a crash is reported, time can be lost between the steps: a dispatch nobody acknowledges, a vehicle whose position is old, a hospital that cannot receive the patient, a case closed with steps still open. RoadResQ gives every step an owner, a time limit and an escalation, and keeps the full timeline.

## Implemented, simulated, planned

| Area | Implemented in this prototype | Simulated | Planned, not built |
|---|---|---|---|
| Intake | Public SOS form, operator entry, idempotency, duplicate flag with human review | Crash sensor, AIS-140 and 112 messages | Real feeds |
| Priority | Transparent rule as a suggestion; a person decides and gives a reason | | |
| Ambulance choice | Filters, road ETA, score, "why" and "why not", override with a reason | The units and their capabilities | Coverage-aware ranking |
| Routing | Shortest path on an OpenStreetMap road graph, static road speeds | | Live traffic |
| Dispatch | Separate states for sent, delivered, acknowledged; timers, escalation, reassignment | Message delivery, loss and retry | Real push or SMS |
| Tracking | Fix age and freshness always shown, stale tracking state, reroute suggestion | GPS positions | Real devices |
| Crew app | Works offline, replays stored steps safely | | Arrival at the hospital as an own step |
| Hospital | Referral, accept or reject, MIST card, team ready, handover | The hospital desks; capabilities are sample data | Live capacity |
| Several patients | One linked case per patient | | |
| Closure | Blocked until every required step is done, or an exception is justified | | |
| Analytics | Time per stage, limits met, latency; batch experiment | The incidents | Field evaluation |

## Setup

You need **Python 3.11 or newer**, **Node.js 22.12 or newer** and Git. Tested on Windows 11 with Python 3.12.10 and Node 24.20.0. The `.sh` scripts are meant for Linux, macOS and Git Bash; they were run in Git Bash only.

Windows PowerShell, in the project folder:

```powershell
Set-ExecutionPolicy -Scope Process Bypass   # this window only: allows the project scripts
.\scripts\setup.ps1     # Python and npm packages, .env (needs internet)
.\scripts\demo.ps1      # the demo story on its own fresh database
```

Linux, macOS or Git Bash:

```bash
bash scripts/setup.sh
bash scripts/demo.sh
```

The demo prints when to open <http://localhost:5173>. Click **Operator (demo)** on the login page and watch. Press Ctrl+C to stop the servers.

To use the app yourself instead:

```powershell
.\scripts\seed.ps1      # resets roadresq.db and loads the demo data
.\scripts\dev.ps1       # API on 127.0.0.1:8000, web app on localhost:5173
```

The simulated units stand still in this mode; only scenarios move them. To play one into the running app, use a second window:

```powershell
.\.venv\Scripts\python.exe simulator\scenario_runner\runner.py 3
```

All scripts exist as `.ps1` and `.sh`:

| Script | Does |
|---|---|
| `setup` | Creates `.venv`, installs packages, copies `.env.example` to `.env` |
| `seed` | **Deletes** the data in the normal database and loads the demo data |
| `dev` | Starts the API and the web app |
| `demo` | Fresh `demo.db`, starts both servers, plays scenarios 1, 2, 5 and 8 (about 4.5 min). Stop `dev` first |
| `test` | Backend tests, then type check and build of the web app |
| `experiment` | Batch simulation; writes to `simulator/results/` |
| `build_graph` | Rebuilds the road graph from OpenStreetMap. Not needed: the graph is in the repository |

## Environment variables

Set in `.env`. All have a default.

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `roadresq.db` in the project folder | SQLite database |
| `SECRET_KEY` | `change-me-demo-only` | Signs login tokens. Change it before anyone else can reach the server |
| `DEMO_PASSWORD` | `demo1234` | Password of all demo accounts; used when seeding |
| `TOKEN_TTL_S` | `43200` | Login lifetime in seconds |
| `ROUTING_PROVIDER` | `auto` | `auto` (road graph, else straight line), `osm`, `haversine` |
| `GRAPH_PATH` | `data/graph/bbsr_ctc.json.gz` | Road graph file |
| `SOS_RATE_LIMIT_PER_MIN` | `5` | Public reports per minute and address |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed web origins, comma-separated |
| `START_WORKERS` | `true` | Background jobs: timers, messages, simulated GPS |

Limits, weights, checklists and speeds are in `config/*.yaml`. They are reference defaults, not official policy.

## Demo accounts

The login page lists every account as a button. The password is `demo1234` unless you changed `DEMO_PASSWORD`.

| Account | Role |
|---|---|
| `operator1` | Control room: verifies, prioritises, assigns, refers, closes |
| `responder1` | Crew, can act for any unit |
| `resp-<unit>`, e.g. `resp-nhai-amb-01` | Crew of one unit |
| `hospital1` | Hospital desk, any facility |
| `hosp-<facility>`, e.g. `hosp-f-capital` | Desk of one facility |
| `admin1` | Everything |

## API

Interactive documentation while the API runs: <http://127.0.0.1:8000/docs>. Overview: [docs/api.md](docs/api.md).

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

Choose with `.\scripts\demo.ps1 7 9 10`. Options: `--speed`, `--pause`, `--delay`, `--exit`. The timed two-minute story is in [docs/demo_script.md](docs/demo_script.md).

## Tests

`.\scripts\test.ps1` runs the backend tests, including every scenario with a frozen clock, and builds the web app. There are no automated browser tests.

## Metrics

`.\scripts\experiment.ps1` compares RoadResQ with two simple dispatch policies on 100 synthetic incidents with a fixed seed. **This is a simulation with assumed delays and failure rates, not field data.**

| Over 4 seeds (simulation) | RoadResQ | Baselines |
|---|---|---|
| Incidents stuck without an owner, of 100 | 0 | 10 to 23 |
| Acknowledged within 5 min | 93 to 98% | 77 to 87% |
| Responding unit has the required capability | 97 to 99% | 82 to 87% |

RoadResQ is **not faster** in this simulation: the median acknowledgement is 5 to 10 s slower, and the median arrival is about the same or slower. The first result follows from the design, because the baselines have no timeout. Method, assumptions and limits: [docs/metrics_method.md](docs/metrics_method.md).

## Architecture

React web app, FastAPI backend, SQLite, live updates by server-sent events, background jobs in the API process. Diagram and main ideas: [docs/architecture.md](docs/architecture.md). Choices and reasons: [docs/decisions.md](docs/decisions.md).

## Data sources

- **Roads and map:** © OpenStreetMap contributors, [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). `data/graph/bbsr_ctc.json.gz` is a database derived from OpenStreetMap and stays under the ODbL. Map tiles come from openstreetmap.org.
- **Hospitals:** names from public listings, positions approximate and unverified. Capabilities and scheme flags are **invented**. They say nothing about the real hospitals.
- **Ambulances, crews, incidents:** invented.
- **Time limits:** NHAI service levels as reported in August 2026, not verified; the others are demo defaults. The source is shown next to each limit.

More: [data/DATA_NOTES.md](data/DATA_NOTES.md).

## Security and privacy

- Use synthetic data only. Do not enter details of real people.
- Every endpoint except the public SOS form, login, the demo account list and the health check needs a signed token; actions are checked by role. All signed-in roles can read all incidents.
- The event log is append-only, enforced in the code and by database triggers.
- Not production-ready: shared demo password, public default `SECRET_KEY`, no limit on login attempts, no HTTPS, token in browser storage and in the URL of the live stream. The servers listen on this computer only; keep it that way.
- Opening a map loads tiles from openstreetmap.org, which sees your address and the map area.

## Limitations

See [docs/limitations.md](docs/limitations.md), which also lists what a real integration would need. Current state of every feature: [STATUS.md](STATUS.md).
