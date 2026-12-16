# Architecture

```mermaid
flowchart LR
  subgraph Browser
    UI[React web app<br/>operator, crew, hospital, analytics]
    OB[(Crew outbox<br/>IndexedDB)]
  end
  subgraph API process
    REST[FastAPI, role checks]
    SVC[Services: state machine, allocation,<br/>referral, closure, routing]
    JOBS[Background jobs: timers, messages,<br/>GPS, reroute, metrics]
    BUS[Event bus]
  end
  SIM[SIMULATED adapters<br/>sensor, AIS-140, 112, messages]
  DB[(SQLite, WAL)]
  GRAPH[(OSM road graph file)]
  RUN[Scenario runner]
  UI -->|REST| REST
  OB -->|replay with key| REST
  RUN -->|REST, as each role| REST
  REST --> SVC
  JOBS --> SVC
  SIM --- SVC
  SVC --> DB
  SVC --> GRAPH
  SVC -->|after commit| BUS
  BUS -->|server-sent events| UI
```

## Parts

| Folder | Content |
|---|---|
| `backend/app/api` | HTTP endpoints: validation, role check, commit |
| `backend/app/services` | All rules. Endpoints, jobs and adapters use the same functions |
| `backend/app/adapters` | Simulated intake and messages |
| `backend/app/workers` | Periodic jobs |
| `config` | Limits, weights, checklists, speeds (YAML) |
| `frontend/src` | Pages, components, API client, live updates, crew outbox |
| `simulator` | Scenario runner (through the API) and batch experiment (own model) |

## Main ideas

- **Timeline is the truth.** Every change writes an event in the same transaction. Events cannot be changed or deleted. `workflow_state` is a cached summary.
- **One transition table** (`services/state_machine.py`) holds the allowed moves, the roles and the closure guard. An illegal move returns 409 and changes nothing.
- **Sent is never done.** Sent, delivered, acknowledged, accepted, team ready and handed over are separate facts. A step tied to an action cannot be ticked off by hand.
- **Timers belong to tasks.** The escalation job raises the level of an overdue task and never completes it.
- **Persist first.** An incident is stored before duplicate check, routing or messages. Live events leave only after the commit.
- **Two people at once.** State changes and unit assignment are conditional updates; the later one gets 409.
- **Routing.** One shortest-path search from the incident on the reversed graph gives the ETA of every unit. Without the graph file, a straight-line estimate is used and labelled as rough.
- **Offline crew.** Each tap is stored on the device with a key, then sent. The API records a key once.

## Workflow

`RECEIVED > VERIFYING > VERIFIED > PRIORITISED > RESOURCE_SEARCH > RESOURCE_ASSIGNED > DISPATCHED > ACKNOWLEDGED > EN_ROUTE > ON_SCENE > PATIENT_TRANSFER > HANDOVER > CLOSED`

Side states: `CANCELLED`, `REJECTED`, `REASSIGNMENT_REQUIRED`, `ESCALATED`, `TRACKING_STALE`, `HOSPITAL_REJECTED`, `RESOURCE_UNAVAILABLE` (defined, not entered automatically).
