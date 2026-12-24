# Integration contract: intake and status

**SIMULATED.** No real 112/ERSS, AIS-140 or vehicle system is connected, and no official interface specification was used. This is the contract the prototype offers, so that a partner can judge it. Machine-readable: [openapi.json](openapi.json) (OpenAPI 3.1, written by `scripts/export_openapi.py`; a test fails when it is out of date).

A message only starts a case. The case is UNVERIFIED, has no priority and no unit. People decide everything after that.

## Sending a case

1. `POST /api/auth/login` with `username` and `password` returns `token`. Send it as `Authorization: Bearer <token>`. It is valid for 12 hours by default (`TOKEN_TTL_S`).
2. `POST /api/adapters/sim112` with the message below. The other adapters are `/api/adapters/ais140` and `/api/adapters/sensor-msd`.
3. Keep the returned `id` and read `GET /api/incidents/{id}` for the status, or `GET /api/incidents/{id}/timeline` for every recorded step.

The adapters need an operator account. Separate machine accounts, signed messages and push notifications back to the sender do not exist yet.

### Sample 112-style message

```json sample-112
{
  "event_id": "DEMO-112-2027-000123",
  "timestamp": "2027-01-15T18:42:10+05:30",
  "lat": 20.36,
  "lon": 85.885,
  "location_text": "NH-16 near Pahala, towards Cuttack",
  "description": "Car and two-wheeler collision, one person on the road",
  "reported_injured_count": 1
}
```

Answer: `201` and the case. The fields that matter to a sender:

```json
{
  "id": 41,
  "verification_status": "UNVERIFIED",
  "workflow_state": "RECEIVED",
  "priority": null,
  "dup_status": "NONE",
  "idempotent_replay": false
}
```

## Resending (idempotency)

- The identity of a message is `event_id` (112), `device_id` + `timestamp` (AIS-140) or `device_id` + `message_id` (sensor).
- The first message returns `201`. The same identity again returns `200`, the same `id` and `"idempotent_replay": true`. Nothing new is written.
- **A resend is not an update.** Changed content under the same identity is ignored. Corrections are made by an operator, with a reason.
- After a timeout, a lost connection or a `503`, send the same message again. This is always safe.
- For AIS-140, send the timestamp in the same form each time: the same moment written with another UTC offset counts as another message.
- Two different messages about one crash create two cases. The second is flagged (`dup_status: "FLAGGED"`) for a person to review and never merged automatically.

## Data dictionary

Unknown fields are refused, so a caller's name or phone number cannot be sent by accident.

| Field | Adapter | Required | Type and limits | Meaning |
|---|---|---|---|---|
| `timestamp` | all | yes | ISO 8601 date and time; include the UTC offset | When the source says it happened. Stored with the message; timers use the server's time of receipt |
| `lat`, `lon` | all | yes | -90 to 90, -180 to 180, WGS 84 | Position of the crash |
| `event_id` | sim112 | yes | 1 to 80 characters | The sender's own case number |
| `location_text` | sim112 | no | up to 300 characters | Landmark or address |
| `description` | sim112 | no | up to 2,000 characters | Free text. Do not put personal details here |
| `reported_injured_count` | sim112 | no, 0 | 0 to 200 | As reported, not confirmed |
| `device_id` | ais140, sensor-msd | yes | 1 to 40 characters | Device identity |
| `emergency` | ais140 | yes | must be `true` | Routine tracking packets are refused |
| `message_id` | sensor-msd | yes | integer, 0 or more | Counter of the device |
| `vehicle_type` | sensor-msd | yes | `CAR`, `TWO_WHEELER`, `BUS`, `TRUCK`, `OTHER` | |
| `trigger` | sensor-msd | yes | `AUTOMATIC`, `MANUAL` | Sensor or button |
| `occupants` | sensor-msd | no, 1 | 0 to 100 | |
| `direction_deg` | sensor-msd | no | 0 to 359 | Direction of travel |
| `position_trusted` | sensor-msd | no, true | boolean | `false` lowers the location confidence to LOW |

The sensor message is modelled on the eCall Minimum Set of Data. It is not a conforming implementation.

### Status fields

| Field | Values |
|---|---|
| `verification_status` | `UNVERIFIED`, `VERIFIED`, `REJECTED` |
| `workflow_state` | `RECEIVED`, `VERIFYING`, `VERIFIED`, `PRIORITISED`, `RESOURCE_SEARCH`, `RESOURCE_ASSIGNED`, `DISPATCHED`, `ACKNOWLEDGED`, `EN_ROUTE`, `ON_SCENE`, `PATIENT_TRANSFER`, `HANDOVER`, `CLOSED`; side states `RESOURCE_UNAVAILABLE`, `REASSIGNMENT_REQUIRED`, `ESCALATED`, `TRACKING_STALE`, `HOSPITAL_REJECTED`, `REJECTED`, `CANCELLED` |
| `priority` | `null` until a person sets `P1`, `P2` or `P3` |
| `dup_status` | `NONE`, `FLAGGED`, `CONFIRMED`, `DISMISSED` |

`DISPATCHED` means the message was sent to the crew. Only `ACKNOWLEDGED` means that a crew has accepted. All times in answers are UTC and end in `Z`.

## Errors

Every error has the same form: `{"error": {"code": "...", "message": "...", "details": ...}}`.

| HTTP | Code | Meaning | What the sender does |
|---|---|---|---|
| 400 | `bad_request` | Values do not fit together | Correct it, do not repeat |
| 400 | `empty` | Upload without content | Correct it |
| 401 | `unauthorized` | No token, or it has expired | Log in again, then repeat |
| 401 | `bad_credentials` | Wrong user name or password | Stop and check the account |
| 403 | `forbidden` | The role may not do this | Stop and check the account |
| 404 | `not_found` | Unknown case or path | Check the `id` |
| 404 | `no_route` | No road route between two points | Not used by intake |
| 409 | `conflict` | The step is not possible in the current state | Read the case first |
| 411 | `length_required` | No `Content-Length` header | Add it |
| 413 | `too_large` | Body over 4 MB | Correct it |
| 415 | `unsupported_type` | Photo or voice format not accepted | Correct it |
| 422 | `validation_error` | A field is missing, unknown or out of range; `details` names it | Correct it, do not repeat |
| 429 | `rate_limited` | Too many requests from this address (public SOS only) | Wait one minute. **In an emergency, dial 112** |
| 503 | `database_unavailable` | The database did not answer within 30 s | Send the same message again |

A `500` or no answer at all is a fault of the system. Resend, and use the phone if it lasts: see [runbook.md](runbook.md).

## Checked by tests

`backend/tests/test_contract.py` sends the sample above, valid messages for each adapter, resends with changed content, and invalid messages (range, type, missing, unknown and personal fields) and checks that nothing is stored for a refused message.
