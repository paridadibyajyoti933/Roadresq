# Label inventory

Every line that said "simulated", "simulation", "demo" or "[DEMO]" on branch `main` before the label tidy (2026-12-23), found with
`git grep -n -i -E "simulated|simulation|demo"` (case-insensitive, so it also covers "SIMULATED", "[DEMO]" and "Simulated demo"; `package-lock.json` left out).
Line numbers are from before the change.

## Summary

- Hits: 450.
- REMOVE: 12 (duplicate phrases in headings, buttons, tooltips and paragraphs).
- SHRINK: 7 (the app banner and the landing-page banner became one footer line; docs and the contrast check that described them).
- MUST STAY: 28.
- KEEP: 403 (code identifiers such as `DEMO_MODE`, labels of simulated adapters required by brief section 2, comments, tests, documentation and records).
- README: no line removed. It already had one disclosure near the top, the Built / Simulated table and the Limits section, and no duplicate.

The app now shows one line in the sticky footer of every screen: **"Prototype. Data is simulated. In an emergency, dial 112."** (contrast 18.47:1 light, 15.06:1 dark).
The landing page (`frontend/public/welcome.html`; there is no `docs/index.html`) shows **"Prototype with simulated data. In a real emergency, dial 112."** in its footer.

## MUST STAY

| File | Line | Text | Purpose | Class |
|---|---|---|---|---|
| .env.example | 11 | # Team alerts for the demo (R12): "[DEMO]" + case ID + link only; never dispatch. | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| README.md | 9 | > **This is a simulated demo.** It is not connected to any real emergency service, ambulance, hospital or came | Dial 112 line (R19) | MUST STAY |
| README.md | 50 | ## What is real and what is simulated | README top disclosure / Built-Simulated table | MUST STAY |
| README.md | 52 | \| Real \| Simulated \| | README top disclosure / Built-Simulated table | MUST STAY |
| README.md | 58 | \| \| Messages and alerts (clearly marked `[DEMO]`) \| | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| README.md | 105 | **Not faster:** in the same simulation, arrival times were about the same or slower. We do **not** claim faste | Honest result limit | MUST STAY |
| backend/app/api/incidents.py | 49 | "message": "Report received for operator verification. This is a demo: dial 112 in a real emergency."} | Dial 112 line (R19) | MUST STAY |
| backend/app/main.py | 43 | "Synthetic data only. Demo only: dial 112 in a real emergency.") | Dial 112 line (R19) | MUST STAY |
| backend/app/models/ops.py | 117 | """Team notification for the demo (R12): "[DEMO]" + case ID + link only, allowlisted numbers only.""" | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| backend/app/services/alerts.py | 3 | Every text is "[DEMO] RoadResQ case #&lt;id>: &lt;link>" and nothing else: no names, no patient details. | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| backend/app/services/alerts.py | 26 | PREFIX = "[DEMO]" | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| backend/app/services/cameras.py | 30 | LABEL = "SIMULATED FEED, recorded clip" | Permanent camera feed label (R15) | MUST STAY |
| docs/limitations.md | 6 | - Comparison figures come from a simulation with assumed delays and failure rates ([metrics_method.md](metrics | States a real limit | MUST STAY |
| docs/limitations.md | 24 | - **Camera feeds:** every camera is simulated and plays a recorded open-licence clip of Chicago traffic (480p) | States a real limit | MUST STAY |
| docs/limitations.md | 32 | - Security is at demo level, see [technical.md](technical.md). | States a real limit | MUST STAY |
| docs/technical.md | 7 | > **No real service is contacted or dispatched.** All data is synthetic and every external system is a simulat | Dial 112 line (R19) | MUST STAY |
| docs/technical.md | 58 | \| Team alerts \| One alert service: simulated channel (default), Twilio WhatsApp sandbox (optional); allowlist, | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| docs/technical.md | 146 | Alerts are team notifications for the demo, not emergency dispatch. With the default `ALERT_CHANNEL=simulated` | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| frontend/public/welcome.html | 67 | &lt;p class="mute" style="font-size:16px;margin-bottom:8px">Example case, simulated data&lt;/p> | Sample card caption on the landing page | MUST STAY |
| frontend/src/components/MapView.tsx | 248 | {cameras.length > 0 && &lt;div>&lt;span className="dot" style={{ background: "#0072b2" }} /> demo camera (simulated, | Camera is simulated (R15 context, UI text) | MUST STAY |
| frontend/src/pages/Admin.tsx | 75 | &lt;tbody>{cams.cameras.map((c) => &lt;tr key={c.id}>&lt;td>{c.code}&lt;/td>&lt;td>{c.road}&lt;/td>&lt;td>{c.status.toLowerCase()}&lt; | Camera is simulated (R15 context, UI text) | MUST STAY |
| frontend/src/pages/Admin.tsx | 85 | &lt;h2>Team alerts (demo notifications, not dispatch)&lt;/h2> | R12 wording: alerts are demo team notifications | MUST STAY |
| frontend/src/pages/Cameras.tsx | 23 | export const camPoint = (c: Camera): MapPoint => ({ id: c.id, lat: c.lat, lon: c.lon, heading: c.heading, labe | Camera is simulated (R15 context, UI text) | MUST STAY |
| frontend/src/pages/Dashboard.tsx | 35 | .then((cs) => setCams(cs.map((c) => ({ id: c.id, lat: c.lat, lon: c.lon, heading: c.heading, label: `${c.code} | Camera is simulated (R15 context, UI text) | MUST STAY |
| frontend/src/pages/FacilityPage.tsx | 32 | Facility data is a simulated sample: no live bed or capacity data. Nothing is preselected. | States a real limit (no live bed data) | MUST STAY |
| frontend/src/pages/Help.tsx | 62 | &lt;p>Every feed says "SIMULATED FEED, recorded clip" and shows a replay time. No real camera is connected. The d | Permanent camera feed label (R15) | MUST STAY |
| frontend/src/pages/Help.tsx | 81 | &lt;li>Alerts are team notifications for the demo, never dispatch. Each text is only "[DEMO]", the case number an | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| frontend/src/pages/PublicSOS.tsx | 27 | &lt;span className="small">This is a demo. It does not reach any real emergency service.&lt;/span> | SOS page: states it reaches no real service | MUST STAY |

## Full inventory

| File | Line | Text | Purpose | Class |
|---|---|---|---|---|
| .env.example | 1 | # Copy to .env. All values are demo defaults; never commit a real .env. | DEMO_MODE / simulated setting | KEEP |
| .env.example | 3 | DEMO_MODE=true # false: hides demo logins; startup fails while default secret or passwords remain | DEMO_MODE / simulated setting | KEEP |
| .env.example | 4 | SECRET_KEY=change-me-demo-only | DEMO_MODE / simulated setting | KEEP |
| .env.example | 5 | DEMO_PASSWORD=demo1234 | DEMO_MODE / simulated setting | KEEP |
| .env.example | 11 | # Team alerts for the demo (R12): "[DEMO]" + case ID + link only; never dispatch. | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| .env.example | 12 | ALERT_CHANNEL=simulated # simulated \| whatsapp \| sms | DEMO_MODE / simulated setting | KEEP |
| .env.example | 24 | MEDIA_RETENTION_DAYS=7 # demo default; ERSS 2.0 reference (not a compliance claim): 1 year live, 3 years archi | DEMO_MODE / simulated setting | KEEP |
| .env.example | 27 | # Weather context, advice only: live (Open-Meteo, no key) or recorded (offline demo sample) | DEMO_MODE / simulated setting | KEEP |
| .gitignore | 1 | # Databases (incl. demo.db) and SQLite WAL/journal files | Code comment | KEEP |
| CLAUDE.md | 5 | - Never break brief section 2: everything external is a labelled SIMULATED adapter; no real dispatch; no AI tr | UI text | KEEP |
| README.md | 9 | > **This is a simulated demo.** It is not connected to any real emergency service, ambulance, hospital or came | Dial 112 line (R19) | MUST STAY |
| README.md | 11 | When the demo runs, &lt;http://localhost:5173> opens on a welcome page (`frontend/public/welcome.html`) with link | Documentation | KEEP |
| README.md | 33 | \| Citizen \| A simple report page (SOS) in the demo, with up to 3 photos and a short voice note \| | Documentation | KEEP |
| README.md | 45 | - **Camera page (simulated).** Recorded video clips stand in for cameras. A detection is only a lead, and a pe | Documentation | KEEP |
| README.md | 50 | ## What is real and what is simulated | README top disclosure / Built-Simulated table | MUST STAY |
| README.md | 52 | \| Real \| Simulated \| | README top disclosure / Built-Simulated table | MUST STAY |
| README.md | 58 | \| \| Messages and alerts (clearly marked `[DEMO]`) \| | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| README.md | 66 | 3. **Start the demo.** Type these lines and press Enter after each: | Documentation | KEEP |
| README.md | 70 | .\scripts\demo.ps1 | Documentation | KEEP |
| README.md | 72 | The first line allows the scripts in this window only. `setup` installs what the demo needs (only once; about  | Documentation | KEEP |
| README.md | 74 | 5. **Follow the on-screen guide.** Click **Open the demo** on the welcome page. The login page has a button fo | Documentation | KEEP |
| README.md | 76 | To stop the demo, press `Ctrl + C` in the PowerShell window. Next time, skip `setup` and run only the first an | Documentation | KEEP |
| README.md | 80 | The camera page shows a placeholder video by default. To fetch the open-licence demo clips, run: | Documentation | KEEP |
| README.md | 102 | - The full demo runs in about 5 minutes (271 to 304 s in our runs), after a one-time setup of 3 to 4 minutes. | Documentation | KEEP |
| README.md | 103 | - In a simulation of 100 incidents (4 random seeds), RoadResQ left **0** incidents without an owner. The basel | Documentation | KEEP |
| README.md | 105 | **Not faster:** in the same simulation, arrival times were about the same or slower. We do **not** claim faste | Honest result limit | MUST STAY |
| README.md | 111 | - Ambulances move about 60 times faster than their estimated time in the demo. | Documentation | KEEP |
| README.md | 119 | Python 3.11 or newer (tested on 3.12), FastAPI, SQLite, React with MapLibre, an OpenStreetMap road map built w | Documentation | KEEP |
| STATUS.md | 3 | Updated: 2026-12-16. Everything is a SIMULATED DEMO with SYNTHETIC DATA; nothing is dispatched. | Progress or decision record | KEEP |
| STATUS.md | 12 | \| M6 Scenario runner and demo \| DONE: gate passed \| | Progress or decision record | KEEP |
| STATUS.md | 21 | - `.gitignore` rewritten (databases incl. `demo.db`, WAL/SHM/journal, caches, venvs, `node_modules`, build out | Progress or decision record | KEEP |
| STATUS.md | 34 | - README already has one scripts table (setup, seed, dev, demo, test, experiment, build_graph). | Progress or decision record | KEEP |
| STATUS.md | 35 | - Gate: 85 tests passed (78 s); `scripts/demo.py --exit --pause 0 --delay 0` exit 0 in 191 s; `git status` sho | Progress or decision record | KEEP |
| STATUS.md | 39 | - `DEMO_MODE` (default `true`): quick-login buttons and `/api/auth/demo-users` only in demo mode. With `DEMO_M | Progress or decision record | KEEP |
| STATUS.md | 42 | - Tests: `tests/test_auth.py` (30 new): every role against admin, analytics, latency, candidates, crew and hos | Progress or decision record | KEEP |
| STATUS.md | 43 | - Gate: 115 tests passed; demo exit 0 in 190 s; `demo.log` has 0 `token=`. | Progress or decision record | KEEP |
| STATUS.md | 46 | - README rewritten in the required order: pitch, screenshot (`docs/screens/operator.jpg`), is / is not (not a  | Progress or decision record | KEEP |
| STATUS.md | 49 | - Gate: fresh `git clone` of `polish` into a folder with a space; `setup.ps1` exit 0 in 18 s (pip and npm cach | Progress or decision record | KEEP |
| STATUS.md | 69 | - Gate: 121 tests passed (128 s); build OK; demo exit 0 in 191 s. | Progress or decision record | KEEP |
| STATUS.md | 72 | - Shell: slim icon sidebar (Ops, Map, Care, Data, Help, Admin; filtered by role), top bar with search (case nu | Progress or decision record | KEEP |
| STATUS.md | 80 | - Gate: 121 tests passed; build OK; demo exit 0 in 186 s. | Progress or decision record | KEEP |
| STATUS.md | 83 | - `services/alerts.py`: one service, channels `simulated` (default; writes to the alerts log in the admin pane | Progress or decision record | KEEP |
| STATUS.md | 85 | - R12: text is exactly `[DEMO] RoadResQ case #&lt;id>: &lt;link>`; only numbers in `ALERT_ALLOWLIST` (checked again  | Progress or decision record | KEEP |
| STATUS.md | 86 | - Queued inside the workflow transaction and sent by a worker every 2 s, so a channel never blocks a request;  | Progress or decision record | KEEP |
| STATUS.md | 88 | - Tests: `tests/test_alerts.py` (9, mocked Twilio): prefix, ID and link only (names and plate in the descripti | Progress or decision record | KEEP |
| STATUS.md | 89 | - Gate: 130 tests passed; demo with `ALERT_CHANNEL=simulated` and no credentials exit 0 in 190 s, 10 alerts DE | Progress or decision record | KEEP |
| STATUS.md | 98 | - Demo warning not to photograph real faces or number plates. Retention `MEDIA_RETENTION_DAYS` (default 7, pur | Progress or decision record | KEEP |
| STATUS.md | 104 | - Gate: 139 tests passed; demo exit 0 in 190 s. | Progress or decision record | KEEP |
| STATUS.md | 110 | - Graph and KD-tree load at startup (as before). Indexes added for the worker and analytics queries (`CREATE I | Progress or decision record | KEEP |
| STATUS.md | 119 | - Worker ticks on the demo database (4 incidents, 163 events), before / after indexes, p50: escalation 2.08 /  | Progress or decision record | KEEP |
| STATUS.md | 120 | - Demo run after the change: 89 route searches, p50 0.9 ms (cached), p95 22.7 ms, max 44.5 ms. | Progress or decision record | KEEP |
| STATUS.md | 122 | - Gate: 139 tests passed (routing and scenario tests unchanged); demo exit 0 in 189 s. | Progress or decision record | KEEP |
| STATUS.md | 127 | \| A. Phone as unit GPS \| Done in code, browser path checked on a laptop only. Crew page "Share this phone's lo | Progress or decision record | KEEP |
| STATUS.md | 133 | Gate: 145 tests passed; demo exit 0 in 191 s. | Progress or decision record | KEEP |
| STATUS.md | 137 | - On merged main: `pytest -q` 157 passed in 146.0 s (156 s wall); `scripts/demo.py --exit --pause 0 --delay 0` | Progress or decision record | KEEP |
| STATUS.md | 140 | - Clean clone of `p10-p11`, with internet: `scripts/setup.ps1` 209 s; `scripts/test.ps1` 157 passed (pytest 14 | Progress or decision record | KEEP |
| STATUS.md | 141 | - Same clone with every outbound HTTP(S) call sent to a dead proxy (`HTTPS_PROXY=http://127.0.0.1:9`; a simula | Progress or decision record | KEEP |
| STATUS.md | 142 | - Still simulated: incidents, units, GPS (except an opted-in phone), message delivery, hospital desks, sensor/ | Progress or decision record | KEEP |
| STATUS.md | 144 | ## P10a Camera feed page: DONE (SIMULATED) | Progress or decision record | KEEP |
| STATUS.md | 145 | - 7 demo cameras (invented names and positions along the Bhubaneswar–Cuttack corridor, at least 2 km from ever | Progress or decision record | KEEP |
| STATUS.md | 148 | - Worker every 2 s posts a lead through the same intake path as the other adapters (`CameraLead`, also `POST / | Progress or decision record | KEEP |
| STATUS.md | 149 | - Camera page (operator, admin): grid with status chip and last-frame age; single view with player, permanent  | Progress or decision record | KEEP |
| STATUS.md | 150 | - Browser gate (Chrome, demo accounts): clip played in sync (replay 0:13 shown, video at 13.5 s); lead #1 appe | Progress or decision record | KEEP |
| STATUS.md | 151 | - Fix found on the way: a force-killed Vite leaves a lock whose PID Windows can reuse; `scripts/demo.py` now s | Progress or decision record | KEEP |
| STATUS.md | 152 | - Tests: `tests/test_cameras.py` (7): role guard, replay label and loop, one UNVERIFIED lead without priority  | Progress or decision record | KEEP |
| STATUS.md | 156 | - Source Open-Meteo free API. Terms read 2026-12-18/19 (open-meteo.com/en/terms, /en/licence): free for non-co | Progress or decision record | KEEP |
| STATUS.md | 159 | - Offline gate (simulated, not a real unplug): API started with `HTTPS_PROXY=http://127.0.0.1:9` so every outb | Progress or decision record | KEEP |
| STATUS.md | 160 | - Tests: `tests/test_weather.py` (5): candidate ranking, scores and ETAs identical with and without weather; o | Progress or decision record | KEEP |
| STATUS.md | 173 | ## Demo camera moment | Progress or decision record | KEEP |
| STATUS.md | 174 | - `scripts/demo.py` ends with a camera moment (about 20 s at the default pause): waits for the first lead, sho | Progress or decision record | KEEP |
| STATUS.md | 182 | - Gate: 152 tests passed; demo exit 0 in 187 s. | Progress or decision record | KEEP |
| STATUS.md | 186 | - Clean clone of branch `polish` with internet: `scripts/setup.ps1` 212 s (exit 0); `scripts/test.ps1` 145 pas | Progress or decision record | KEEP |
| STATUS.md | 187 | - Browser click-through (operator and crew, demo accounts): crew NHAI-AMB-01 accepted, departed, then "Cannot  | Progress or decision record | KEEP |
| STATUS.md | 188 | - Secrets scan (pattern search for Twilio, AWS, GitHub, Google, OpenAI keys, private keys and `TOKEN/SECRET/PA | Progress or decision record | KEEP |
| STATUS.md | 190 | ### Built / Simulated / Planned (summary) | Progress or decision record | KEEP |
| STATUS.md | 192 | - Simulated: all incidents, units, GPS (except a phone that opts in), message delivery, hospital desks, sensor | Progress or decision record | KEEP |
| STATUS.md | 204 | - Seed: 13 synthetic resources, 8 facilities (names from public listings, capability SYNTHETIC), demo users. | Progress or decision record | KEEP |
| STATUS.md | 209 | - React + Vite + TypeScript app (`frontend/`): login with role switcher, persistent SIMULATED banner and "Dial | Progress or decision record | KEEP |
| STATUS.md | 225 | - Simulated dispatch message after every assignment: delay, random loss, retry with backoff, FAILED after the  | Progress or decision record | KEEP |
| STATUS.md | 227 | - SLA timers: acknowledgement from assignment, departure from acknowledgement, arrival from departure (scaled  | Progress or decision record | KEEP |
| STATUS.md | 228 | - Escalation worker (every 5 s; 2 s since P8): level 1 at the due time, next level every 60 s up to the maximu | Progress or decision record | KEEP |
| STATUS.md | 241 | - SIMULATED intake adapters: `/api/adapters/sensor-msd`, `/ais140`, `/sim112`. Each creates an UNVERIFIED inci | Progress or decision record | KEEP |
| STATUS.md | 246 | ## M6 Scenario runner and demo: what works | Progress or decision record | KEEP |
| STATUS.md | 249 | - `scripts/demo.ps1` / `.sh`: seeds its own `demo.db` (the normal database is not touched), starts API and web | Progress or decision record | KEEP |
| STATUS.md | 251 | - Gate: the full demo ran on a fresh database with no manual step in 271 s (scenario 1 watched in Chrome). Sce | Progress or decision record | KEEP |
| STATUS.md | 257 | - `scripts/experiment.ps1` / `.sh`: SimPy simulation, 100 seeded incidents, two baselines and RoadResQ. Writes | Progress or decision record | KEEP |
| STATUS.md | 258 | - Result (simulation, 4 seeds): RoadResQ leaves no incident without an owner (baselines 10 to 23 of 100) and s | Progress or decision record | KEEP |
| STATUS.md | 259 | - Gate: the same seed gives byte-identical `summary.csv` and `incidents.csv`; the page shows the waterfall of  | Progress or decision record | KEEP |
| STATUS.md | 274 | - New documents: README, `docs/architecture.md`, `docs/api.md`, `docs/limitations.md`, `docs/demo_script.md`. | Progress or decision record | KEEP |
| STATUS.md | 275 | - Gate (Windows 11): a fresh clone, in a folder with a space in its name, ran setup (187 s), tests, demo (exit | Progress or decision record | KEEP |
| STATUS.md | 278 | ## Simulated | Progress or decision record | KEEP |
| STATUS.md | 279 | - Units in scenarios move 60 times faster than their ETA (`--speed`). Recorded arrival and delivery times of d | Progress or decision record | KEEP |
| STATUS.md | 303 | - 2026-12-16, one short demo run (scenarios 2 and 8, 218 API calls): API p50 11 ms, p95 64 ms. Matching p50 9  | Progress or decision record | KEEP |
| backend/app/adapters/sim_intake.py | 1 | """SIMULATED intake adapters. No real device, AIS-140 backend or 112/ERSS system is connected. | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/adapters/sim_intake.py | 81 | """A pre-computed detection on a SIMULATED camera clip. Only a lead: the case starts UNVERIFIED, | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/adapters/sim_intake.py | 83 | source_type = "CAMERA_SIMULATED" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/adapters/sim_intake.py | 99 | return {"location_confidence": "MEDIUM", "location_text": f"{self.camera_name} (simulated camera)"} | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/adapters/sim_notify.py | 1 | """SIMULATED notification adapter: delay, loss, retry with backoff. Nothing reaches a real person or service. | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/adapters/sim_notify.py | 76 | event, note = "DELIVERED", f"Simulated message delivered; {who} yet" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/adapters/sim_notify.py | 79 | event, note = "FAILED", f"Simulated message lost {n.retry_count + 1} times; no more retries" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/adapters/sim_notify.py | 83 | event, note = "LOST", f"Simulated message lost; retry {n.retry_count} of {cfg['max_retries']}" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/adapters/sim_notify.py | 100 | note=f"Simulated dispatch message sent to {code}; not yet acknowledged") | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/adapters.py | 1 | """SIMULATED intake adapters (push). Each creates an UNVERIFIED incident; none is linked to a real system.""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/adapters.py | 13 | router = APIRouter(prefix="/api/adapters", tags=["adapters (simulated)"]) | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/admin.py | 76 | """Read-only: simulated cameras, detection log and what people did with the leads (demo numbers).""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/admin.py | 83 | "note": "Demo numbers from simulated clips and synthetic detection labels; not a measure of real detection acc | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/auth.py | 39 | """Refuse to start outside DEMO_MODE while the public default secret or password still works.""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/auth.py | 40 | if settings.demo_mode: | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/auth.py | 43 | raise RuntimeError("DEMO_MODE=false but SECRET_KEY is the public default; set a real SECRET_KEY") | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/auth.py | 45 | or verify_password(settings.demo_password, u.password_hash)] | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/auth.py | 47 | raise RuntimeError(f"DEMO_MODE=false but {len(weak)} account(s) still use a default password; reset them") | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/auth.py | 50 | @router.get("/demo-users") | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/auth.py | 51 | def demo_users(db: Session = Depends(get_db)) -> dict: | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/auth.py | 52 | """Synthetic demo accounts for the quick-login buttons. Empty unless DEMO_MODE=true.""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/auth.py | 53 | if not settings.demo_mode: | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/auth.py | 54 | return {"demo_mode": False, "password_hint": None, "users": []} | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/auth.py | 55 | return {"demo_mode": True, "password_hint": "see DEMO_PASSWORD in .env (default demo1234)" if settings.demo_pa | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/cameras.py | 1 | """SIMULATED camera feeds: operator and admin only. Recorded clips, never live (R15); leads only (R16).""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/cameras.py | 21 | router = APIRouter(prefix="/api", tags=["cameras (simulated)"]) | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/cameras.py | 69 | """Demo control: set a simulated camera OFFLINE or DEGRADED. Audited.""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/incidents.py | 44 | """Public citizen SOS (SIMULATED DEMO). Creates an UNVERIFIED incident; dispatches nothing.""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/incidents.py | 49 | "message": "Report received for operator verification. This is a demo: dial 112 in a real emergency."} | Dial 112 line (R19) | MUST STAY |
| backend/app/api/incidents.py | 166 | """Assign or replace a unit. A SIMULATED dispatch message follows; no real service is contacted.""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/referrals.py | 45 | """Contact a facility through the SIMULATED adapter. No real hospital is contacted.""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/api/sos.py | 1 | """SOS v2 follow-up (SIMULATED DEMO): status, details and media for a citizen report, and staff media access. | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/config.py | 30 | DEFAULT_SECRET = "change-me-demo-only" | DEMO_MODE / simulated setting | KEEP |
| backend/app/config.py | 31 | DEFAULT_PASSWORD = "demo1234" | DEMO_MODE / simulated setting | KEEP |
| backend/app/config.py | 37 | self.demo_mode = os.environ.get("DEMO_MODE", "true").lower() == "true" | DEMO_MODE / simulated setting | KEEP |
| backend/app/config.py | 39 | self.demo_password = os.environ.get("DEMO_PASSWORD", DEFAULT_PASSWORD) | DEMO_MODE / simulated setting | KEEP |
| backend/app/config.py | 45 | self.alert_channel = os.environ.get("ALERT_CHANNEL", "simulated") # simulated \| whatsapp \| sms | DEMO_MODE / simulated setting | KEEP |
| backend/app/config.py | 55 | self.media_retention_days = float(os.environ.get("MEDIA_RETENTION_DAYS", "7")) # demo default; ERSS 2.0 refere | DEMO_MODE / simulated setting | KEEP |
| backend/app/main.py | 1 | """RoadResQ 2.0 API. SIMULATED DEMO: no real services are integrated or dispatched.""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/main.py | 41 | app = FastAPI(title="RoadResQ 2.0 API (SIMULATED DEMO)", version="2.0.0", lifespan=lifespan, | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/main.py | 42 | description="Coordination layer prototype. All external systems are SIMULATED adapters. " | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/main.py | 43 | "Synthetic data only. Demo only: dial 112 in a real emergency.") | Dial 112 line (R19) | MUST STAY |
| backend/app/main.py | 68 | return {"ok": True, "simulated": True, "notice": "SIMULATED DEMO / SYNTHETIC DATA"} | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/models/ops.py | 61 | """SIMULATED notification adapter records. Nothing is sent to real people.""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/models/ops.py | 117 | """Team notification for the demo (R12): "[DEMO]" + case ID + link only, allowlisted numbers only.""" | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| backend/app/models/ops.py | 125 | channel: Mapped[str] = mapped_column(String(20)) # simulated\|whatsapp\|sms | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/models/ops.py | 174 | """SIMULATED demo camera: plays a recorded clip on a loop. Never a live feed (R15).""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/models/ops.py | 187 | source_type: Mapped[str] = mapped_column(String(20), default="SIMULATED_CLIP") # SIMULATED_CLIP\|HLS\|MJPEG | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/models/resource.py | 26 | sim_gps: Mapped[str] = mapped_column(String(8), default="ok") # SIMULATED feed profile: ok\|stale\|none | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/schemas/__init__.py | 146 | source: Literal["device"] \| None = None # "device": a real phone reports for this unit; the simulated feed sto | UI text | KEEP |
| backend/app/seed.py | 1 | """Seed synthetic demo data. Usage: python -m app.seed [--reset]""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/seed.py | 44 | clip=c["clip"], detections=c["detections"], status="ONLINE", source_type="SIMULATED_CLIP", | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/seed.py | 47 | pw = hash_password(settings.demo_password) | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/seed.py | 48 | for u in policy("roles")["demo_users"]: | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/seed.py | 51 | db.add(User(username=f"resp-{r.code.lower()}", role="responder", display_name=f"Crew {r.code} (demo)", | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/seed.py | 54 | db.add(User(username=f"hosp-{f.code.lower()}", role="hospital", display_name=f"Desk {f.code} (demo)", | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/alerts.py | 1 | """Team alerts for the demo (R12). Not emergency dispatch. | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/alerts.py | 3 | Every text is "[DEMO] RoadResQ case #&lt;id>: &lt;link>" and nothing else: no names, no patient details. | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| backend/app/services/alerts.py | 6 | channel never blocks the workflow. A Twilio error falls back to the simulated channel and is logged. | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/alerts.py | 26 | PREFIX = "[DEMO]" | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| backend/app/services/alerts.py | 28 | SIM_RECIPIENT = "team (simulated)" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/alerts.py | 61 | recipients = settings.alert_allowlist or ([SIM_RECIPIENT] if channel == "simulated" else []) | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/alerts.py | 109 | elif a.channel == "simulated": | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/alerts.py | 110 | a.status, a.sent_at, a.delivered_at, a.note = "DELIVERED", now, now, "simulated: nothing left this computer" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/alerts.py | 117 | log.warning("alert %s via %s failed (%s); simulated fallback", a.id, a.channel, a.note) | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/alerts.py | 118 | db.add(Alert(created_at=now, trigger=a.trigger, incident_id=a.incident_id, channel="simulated", | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/allocation.py | 130 | The caller commits; raising leaves nothing changed. The simulated dispatch message is only queued here.""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/cameras.py | 1 | """SIMULATED camera feeds (R15, R16). Each camera loops a recorded clip; nothing connects to a real camera. | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/cameras.py | 4 | detections post leads through the same intake path as the other simulated adapters. | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/cameras.py | 29 | SOURCE = "CAMERA_SIMULATED" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/cameras.py | 30 | LABEL = "SIMULATED FEED, recorded clip" | Permanent camera feed label (R15) | MUST STAY |
| backend/app/services/cameras.py | 100 | "detections_enabled": cam.detections, "label": LABEL, "simulated": True, | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/referral.py | 77 | """Contact a facility (SIMULATED message). Replaces the current referral if there is one.""" | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/sim_gps.py | 1 | """SIMULATED GPS feed for the seeded units. No real device is read. | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/app/services/views.py | 32 | "freshness_policy": policy("freshness"), "simulated": True} | Labels simulated adapter or demo-only behaviour (brief section 2) | KEEP |
| backend/tests/conftest.py | 33 | r = c.post("/api/auth/login", json={"username": username, "password": "demo1234"}) | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_alerts.py | 1 | """P6: alerts are team notifications for the demo (R12).""" | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_alerts.py | 48 | assert body == f"[DEMO] RoadResQ case #{inc['id']}: {settings.alert_link_base}/#/incidents/{inc['id']}" | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_alerts.py | 94 | assert [(r.channel, r.status) for r in rows] == [("whatsapp", "FAILED"), ("simulated", "DELIVERED")] | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_alerts.py | 101 | def test_simulated_default_needs_no_credentials(client, op): | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_alerts.py | 102 | assert settings.alert_channel == "simulated" | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_alerts.py | 105 | assert rows[0].status == "DELIVERED" and rows[0].recipient == "team (simulated)" | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_analytics.py | 13 | """M7 gate data: the demo incident whose first crew never acknowledged.""" | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_analytics.py | 14 | Runner(client, "demo1234", sleep=tick).play("02") | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_analytics.py | 39 | Runner(client, "demo1234", sleep=tick).play("08") | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_auth.py | 1 | """P2: role boundaries, one-time SSE tickets, demo-mode credential guard.""" | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_auth.py | 55 | def test_demo_users_hidden_outside_demo_mode(client, monkeypatch): | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_auth.py | 56 | monkeypatch.setattr(settings, "demo_mode", False) | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_auth.py | 57 | assert client.get("/api/auth/demo-users").json()["users"] == [] | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_auth.py | 60 | def test_startup_refuses_default_credentials_outside_demo_mode(client, monkeypatch): | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_auth.py | 61 | monkeypatch.setattr(settings, "demo_mode", False) | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 1 | """P10a: SIMULATED camera feeds and leads (R15, R16).""" | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 31 | cam = _cam(client, op, "DEMO-CAM-01") | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 42 | assert c["label"] == "SIMULATED FEED, recorded clip" and c["simulated"] and c["source_type"] == "SIMULATED_CLI | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 44 | c = _cam(client, op, "DEMO-CAM-01") | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 57 | leads = db.scalars(select(Incident).where(Incident.source_type == "CAMERA_SIMULATED")).all() | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 63 | assert (p["camera_code"], p["clip"], p["start_s"], p["end_s"]) == ("DEMO-CAM-01", "interchange", 12.0, 18.0) | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 64 | assert p["note"] == "pre-computed, not live inference" and inc.idempotency_key == "CAMERA_SIMULATED:DEMO-CAM-0 | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 70 | cam = _cam(client, op, "DEMO-CAM-01") | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 86 | cam = _cam(client, op, "DEMO-CAM-01") | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 87 | r = client.patch(f"/api/cameras/{cam['id']}", headers=admin, json={"status": "OFFLINE", "reason": "demo: cable | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 91 | c = _cam(client, op, "DEMO-CAM-01") | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 93 | client.patch(f"/api/cameras/{cam['id']}", headers=admin, json={"status": "DEGRADED", "reason": "demo: slow lin | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 95 | assert _cam(client, op, "DEMO-CAM-01")["frame_freshness"] == "DELAYED" | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_cameras.py | 100 | cam = _cam(client, op, "DEMO-CAM-01") | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_core.py | 93 | assert public == {"/api/auth/login", "/api/auth/demo-users", "/api/health", "/api/public/sos", | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_extras.py | 22 | def test_phone_gps_stops_simulated_feed_and_goes_stale(client): | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_response.py | 44 | """Incident whose first-ranked unit has been sent (and delivered) the simulated dispatch.""" | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_routing.py | 177 | def test_simulated_gps_profiles(client): | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_scenarios.py | 23 | Runner(client, "demo1234", speed=60, sleep=tick).play(number) | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_scenarios.py | 29 | r = Runner(client, "demo1234", sleep=tick) | Test of a label, demo setting or simulated adapter | KEEP |
| backend/tests/test_scenarios.py | 42 | Runner(client, "demo1234", speed=60, sleep=sleep).drive("NHAI-AMB-01", [20.36, 85.885]) | Test of a label, demo setting or simulated adapter | KEEP |
| config/cameras.yaml | 1 | # SIMULATED camera feeds. Reference defaults, not official policy. | DEMO_MODE / simulated setting | KEEP |
| config/cameras.yaml | 2 | # Only SIMULATED_CLIP is enabled: every camera plays a recorded clip on a loop (R15). | DEMO_MODE / simulated setting | KEEP |
| config/cameras.yaml | 4 | # from the authority that owns the camera, and is out of scope for this demo. | DEMO_MODE / simulated setting | KEEP |
| config/cameras.yaml | 5 | enabled_sources: [SIMULATED_CLIP] | DEMO_MODE / simulated setting | KEEP |
| config/freshness.yaml | 1 | # Demo defaults for GPS fix freshness (seconds since last fix). | DEMO_MODE / simulated setting | KEEP |
| config/notifications.yaml | 1 | # SIMULATED notification adapter. Nothing is sent to any real person or service. Demo defaults. | DEMO_MODE / simulated setting | KEEP |
| config/roles.yaml | 3 | demo_users: | DEMO_MODE / simulated setting | KEEP |
| config/roles.yaml | 4 | - {username: operator1, role: operator, display_name: "Operator (demo)"} | DEMO_MODE / simulated setting | KEEP |
| config/roles.yaml | 5 | - {username: admin1, role: admin, display_name: "Admin (demo)"} | DEMO_MODE / simulated setting | KEEP |
| config/roles.yaml | 6 | - {username: responder1, role: responder, display_name: "Responder, any unit (demo)"} | DEMO_MODE / simulated setting | KEEP |
| config/roles.yaml | 7 | - {username: hospital1, role: hospital, display_name: "Hospital desk, any facility (demo)"} | DEMO_MODE / simulated setting | KEEP |
| config/sla.yaml | 33 | source_note: "Demo default" | DEMO_MODE / simulated setting | KEEP |
| config/sla.yaml | 39 | source_note: "Demo default" | DEMO_MODE / simulated setting | KEEP |
| config/sla.yaml | 45 | source_note: "Demo default" | DEMO_MODE / simulated setting | KEEP |
| config/sla.yaml | 51 | source_note: "Demo default" | DEMO_MODE / simulated setting | KEEP |
| data/DATA_NOTES.md | 3 | Everything in this folder is for a SIMULATED DEMO. | Synthetic data marker | KEEP |
| data/DATA_NOTES.md | 6 | `sim_gps` drives the simulated GPS feed: `ok` (regular fixes), `stale` (fixes arrive 200 s late), `none` (neve | Synthetic data marker | KEEP |
| data/DATA_NOTES.md | 13 | - `scenarios/*.json`: scripted demo scenarios played through the real HTTP API by `simulator/scenario_runner`. | Synthetic data marker | KEEP |
| data/cameras/LICENSES.md | 3 | The demo cameras play recorded clips. Nothing here is a live feed. The video files are downloaded by | Synthetic data marker | KEEP |
| data/cameras/LICENSES.md | 15 | ordinary traffic: the "possible crash" labels in `detections/` are synthetic demo labels. | Synthetic data marker | KEEP |
| data/cameras/cameras.json | 2 | "_note": "DEMO cameras. Positions, names and headings are invented. No real installation or owner is represent | Synthetic data marker | KEEP |
| data/cameras/cameras.json | 4 | {"code": "DEMO-CAM-01", "name": "Demo camera 1", "road": "NH-16, Vani Vihar side (demo)", "lat": 20.3200, "lon | Synthetic data marker | KEEP |
| data/cameras/cameras.json | 5 | {"code": "DEMO-CAM-02", "name": "Demo camera 2", "road": "Nandankanan Road (demo)", "lat": 20.3480, "lon": 85. | Synthetic data marker | KEEP |
| data/cameras/cameras.json | 6 | {"code": "DEMO-CAM-03", "name": "Demo camera 3", "road": "NH-16, north of Pahala (demo)", "lat": 20.3950, "lon | Synthetic data marker | KEEP |
| data/cameras/cameras.json | 7 | {"code": "DEMO-CAM-04", "name": "Demo camera 4", "road": "NH-16, Phulnakhara side (demo)", "lat": 20.4400, "lo | Synthetic data marker | KEEP |
| data/cameras/cameras.json | 8 | {"code": "DEMO-CAM-05", "name": "Demo camera 5", "road": "Cuttack ring road (demo)", "lat": 20.4900, "lon": 85 | Synthetic data marker | KEEP |
| data/cameras/cameras.json | 9 | {"code": "DEMO-CAM-06", "name": "Demo camera 6", "road": "Airport road (demo)", "lat": 20.2700, "lon": 85.8100 | Synthetic data marker | KEEP |
| data/cameras/cameras.json | 10 | {"code": "DEMO-CAM-07", "name": "Demo camera 7", "road": "Old Cuttack Road (demo)", "lat": 20.3000, "lon": 85. | Synthetic data marker | KEEP |
| data/cameras/detections/interchange.json | 1 | {"clip": "interchange", "note": "pre-computed, not live inference. SYNTHETIC demo label: the clip shows ordina | Synthetic data marker | KEEP |
| data/cameras/detections/lakeshore.json | 1 | {"clip": "lakeshore", "note": "pre-computed, not live inference. SYNTHETIC demo label: the clip shows ordinary | Synthetic data marker | KEEP |
| data/scenarios/04_crew_rejects.json | 7 | {"say": "{unit} rejects with a reason", "as": "resp-{unit}", "call": "POST /assignments/{assignment}/reject",  | Synthetic data marker | KEEP |
| data/scenarios/05_hospital_rejects.json | 10 | {"say": "{facility} rejects the patient", "as": "hosp-{facility}", "call": "POST /referrals/{referral}/respons | Synthetic data marker | KEEP |
| data/scenarios/06_duplicate_reports.json | 5 | {"say": "The simulated 112 adapter pushes the same crash", "as": "operator1", "call": "POST /adapters/sim112", | Synthetic data marker | KEEP |
| data/scenarios/07_multi_casualty.json | 7 | {"say": "The second patient needs a separate ambulance: operator adds a linked case", "as": "operator1", "call | Synthetic data marker | KEEP |
| data/scenarios/08_incomplete_task.json | 12 | {"say": "Operator tries to close: refused, the police step is open", "as": "operator1", "call": "POST /inciden | Synthetic data marker | KEEP |
| data/scenarios/_close.json | 3 | {"say": "Operator records the police information step", "as": "operator1", "call": "POST /tasks/{task}/complet | Synthetic data marker | KEEP |
| data/scenarios/_close.json | 4 | {"say": "Every required step is done: operator closes the case", "as": "operator1", "call": "POST /incidents/{ | Synthetic data marker | KEEP |
| data/scenarios/_confirm_location.json | 3 | {"say": "Operator confirms the location", "as": "operator1", "call": "POST /tasks/{task}/complete", "body": {" | Synthetic data marker | KEEP |
| data/scenarios/_handover.json | 2 | {"say": "{facility} accepts the patient", "as": "hosp-{facility}", "call": "POST /referrals/{referral}/respons | Synthetic data marker | KEEP |
| data/scenarios/_to_scene.json | 2 | {"say": "{unit} acknowledges the simulated dispatch", "as": "resp-{unit}", "call": "POST /assignments/{assignm | Synthetic data marker | KEEP |
| data/scenarios/_verify.json | 2 | {"say": "Operator verifies the report", "as": "operator1", "call": "POST /incidents/{id}/verify", "body": {"de | Synthetic data marker | KEEP |
| data/scenarios/_verify.json | 3 | {"say": "Operator sets the priority with a reason", "as": "operator1", "call": "POST /incidents/{id}/prioritis | Synthetic data marker | KEEP |
| data/seed_facilities.json | 2 | "_note": "Names are from public listings; coordinates are APPROXIMATE and UNVERIFIED. capability_tags and sche | Synthetic data marker | KEEP |
| data/seed_resources.json | 2 | "_note": "SYNTHETIC demo resources. Codes, positions and capabilities are invented. sim_gps controls the SIMUL | Synthetic data marker | KEEP |
| data/seed_resources.json | 4 | {"code": "NHAI-AMB-01", "name": "NHAI Highway Ambulance 01 (Pahala)", "type": "NHAI_AMBULANCE", "agency": "NHA | Synthetic data marker | KEEP |
| data/seed_resources.json | 5 | {"code": "NHAI-AMB-02", "name": "NHAI Highway Ambulance 02 (Phulnakhara)", "type": "NHAI_AMBULANCE", "agency": | Synthetic data marker | KEEP |
| data/seed_resources.json | 6 | {"code": "NHAI-AMB-03", "name": "NHAI Highway Ambulance 03 (Jagatpur)", "type": "NHAI_AMBULANCE", "agency": "N | Synthetic data marker | KEEP |
| data/seed_resources.json | 7 | {"code": "NHAI-AMB-04", "name": "NHAI Highway Ambulance 04 (Rasulgarh)", "type": "NHAI_AMBULANCE", "agency": " | Synthetic data marker | KEEP |
| data/seed_resources.json | 8 | {"code": "108-AMB-01", "name": "108 Ambulance 01 (Master Canteen)", "type": "108_AMBULANCE", "agency": "108 se | Synthetic data marker | KEEP |
| data/seed_resources.json | 9 | {"code": "108-AMB-02", "name": "108 Ambulance 02 (Patia)", "type": "108_AMBULANCE", "agency": "108 service (si | Synthetic data marker | KEEP |
| data/seed_resources.json | 10 | {"code": "108-AMB-03", "name": "108 Ambulance 03 (Old Town)", "type": "108_AMBULANCE", "agency": "108 service  | Synthetic data marker | KEEP |
| data/seed_resources.json | 11 | {"code": "108-AMB-04", "name": "108 Ambulance 04 (Buxi Bazar, Cuttack)", "type": "108_AMBULANCE", "agency": "1 | Synthetic data marker | KEEP |
| data/seed_resources.json | 12 | {"code": "108-AMB-05", "name": "108 Ambulance 05 (CDA, Cuttack)", "type": "108_AMBULANCE", "agency": "108 serv | Synthetic data marker | KEEP |
| data/seed_resources.json | 13 | {"code": "108-AMB-06", "name": "108 Ambulance 06 (Chandrasekharpur)", "type": "108_AMBULANCE", "agency": "108  | Synthetic data marker | KEEP |
| data/seed_resources.json | 14 | {"code": "PVT-AMB-01", "name": "Private Ambulance 01 (Saheed Nagar)", "type": "PRIVATE_AMBULANCE", "agency": " | Synthetic data marker | KEEP |
| data/seed_resources.json | 15 | {"code": "PATROL-01", "name": "Highway Patrol 01 (NH-16)", "type": "PATROL", "agency": "Highway patrol (simula | Synthetic data marker | KEEP |
| data/seed_resources.json | 16 | {"code": "CRANE-01", "name": "Recovery Crane 01", "type": "CRANE", "agency": "Highway recovery (simulated)", " | Synthetic data marker | KEEP |
| docs/api.md | 34 | \| `POST /adapters/sensor-msd`, `/ais140`, `/sim112` \| operator \| SIMULATED intake \| | Documentation | KEEP |
| docs/api.md | 38 | \| `GET /health`, `GET /auth/demo-users` \| public \| State, demo accounts \| | Documentation | KEEP |
| docs/architecture.md | 15 | SIM[SIMULATED adapters&lt;br/>sensor, AIS-140, 112, messages] | Documentation | KEEP |
| docs/architecture.md | 37 | \| `backend/app/adapters` \| Simulated intake and messages \| | Documentation | KEEP |
| docs/brief.md | 4 | - Goal: a FINISHED, WORKING, demo-ready platform. Not a skeleton, not a mock. Every feature listed as P0 must  | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 8 | - Never fake results. If something is simulated, say so in the UI, code comments, README and STATUS.md. | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 17 | 1. No claim of any real integration (ERSS/112, NHAI, 108, police, hospitals). Every external system is a clear | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 22 | 6. No invented live hospital bed data. Facility data is sample data with source and last_verified_at, labelled | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 24 | 8. No survival-improvement or crash-detection-accuracy claims. Report only measured prototype metrics; label s | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 36 | - Simulation: SimPy for batch experiments; a separate scenario runner plays simulated actors through the real  | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 37 | - Scripts (both .ps1 and .sh): setup, dev (starts API + web), seed, demo, test, experiment, build_graph. | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 49 | docs/{architecture.md, api.md, limitations.md, decisions.md, metrics_method.md, demo_script.md} | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 60 | Roles: operator, responder, hospital, admin. Seeded demo users; signed-token login; every endpoint enforces ro | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 70 | - freshness.yaml (demo defaults): FRESH &lt; 30 s; DELAYED 30–120 s; STALE 120–300 s; UNAVAILABLE > 300 s or no f | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 92 | - Simulated notification adapter with delay, loss and retry with backoff. | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 109 | 1. Operations dashboard: live map, incident list (state, priority, SLA countdown chip), resource markers colou | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 122 | `scripts/demo` seeds data and plays scenarios 1, 2, 5 and 8 with moving ambulances for the demo video. | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 124 | ## 15. EVALUATION (P0, simulation) | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 134 | Type hints, small modules, no dead code, clear errors, input validation with Pydantic, consistent JSON errors, | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 143 | M4 Closed loop (P0): dispatch via simulated notification adapter, acknowledge/reject/depart/arrive/transfer, r | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 147 | M6 Scenario runner and demo (P0): all P0 scenarios as scripts; simulated ambulances move along real routes; sc | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 148 | Gate: scripts/demo runs start to finish on a fresh database with no manual step. | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 150 | Gate: the experiment reproduces the same table with the same seed; the analytics page shows the waterfall for  | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 152 | M9 Hardening and submission (P0): fix bugs, remove dead code, final audit against section 2 (list any violatio | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 156 | All P0 milestones pass their gates; tests green; scripts/demo runs clean; no hard-rule violation; STATUS.md is | Brief (source of truth): rule or scope text | KEEP |
| docs/brief.md | 159 | Built and verified / Simulated / Stubbed or missing / Known bugs / Measured numbers (latency) / Next milestone | Brief (source of truth): rule or scope text | KEEP |
| docs/decisions.md | 9 | \| 3 \| Signed tokens are HMAC-signed JSON (stdlib), not a JWT library. \| No extra dependency; demo-only account | Progress or decision record | KEEP |
| docs/decisions.md | 10 | \| 4 \| SSE auth by `?token=` query parameter. \| Browser `EventSource` cannot send headers. Tokens therefore app | Progress or decision record | KEEP |
| docs/decisions.md | 15 | \| 9 \| Session token kept in `localStorage`. \| Demo with synthetic accounts; would be an httpOnly cookie in pro | Progress or decision record | KEEP |
| docs/decisions.md | 19 | \| 13 \| Required capability excludes a unit; a missing *preferred* capability (TRAUMA_KIT for P1 and P2) adds t | Progress or decision record | KEEP |
| docs/decisions.md | 21 | \| 15 \| The simulated `stale` GPS profile reports fixes 200 s late instead of stopping. \| A stopped feed would  | Progress or decision record | KEEP |
| docs/decisions.md | 27 | \| 21 \| Added an "Assign a unit" task with a 120 s demo-default timer, opened after prioritising and after a re | Progress or decision record | KEEP |
| docs/decisions.md | 31 | \| 25 \| Added a "Choose and contact a receiving facility" task (180 s demo default), opened on arrival and afte | Progress or decision record | KEEP |
| docs/decisions.md | 32 | \| 26 \| Intake adapter endpoints need the operator role. \| No machine accounts in the demo; a real integration  | Progress or decision record | KEEP |
| docs/decisions.md | 35 | \| 29 \| `scripts/demo` uses its own `demo.db` and refuses to start if port 8000 or 5173 is in use. \| It resets  | Progress or decision record | KEEP |
| docs/decisions.md | 36 | \| 30 \| Scenario units move faster than real time; timers are not accelerated. \| An 8 minute drive is too long  | Progress or decision record | KEEP |
| docs/decisions.md | 49 | \| 43 \| `DEMO_MODE=false` refuses to start while the public default secret or a default password works. \| A for | Progress or decision record | KEEP |
| docs/decisions.md | 53 | \| 47 \| Team alerts use the Twilio WhatsApp sandbox only; SMS code exists but is off. \| Indian SMS needs DLT re | Progress or decision record | KEEP |
| docs/decisions.md | 55 | \| 49 \| Alert text is only "[DEMO]", the case number and a link. \| R12: a forwarded message must reveal nothing | Progress or decision record | KEEP |
| docs/decisions.md | 57 | \| 51 \| Uploads are a raw request body, one file per request; photos are re-encoded with Pillow, voice notes on | Progress or decision record | KEEP |
| docs/decisions.md | 61 | \| 55 \| Web Push is planned, not built. \| Needs push service worker, VAPID keys and subscriptions; the simulate | Progress or decision record | KEEP |
| docs/decisions.md | 66 | \| 60 \| Weather from Open-Meteo free API: non-commercial, &lt;10,000 calls/day, &lt;5,000/hour, &lt;600/minute, CC BY 4. | Progress or decision record | KEEP |
| docs/demo_script.md | 1 | # Demo script: two minutes | Documentation | KEEP |
| docs/demo_script.md | 7 | 2. Run `.\scripts\demo.ps1 2 --delay 45`. | Documentation | KEEP |
| docs/demo_script.md | 8 | 3. Open &lt;http://localhost:5173> and click **Operator (demo)**. The banner "SIMULATED DEMO / SYNTHETIC DATA" mu | Demo script now names the footer line | SHRINK |
| docs/demo_script.md | 15 | \| 0:00 \| Dashboard, the incident appears \| "This is a simulation; nothing real is dispatched. A crash is repor | Documentation | KEEP |
| docs/demo_script.md | 31 | - **Experiment:** "In a simulation of 100 incidents, none was left without an owner; with simple dispatch rule | Documentation | KEEP |
| docs/demo_script.md | 37 | - Arrival times from the demo: the units drive 60 times too fast. | Documentation | KEEP |
| docs/design.md | 10 | - The "SIMULATED DEMO" banner and the "Dial 112" footer are on every screen in both themes. | Design note now names the footer line | SHRINK |
| docs/design.md | 45 | \| Simulated banner \| 11.94 \| 11.94 \| `#ffd54a` \| `#1d1d1d` \| | Contrast table row regenerated | SHRINK |
| docs/limitations.md | 6 | - Comparison figures come from a simulation with assumed delays and failure rates ([metrics_method.md](metrics | States a real limit | MUST STAY |
| docs/limitations.md | 24 | - **Camera feeds:** every camera is simulated and plays a recorded open-licence clip of Chicago traffic (480p) | States a real limit | MUST STAY |
| docs/limitations.md | 32 | - Security is at demo level, see [technical.md](technical.md). | States a real limit | MUST STAY |
| docs/metrics_method.md | 6 | 2. **Simulation experiment** (`simulator/experiment/run.py`, results in `simulator/results/`): a SimPy model t | Documentation | KEEP |
| docs/metrics_method.md | 10 | ## Simulation experiment | Documentation | KEEP |
| docs/metrics_method.md | 67 | `summary.csv`, `incidents.csv` and the charts repeat exactly for the same seed. `latency.csv` holds wall-clock | Documentation | KEEP |
| docs/metrics_method.md | 76 | - Scenario ambulances move 60 times faster than their ETA, so arrival and delivery figures of demo incidents a | Documentation | KEEP |
| docs/technical.md | 1 | # RoadResQ 2.0: developer guide (SIMULATED DEMO) | Documentation | KEEP |
| docs/technical.md | 5 | ![Operator console during the demo](screens/operator.jpg) | Documentation | KEEP |
| docs/technical.md | 7 | > **No real service is contacted or dispatched.** All data is synthetic and every external system is a simulat | Dial 112 line (R19) | MUST STAY |
| docs/technical.md | 24 | .\scripts\demo.ps1 # fresh demo database, both servers, scripted scenarios | Documentation | KEEP |
| docs/technical.md | 27 | Linux, macOS or Git Bash: `bash scripts/setup.sh` then `bash scripts/demo.sh`. | Documentation | KEEP |
| docs/technical.md | 29 | Open &lt;http://localhost:5173>, click **Operator (demo)** and watch. Ctrl+C stops the servers. | Documentation | KEEP |
| docs/technical.md | 38 | \| `seed` \| **Deletes** the data in `roadresq.db` and loads the demo data \| | Documentation | KEEP |
| docs/technical.md | 40 | \| `demo` \| Fresh `demo.db`, both servers, scenarios 1, 2, 5 and 8 (about 5 min). Stop `dev` first. Options: sc | Documentation | KEEP |
| docs/technical.md | 42 | \| `experiment` \| Batch simulation; writes to `simulator/results/` \| | Documentation | KEEP |
| docs/technical.md | 44 | \| `fetch_clips` \| Downloads the two open-licence demo camera clips (optional: without them the camera page sho | Documentation | KEEP |
| docs/technical.md | 48 | ## Built, simulated, planned | Documentation | KEEP |
| docs/technical.md | 50 | \| Area \| Built \| Simulated \| Planned, not built \| | Documentation | KEEP |
| docs/technical.md | 53 | \| Accounts \| Login with four roles, role landing pages, route guards on API and UI, one-time stream tickets, d | Documentation | KEEP |
| docs/technical.md | 58 | \| Team alerts \| One alert service: simulated channel (default), Twilio WhatsApp sandbox (optional); allowlist, | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| docs/technical.md | 68 | \| Weather \| Rain, wind, visibility and temperature near a case or camera from Open-Meteo (CC BY 4.0), advice o | Documentation | KEEP |
| docs/technical.md | 69 | \| Camera feeds \| Camera page, map layer, leads that a person opens or dismisses, admin detection log \| Every c | Documentation | KEEP |
| docs/technical.md | 83 | SIMULATED adapters: sensor, AIS-140, 112, messages | Documentation | KEEP |
| docs/technical.md | 89 | ## Demo accounts | Documentation | KEEP |
| docs/technical.md | 91 | Quick-login buttons appear only when `DEMO_MODE=true` (default). Password: `demo1234` unless you changed `DEMO | Documentation | KEEP |
| docs/technical.md | 102 | From `scripts/experiment` (SimPy, 100 synthetic incidents, 4 seeds). **A simulation with assumed delays and fa | Documentation | KEEP |
| docs/technical.md | 104 | \| Over 4 seeds (simulation) \| RoadResQ \| Baselines \| | Documentation | KEEP |
| docs/technical.md | 112 | Measured on one Windows 11 laptop (see [STATUS.md](../STATUS.md)): API p50 11 ms, p95 64 ms in a demo run; POS | Documentation | KEEP |
| docs/technical.md | 125 | \| `DEMO_MODE` \| `true` \| Shows demo quick-login buttons. `false` refuses to start while the default secret or  | Documentation | KEEP |
| docs/technical.md | 126 | \| `WEATHER_MODE` \| `live` \| `recorded` serves a labelled recorded weather sample (offline demo); weather is ad | Documentation | KEEP |
| docs/technical.md | 127 | \| `SECRET_KEY` \| `change-me-demo-only` \| Signs login tokens. Change it before anyone else can reach the server | Documentation | KEEP |
| docs/technical.md | 128 | \| `DEMO_PASSWORD` \| `demo1234` \| Password of all demo accounts; used when seeding \| | Documentation | KEEP |
| docs/technical.md | 134 | \| `START_WORKERS` \| `true` \| Background jobs: timers, messages, simulated GPS \| | Documentation | KEEP |
| docs/technical.md | 135 | \| `MEDIA_DIR`, `MEDIA_RETENTION_DAYS`, `UPLOAD_RATE_LIMIT_PER_MIN` \| `uploads/`, `7`, `10` \| Citizen media sto | Documentation | KEEP |
| docs/technical.md | 136 | \| `ALERT_CHANNEL`, `ALERT_ALLOWLIST`, `ALERT_MAX_PER_HOUR`, `ALERT_LINK_BASE`, `ALERT_SMS_ENABLED`, `TWILIO_*` | Documentation | KEEP |
| docs/technical.md | 142 | Phone browsers allow location and the microphone only over HTTPS (or on `localhost`). To try the SOS page, voi | Documentation | KEEP |
| docs/technical.md | 146 | Alerts are team notifications for the demo, not emergency dispatch. With the default `ALERT_CHANNEL=simulated` | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| docs/technical.md | 165 | Choose with `.\scripts\demo.ps1 7 9 10`. Options: `--speed`, `--pause`, `--delay`, `--exit`. The timed two-min | Documentation | KEEP |
| docs/technical.md | 187 | - **Time limits:** NHAI service levels as reported in August 2026, not verified; the others are demo defaults. | Documentation | KEEP |
| frontend/index.html | 8 | &lt;title>RoadResQ 2.0 (SIMULATED DEMO)&lt;/title> | UI text | KEEP |
| frontend/package-lock.json | 1101 | "integrity": "sha512-ar+Ju7LmcN0Jo4FpL4hpFybwNG9/3A/Br5KW2n2jyODg3MEZXaDYADdemoNS+BDNfMgKvylJLj4S5tyRActuAg==" | UI text | KEEP |
| frontend/public/manifest.webmanifest | 2 | "name": "RoadResQ 2.0 (SIMULATED DEMO)", | UI text | KEEP |
| frontend/public/manifest.webmanifest | 3 | "short_name": "RoadResQ demo", | UI text | KEEP |
| frontend/public/welcome.html | 7 | &lt;meta name="description" content="RoadResQ 2.0: a simulated coordination and proof layer on top of 112, 1033 a | UI text | KEEP |
| frontend/public/welcome.html | 51 | &lt;div class="banner">Simulated demo. Not connected to any real emergency service. In a real emergency, dial 112 | Top red banner removed; footer line 'Prototype with simulated data. In a real emergency, dial 112.' | SHRINK |
| frontend/public/welcome.html | 64 | &lt;div class="btns">&lt;a class="btn p" href="/#/login">Open the demo&lt;/a>&lt;a class="btn s" href="/#/sos">Report a cr | UI text | KEEP |
| frontend/public/welcome.html | 67 | &lt;p class="mute" style="font-size:16px;margin-bottom:8px">Example case, simulated data&lt;/p> | Sample card caption on the landing page | MUST STAY |
| frontend/public/welcome.html | 114 | &lt;div>&lt;h2 style="font-size:30px;margin-bottom:12px">What we measured, and what we did not&lt;/h2>&lt;p class="mute">I | UI text | KEEP |
| frontend/public/welcome.html | 115 | &lt;div class="warnbox">&lt;b>Not faster&lt;/b>&lt;p class="mute">In the same simulation, arrival times were about the sam | UI text | KEEP |
| frontend/public/welcome.html | 126 | &lt;div class="card">&lt;div class="step">Citizen&lt;/div>&lt;p class="mute">Report a crash with the demo SOS form. No rea | UI text | KEEP |
| frontend/public/welcome.html | 129 | &lt;p class="mute" style="margin-top:20px">On the login page, pick the demo account for the role you want. Demo p | Demo accounts switch (DEMO_MODE) | KEEP |
| frontend/public/welcome.html | 134 | &lt;p>Prototype for the Road Safety Innovation Challenge and Hackathon 2027. All people, vehicles and cameras sho | Duplicate footer sentence removed | REMOVE |
| frontend/src/App.tsx | 138 | &lt;div className="banner" role="note">SIMULATED DEMO / SYNTHETIC DATA&lt;/div> | Top banner removed; replaced by the one footer line 'Prototype. Data is simulated. In an emergency, dial 112.' | SHRINK |
| frontend/src/App.tsx | 177 | &lt;footer>&lt;strong>Dial 112 in a real emergency.&lt;/strong> Demo only: no real services are contacted or dispatched | Footer now the single notice + OSM credit | SHRINK |
| frontend/src/api/types.ts | 77 | /** SIMULATED message to a crew or a hospital. */ | Code comment | KEEP |
| frontend/src/components/Candidates.tsx | 155 | {busy ? "Saving…" : unit ? `Assign ${unit.resource.code} (simulated)` : "Select a unit"} | Button text now 'Assign <unit>' | REMOVE |
| frontend/src/components/Chips.tsx | 54 | return &lt;>{DISPATCH_TEXT[d.delivery_status](who)}{d.retry_count > 0 && ` (${d.retry_count} ${d.retry_count ===  | UI text | KEEP |
| frontend/src/components/Chips.tsx | 59 | /** SLA countdown for the next due task. Uses the server's seconds_left (server clock may be simulated). */ | Code comment | KEEP |
| frontend/src/components/MapView.tsx | 81 | cameras?: MapPoint[]; // SIMULATED demo cameras, with view direction | Code comment | KEEP |
| frontend/src/components/MapView.tsx | 248 | {cameras.length > 0 && &lt;div>&lt;span className="dot" style={{ background: "#0072b2" }} /> demo camera (simulated, | Camera is simulated (R15 context, UI text) | MUST STAY |
| frontend/src/components/PhoneGps.tsx | 7 | /** This phone reports the unit's position. The simulated feed stops for the unit; if fixes stop, | Code comment | KEEP |
| frontend/src/components/Referral.tsx | 11 | ["Contacted (simulated)", at(r.contacted_at)], | UI text | KEEP |
| frontend/src/pages/Admin.tsx | 71 | &lt;h2>Camera feeds (simulated) and leads&lt;/h2> | Heading now 'Camera feeds and leads' | REMOVE |
| frontend/src/pages/Admin.tsx | 75 | &lt;tbody>{cams.cameras.map((c) => &lt;tr key={c.id}>&lt;td>{c.code}&lt;/td>&lt;td>{c.road}&lt;/td>&lt;td>{c.status.toLowerCase()}&lt; | Camera is simulated (R15 context, UI text) | MUST STAY |
| frontend/src/pages/Admin.tsx | 85 | &lt;h2>Team alerts (demo notifications, not dispatch)&lt;/h2> | R12 wording: alerts are demo team notifications | MUST STAY |
| frontend/src/pages/Cameras.tsx | 23 | export const camPoint = (c: Camera): MapPoint => ({ id: c.id, lat: c.lat, lon: c.lon, heading: c.heading, labe | Camera is simulated (R15 context, UI text) | MUST STAY |
| frontend/src/pages/Cameras.tsx | 117 | &lt;h1>Camera feeds &lt;span className="chip state">SIMULATED: recorded clips, demo cameras&lt;/span>&lt;/h1> | Removed heading chip; every feed keeps 'SIMULATED FEED, recorded clip' | REMOVE |
| frontend/src/pages/Cameras.tsx | 140 | {c.detections_enabled && &lt;span className="small muted">Pre-computed detections attached (demo)&lt;/span>} | UI text | KEEP |
| frontend/src/pages/Dashboard.tsx | 35 | .then((cs) => setCams(cs.map((c) => ({ id: c.id, lat: c.lat, lon: c.lon, heading: c.heading, label: `${c.code} | Camera is simulated (R15 context, UI text) | MUST STAY |
| frontend/src/pages/Dashboard.tsx | 103 | return [{ id: r.id, lat: r.last_lat, lon: r.last_lon, color: FCOLOR[f.state], label: `${r.code} (simulated): $ | Unit map tooltip no longer repeats '(simulated)' | REMOVE |
| frontend/src/pages/FacilityPage.tsx | 32 | Facility data is a simulated sample: no live bed or capacity data. Nothing is preselected. | States a real limit (no live bed data) | MUST STAY |
| frontend/src/pages/FacilityPage.tsx | 52 | &lt;td className="small muted">{o.facility.source}. Last verified: {o.facility.last_verified_at ? new Date(o.faci | Per-row repeat removed; page intro still says data is a simulated sample | REMOVE |
| frontend/src/pages/FacilityPage.tsx | 61 | submitLabel="Contact facility (simulated)" | Button text now 'Contact facility' | REMOVE |
| frontend/src/pages/Help.tsx | 62 | &lt;p>Every feed says "SIMULATED FEED, recorded clip" and shows a replay time. No real camera is connected. The d | Permanent camera feed label (R15) | MUST STAY |
| frontend/src/pages/Help.tsx | 66 | &lt;p>The demo clips show ordinary traffic, so most leads are false alarms: dismiss them with a short reason. A l | UI text | KEEP |
| frontend/src/pages/Help.tsx | 79 | &lt;li>Check that demo accounts are not used outside a demo: run with &lt;span className="mono">DEMO_MODE=false&lt;/spa | Demo accounts switch (DEMO_MODE) | KEEP |
| frontend/src/pages/Help.tsx | 81 | &lt;li>Alerts are team notifications for the demo, never dispatch. Each text is only "[DEMO]", the case number an | [DEMO] prefix on outbound team alerts (R12) | MUST STAY |
| frontend/src/pages/Hospital.tsx | 88 | /** Hospital desk. Answers are demo records; no real hospital is contacted. */ | Code comment | KEEP |
| frontend/src/pages/Hospital.tsx | 109 | &lt;p className="muted small">{session?.user.facility_id ? "Showing your facility only." : "This account can answ | Removed trailing 'Simulated demo.' (footer notice covers it) | REMOVE |
| frontend/src/pages/IncidentPage.tsx | 162 | {inc.source_payload && &lt;>&lt;dt>Source data (simulated)&lt;/dt>&lt;dd className="mono small">{Object.entries(inc.source | UI text | KEEP |
| frontend/src/pages/IncidentPage.tsx | 277 | resources={located ? [{ id: unit.id, lat: unit.last_lat!, lon: unit.last_lon!, color: FCOLOR[fresh.state], lab | Unit map tooltip no longer repeats '(simulated)' | REMOVE |
| frontend/src/pages/Login.tsx | 7 | type DemoUsers = { demo_mode: boolean; users: User[] }; | Demo accounts switch (DEMO_MODE) | KEEP |
| frontend/src/pages/Login.tsx | 9 | /** Login page. Quick-login buttons for synthetic demo accounts appear only when the API runs with DEMO_MODE=t | Code comment | KEEP |
| frontend/src/pages/Login.tsx | 11 | const [demo, setDemo] = useState&lt;DemoUsers>({ demo_mode: false, users: [] }); | Demo accounts switch (DEMO_MODE) | KEEP |
| frontend/src/pages/Login.tsx | 18 | api&lt;DemoUsers>("/auth/demo-users").then(setDemo).catch((e) => setErr(errorText(e))); | Demo accounts switch (DEMO_MODE) | KEEP |
| frontend/src/pages/Login.tsx | 35 | const byRole = (role: User["role"]) => demo.users.filter((u) => u.role === role); | UI text | KEEP |
| frontend/src/pages/Login.tsx | 48 | {demo.demo_mode && ( | Demo accounts switch (DEMO_MODE) | KEEP |
| frontend/src/pages/Login.tsx | 50 | &lt;h2>Demo accounts (DEMO_MODE)&lt;/h2> | Demo accounts switch (DEMO_MODE) | KEEP |
| frontend/src/pages/Login.tsx | 51 | &lt;p className="muted small">Synthetic accounts sharing the demo password (DEMO_PASSWORD, default &lt;span classNam | Demo accounts switch (DEMO_MODE) | KEEP |
| frontend/src/pages/Login.tsx | 58 | &lt;button key={u.id} className="secondary" disabled={busy} onClick={() => submit(u.username, "demo1234")}> | Demo accounts switch (DEMO_MODE) | KEEP |
| frontend/src/pages/Login.tsx | 68 | &lt;p className="small">Member of the public? &lt;a href="#/sos">Report a crash (demo SOS form)&lt;/a>&lt;/p> | Link now 'Report a crash (SOS form)' | REMOVE |
| frontend/src/pages/PublicSOS.tsx | 27 | &lt;span className="small">This is a demo. It does not reach any real emergency service.&lt;/span> | SOS page: states it reaches no real service | MUST STAY |
| frontend/src/pages/PublicSOS.tsx | 79 | &lt;h1>Report a road crash (demo)&lt;/h1> | Heading now 'Report a road crash' | REMOVE |
| frontend/src/pages/PublicSOS.tsx | 89 | &lt;p className="small muted">Pressing SOS shares your phone location with the demo control room after a 5-second | UI text | KEEP |
| frontend/src/pages/PublicSOS.tsx | 153 | &lt;div className="alert warn small">&lt;strong>Demo:&lt;/strong> do not photograph real faces or number plates. Photos | Privacy guidance on photos | KEEP |
| frontend/src/pages/Responder.tsx | 126 | /** Crew view, mobile layout. Buttons record crew actions in the demo; nothing real is contacted. */ | Code comment | KEEP |
| frontend/src/pages/Responder.tsx | 159 | &lt;p className="muted small">{session?.user.resource_id ? "Showing your unit only." : "This account can act for  | Removed trailing 'Simulated demo.' (footer notice covers it) | REMOVE |
| frontend/src/state/auth.ts | 4 | // Token kept in localStorage: acceptable for a synthetic-data demo, not for production. | Code comment | KEEP |
| frontend/src/state/live.ts | 51 | // Event-to-dashboard delay; assumes server and browser clocks agree (same machine in the demo). | Code comment | KEEP |
| frontend/src/styles/app.css | 156 | /* P10a camera feeds (SIMULATED, recorded clips) */ | Code comment | KEEP |
| scripts/contrast_table.py | 24 | ("State chip", "ink", "STATE_BG"), ("Simulated banner", "#ffd54a", "#1d1d1d"), | Contrast row now 'Prototype notice (footer)' | SHRINK |
| scripts/demo.ps1 | 1 | # Play the SIMULATED demo story on a fresh demo database. Options: see scripts/demo.py --help. | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.ps1 | 4 | & $Py "$PSScriptRoot\demo.py" @args | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 1 | """One-command SIMULATED demo: fresh demo database, API, web app, then scenarios with moving ambulances. | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 3 | Uses demo.db, never the normal database. Servers keep running afterwards unless --exit is given. | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 25 | LOG = ROOT / "demo.log" | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 43 | """About 20 s: a simulated camera lead is waiting, the operator watches the clip and opens the case; | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 44 | an admin takes another demo camera OFFLINE, which then never shows as live (R15, R16).""" | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 45 | print("\n== Camera moment (SIMULATED feeds, recorded clips)", flush=True) | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 65 | cam = next(c for c in r.call("operator1", "GET /cameras")[1] if c["code"] == "DEMO-CAM-05") | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 66 | status, cam = r.call("admin1", f"PATCH /cameras/{cam['id']}", {"status": "OFFLINE", "reason": "demo: link down | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 69 | print(f" Admin takes DEMO-CAM-05 offline: feed frozen, shown as {cam['frame_freshness'].lower()}, never live", | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 91 | env = {**os.environ, "DATABASE_URL": f"sqlite:///{(ROOT / 'demo.db').as_posix()}", "START_WORKERS": "true"} | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 104 | print(f"\nSIMULATED DEMO / SYNTHETIC DATA. Nothing real is dispatched.\nOpen {WEB} and sign in as operator1. " | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 108 | runner = Runner(client, settings.demo_password, a.speed, a.pause) | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 112 | print("\nDemo finished: every scenario ended as expected.", flush=True) | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.py | 117 | print(f"DEMO FAILED: {e}", file=sys.stderr) | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.sh | 2 | # Play the SIMULATED demo story on a fresh demo database. Options: see scripts/demo.py --help. | Script output or comment about the simulation/demo | KEEP |
| scripts/demo.sh | 5 | exec "$PY" "$ROOT/scripts/demo.py" "$@" | Script output or comment about the simulation/demo | KEEP |
| scripts/experiment.ps1 | 1 | # Run the SIMULATION experiment; writes CSV files and charts to simulator/results. Options: --seed, --incident | Script output or comment about the simulation/demo | KEEP |
| scripts/experiment.sh | 2 | # Run the SIMULATION experiment; writes CSV files and charts to simulator/results. Options: --seed, --incident | Script output or comment about the simulation/demo | KEEP |
| scripts/fetch_clips.ps1 | 1 | # Download the open-licence demo camera clips (needs internet). Credits: data/cameras/LICENSES.md. | Script output or comment about the simulation/demo | KEEP |
| scripts/fetch_clips.py | 1 | """Download the open-licence demo clips listed in data/cameras/clips.json (needs internet; run by hand). | Script output or comment about the simulation/demo | KEEP |
| scripts/fetch_clips.py | 18 | UA = "RoadResQ-demo-clip-fetch/1.0 (educational prototype; run by hand)" # Wikimedia asks for a descriptive ag | Script output or comment about the simulation/demo | KEEP |
| scripts/fetch_clips.sh | 2 | # Download the open-licence demo camera clips (needs internet). Credits: data/cameras/LICENSES.md. | Script output or comment about the simulation/demo | KEEP |
| scripts/refresh_facilities.py | 20 | UA = "RoadResQ-demo-facility-refresh/1.0 (educational prototype; run by hand)" | Script output or comment about the simulation/demo | KEEP |
| scripts/seed.ps1 | 1 | # Reset the database and load synthetic demo data. | Script output or comment about the simulation/demo | KEEP |
| scripts/seed.sh | 2 | # Reset the database and load synthetic demo data. | Script output or comment about the simulation/demo | KEEP |
| scripts/sse_check.py | 16 | tok = httpx.post(f"{BASE}/api/auth/login", json={"username": "operator1", "password": "demo1234"}).json()["tok | Script output or comment about the simulation/demo | KEEP |
| simulator/experiment/run.py | 1 | """SIMULATION experiment: the same seeded incidents handled by three dispatch policies. Method: docs/metrics_m | Script output or comment about the simulation/demo | KEEP |
| simulator/experiment/run.py | 252 | note = f"SIMULATION with assumed delays and failure rates. {n} synthetic incidents, seed {seed}. Not field dat | Script output or comment about the simulation/demo | KEEP |
| simulator/experiment/run.py | 301 | print(f"SIMULATION, seed {a.seed}, {a.incidents} incidents. Assumed delays and failure rates; not field data.\ | Script output or comment about the simulation/demo | KEEP |
| simulator/scenario_runner/runner.py | 1 | """Play scripted scenarios (data/scenarios/*.json) through the real HTTP API, as SIMULATED actors. | Script output or comment about the simulation/demo | KEEP |
| simulator/scenario_runner/runner.py | 29 | TICK_S = 1.0 # one simulated GPS fix per second while a unit drives | Script output or comment about the simulation/demo | KEEP |
| simulator/scenario_runner/runner.py | 77 | print(f"\n== Scenario {number}: {doc['title']} (SIMULATED)", flush=True) | Script output or comment about the simulation/demo | KEEP |
| simulator/scenario_runner/runner.py | 162 | ap = argparse.ArgumentParser(description="Play SIMULATED scenarios through the RoadResQ API") | Script output or comment about the simulation/demo | KEEP |
| simulator/scenario_runner/runner.py | 169 | runner = Runner(client, os.environ.get("DEMO_PASSWORD", "demo1234"), a.speed, a.pause) | Script output or comment about the simulation/demo | KEEP |
