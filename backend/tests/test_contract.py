"""Integration contract: the published OpenAPI file, the documented example and the rules of docs/integration.md."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

from tests.conftest import auth

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import export_openapi  # noqa: E402

DOC = (ROOT / "docs" / "integration.md").read_text(encoding="utf-8")
SAMPLE = json.loads(re.search(r"```json sample-112\n(.*?)```", DOC, re.S).group(1))
AT = {"timestamp": "2026-12-16T10:00:00+05:30", "lat": 20.36, "lon": 85.885}
VALID = {
    "sim112": SAMPLE,
    "sensor-msd": {**AT, "device_id": "SIM-1", "message_id": 7, "vehicle_type": "CAR", "trigger": "AUTOMATIC"},
    "ais140": {**AT, "device_id": "SIM-2", "emergency": True},
}


def test_the_published_openapi_file_is_current(client):
    assert json.loads(export_openapi.FILE.read_text(encoding="utf-8")) == export_openapi.contract(client.app), \
        "run: python scripts/export_openapi.py"


@pytest.mark.parametrize("path", VALID)
def test_valid_payload_starts_unverified_and_a_resend_adds_nothing(client, op, path):
    url, body = f"/api/adapters/{path}", VALID[path]
    first = client.post(url, json=body, headers=op)
    assert first.status_code == 201, first.text
    inc = first.json()
    assert (inc["verification_status"], inc["workflow_state"], inc["priority"], inc["assignment"]) == ("UNVERIFIED", "RECEIVED", None, None)
    again = client.post(url, json={**body, "lat": body["lat"] + .01}, headers=op)  # same identity, changed content
    assert (again.status_code, again.json()["idempotent_replay"]) == (200, True)
    assert (again.json()["id"], again.json()["lat"]) == (inc["id"], body["lat"])
    assert len(client.get("/api/incidents", headers=op).json()) == 1


BAD = [(p, k, v) for p in VALID for k, v in (("lat", 91), ("lon", "east"), ("lat", None), ("timestamp", "yesterday"),
                                             ("priority", "P1"), ("caller_phone", "0000000000"))]
BAD += [("sim112", "event_id", ""), ("sim112", "event_id", "x" * 81), ("sim112", "reported_injured_count", -1),
        ("sim112", "description", "x" * 2001), ("sensor-msd", "vehicle_type", "PLANE"), ("sensor-msd", "message_id", -1),
        ("sensor-msd", "occupants", 101), ("sensor-msd", "direction_deg", 360), ("ais140", "emergency", False), ("ais140", "device_id", "")]


@pytest.mark.parametrize("path,field,value", BAD)
def test_invalid_payload_is_refused_with_the_field_and_stores_nothing(client, op, path, field, value):
    r = client.post(f"/api/adapters/{path}", json={**VALID[path], field: value}, headers=op)
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "validation_error" and any(field in d["loc"] for d in err["details"])
    assert client.get("/api/incidents", headers=op).json() == []


@pytest.mark.parametrize("path", VALID)
def test_every_required_field_is_required(client, op, path):
    schema = client.app.openapi()["components"]["schemas"]
    required = schema[{"sim112": "Sim112", "sensor-msd": "SensorMsd", "ais140": "Ais140Sos"}[path]]["required"]
    for field in required:
        body = {k: v for k, v in VALID[path].items() if k != field}
        assert client.post(f"/api/adapters/{path}", json=body, headers=op).status_code == 422, field


def test_refused_callers_and_broken_json(client, op):
    url = "/api/adapters/sim112"
    assert client.post(url, json=SAMPLE).status_code == 401
    assert client.post(url, json=SAMPLE, headers=auth(client, "hospital1")).status_code == 403
    assert client.post(url, content="{not json", headers={**op, "content-type": "application/json"}).status_code == 422


def test_every_error_code_in_the_code_is_documented():
    code = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "backend" / "app").rglob("*.py"))
    used = set(re.findall(r'(?:ApiError|reply)\(\d+, "([a-z_]+)"', code)) | {"validation_error"}
    assert used <= set(re.findall(r"^\| \d+ \| `([a-z_]+)`", DOC, re.M))


def test_a_case_always_has_its_first_timer(client, op, monkeypatch):
    """Whatever fails after the case is saved, its verification limit is saved with it."""
    from app.services import dedup
    monkeypatch.setattr(dedup, "check", lambda *_: (_ for _ in ()).throw(RuntimeError("crash")))
    with pytest.raises(RuntimeError):
        client.post("/api/adapters/sim112", json=SAMPLE, headers=op)
    inc = client.get("/api/incidents", headers=op).json()[0]
    tasks = client.get(f"/api/incidents/{inc['id']}/tasks", headers=op).json()
    assert [t["key"] for t in tasks if t["due_at"]] == ["verify_incident"]
