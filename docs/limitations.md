# Limitations

## What this prototype cannot show
- It has never been used by a control room, crew or hospital. Nothing here is evidence for real response times or patient outcomes.
- Crash detection is not part of it. The sensor adapter accepts an invented message.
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
- **Language:** English only.

## Technical limits
- One API process: live events, rate limit and jobs live in its memory.
- SQLite. PostgreSQL is untested.
- Security is at demo level, see the README.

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
