from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="roadresq-test-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["START_WORKERS"] = "false"
os.environ["SOS_RATE_LIMIT_PER_MIN"] = "1000"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402
from app.services.clock import clock  # noqa: E402

_tokens: dict[str, str] = {}


@pytest.fixture()
def client():
    clock.freeze()
    seed(reset=True)
    with TestClient(app) as c:
        yield c
    clock.reset()


def auth(c: TestClient, username: str) -> dict:
    r = c.post("/api/auth/login", json={"username": username, "password": "demo1234"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture()
def op(client):
    return auth(client, "operator1")


def new_incident(c: TestClient, headers: dict, **kw) -> dict:
    body = {"idempotency_key": uuid.uuid4().hex, "lat": 20.3600, "lon": 85.8850,
            "location_text": "NH-16 near Pahala", "reported_injured_count": 2, "description": "two-wheeler hit by truck"}
    body.update(kw)
    r = c.post("/api/incidents", json=body, headers=headers)
    assert r.status_code in (200, 201), r.text
    return r.json()


def to_search(c: TestClient, headers: dict, **kw) -> dict:
    inc = new_incident(c, headers, **kw)
    r = c.post(f"/api/incidents/{inc['id']}/verify", json={"decision": "VERIFIED", "reason": "caller confirmed"}, headers=headers)
    assert r.status_code == 200, r.text
    r = c.post(f"/api/incidents/{inc['id']}/prioritise", json={"priority": "P1", "reason": "multiple injured"}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()
