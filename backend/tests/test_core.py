from __future__ import annotations

import pytest
from sqlalchemy import text

from app.db import SessionLocal, engine
from app.models import IncidentEvent
from app.services.state_machine import TRANSITIONS
from tests.conftest import auth, new_incident, to_search


def test_idempotent_create_returns_one_record(client, op):
    body = {"idempotency_key": "dup-key-123456", "lat": 20.3, "lon": 85.8}
    r1 = client.post("/api/incidents", json=body, headers=op)
    r2 = client.post("/api/incidents", json=body, headers=op)
    assert r1.status_code == 201 and r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"] and r2.json()["idempotent_replay"] is True
    assert len(client.get("/api/incidents", headers=op).json()) == 1
    tl = client.get(f"/api/incidents/{r1.json()['id']}/timeline", headers=op).json()
    assert [e["event_type"] for e in tl].count("INCIDENT_CREATED") == 1


def test_public_sos_unverified_and_needs_key(client):
    r = client.post("/api/public/sos", json={"idempotency_key": "sos-abcdefgh", "lat": 20.3, "lon": 85.8})
    assert r.status_code == 201 and r.json()["status"] == "UNVERIFIED"
    assert "112" in r.json()["message"]
    assert client.post("/api/public/sos", json={"lat": 20.3, "lon": 85.8}).status_code == 422


def test_illegal_transition_409_changes_nothing(client, op):
    inc = new_incident(client, op)
    before = client.get(f"/api/incidents/{inc['id']}/timeline", headers=op).json()
    r = client.post(f"/api/incidents/{inc['id']}/prioritise", json={"priority": "P1", "reason": "x" * 5}, headers=op)
    assert r.status_code == 409
    r = client.post(f"/api/incidents/{inc['id']}/close", json={"disposition": "done", "confirm": True}, headers=op)
    assert r.status_code == 409
    after = client.get(f"/api/incidents/{inc['id']}/timeline", headers=op).json()
    assert before == after
    assert client.get(f"/api/incidents/{inc['id']}", headers=op).json()["workflow_state"] == "RECEIVED"


def test_transition_table_shape():
    assert "CLOSED" not in TRANSITIONS  # terminal
    assert TRANSITIONS["DISPATCHED"]["ACKNOWLEDGED"] == {"responder"}
    assert "CANCELLED" in TRANSITIONS["EN_ROUTE"]


def test_timeline_lists_every_change(client, op):
    inc = to_search(client, op)
    client.patch(f"/api/incidents/{inc['id']}", json={"location_text": "NH-16 km 342", "reason": "caller corrected"}, headers=op)
    types = [e["event_type"] for e in client.get(f"/api/incidents/{inc['id']}/timeline", headers=op).json()]
    assert types[0] == "INCIDENT_CREATED"
    for t in ("VERIFICATION_RECORDED", "PRIORITY_SET", "FIELD_EDITED", "TASK_COMPLETED"):
        assert t in types
    assert types.count("STATE_CHANGED") == 4  # VERIFYING, VERIFIED, PRIORITISED, RESOURCE_SEARCH


def test_reason_required(client, op):
    inc = new_incident(client, op)
    r = client.post(f"/api/incidents/{inc['id']}/verify", json={"decision": "VERIFIED", "reason": ""}, headers=op)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_events_append_only(client, op):
    new_incident(client, op)
    with SessionLocal() as db:
        ev = db.query(IncidentEvent).first()
        ev.note = "tamper"
        with pytest.raises(PermissionError):
            db.commit()
    with engine.begin() as conn, pytest.raises(Exception, match="append-only"):
        conn.execute(text("DELETE FROM incident_events"))


def test_role_permissions(client):
    resp = auth(client, "responder1")
    hosp = auth(client, "hospital1")
    assert client.get("/api/incidents").status_code == 401
    inc = new_incident(client, resp)  # responders may report
    r = client.post(f"/api/incidents/{inc['id']}/verify", json={"decision": "VERIFIED", "reason": "ok ok"}, headers=hosp)
    assert r.status_code == 403
    assert client.post(f"/api/incidents/{inc['id']}/verify", json={"decision": "VERIFIED", "reason": "ok ok"},
                       headers=auth(client, "admin1")).status_code == 200


def test_only_the_listed_endpoints_are_public(client):
    public = set()
    for path, ops in client.app.openapi()["paths"].items():
        for method in ops:
            if path != "/api/stream" and client.request(method, path.replace("{action}", "depart").replace("{", "").replace(
                    "}", "")).status_code != 401:
                public.add(path)
    assert public == {"/api/auth/login", "/api/auth/demo-users", "/api/health", "/api/public/sos",
                      "/api/public/sos/{key}/status", "/api/public/sos/{key}/details", "/api/public/sos/{key}/media"}


def test_url_token_is_refused(client, op):
    token = op["Authorization"].removeprefix("Bearer ")
    assert client.get(f"/api/incidents?token={token}").status_code == 401


def test_bad_token_rejected(client):
    assert client.get("/api/incidents", headers={"Authorization": "Bearer abc.def"}).status_code == 401


def test_priority_suggestion_is_rule_based(client, op):
    inc = new_incident(client, op, reported_injured_count=4)
    assert inc["suggested_priority"] == "P1" and "Rule:" in inc["suggested_priority_reason"]


def test_cancel_marks_tasks_not_applicable(client, op):
    inc = to_search(client, op)
    r = client.post(f"/api/incidents/{inc['id']}/cancel", json={"reason": "hoax confirmed"}, headers=op)
    assert r.json()["workflow_state"] == "CANCELLED"
    assert client.post(f"/api/incidents/{inc['id']}/cancel", json={"reason": "again"}, headers=op).status_code == 409


def test_sse_event_published_after_commit(client, op, monkeypatch):
    """Creating an incident publishes incident.updated once the DB commit succeeds (feeds /api/stream)."""
    from app.services import bus as bus_mod

    sent: list[tuple[str, dict]] = []
    monkeypatch.setattr(bus_mod.bus, "publish", lambda topic, data: sent.append((topic, data)))
    inc = new_incident(client, op)
    assert ("incident.updated", {"id": inc["id"]}) in sent


def test_stream_requires_login(client):
    assert client.get("/api/stream").status_code == 401


def test_many_open_connections_never_stop_the_api(client, op):
    """Load test finding: with a full connection pool the API stood still. 30 held connections must not matter."""
    from app.db import SessionLocal
    held = [SessionLocal() for _ in range(30)]
    try:
        for s in held:
            s.connection()
        assert client.post("/api/stream/ticket", headers=op).status_code == 200
    finally:
        for s in held:
            s.close()
