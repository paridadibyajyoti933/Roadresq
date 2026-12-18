"""P2: role boundaries, one-time SSE tickets, demo-mode credential guard."""
from __future__ import annotations

import pytest

from app.api import auth as auth_api
from app.auth.security import make_ticket, use_ticket
from app.config import settings
from app.db import SessionLocal
from tests.conftest import auth

ROLES = {"operator": "operator1", "crew": "responder1", "hospital": "hospital1", "admin": "admin1"}
# (method, path, roles allowed): one representative endpoint per role-gated area
BOUNDARIES = [
    ("GET", "/api/admin/users", {"admin"}),
    ("GET", "/api/analytics/sla", {"operator", "admin"}),
    ("GET", "/api/metrics/latency", {"operator", "admin"}),
    ("GET", "/api/incidents/1/candidates", {"operator", "admin"}),
    ("GET", "/api/assignments", {"crew", "admin"}),
    ("GET", "/api/referrals", {"hospital", "admin"}),
]


@pytest.mark.parametrize("method,path,allowed", BOUNDARIES)
@pytest.mark.parametrize("role", ROLES)
def test_role_boundary(client, role, method, path, allowed):
    code = client.request(method, path, headers=auth(client, ROLES[role])).status_code
    assert (code != 403) == (role in allowed), (role, path, code)


def test_crew_cannot_reach_any_admin_endpoint(client):
    crew = auth(client, "responder1")
    ops = [(m, p) for p, d in client.app.openapi()["paths"].items() if p.startswith("/api/admin") for m in d]
    assert ops and all(client.request(m, p, headers=crew, json={}).status_code == 403 for m, p in ops)


def test_admin_users_hides_password_hash(client):
    users = client.get("/api/admin/users", headers=auth(client, "admin1")).json()
    assert users and all("password_hash" not in u for u in users)


def test_ticket_is_one_time():
    t = make_ticket(7)
    assert use_ticket(t) == 7 and use_ticket(t) is None


def test_stream_refuses_token_in_url(client, op):
    token = op["Authorization"].removeprefix("Bearer ")
    assert client.get(f"/api/stream?token={token}").status_code == 401
    assert client.get("/api/stream?ticket=forged").status_code == 401
    assert client.post("/api/stream/ticket").status_code == 401
    assert client.post("/api/stream/ticket", headers=op).json()["ticket"]


def test_demo_users_hidden_outside_demo_mode(client, monkeypatch):
    monkeypatch.setattr(settings, "demo_mode", False)
    assert client.get("/api/auth/demo-users").json()["users"] == []


def test_startup_refuses_default_credentials_outside_demo_mode(client, monkeypatch):
    monkeypatch.setattr(settings, "demo_mode", False)
    with SessionLocal() as db, pytest.raises(RuntimeError, match="SECRET_KEY"):
        auth_api.check_credentials(db)
    monkeypatch.setattr(settings, "secret_key", "a-real-secret")
    with SessionLocal() as db, pytest.raises(RuntimeError, match="default password"):
        auth_api.check_credentials(db)
