# Limitations

## What this prototype cannot show
- It has never been used by a control room, crew or hospital. Nothing here is evidence for real response times or patient outcomes.
- Crash detection is not part of it. The sensor adapter accepts an invented message.
- **All results come from calibrated simulations and from tests on one laptop, not from field data.** Calibrated means that some inputs come from public statistics; the rate of silent crews and most delays are guesses ([assumptions.md](assumptions.md)).
- Comparison figures come from a simulation with assumed delays and failure rates ([metrics_method.md](metrics_method.md)).
- Time limits and weights are reference defaults. They need approval by the responsible agencies.

## Known functional limits
- **ETA:** static road speeds, no live traffic. The gap between a point and the nearest mapped road is shown, not added. Outside the Bhubaneswar–Cuttack road graph a rough straight-line estimate is used.
- **Route line:** follows the stored OSM road shape; it is still a static-speed route, not live traffic.
- **Facility ETA:** starts at the crash site, also when the patient is already on the way.
- **Hospital arrival:** there is no own step; the next fact after "patient on board" is the handover.
- **Offline steps:** they count from the time of receipt, so limits show them as late. Reroute answers need a connection. Offline start needs one earlier visit, and HTTPS or `localhost`.
- **Several patients:** closing a case that covers more than one patient gives no warning.
- **No eligible unit:** the page says so and allows an override; the state `RESOURCE_UNAVAILABLE` is not set.
- **Language:** key labels in English, Odia and Hindi; everything else English only.
- **Team alerts:** Twilio WhatsApp sandbox only, and only to allowlisted team phones that joined the sandbox. Twilio SMS code is present but off: Indian SMS needs DLT registration, which takes weeks. Alerts are team notifications, not dispatch.
- **Photos and voice:** no automated analysis of any kind (no AI diagnosis, no auto-transcription); a person looks, listens and may type a transcript. Audio is size- and type-checked but not re-encoded (no encoder in the project). Real phone capture not tested.
- **Checks before choosing:** non-P1 cases must confirm location, injured count and callback before unit options unlock. This costs a few seconds per case (measured 3.0 s in the P4 walkthrough); P1 cases skip with one tap and a reason code.
- **Phone as unit GPS:** works only over HTTPS (tunnel) and only while the crew page stays open; tested on a laptop browser, not on a real phone.
- **Reach area:** static speeds, no traffic, approximate; drawn from the last known position, even if that position is stale.
- **Web Push:** planned, not built.
- **Camera feeds:** every camera is simulated and plays a recorded open-licence clip of Chicago traffic (480p). Detections are pre-computed synthetic labels: there is no detector and no real-world detection accuracy. A lead is only a lead; a person decides. Real camera integration needs written permission from the owning authority.
- **Weather:** advice only, from Open-Meteo (free, non-commercial terms). It never changes ranking, ETAs or timers. Offline it shows unavailable, stale or a labelled recorded sample.
- **3D map:** needs internet and depends on OpenFreeMap's free vector tiles; building heights are estimated where OpenStreetMap has none. Off by default.
- **Facility list from OSM:** 203 hospitals and 1 fire station on the corridor (`data/facilities_osm.json`, 2026-12-24), no ambulance station found. For review only: the app does not load it, because OSM says nothing reliable about trauma capability.
- **Reading rights:** the crew and hospital screens show their own work, but the API lets both roles read every case ([privacy.md](privacy.md)).
- **Erasure:** personal text in the append-only record cannot be removed.
- **Re-entry after an outage:** the record stamps the time of entry and cannot be back-dated ([runbook.md](runbook.md)).

## Technical limits
- One API process: live events, rate limit and jobs live in its memory.
- **Load:** see [performance.md](performance.md). One API process uses about one processor core, and the target load exceeds it.
- **SQLite only. There is no working PostgreSQL path:** `DATABASE_URL` accepts such an address, but no driver is installed, nothing was tested, and the database guard that refuses changes to the record exists only for SQLite. On PostgreSQL only the application would protect the record. The backup script also supports SQLite only.
- No limit on login attempts.
- Security is at demo level, see [technical.md](technical.md).

## What a real integration would need
None of this exists yet.

| Partner | Needed |
|---|---|
| 112/ERSS | Agreement with the state operator, the official interface and its test system, rules on who may change a case |
| NHAI and 108 ambulance operators | Vehicle list with verified capabilities, position feed, acknowledgement from the crew's own device |
| AIS-140 devices and crash sensors | Access through an approved backend, device identity, false-alarm handling |
| Hospitals | Verified capabilities, a staffed contact point, agreed meaning of "accepted" and "team ready", capacity data if offered |
| Police and the cashless treatment scheme | Official reporting path and case numbers |
| Messages | Push or SMS provider with delivery receipts, voice call as a fallback |
| Data protection | Legal basis, consent and retention rules for location and health data, access by need, audit |
| Operation | Single sign-on, HTTPS, PostgreSQL, shared event bus, monitoring, backup, round-the-clock support |
| Medical governance | Approval of priority rules, capability rules and time limits |
