"""The SOS endpoints are open to anyone: limits on size, rate and content."""
from __future__ import annotations

import sqlite3
import uuid

import pytest

from app import db as app_db
from app.config import settings
from app.main import MAX_BODY_BYTES

GOOD = {"lat": 20.3, "lon": 85.8, "reported_injured_count": 1}


def sos(client, **kw):
    return client.post("/api/public/sos", json={"idempotency_key": f"sos-{uuid.uuid4()}", **GOOD, **kw})


@pytest.mark.parametrize("bad", [
    {"lat": 91}, {"lon": -181}, {"lat": "north"}, {"lat": None}, {"reported_injured_count": -1}, {"reported_injured_count": 201},
    {"description": "x" * 1001}, {"location_text": "x" * 301}, {"description": "a\x00b"}, {"idempotency_key": "short"},
    {"idempotency_key": "has/slash/in/it"}, {"idempotency_key": "x" * 129}, {"priority": "P1"}, {"source_type": "OPERATOR"}])
def test_bad_input_is_refused_and_nothing_is_stored(client, op, bad):
    assert sos(client, **bad).status_code == 422
    assert client.get("/api/incidents", headers=op).json() == []


def test_not_a_number_and_text_in_other_scripts(client):
    raw = '{"idempotency_key": "sos-nan-check", "lat": NaN, "lon": 85.8}'
    assert client.post("/api/public/sos", content=raw, headers={"content-type": "application/json"}).status_code == 422
    assert sos(client, description="ଦୁର୍ଘଟଣା\nदो घायल").status_code == 201


def test_rate_limits(client, monkeypatch):
    from app.auth import deps
    for limiter in (deps.sos_rate_limit, deps.details_rate_limit):
        limiter.hits.clear()
    monkeypatch.setattr(settings, "sos_rate_limit_per_min", 3)
    key = f"sos-{uuid.uuid4()}"
    assert [sos(client, idempotency_key=key).status_code for _ in range(4)] == [201, 200, 200, 429]
    change = lambda: client.post(f"/api/public/sos/{key}/details", json={"reported_injured_count": 2}).status_code  # noqa: E731
    assert [change() for _ in range(4)] == [200, 200, 200, 429]
    for limiter in (deps.sos_rate_limit, deps.details_rate_limit):
        limiter.hits.clear()


def test_large_or_unannounced_bodies_are_refused_unread(client):
    r = client.post("/api/public/sos", content=b"x" * (MAX_BODY_BYTES + 1))
    assert r.status_code == 413 and r.json()["error"]["code"] == "too_large"
    assert client.post("/api/public/sos", content=iter([b"{", b"}"])).status_code == 411


def test_locked_database_gives_a_clear_error_and_saves_nothing(client, op, monkeypatch):
    path = app_db.engine.url.database
    with app_db.engine.connect() as c:
        c.exec_driver_sql("PRAGMA busy_timeout=100")  # this pooled connection serves the next request
    monkeypatch.setattr(app_db.engine.pool, "_timeout", 1, raising=False)
    other = sqlite3.connect(path, isolation_level=None)
    other.execute("BEGIN IMMEDIATE")
    try:
        r = sos(client)
    finally:
        other.execute("ROLLBACK")
        other.close()
    assert r.status_code == 503 and r.json()["error"]["code"] == "database_unavailable"
    with app_db.engine.connect() as c:
        c.exec_driver_sql("PRAGMA busy_timeout=30000")
    assert client.get("/api/incidents", headers=op).json() == []
    assert sos(client).status_code == 201
