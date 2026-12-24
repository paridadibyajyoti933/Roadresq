# RoadResQ 2.0

**After a crash is reported, make sure help is really on the way.**

> Humans decide. Software advises. Nothing counts as done until someone confirms it.

RoadResQ is a prototype built for the Road Safety Innovation Challenge and Hackathon 2027 (PanIIT Odisha), Theme 3: Emergency Care that Saves Crash Victims.

> **This is a simulated demo.** It is not connected to any real emergency service, ambulance, hospital or camera. **In a real emergency, dial 112.**

When the demo runs, <http://localhost:5173> opens on a welcome page (`frontend/public/welcome.html`) with links to every screen.

---

## What is it, in plain words?

When someone reports a crash, many things can quietly go wrong: a message is sent but nobody reads it, an ambulance is chosen but never leaves, or a hospital is never asked. RoadResQ sits on top of existing emergency numbers (112, 1033, 108). It does not replace them.

It does three simple things:

1. **Keeps a record** of every step of every case. The record cannot be edited later.
2. **Alerts a person** when a step is taking too long. It never completes a step by itself.
3. **Suggests, but never decides.** A human operator picks the ambulance and the hospital.

## Who uses it?

| Person | What they see |
|---|---|
| Operator | The control screen: new cases, a map, suggested ambulances and hospitals, alerts |
| Crew | A simple phone page: accept the job, update the trip, hand over the patient |
| Hospital desk | Accept or decline an incoming patient, and see the handover card |
| Admin | Units, hospitals, users, settings, the audit log and team alerts |
| Citizen | A simple report page (SOS) in the demo, with up to 3 photos and a short voice note |

## Features

- **Full case history.** Every action is logged, with who did it and when.
- **Stall alerts.** If nobody responds in time, the operator is alerted to call, reassign or override.
- **Suggested ambulances and hospitals.** Ranked using a saved road map of Bhubaneswar and Cuttack. The operator always chooses. Nothing is pre-selected.
- **Works with a weak signal.** The crew page keeps working offline and sends its updates when the signal returns.
- **Handover card.** A short patient summary that travels with the crew.
- **Closure check.** A case closes only when the hospital has confirmed the handover and every required step is done, or a person records a reason for the exception.
- **Duplicate flags.** Two reports of the same crash are flagged for a person to review, never merged automatically.
- **Linked patients.** Several patients from one crash stay in one case.
- **Camera page (simulated).** Recorded video clips stand in for cameras. A detection is only a lead, and a person must check it.
- **Analytics page.** Time spent in each step and how many time limits were met.
- **Shift report.** Counts and median times for a chosen period, calculated from the case history, with CSV and PDF export.
- **Backup and restore.** One script, with a check that the restored history is unchanged.
- **3D map.** A 3D button on the full map tilts it and shows buildings (OpenStreetMap data from OpenFreeMap). Off by default.
- **Help in the app.** A short manual for each role. Labels in English, Odia or Hindi, and a dark mode.

## What is real and what is simulated

The full table of what is built, simulated and only planned is in [docs/technical.md](docs/technical.md#built-simulated-planned).

| Real | Simulated |
|---|---|
| The workflow, timers and alerts | GPS positions and ambulance movement |
| The case history | Incoming reports from sensors and call centres |
| The offline crew page | Cameras (recorded clips) |
| Route search on a saved road map | Hospital data (sample data, never verified) |
| | Messages and alerts (clearly marked `[DEMO]`) |

## Quick start (no coding needed)

**You need:** a Windows 11 computer (the only system we tested), [Python 3.11 or newer](https://www.python.org/downloads/), [Node.js 22.12 or newer](https://nodejs.org/), and an internet connection (for the first-run install and for the map tiles).

1. **Download.** On this page, click the green **Code** button, choose **Download ZIP**, and unzip it.
2. **Open PowerShell in the folder.** In File Explorer, open the unzipped folder, click the address bar, type `powershell` and press Enter.
3. **Start the demo.** Type these lines and press Enter after each:
   ```
   Set-ExecutionPolicy -Scope Process Bypass
   .\scripts\setup.ps1
   .\scripts\demo.ps1
   ```
   The first line allows the scripts in this window only. `setup` installs what the demo needs (only once; about 3 to 4 minutes). `demo` starts the demo and plays the example cases (about 5 minutes).
4. **Open <http://localhost:5173>** in your browser.
5. **Follow the on-screen guide.** Click **Open the demo** on the welcome page. The login page has a button for each demo user, grouped by role. The demo password is `demo1234`. These are demo passwords only.

To stop the demo, press `Ctrl + C` in the PowerShell window. Next time, skip `setup` and run only the first and last lines.

### Optional: real camera clips

The camera page shows a placeholder video by default. To fetch the open-licence demo clips, run:

```
.\scripts\fetch_clips.ps1
```

Check `data/cameras/LICENSES.md` for each clip's licence and credit.

## Try this 2-minute walk-through

1. Log in as **Operator**.
2. Open the **Cams** page and open the case from a camera lead (or start a new case). Verify the case and set its priority.
3. Choose an ambulance from the ranked list.
4. Log in as **Crew** (another browser window) and acknowledge the job under **My assignments**.
5. Back as Operator, choose a hospital. Log in as **Hospital desk** and accept it under **Incoming referrals**.
6. Complete the handover and close the case. Look at the history.

## What we measured

- All nine build milestones are done (see `STATUS.md`).
- A new case is accepted in about 15 ms when nothing else runs.
- A route search takes about 18 ms (median, 13 targets, 36,000-node map).
- The full demo runs in about 5 minutes (271 to 304 s in our runs), after a one-time setup of 3 to 4 minutes.
- In a simulation of 100 incidents, repeated with 30 random seeds and assuming 15% of dispatches are never answered, RoadResQ left **0** incidents without an owner. The baseline methods left a median of **14 to 15** (8 to 24 across seeds). With no unanswered dispatches there is no difference. Details: [docs/simulation_sensitivity.md](docs/simulation_sensitivity.md).
- In a second simulation, calibrated with public figures for the Bhubaneswar to Cuttack corridor (4 scenarios, 30 seeds, 456 incidents per method in each), RoadResQ left **0** incidents without an owner and the baselines 58 to 66. The arrival was 1.6 to 2.9 minutes **slower** (medians). Details: [docs/simulation.md](docs/simulation.md), every assumption: [docs/assumptions.md](docs/assumptions.md).
- With 50 users on one laptop, half of all requests took up to 0.4 s at 250 incidents an hour and 1.7 s at 500: **500 an hour is too much for this setup**. All 33 failure checks passed (crash, restart, repeated messages, locked database, restore). Details: [docs/performance.md](docs/performance.md).
- **All results come from calibrated simulations and from tests, not from the field.**

**Not faster:** in the same simulation, acknowledgement was about 5 s slower and arrival about 2 minutes slower (medians). We do **not** claim faster ambulances or lives saved. We claim fewer silent failures and a record of who confirmed what. A real pilot is the next step.

## Evidence

Checked against published sources. No field data or interviews yet. Sources, dates and what each one does and does not say: [docs/evidence.md](docs/evidence.md).

## Limits you should know

- Tested on Windows 11 only.
- No live traffic. Road speeds are fixed values.
- Simulated ambulances move in real time by default. The scripted demo uses a fast-forward mode (60 times), marked with a "Fast-forward" badge on every screen; timers are never accelerated.
- Hospital data is sample data, never verified.
- Map tiles and 3D buildings need an internet connection. Building heights are estimated where OpenStreetMap has none.
- A real deployment needs a proper database, background workers and a person reviewing the alerts.
- Weather is advice only and never changes any ranking or timer.

## How it is built

Python 3.11 or newer (tested on 3.12), FastAPI, SQLite, React with MapLibre, an OpenStreetMap road map built with OSMnx and searched with SciPy, SimPy and pytest for simulation and tests. More detail is in `STATUS.md` and `docs/`: [integration contract](docs/integration.md), [privacy](docs/privacy.md), [runbook](docs/runbook.md), one-page guides per role in [docs/manuals](docs/manuals), and three [case reconstructions](docs/cases) from public reports. The developer guide (all scripts, demo accounts, settings, scenarios and API) is in `docs/technical.md`.

## Run the tests

In PowerShell, in the project folder (after `setup`):

```
.\scripts\test.ps1
```

## Team

- Sachidananda Mallick (team leader)
- Asit Kumar Pradhan
- Dibyajyoti Parida
- Sandeep Kumar Sahu

## Credits and licences

- Road data, map tiles and the list of hospitals on the corridor (`data/facilities_osm.json`): © OpenStreetMap contributors (ODbL).
- Camera clips: see `data/cameras/LICENSES.md`. Fonts (Chakra Petch, Inter, SIL OFL 1.1): see `frontend/public/licenses/`. Weather data: Open-Meteo.com (CC BY 4.0).
- Built with AI coding assistance (Claude Code); design decisions and testing by the team.
- 3D buildings: OpenFreeMap, © OpenMapTiles, data from OpenStreetMap.
- Road accident figures: MoRTH, *Road Accidents in India 2023*.

## Licence

The code is under the MIT licence: see `LICENSE`. The road map file (`data/graph/bbsr_ctc.json.gz`) and the hospital list (`data/facilities_osm.json`) are derived from OpenStreetMap and stay under the ODbL. Camera clips, fonts and libraries keep their own licences.
