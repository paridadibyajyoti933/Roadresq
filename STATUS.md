# STATUS

Updated: 2026-12-24. Everything is a SIMULATED DEMO with SYNTHETIC DATA; nothing is dispatched.

| Milestone | State |
|-----------|-------|
| M1 Core engine | DONE: gate passed |
| M2 Live console | DONE: gate passed |
| M3 Routing and ranking | DONE: gate passed |
| M4 Closed loop | DONE: gate passed |
| M5 Hospital and closure | DONE: gate passed |
| M6 Scenario runner and demo | DONE: gate passed |
| M7 Analytics and experiment | DONE: gate passed |
| M8 P1 features | DONE |
| M9 Hardening and submission | DONE: gate passed |

# Polish v2 (branch `polish`, from tag `v1.0-submittable`)

## P1 Safety net and cleanup: DONE
- Tag `v1.0-submittable` on the M9 commit; work continues on branch `polish`.
- `.gitignore` rewritten (databases incl. `demo.db`, WAL/SHM/journal, caches, venvs, `node_modules`, build output, logs, `uploads/`, `.env*` except `.env.example`, IDE and OS files). `git ls-files -ci --exclude-standard` lists nothing: no generated file was tracked.
- Dead-code scan (ruff F401/F811/F841/F821, vulture, knip):

| Candidate | Tool | Decision |
|---|---|---|
| `timedelta`, `SessionLocal`, `post` imports in `backend/tests/test_field.py` | ruff | Deleted |
| FastAPI route functions (`api/*.py`), `health`, exception handlers in `errors.py` | vulture 60% | Kept: registered by decorators |
| `_pragmas`, `_append_only`, `_flush_outbox`, `_drop_outbox` | vulture 60% | Kept: SQLAlchemy event listeners |
| ORM columns and schema fields (`contact_ref`, `mist_*`, ...) | vulture 60% | Kept: database columns, read by API serialisation |
| `frontend/public/sw.js` | knip | Kept: service worker, registered by URL at runtime |
| exported types `RouteMeta`, `Candidate`, `Facility` | knip | Kept: used inside `types.ts` |
| `simulator/results/*` | manual | Kept: final experiment results quoted in README |

- README already has one scripts table (setup, seed, dev, demo, test, experiment, build_graph).
- Gate: 85 tests passed (78 s); `scripts/demo.py --exit --pause 0 --delay 0` exit 0 in 191 s; `git status` shows no generated files.

## P2 Login and accounts: DONE
- Login page with four roles (operator, crew, hospital desk, admin; the API still calls crew `responder`). Each role lands on its own page: operator `#/`, crew `#/responder`, hospital `#/hospital`, admin `#/admin` (checked in Chrome, all four). Log out button. A refused (expired or invalid) token logs out and shows "Session ended. Please log in again." (checked in Chrome with a corrupted token).
- `DEMO_MODE` (default `true`): quick-login buttons and `/api/auth/demo-users` only in demo mode. With `DEMO_MODE=false` the API refuses to start while `SECRET_KEY` is the public default or any account still accepts the default or `DEMO_PASSWORD` password. Passwords were already PBKDF2-hashed.
- SSE: the login token is no longer accepted in any URL. The browser trades it for a one-time ticket (`POST /api/stream/ticket`, valid 30 s, single use) and opens `/api/stream?ticket=`; scripts may send the bearer header. Checked: after logins, a live connection and `scripts/sse_check.py` (46 ms), the API access log had 0 lines with `token=` and 0 token strings; it shows only spent tickets.
- Route guards: frontend refuses pages outside the role ("not available for the Crew role", checked in Chrome on `#/admin`); API already checked roles. New admin endpoint `GET /api/admin/users` (no password hashes).
- Tests: `tests/test_auth.py` (30 new): every role against admin, analytics, latency, candidates, crew and hospital endpoints; crew gets 403 on every `/api/admin/*`; ticket is one-time; token in URL refused; demo users hidden and startup refused outside demo mode.
- Gate: 115 tests passed; demo exit 0 in 190 s; `demo.log` has 0 `token=`.

## P3 README and manuals: DONE
- README rewritten in the required order: pitch, screenshot (`docs/screens/operator.jpg`), is / is not (not a replacement for 112, 108 or 1033), quickstart, one scripts table, Built / Simulated / Planned, text architecture diagram, demo accounts with landing pages, honest results (not faster), API overview, environment, limitations, references, attribution. No licence file exists yet; README says all rights reserved until one is chosen.
- In-app Help (`#/help`, also without login): operator, crew, hospital desk and admin manuals (what you see, what you do, colours, stale or late), plus `#/help/decide` "How humans decide here".
- Citizen guidance on the SOS page: placeholder "Official guidance to be added" and a link to the official 112 site; no first-aid advice written by us.
- Gate: fresh `git clone` of `polish` into a folder with a space; `setup.ps1` exit 0 in 18 s (pip and npm caches warm), `demo.ps1 --exit --pause 0 --delay 0` exit 0 in 205 s. Every local README link exists; both external links (ODbL, 112.gov.in) answered 200.

## P4 Humans decide, software advises: DONE
- Unit options: neutral ranked table, "advice only" line, no preselected row, no "recommended" badge; score parts shown per row (eta, capability, availability, uncertainty) with the why / why-not text. Excluded units collapsed.
- Close-call flag when the top two scores differ by less than `decision.close_call_gap` (default 60, `config/scoring.yaml`); stored in each assignment event.
- Data-quality badges per option: GPS freshness and fix age, distance to mapped road, ETA source (road graph or straight-line estimate). Facility options already showed "last verified" (never for the samples).
- Checks before choosing: location, injured count, callback number. Non-P1: the API refuses an assignment until all three are confirmed (`POST /incidents/{id}/decision-checks`). P1: never blocked by the API; the UI offers one-tap "Skip, urgent" reason codes (`URGENT_SKIP` event).
- Override of the first-ranked unit needs a reason: one-tap common reasons (config) or typed text; stored with who and when in the append-only log (already enforced since M3, now tested again).
- Admin "Human decisions" panel (`GET /api/admin/decisions`): override rate and reasons, median time to decision (options unlocked to first assignment), close-call rate, urgent skips, checks confirmed, "was the suggestion useful?" counts. The one-tap question appears on a closed case (`SUGGESTION_FEEDBACK` event).
- Subtractive incident page: details open only until verified and prioritised; timeline and resolved escalations collapsed.
- R11 fixes found while doing this: the verify and priority dropdowns preselected an answer (verified / the suggested priority). Both now start at "Choose…".
- Tests: `tests/test_decision.py` (6): no option selected or recommended, quality fields present; non-urgent assign refused until all checks (and skip refused for non-P1); P1 assign never blocked, skip logs code, actor and time; override without reason 400/422, with reason logged; analytics equal counts taken straight from `incident_events`; feedback only after closure. Scenario step `_assign` now confirms the checks.
- Browser walkthrough (Chrome, driven by Claude through browser automation, so faster than a person; fresh seed):

| Case | Priority set to options unlocked | Options unlocked to assignment | Choice |
|---|---|---|---|
| #1 bus and truck, P1 | 7.0 s ("Skip, urgent: Several casualties") | 14.5 s (includes a screenshot pause) | rank 1 |
| #2 scooter skid, P3 | 3.0 s (three checks) | 3.1 s | rank 2, reason "Better equipped for these injuries" |

  Admin panel afterwards: 2 assignments, override rate 50%, median time to decision 8.8 s, close calls 0.
- Gate: 121 tests passed (128 s); build OK; demo exit 0 in 191 s.

## P5 Operator console and map redesign: DONE (partly checked)
- Shell: slim icon sidebar (Ops, Map, Care, Data, Help, Admin; filtered by role), top bar with search (case number opens the case, anything else opens the map following that unit), live badge, alerts bell with the open-escalation count, language select (English, Odia, Hindi for sidebar and a few key labels only, English fallback; translations not reviewed by native speakers), dark-mode toggle saved per user. SIMULATED banner on top and "Dial 112" footer sticky on every screen, including login and SOS.
- Case page: header with ID, priority, state, patient count, SLA chip; tabs Case / Units / Care; time-per-step strip with late steps in red (from `/analytics/waterfall`); vertical event list (last 8, full timeline collapsed); the decision card (verify, priority, checks, unit table, checklist) always at the bottom of the panel; map on the right.
- Map: muted base (desaturated raster), strong magenta route, heading arrow from the last two fixes, "ETA … · no traffic" chip, follow-unit button, layer toggles (units, hospitals, routes), incidents clustered when more than 5, stale or unavailable units drawn with a pink ring and an age label at their last known position, hospital capability tag (designated / limited / unknown from the sample capabilities), collapsible legend.
- Keyboard shortcuts: `/` search, `j` next open case, Ctrl+Enter submits the focused form. Listed in Help.
- Code splitting (`npm run build`): before, one JS file of 1,398.90 kB (gzip 392.87 kB) and 76.89 kB CSS. After, initial JS 293.09 kB (gzip 89.15 kB) and 9.10 kB CSS; MapLibre 1,112.80 kB JS and 71.24 kB CSS load only with a map; Analytics 6.84 kB, Admin 2.81 kB, Help 8.51 kB on demand. No Lighthouse run.
- Screens in `docs/screens/`: login, operator, operator-dark, incident, incident-tablet (768 px), map (stale ring visible), analytics, admin-dark, help, how-humans-decide, crew, hospital, sos, sos-phone (390 px).
- Sizes checked in Chrome: 1272x621 viewport (a 1366x768 window) for every screen above; 768 px (case page) and 390 px (SOS page) in same-origin iframes, because the window could not be resized: no horizontal scroll at either width (scroll width 751 and 373 px).
- Not checked: the facility page screenshot; a real tablet or phone; screen readers.
- Gate: 121 tests passed; build OK; demo exit 0 in 186 s.

## P6 Alert service: DONE (Twilio not tested live)
- `services/alerts.py`: one service, channels `simulated` (default; writes to the alerts log in the admin panel), `whatsapp` (Twilio sandbox, optional) and `sms` (code present, refused unless `ALERT_SMS_ENABLED=true`; README and admin manual say Indian SMS needs DLT registration).
- Triggers, from the event log in one place: new unverified case, crew assignment, escalation levels 1 to 3, hospital pre-arrival notice (MIST card sent), stale unit (TRACKING_STALE).
- R12: text is exactly `[DEMO] RoadResQ case #<id>: <link>`; only numbers in `ALERT_ALLOWLIST` (checked again at send time); hourly cap `ALERT_MAX_PER_HOUR`; admin kill switch (written to the new audit log with who, old, new). Recipients are masked in the API.
- Queued inside the workflow transaction and sent by a worker every 2 s, so a channel never blocks a request; queueing cannot raise. Status SENT, DELIVERED, FAILED, BLOCKED kept separately. A Twilio error marks the row FAILED and adds a simulated DELIVERED row (`fallback_of`). Twilio delivery is not confirmed (no status callback): it stays SENT.
- `.env.example`: placeholder keys only. Admin manual: WhatsApp sandbox join steps for team phones.
- Tests: `tests/test_alerts.py` (9, mocked Twilio): prefix, ID and link only (names and plate in the description are absent); assignment trigger; allowlist enforced; no allowlist means nothing sent; cap; kill switch (403 for operator, audit row); failure falls back and no token or number in logs or API; simulated default needs no credentials; SMS off by default.
- Gate: 130 tests passed; demo with `ALERT_CHANNEL=simulated` and no credentials exit 0 in 190 s, 10 alerts DELIVERED (simulated), first text `[DEMO] RoadResQ case #1: http://localhost:5173/#/incidents/1`. `demo.log`: 0 matches for auth token or account SID patterns; `git log -p --all`: 0 matches besides the placeholders.
- Not done: a real WhatsApp message (needs your Twilio account and the sandbox join).

## P7 SOS v2 with photo and voice: DONE (not tested on a real phone)
- Send first: one large SOS button, 5 s countdown with Cancel, then the report (phone location, idempotency key) is stored in the existing IndexedDB outbox and sent; retried every 5 s and when the browser comes back online. If no location is available the page asks for coordinates instead of guessing. "Call 112" (`tel:112`) is on every SOS screen.
- Status page `#/sos/<key>`: Received, Verified, Unit assigned, On the way, and an ETA in minutes estimated from the assignment time (static speeds, no traffic), never the unit's position. The key is the reporter's proof of ownership.
- Details later on the same case: injured count (event `FIELD_EDITED` by "public"), up to 3 photos (compressed in the browser to 1280 px JPEG), one voice note up to 30 s (MediaRecorder; WebM/Opus where supported, else audio/mp4 for Safari; clear message without HTTPS or microphone).
- Server (R14): photos checked by file signature (JPEG, PNG, WebP), 3 MB, 64 to 6000 px, decoded and re-encoded as JPEG without EXIF; voice checked by signature (WebM, Ogg, MP4) and 1 MB. Max 3 photos, 1 voice, 6 MB per case. Upload rate limit 10 per minute per address (SOS keeps 5). Files in `uploads/` (gitignored), outside the web root, with random names; served only to operator and admin through `/api/media/{id}` with the bearer header. Voice notes are NOT re-encoded: there is no audio encoder in the project (known limit).
- R13: operator sees thumbnails and plays the voice note; a transcript can only be typed by a person (`TRANSCRIPT_TYPED` event). No automatic analysis.
- Demo warning not to photograph real faces or number plates. Retention `MEDIA_RETENTION_DAYS` (default 7, purge worker every 10 min); admin "Delete media" (audit log row). ERSS 2.0 values (1 year live, 3 years archive) are cited as a reference only.
- README: HTTPS tunnel note for phone location and microphone.
- Tests: `tests/test_media.py` (9): bad type 415, oversize 413, too small 400, EXIF GPS and camera maker absent from the stored file, crew and hospital get 403 (no login 401), idempotent retry gives one case, 4th photo refused, typed transcript by staff only, status has no position, retention purge, upload rate limit 429.
- Browser check (Chrome, desktop, location stubbed to avoid the permission prompt): with the API stopped, SOS stored "Not received yet"; after starting the API the outbox sent it once (1 POST in the access log, 1 incident). Injured count saved, one photo sent from the page, operator saw the thumbnail.
- Offline replay has no automated test: there are no browser tests in this project.
- Real phone through a tunnel: NOT TESTED.
- Gate: 139 tests passed; demo exit 0 in 190 s.

## P8 Routing and efficiency: DONE
- Graph rebuilt with `scripts/build_graph.py` (OSMnx 2.2.0, same bbox; the OSM download came from the local OSMnx cache, so it is the same network: 36,476 nodes, 91,036 edges). Each edge now stores its bend points; routes follow the road (example: crash at 20.36, 85.885 to NHAI-AMB-01, 167 shape points). File 1.14 MB to 2.13 MB. The build writes a temporary file and keeps the previous graph as `bbsr_ctc.json.gz.bak` (gitignored).
- Search: SciPy sparse matrix + `scipy.sparse.csgraph.dijkstra` from the incident (one search for all units), strongly connected part from `connected_components`, snapping with a `cKDTree`. Haversine fallback unchanged. New dependency: `scipy==1.18.1` (and `pillow` listed explicitly, used since P7).
- Off the event loop: every route search already runs outside it (sync FastAPI endpoints run in the thread pool; workers use `asyncio.to_thread`). No change needed.
- Graph and KD-tree load at startup (as before). Indexes added for the worker and analytics queries (`CREATE INDEX IF NOT EXISTS`, so old databases get them too); the task query plan now uses `ix_tasks_status_due`. Escalation worker interval 5 s to 2 s (tick p50 about 1 to 2 ms on the demo database).
- Benchmark `scripts/bench_routing.py` (same method as M3: 40 seeded random origins, 13 targets, path included), same machine, same graph network:

| | Before (heapq Dijkstra, grid snap) | After (SciPy, KD-tree) |
|---|---|---|
| Graph load | 816 ms | 1,259 ms (slower: larger file, matrix and tree build) |
| Uncached search p50 / p95 | 152.8 / 176.2 ms | 17.7 / 22.7 ms |
| Cached search p50 / p95 | 12.6 / 14.9 ms | 4.4 / 9.1 ms |

- Worker ticks on the demo database (4 incidents, 163 events), before / after indexes, p50: escalation 2.08 / 1.00 ms, notify 0.59 / 0.44 ms, alerts 0.81 / 0.42 ms, decision analytics 1.41 / 0.68 ms. The data is too small for indexes to matter; the difference is mostly noise and warm caches.
- Demo run after the change: 89 route searches, p50 0.9 ms (cached), p95 22.7 ms, max 44.5 ms.
- Ranking: the unit order by road ETA is identical for all 10 seeded scenario locations (before/after snapshots compared). ETA and distance to NHAI-AMB-01 from the P4 walkthrough case are unchanged (7 min 42 s, 6.8 km).
- Gate: 139 tests passed (routing and scenario tests unchanged); demo exit 0 in 189 s.

## P9 Extras
| Extra | Status | Test |
|---|---|---|
| A. Phone as unit GPS | Done in code, browser path checked on a laptop only. Crew page "Share this phone's location": `watchPosition`, sent every 10 s with fix time and `source: device`; the unit's simulated feed stops; fix age and accuracy shown; no fixes means STALE through the normal freshness rules. Needs HTTPS (tunnel note in README). Real phone NOT tested. | `test_phone_gps_stops_simulated_feed_and_goes_stale` |
| B. 10-minute reach | Done. Map page: pick a unit, roads reachable in 10 min shown in green, labelled "no traffic, approximate". One bounded SciPy search from the unit's snapped node, cached per node. Example: NHAI-AMB-01, 7,607 road segments (`docs/screens/map-reach.jpg`). | `test_reach_area_is_one_cached_search` |
| C. Dark mode | Done (P5): all screens, saved per user. Contrast now checked by a test: text and accent pairs reach WCAG AA 4.5:1 in both themes. | `test_text_contrast_meets_wcag_aa_in_both_themes` |
| D. Web Push | Planned, not built (needs a service-worker push handler, VAPID key handling and per-user subscriptions: more than modest work). | none |
| E. Admin | Done. Read-only: units, facilities, users and roles, SLA, freshness and scoring config with allowed ranges, audit log, latency table, alerts log. Editing: facility capabilities, scheme flag and "verified now"; unit status with a reason; config values. Each edit writes who, when, old and new to the audit log. Ranges are enforced; every SLA step keeps max_level of at least 1 and a time limit, so escalation cannot be switched off. Edits are stored in the database and re-applied at startup; the YAML stays the reference default. Browser check: max_level 0 refused with "must be between 1 and 5"; 2 accepted and shown in the audit log. | `test_admin_read_only_overview`, `test_config_edit_validated_and_audited`, `test_facility_and_unit_edits_audited` |

Gate: 145 tests passed; demo exit 0 in 191 s.

## Release check on main (2026-12-19)
- `polish` (P1–P11) merged into `main` (merge 0815edd before the history rewrite); the trees are identical.
- On merged main: `pytest -q` 157 passed in 146.0 s (156 s wall); `scripts/demo.py --exit --pause 0 --delay 0` exit 0 in 195 s, camera moment included.

## Final checks P10/P11 (2026-12-19)
- Clean clone of `p10-p11`, with internet: `scripts/setup.ps1` 209 s; `scripts/test.ps1` 157 passed (pytest 147.8 s); `scripts/demo.py --exit --pause 0` exit 0 in 195 s. No camera clips in the clone (not fetched): the placeholder path is what a fresh clone gets.
- Same clone with every outbound HTTP(S) call sent to a dead proxy (`HTTPS_PROXY=http://127.0.0.1:9`; a simulation of no internet, the network cable was not unplugged): 157 passed (132.7 s); demo exit 0 in 198 s. The browser was not part of this run, so map tiles were not tested offline (they need internet).
- Still simulated: incidents, units, GPS (except an opted-in phone), message delivery, hospital desks, sensor/AIS-140/112 feeds, every camera (recorded clips, synthetic detections).

## P10a Camera feed page: DONE (SIMULATED)
- 7 demo cameras (invented names and positions along the Bhubaneswar–Cuttack corridor, at least 2 km from every scenario location) play two open-licence Wikimedia Commons clips (CC BY-SA 4.0, 480p transcodes, 3.9 and 4.1 MB, downloaded by `scripts/fetch_clips`, gitignored). Credits on the page footer and in `data/cameras/LICENSES.md`. Without the clips the server makes an animated WebP labelled "SYNTHETIC PLACEHOLDER" (Pillow; no ffmpeg in the project).
- Both clips are aerial wide views of Chicago traffic (not fixed CCTV, not India) and show no crash. The "possible crash" detections are synthetic labels (`data/cameras/detections/*.json`, "pre-computed, not live inference"). Accident datasets were not used: their redistribution licences could not be confirmed.
- Timeline from the clock: replay position and loop count via the API; OFFLINE freezes at the last frame and is never FRESH or DELAYED; DEGRADED shows DELAYED (45 s lag). Status changes are admin-only and audited (`PATCH /api/cameras/{id}`). HLS and MJPEG exist only as disabled source types (`config/cameras.yaml`, needs written permission from the owning authority).
- Worker every 2 s posts a lead through the same intake path as the other adapters (`CameraLead`, also `POST /api/adapters/camera`), key camera + event + loop, at most one per camera per 15 min. Case: UNVERIFIED, no priority, injured 0, source CAMERA_SIMULATED with clip and time range. Duplicate detection unchanged (flags, never merges).
- Camera page (operator, admin): grid with status chip and last-frame age; single view with player, permanent "SIMULATED FEED, recorded clip" label, replay time, mini-map, leads with "Open case" / "Dismiss with reason" (both written to the event log; nothing preselected). Map layer "Cameras" with view direction. Camera manual in Help. Admin: camera list, detection log, opened / dismissed / confirmed / false-alarm counts (labelled demo numbers).
- Browser gate (Chrome, demo accounts): clip played in sync (replay 0:13 shown, video at 13.5 s); lead #1 appeared 2 s into the window; "Open case" → incident page, UNVERIFIED, priority not set; verified and set P2 in the UI; assignment and crew steps by API; closed in the UI with a justified exception. Lead #2 dismissed in the UI with a reason. Screenshots: `docs/screens/cameras-dark.jpg`, `camera-view-dark.jpg`, `map-cameras-dark.jpg`.
- Fix found on the way: a force-killed Vite leaves a lock whose PID Windows can reuse; `scripts/demo.py` now starts Vite with `--bypass-lock` (it already refuses to start when the port is busy).
- Tests: `tests/test_cameras.py` (7): role guard, replay label and loop, one UNVERIFIED lead without priority and no duplicate on replay, dismiss needs a reason and is logged, OFFLINE never FRESH, placeholder without downloads, no stream credentials in tracked files. Gate: 152 passed; demo exit 0 in 191 s (2 camera leads during the run, scenarios unaffected).
- Not done: real phone or real camera (by design); the browser run did not click the assignment and crew steps.

## P10b Weather context: DONE (advice only)
- Source Open-Meteo free API. Terms read 2026-12-18/19 (open-meteo.com/en/terms, /en/licence): free for non-commercial use, under 10,000 calls a day, 5,000 an hour, 600 a minute; data CC BY 4.0 with attribution. This demo is non-commercial; a commercial pilot would need their subscription.
- `services/weather.py`: sends only coordinates rounded to 0.1 degree (about 11 km) and the variable list; cache 5 min per cell; 3 s timeout; failure shows the last value as STALE with its age, or UNAVAILABLE; `WEATHER_MODE=recorded` serves `data/weather/sample.json`, labelled "recorded sample". `GET /api/weather` (operator, admin). Weather is not read by ranking, ETAs, SLA timers or suggestions (R17).
- UI: chip on the case panel and the camera view ("No rain, wind 7 km/h, visibility 2.5 km, 20.5 °C, fetched …, source Open-Meteo") plus advice chips (wet road, low visibility, strong wind). Screenshot: `docs/screens/weather-recorded-dark.jpg`.
- Offline gate (simulated, not a real unplug): API started with `HTTPS_PROXY=http://127.0.0.1:9` so every outbound call fails. Weather returned UNAVAILABLE after 4.9 s (the chip loads on its own, nothing waits for it); creating and verifying a case still worked. With `WEATHER_MODE=recorded` the chip showed "recorded sample". Map tiles still came from the browser's own connection in that run.
- Tests: `tests/test_weather.py` (5): candidate ranking, scores and ETAs identical with and without weather; outbound parameters are only rounded coordinates and variable names; failure gives UNAVAILABLE, an old value gives STALE; recorded sample labelled and makes no request; crew gets 403. Gate: 157 passed; demo exit 0 in 189 s.

## P10c Offline tools: PARTLY
- `scripts/refresh_facilities.py` written: one Overpass query for `amenity=hospital` in the road-graph area, descriptive User-Agent, writes `data/facilities_osm.json` with `last_verified: never` and no capabilities, never replaces the seed, never runs at runtime. NOT run successfully: overpass-api.de answered HTTP 502 twice on 2026-12-19; not retried further.
- `simulator/camera_detect`: PLANNED, not built. It needs a detector stack (PyTorch and a model) and crash clips with confirmed licences that were never used in training; neither is available, so no accuracy figure exists. The detections stay pre-computed synthetic labels.

## P11b 3D map: DONE (needs internet)
- 3D button on the full map (`MapView.tsx`, not on small maps): tilts to 55°, zooms to at least 15, adds OpenFreeMap building extrusion under the route and markers; off removes the layer and source and returns to flat. Off by default, so the 2D map makes no extra requests. Legend line and attribution (OpenFreeMap, OpenMapTiles, OSM) shown while on.
- Checked in Chrome on 2026-12-19 as operator on `#/map`: on shows tilted buildings, off returns flat and the attribution goes. No automated test (no browser tests in the project). Build passes.

## Licence: MIT (2026-12-19)
- `LICENSE` added (MIT, the four team members). README and `docs/technical.md` updated.

## Demo camera moment
- `scripts/demo.py` ends with a camera moment (about 20 s at the default pause): waits for the first lead, shows it, the operator "watches" the clip and opens the case (stays UNVERIFIED, no priority), an admin takes DEMO-CAM-05 offline and the feed shows as stale. Run with `--pause 1`: exit 0 in 277 s.

## P11a Dark theme and fonts: DONE
- Tokens: near-black dark theme (`--bg #0a0c0f`, `--surface #11151a`, thin `--line`, faint `--grid`), light theme kept; choice saved per user (unchanged mechanism). Teal `--accent` for operator decisions and actions (both themes), red `--danger` for late, grey `--system` for system events; event-list dots now use these three meanings. Faint 24 px grid on the page background, sentence case for workflow states (no all-caps data), no animation under `prefers-reduced-motion`.
- Fonts: Chakra Petch (headings, brand, big labels) and Inter (everything else, tabular figures), both SIL OFL 1.1, bundled from `@fontsource` packages; licences in `frontend/public/licenses/`. No request to Google Fonts (grep of `src`, `dist`, `index.html`: 0). Odia and Hindi labels fall back to system fonts.
- Contrast: `scripts/contrast_table.py` checks 19 text and chip pairs in both themes and writes the table to `docs/design.md`; all pass 4.5:1 now. Fixed failures: P1 chip (white on #d55e00, 3.87) now on #a94400; "priority not set" grey in dark (3.43) now #9ca3af. The test in `test_extras.py` runs the same check.
- Screenshots, both themes, 8 screens: `docs/screens/themes/{login,operator,camera,admin,crew,hospital,sos,help}-{light,dark}.jpg` (Chrome, 1272 px wide window, saved at 40 % scale).
- Build: initial JS 302.95 kB (gzip 92.41), CSS 30.91 kB (was 293.09 kB JS before P9/P10); woff2 files are loaded only for the characters in use.
- Gate: 152 tests passed; demo exit 0 in 187 s.
- Not checked: contrast of map tiles and of colours inside the map canvas; Lighthouse.

## Final checks (polish v2, 2026-12-18)
- Clean clone of branch `polish` with internet: `scripts/setup.ps1` 212 s (exit 0); `scripts/test.ps1` 145 passed (pytest 90.8 s, script 129 s); `scripts/demo.ps1` reached "Demo finished: every scenario ended as expected." about 285 s after start (from file times; includes server start; the script then keeps the servers up until Ctrl+C).
- Browser click-through (operator and crew, demo accounts): crew NHAI-AMB-01 accepted, departed, then "Cannot continue" with a reason; the case went back to unit search and the event list shows the reason. Second unit taken to scene by API; operator closed the case from the facility page with a justified exception (patient refused transport). First attempt was refused while two operator tasks were open ("required steps missing"); after those were done the case closed with disposition and exception shown.
- Secrets scan (pattern search for Twilio, AWS, GitHub, Google, OpenAI keys, private keys and `TOKEN/SECRET/PASSWORD=` values) on the working tree and every commit: only `.env.example` placeholders and the documented demo password `DEMO_PASSWORD=demo1234` (refused at startup when `DEMO_MODE=false`). No `.env` file was ever committed. No dedicated scanner (gitleaks) was run.

### Built / Simulated / Planned (summary)
- Built: login with four roles and guards; transparent priority and unit suggestions where humans decide (no preselection, checks before choosing, close-call flag, quality badges, override reasons, analytics); dispatch states, timers, escalation (2 s worker); crew offline app; hospital referral and handover; closure rules with justified exceptions; alert service with R12 safeguards; SOS v2 with photos and voice; SciPy road routing with real road shapes and 10-minute reach; phone GPS for a unit; admin panel with audited edits; dark mode; in-app manuals.
- Simulated: all incidents, units, GPS (except a phone that opts in), message delivery, hospital desks, sensor/AIS-140/112 feeds, default alert channel.
- Planned: Web Push; Twilio SMS (DLT); live traffic; real feeds and integrations; audio re-encoding; official citizen guidance text.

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
- `GET /api/stream` SSE (incident.updated, task.updated, resource.updated, escalation.created). Keepalive every 15 s.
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

## M4 Closed loop: what works
- Simulated dispatch message after every assignment: delay, random loss, retry with backoff, FAILED after the last retry (`config/notifications.yaml`). Sent, delivered and acknowledged are stored and shown separately. A replaced or cancelled unit gets a simulated stand-down message.
- Crew actions: acknowledge, reject (reason required), depart, arrive, transfer. Crews can act only for their own unit. A repeated or out-of-order action returns 409.
- SLA timers: acknowledgement from assignment, departure from acknowledgement, arrival from departure (scaled beyond 10 km). Assigning a unit has its own timer (demo default 120 s).
- Escalation worker (every 5 s; 2 s since P8): level 1 at the due time, next level every 60 s up to the maximum, event and simulated notification each time. It never completes the task. Manual escalation is also possible.
- TRACKING_STALE when the GPS of an en-route unit goes stale; back to EN_ROUTE when fixes return.
- Units that rejected, or never acknowledged, an incident are excluded for that incident unless the operator overrides with a reason.
- UI: responder page (mobile layout), escalation panel, checklist with countdowns, escalation list, dispatch message status.
- Gate: `tests/test_response.py` (frozen clock: nothing at 59 s, escalated at 60 s, task still PENDING). In Chrome: the escalation appeared on the dashboard without refresh, the operator replaced the unit, the new crew went from accept to transfer.

## M5 Hospital and closure: what works
- Facility options side by side: road ETA from the crash site, capability compared for the priority, scheme flag, source, last verified time and a plain-language trade-off. Nothing is preselected; a reason is always required.
- Referral flow with separate facts: contacted, message delivered, accepted or rejected (reason), MIST card, team ready, handover confirmed. Each is recorded by the role that did it, and a hospital desk can act only for its own facility.
- A facility can be contacted from crew acknowledgement on. A hospital may still reject after accepting, until the handover.
- After a rejection the operator gets a timed task and the remaining facilities first; the rejecting one is listed last with its reason. The MIST card moves to the next facility.
- Handover needs acceptance, MIST card and team ready. It releases the ambulance; the case stays open.
- Closure is blocked with the exact missing steps. A justified exception replaces only the hospital handover; other open tasks still block.
- SIMULATED intake adapters: `/api/adapters/sensor-msd`, `/ais140`, `/sim112`. Each creates an UNVERIFIED incident; a resend returns the same record.
- Duplicate review: both reports side by side, operator decides, both stay on record.
- UI: facility and closure page, hospital panel, MIST form on the responder page.
- Gate: `tests/test_referral.py`. In Chrome: first hospital rejected, second accepted, MIST, team ready, handover, close refused with two open tasks, then closed after both were done.

## M6 Scenario runner and demo: what works
- `data/scenarios/*.json`: scenarios 1, 2, 3, 4, 5, 6 and 8, played by `simulator/scenario_runner/runner.py` through the real HTTP API as each role. A step that does not end as expected stops the run with the reason.
- Units drive along the computed road route and send one GPS fix per second.
- `scripts/demo.ps1` / `.sh`: seeds its own `demo.db` (the normal database is not touched), starts API and web app, plays 1, 2, 5 and 8. Options: other scenario numbers, `--speed`, `--pause`, `--delay`, `--exit`.
- Incident page: the route line leads to the facility once the patient is on board.
- Gate: the full demo ran on a fresh database with no manual step in 271 s (scenario 1 watched in Chrome). Scenarios 3, 4 and 6 also ran live. `tests/test_scenarios.py` plays every scenario with a frozen clock.

## M7 Analytics and experiment: what works
- `/api/analytics/lifecycle`, `/sla`, `/waterfall/{id}` and `/api/metrics/latency` (operator, admin), all read from stored events, tasks and metrics.
- Analytics page: time per stage for one incident with the steps that passed their limit, SLA pass rates, ERSS-style stages, acknowledgement delay, stale-GPS detections, cases correctly left open, latency table.
- The browser reports its event-to-dashboard delay (at most one sample per 10 s), so it is stored and shown.
- `scripts/experiment.ps1` / `.sh`: SimPy simulation, 100 seeded incidents, two baselines and RoadResQ. Writes CSV files and charts to `simulator/results/`. Method, assumptions and limits: `docs/metrics_method.md`.
- Result (simulation, 4 seeds): RoadResQ leaves no incident without an owner (baselines 10 to 23 of 100) and sends a capable unit more often. It is NOT faster: median acknowledgement is 5 to 10 s slower and median arrival is about the same or slower.
- Gate: the same seed gives byte-identical `summary.csv` and `incidents.csv`; the page shows the waterfall of the demo incident (checked in Chrome).

## M8 P1 features: what works
- Crew app works without a connection: every crew step, rejection and MIST card is stored in IndexedDB first, then sent in order. Waiting steps are marked NOT SENT YET; the operator keeps seeing the last confirmed state. A step the API refuses stays visible until the crew dismisses it.
- Replay is safe: each tap has a key, and the API records it once. A step received more than 10 s late gets a RECORDED_OFFLINE event with the device time and the time of receipt.
- The web app is installable and starts without a connection after the first visit (service worker, last assignment list kept on the device until sign-out).
- Several patients: the operator adds a linked case per patient. Each has its own unit, hospital, checklist and closure; cases of one crash link to each other.
- Reroute suggestion: a unit more than 300 m off its planned route whose road ETA rose by more than 60 s gets a suggestion (`reroute` in `config/scoring.yaml`). The crew accepts or declines; nothing is applied by itself.
- Scenarios 7 (two patients), 9 (connectivity loss and replay) and 10 (route deviation).
- Checked: `tests/test_field.py`; scenarios 7, 9 and 10 ran live. In Chrome with API and web server stopped: two crew steps stored, page reloaded offline, then both replayed in order, once each, after the restart. Linked case and reroute card were also clicked through.

## M9 Hardening and submission: what was done
- Audit against brief section 2. One violation found and fixed: the hospital page showed a road time without its provider (rule 7).
- Two weak points fixed: sample facilities showed the seed time as "last verified" and now show "never"; a login token in the URL is now accepted only by the live stream.
- Dead settings removed (`SIM_CLOCK_ENABLED`, the unread coverage weight). `setup.ps1` stops with a clear message when a step fails; `dev.ps1` also stops the API's child process.
- New documents: README, `docs/architecture.md`, `docs/api.md`, `docs/limitations.md`, `docs/demo_script.md`.
- Gate (Windows 11): a fresh clone, in a folder with a space in its name, ran setup (187 s), tests, demo (exit 0, 287 s), seed, dev and scenario 3 using only the README commands. Scenario 2, the two-minute story, took 1 min 54 s from report to closure and was followed in Chrome.
- Not tested: Linux and macOS; a computer without Python or npm caches.

## Simulated
- Units in scenarios move in real time by default. `scripts/demo` uses fast-forward (60 times, `--speed`), with a badge on every screen. Its recorded arrival and delivery times of demo incidents are therefore compressed: they are not evidence for any service level. The 60 s acknowledgement wait in scenario 2 is real time.
- Notifications: nothing is sent to any person or device unless an admin configures the optional Twilio WhatsApp sandbox with allowlisted team phones.
- GPS: a background worker gives seeded units a new fix about every 15–20 s (`ok`), 200 s late (`stale`) or never (`none`). Units move only when a scenario drives them.
- All intake is synthetic; no real 112/ERSS, NHAI, 108, police or hospital connection.

## Stubbed or missing
- The RESOURCE_UNAVAILABLE state is never entered automatically; with no eligible unit the UI says so and allows an override.
- The crew has no separate "arrived at hospital" step; the next recorded fact after "patient on board" is the hospital's handover.
- A case has one unit, one referral and one MIST card. Each further patient who needs a separate unit gets a linked case.

## Known issues
- Steps stored offline count at the time of receipt, so SLA figures show them as late. The device time is only in the timeline.
- Accepting or declining a reroute needs a connection; it is not stored offline.
- There is no warning when a case covering several patients is closed; the incident page shows how many patients a case covers.
- The service worker stays registered for `localhost:5173` in the browser. It only serves stored copies when that address does not answer.
- Map tiles need internet.
- ETAs exclude the gap between a point and its nearest mapped road; the gap is shown and scored.
- An escalation appears up to 2 s after the due time (worker interval).
- Facility ETAs start at the crash site, also when the patient is already on the way (labelled in the UI).
- Rate limiter, workers and SSE bus are in-process; run one API process only.

## Measured numbers (this prototype, local machine)
- POST incident API time: ~15 ms (curl). SSE delivery: 10–26 ms. POST to dashboard row: 83–97 ms.
- Route search, 13 targets, 36k-node graph (40 random origins), since P8: p50 17.7 ms, p95 22.7 ms uncached; p50 4.4 ms cached. Graph load at startup: 1.26 s. (Before P8: p50 161 ms, p95 192 ms; see P8.)
- 2026-12-16, one short demo run (scenarios 2 and 8, 218 API calls): API p50 11 ms, p95 64 ms. Matching p50 9 ms, max 181 ms (7 samples). Incident persistence 1.4 and 13.7 ms (2 samples). Server publish to browser: 1 ms (1 sample, same machine).
- Experiment run, 879 routing searches, cached and uncached: see `simulator/results/latency.csv`.

# Evidence pass (branch `evidence-pass`, 2026-12-23)

## Label tidy: DONE
- Inventory of every "simulated", "simulation", "demo" or "[DEMO]" line: `docs/labels.md`. 450 hits: 12 removed (repeats in headings, buttons, map tooltips, paragraphs), 7 shrunk (banners and the docs describing them), 28 must stay, 403 kept (identifiers, simulated-adapter labels, comments, tests, records). README had no duplicate to remove.
- The top banner and the separate footer became one sticky footer line on every screen: "Prototype. Data is simulated. In an emergency, dial 112." Contrast 18.47:1 light, 15.06:1 dark (`scripts/contrast_table.py`, 19 pairs, 0 below 4.5). Decision 63 records the change to brief section 2 rule 1.
- Landing page: top red banner removed; footer line "Prototype with simulated data. In a real emergency, dial 112."; sample card caption kept.
- Unchanged: "SIMULATED FEED, recorded clip" on every camera feed, "[DEMO]" alert text, the Built / Simulated table, the Limits sections.
- Checked in Chrome (1272 px wide): login, operator, camera grid, camera view, admin, crew, hospital desk, SOS and Help each show the notice once and one footer with 112, no banner, notice 16 px high (one line); camera view shows "SIMULATED FEED, recorded clip"; dark theme text rgb(230,233,238) on rgb(17,21,26). Not checked at phone width.
- Tests: `tests/test_labels.py` (6) reads the source, because the repo has no browser test runner: every listed screen renders inside the one shell with one notice and one footer, no screen repeats it, the notice is one line and AA, the landing page footer, the camera label, the "[DEMO]" prefix.

## Evidence file: DONE
- `docs/evidence.md`: 16 rows, 13 checked, 3 unverified (Uttarakhand 108 study and Meghalaya 108 evaluation: connection timed out from two networks; MoRTH 2023 edition: link now opens the ministry's web app). The 2023 road figures are checked in the official 2024 edition instead.
- Corrections found while checking: the "IIT Madras 108 report" is a Madras Christian College report for the Tamil Nadu Health System Reform Programme, hosted on an IIT Madras site. 31.2% is the National Highways share of accidents in 2023; their share of deaths is 36.5%. The Odisha Assembly item gives a 30-minute standard, not 20.
- README has an "Evidence" section.

## Simulation sensitivity: DONE
- The silent-crew rate is `silent_rate` in `config/simulation.yaml` (default 0.15, unchanged). The published seed-2027 `summary.csv` is byte-identical after the change. RoadResQ's logic is unchanged.
- `scripts/sim_sensitivity` (`.ps1`/`.sh`) runs 30 seeds × 100 incidents at silent rates 0, 0.05, 0.15 and 0.30 (5 min 20 s, 8 processes) and writes `results/sensitivity.csv` and `docs/simulation_sensitivity.md`.

| Silent rate | Without an owner, median (min–max): straight line / road ETA / RoadResQ | Median ack, s | Median arrival, s |
|---|---|---|---|
| 0 | 0 (0–0) / 0 (0–0) / 0 (0–0) | 67.8 / 67.6 / 68.4 | 895 / 862 / 935 |
| 0.05 | 5 (0–13) / 5 (1–9) / 0 (0–0) | 67.3 / 67.8 / 68.6 | 879 / 839 / 944 |
| 0.15 | 14 (8–23) / 15 (10–24) / 0 (0–0) | 67.8 / 67.4 / 72.6 | 881 / 833 / 996 |
| 0.30 | 28.5 (23–38) / 30 (20–38) / 0 (0–0) | 67.4 / 67.6 / 79.6 | 837 / 818 / 1050 |

- With no silent crews the ownership advantage disappears. RoadResQ's median arrival is later in all four settings (+40 to +212 s against the straight-line baseline).
- Why acknowledgement is slower (0.15, same 2,281 incidents acknowledged under all policies, mean seconds): waiting out a silent or slow crew +13.3, waiting for an eligible unit +6.1, crew answer time −2.6, operator 0 (same draw). Selection effect: medians 68.0 vs 71.5 s on the same incidents, 67.8 vs 72.8 s on all acknowledged ones. The real app's decision checks are not modelled; they would add a few seconds to RoadResQ.
- Replaces the old "4 seeds, 0 versus 10 to 23" figure in README, landing page, technical guide and demo script.
- Tests: `tests/test_simulation.py` (2): rate from config; no silent crews means nothing stuck and the acknowledgement parts add up.

## Gate
- 165 tests passed (59 s). `npm run build` OK. `scripts/demo.sh --exit --pause 0 --delay 0` exit 0 in 181 s.

# Realism (branch `realism`, 2026-12-24)

Results come from calibrated simulations and from tests on one laptop (18 logical CPUs, 16.6 GB RAM, Windows 11), not from the field.

| Phase | State |
|---|---|
| 1 Real data | DONE: OSM hospital list, sources with licences, `docs/assumptions.md`. No openly licensed location-level accident data found; district and state totals used |
| 2 Calibrated scenarios, real-time mode | DONE: `scripts/run_scenarios`, `docs/simulation.md`; real time is the default, fast-forward has a badge |
| 3 Shift report | DONE: page, CSV, PDF, all from the append-only record |
| 4 Load and failure tests | PARTLY: load and failure tests done, **soak test valid for 100 minutes of the planned 4 hours** (the laptop slept), full run still to do. PostgreSQL does not work and is documented as a gap |
| 5 Security and privacy | DONE: role matrix, audits (`docs/technical.md`), SOS limits, `docs/privacy.md`, record export |
| 6 Contract and runbook | DONE: `docs/openapi.json`, `docs/integration.md`, contract tests, `docs/runbook.md`, `docs/manuals/` |
| 7 Case reconstructions | DONE: three in `docs/cases/`, illustrative only |

## Measured
- Load, 50 users, p50 / p95: 188 / 624 ms at 100 incidents per hour, 433 / 980 ms at 250, 1,660 / 3,273 ms at 500. 0 errors in 56,032 requests. **At 500 the API uses a whole core and is too slow.**
- Soak, 60 incidents per hour, 100 minutes: API memory 240 MB (first quarter) to 236 MB (last quarter), 99 of 101 cases closed and 2 in work, no failed case request. Answer times and errors of the open pages were lost with the stopped run.
- Failure tests: 33 of 33 checks passed; restart in 8.7 s.
- Calibrated simulation, 30 seeds, 456 incidents per method and scenario: without an owner RoadResQ 0, baselines 58 to 66; RoadResQ's median arrival 1.6 to 2.9 minutes later than the straight-line baseline.

## Gate
- 242 tests passed (six parallel parts, the longest 68 s), `npm run build` OK, `scripts/demo.sh --exit --pause 0 --delay 0` exit 0.
- Not checked in a browser in this phase: the merged reloads of the dashboard, crew and hospital pages.
