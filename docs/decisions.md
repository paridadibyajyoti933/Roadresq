# Decisions

Simplest option that obeys the hard rules (brief section 2), recorded as made.

| # | Decision | Why |
|---|----------|-----|
| 1 | Python 3.12 in the venv (brief says 3.11). | Installed interpreter; code uses nothing 3.12-only beyond 3.11 features. |
| 2 | Road graph stored as compact gzipped JSON (`data/graph/bbsr_ctc.json.gz`, ~1 MB) instead of GraphML. | Small enough to commit; loads without OSMnx at runtime, so only `build_graph` needs OSMnx. |
| 3 | Signed tokens are HMAC-signed JSON (stdlib), not a JWT library. | No extra dependency; demo-only accounts. |
| 4 | SSE auth by `?token=` query parameter. | Browser `EventSource` cannot send headers. Tokens therefore appear in access logs: acceptable for synthetic demo only. |
| 5 | In-process pub/sub bus; events published only after the DB commit. | No Redis allowed; a rolled-back change never reaches the dashboard. Single-process only. |
| 6 | Frontend uses a ~10-line hash router instead of react-router. | Five pages; no dependency needed. |
| 7 | Dashboard upserts a single incident on each `incident.updated` event (GET by id) rather than pushing full rows over SSE. | One source of truth (the REST view, role-checked); SSE stays tiny. |
| 8 | `maplibre-gl` excluded from Vite dependency pre-bundling. | Its ESM build loads its worker by relative URL; pre-bundling broke it ("Worker failed to load"). |
| 9 | Session token kept in `localStorage`. | Demo with synthetic accounts; would be an httpOnly cookie in production. |
| 10 | Map tiles from tile.openstreetmap.org (needs internet). Everything else runs offline. | Brief requires OSM raster tiles with attribution; no offline tile server in scope. |
| 11 | Unit-to-incident ETAs search the reversed graph; incident-to-facility ETAs will search the forward graph. | Brief section 3 names the reversed graph for both, but one-way roads make the two directions differ. |
| 12 | An ALS unit also satisfies a BLS requirement (`capability_implies` in `config/scoring.yaml`). | Otherwise P2 and P3 incidents would exclude the better-equipped units. |
| 13 | Required capability excludes a unit; a missing *preferred* capability (TRAUMA_KIT for P1 and P2) adds the mismatch penalty. | Gives weight w2 a meaning once units missing a required capability are already filtered out. Demo default, not policy. |
| 14 | An operator may override capability, GPS and no-route exclusions with a reason, but not availability or unit type. | The human decides, but one unit cannot serve two incidents. |
| 15 | The simulated `stale` GPS profile reports fixes 200 s late instead of stopping. | A stopped feed would turn UNAVAILABLE after 100 s, so the STALE case could not be demonstrated. |
| 16 | Snapping uses only nodes reachable in both directions (36,420 of 36,476). | Avoids false "no route" results on one-way stubs at the map edge. |
| 17 | The acknowledgement timer starts at assignment, not at "message sent". | If the message never gets out, the case must still escalate. |
| 18 | Steps tied to a workflow action (`by_action` in `config/checklists.yaml`) cannot be ticked off by hand. | "Sent" is never "done": an operator's tick must not stand in for a crew acknowledgement. |
| 19 | State changes use a conditional update (`WHERE workflow_state = <old>`). | A worker and a user can act at the same moment; the later one gets 409 instead of overwriting. |
| 20 | A manual escalation does not replace the automatic one at the due time. | Otherwise raising the alarm early would suppress the ESCALATED state. |
| 21 | Added an "Assign a unit" task with a 120 s demo-default timer, opened after prioritising and after a rejection. | Otherwise a rejected case would have no owner and no timer. |
| 22 | Facility capabilities compared per priority are set in `config/scoring.yaml` and never exclude a facility. | The operator must see the trade-off; only a human may rule a hospital out. |
| 23 | The operator may close from PATIENT_TRANSFER and HOSPITAL_REJECTED, but only with a justified exception. | Otherwise a case where the hospital desk never confirms could never be closed. The guard still blocks closure without a handover or an exception. |
| 24 | A justified exception ends the referral, releases the unit and marks handover steps NOT_APPLICABLE, not DONE. | It stands in for the handover only; police and location tasks still block. |
| 25 | Added a "Choose and contact a receiving facility" task (180 s demo default), opened on arrival and after a hospital rejection. | Otherwise a patient without a destination would have no owner and no timer. |
| 26 | Intake adapter endpoints need the operator role. | No machine accounts in the demo; a real integration would use its own credentials. |
| 27 | Sensor and AIS-140 incidents have no description; duplicate detection then uses distance and time only. | Generated text would never match a caller's words, so duplicates across channels would be missed. |
| 28 | Scenarios are JSON lists of HTTP calls with expected results; shared parts are `_*.json` files. | The runner stays generic: a new scenario needs no new code, and it can do nothing a real user could not. |
| 29 | `scripts/demo` uses its own `demo.db` and refuses to start if port 8000 or 5173 is in use. | It resets its database on every run and must never wipe working data or play into another server. |
| 30 | Scenario units move faster than real time; timers are not accelerated. | An 8 minute drive is too long for a demo; a faster server clock would make every displayed time wrong. |
| 31 | An SLA step counts as missed when its limit passed before it was done, also if it was dropped later. Steps still running, or dropped earlier, are not counted. | Otherwise replacing a silent unit would erase the miss. |
| 32 | The experiment adds a second baseline (road ETA only). | It shows how much comes from better routing and how much from timeouts and filters. |
| 33 | Experiment latency goes to its own file. | Wall-clock times differ on every run; every other output must repeat exactly. |
| 34 | Another patient of the same crash is a linked incident (`parent_id`), not a second assignment on one incident. | One state machine, checklist and closure guard per patient; closing one case cannot hide an open step of another. |
| 35 | A case may cover several patients; closure does not demand one case per patient. | One ambulance can carry two patients, and the reported number is often wrong. The page shows the number covered. |
| 36 | Offline crew steps are recorded at the time of receipt; the device time is kept in the timeline. | A device clock is not trusted, and the operator could not act on the step before it arrived. |
| 37 | Crew actions are stored on the device before sending, also when online. | A lost reply is then retried with the same key and cannot be recorded twice. |
| 38 | A reroute suggestion needs both signs: distance from the planned line and a higher road ETA. | The line cuts bends, and GPS can snap to the other carriageway; either sign alone would raise false alarms. |
| 39 | After a declined suggestion the app stays quiet for the rest of that leg. | The crew has decided; repeated prompts distract a driver. |
| 40 | `last_verified_at` of the sample facilities is empty and shown as "never". | The seed time looked like a check that nobody made, next to real hospital names. |
| 41 | A token in the URL is accepted only by `/api/stream`. | URLs end up in logs; only `EventSource` needs it. |
| 42 | The SSE stream takes a one-time ticket (30 s, single use), not the login token. Replaces #41. | `EventSource` cannot send headers; a spent ticket in an access log is useless to anyone reading it. Kept in memory: one API process only. |
| 43 | `DEMO_MODE=false` refuses to start while the public default secret or a default password works. | A forgotten demo password on a reachable server is the most likely real-world failure. |
| 44 | The crew role stays `responder` in the API and database; the UI says "Crew". | A rename touches every test, scenario and seed file for no user-visible gain. |
| 45 | Checks before choosing (location, injured count, callback) are enforced by the API for non-P1 only; P1 gets a one-tap skip with a reason code. | Cognitive forcing catches a wrong location before a unit moves, at the cost of a few seconds. A P1 case must never wait for it. |
| 46 | Time to decision runs from "options unlocked" (checks or skip; else priority set) to the first assignment, from the event log. | Viewing the options is not an event; a GET must not write to the log. |
| 47 | Team alerts use the Twilio WhatsApp sandbox only; SMS code exists but is off. | Indian SMS needs DLT registration (weeks). The sandbox needs each phone to opt in, which suits a team demo. |
| 48 | Alerts are queued in the workflow transaction and sent by a worker; Twilio is called with httpx, not the Twilio SDK. | A slow or failing channel must never block a step; one REST call does not justify a dependency. |
| 49 | Alert text is only "[DEMO]", the case number and a link. | R12: a forwarded message must reveal nothing about a patient. |
| 50 | No automated analysis of photos or voice; transcripts are typed by a person. | R13: humans look and listen. Automatic labels would read as a diagnosis. |
| 51 | Uploads are a raw request body, one file per request; photos are re-encoded with Pillow, voice notes only validated. | Avoids a multipart dependency. Re-encoding audio needs ffmpeg, which is too heavy for the demo; documented as a limit. |
| 52 | A citizen reads and extends only their own report, proven by its random idempotency key. | No citizen accounts; the key never leaves the phone except to this API. |
| 53 | Routing uses SciPy's sparse Dijkstra and a KD-tree; graph edges carry their bend points. | 8x faster uncached search for one extra dependency; the route line now follows the road. Graph load got slower (about 0.4 s), paid once at startup. |
| 54 | Admin config edits are stored as overrides in the database, not written back to YAML. | YAML stays the reviewed reference default; edits are audited and re-applied at startup. Ranges keep escalation on. |
| 55 | Web Push is planned, not built. | Needs push service worker, VAPID keys and subscriptions; the simulated alert service already covers the demo. |
| 56 | Camera clips: two CC BY-SA 4.0 Wikimedia Commons traffic clips at 480p, fetched by hand; detections are synthetic labels. | Licences verifiable through the Commons API; accident datasets had unclear redistribution terms. 480p keeps plates and faces unreadable. |
| 57 | Camera replay is derived from the clock, not decoded on the server; leads go through the normal intake with key camera+event+loop and a 15 min per-camera cooldown. | No video tooling needed; a loop cannot flood the console; a restart cannot duplicate a lead. |
| 58 | Fonts from @fontsource npm packages (Inter, Chakra Petch), bundled by Vite. | Self-hosted with licence files, no Google Fonts request, no hand-managed font files. |
| 59 | Accent became teal in both themes. | R19: teal means a person decides; contrast AA: white on teal 5.47 (light), near-black on teal 10.52 (dark). |
| 60 | Weather from Open-Meteo free API: non-commercial, <10,000 calls/day, <5,000/hour, <600/minute, CC BY 4.0 attribution (terms read 2026-12-19). | No key, terms allow this demo; rounded coordinates and a 5 min cache keep calls and exposure low. Advice only (R17). |
| 61 | 3D buildings from OpenFreeMap vector tiles (`tiles.openfreemap.org/planet`, OpenMapTiles schema, `render_height`), added as a layer only while the 3D button is on. | Free, no key or account; raster OSM base kept, so the 2D map is unchanged and makes no extra requests. |
| 62 | Code licence: MIT, chosen by the team. | Permissive; data (ODbL graph), clips and fonts keep their own licences. |
| 63 | The top "SIMULATED DEMO / SYNTHETIC DATA" banner and the "Demo only. Dial 112" footer became one sticky footer line on every screen: "Prototype. Data is simulated. In an emergency, dial 112." Changes the wording of brief section 2 rule 1, by the team's request (2026-12-23). | Banners on every screen and panel read as clutter. The label stays persistent, on every screen, AA in both themes; camera feed labels, "[DEMO]" alert text and the limits sections are unchanged. |
| 64 | Simulated units move in real time by default; fast-forward (up to 60 times) is a separate mode with a badge on every screen, used by `scripts/demo`. Replaces #30. | A viewer must never mistake a compressed drive for a real response time. |
| 65 | The shift report and the audit export read only the append-only record. | A separate counter can drift from the record or be edited. |
| 66 | Backups carry a SHA-256 chain over the record in a manifest; the chain is not stored in the live database. | It proves that a restore is complete, without a change to the schema. It does not stop somebody who can edit both files. |
| 67 | SQLite connections have no upper limit. | The load test showed a standstill: requests held connections and waited for threads, while the threads waited for connections. SQLite connections are only file handles. |
| 68 | The web app merges reloads: one at a time per list, and one more if messages arrived meanwhile. | Under load each live message started a reload before the last one was answered. |
| 69 | A new case and its verification limit are saved in one transaction. | A crash between two transactions left a case that nobody was reminded of, and a resend did not repair it. |
| 70 | The OSM hospital list is a file for review and is not loaded. | OSM does not say reliably which hospital can treat severe injuries; loading it would look like verified data. |
| 71 | No PostgreSQL support is claimed. | Without a server to test on, and with the record's database guard written for SQLite only, a claim would be a guess. |
