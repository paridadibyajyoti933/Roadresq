"""Every endpoint and every screen against every role. A new endpoint or a changed role fails here until the matrix says so."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from tests.conftest import auth

USERS = {"operator": "operator1", "crew": "responder1", "hospital": "hospital1", "admin": "admin1"}
ANYONE, STAFF = {"anonymous", *USERS}, set(USERS)
OPS, CREW, HOSPITAL, ADMIN = {"operator", "admin"}, {"crew", "admin"}, {"hospital", "admin"}, {"admin"}
FIELD = {"operator", "crew", "admin"}

MATRIX: dict[str, set[str]] = {
    "GET /api/health": ANYONE, "GET /api/auth/demo-users": ANYONE, "POST /api/auth/login": ANYONE,
    "POST /api/public/sos": ANYONE, "GET /api/public/sos/{key}/status": ANYONE,
    "POST /api/public/sos/{key}/details": ANYONE, "POST /api/public/sos/{key}/media": ANYONE,
    "GET /api/auth/me": STAFF, "GET /api/stream": STAFF, "POST /api/stream/ticket": STAFF,
    "GET /api/incidents": STAFF, "GET /api/incidents/{incident_id}": STAFF, "GET /api/incidents/{incident_id}/timeline": STAFF,
    "GET /api/incidents/{incident_id}/tasks": STAFF, "GET /api/escalations": STAFF,
    "POST /api/tasks/{task_id}/complete": STAFF, "POST /api/tasks/{task_id}/escalate": STAFF,  # then only the task's own role
    "GET /api/resources": STAFF, "GET /api/facilities": STAFF, "POST /api/routes/compute": STAFF,
    "POST /api/routes/matrix": STAFF, "POST /api/metrics/event-delay": STAFF,
    "POST /api/incidents": FIELD, "PATCH /api/resources/{resource_id}/location": FIELD,
    "PATCH /api/resources/{resource_id}/availability": FIELD,
    **dict.fromkeys(("PATCH /api/incidents/{incident_id}", "GET /api/resources/{resource_id}/reach", "GET /api/weather",
                     "GET /api/cameras", "GET /api/cameras/{camera_id}", "GET /api/cameras/{camera_id}/clip",
                     "GET /api/media/{media_id}", "POST /api/media/{media_id}/transcript", "GET /api/metrics/latency",
                     "GET /api/analytics/lifecycle", "GET /api/analytics/sla", "GET /api/analytics/waterfall/{incident_id}",
                     "GET /api/analytics/shift", "GET /api/analytics/shift/export"), OPS),
    **{f"POST /api/adapters/{a}": OPS for a in ("sensor-msd", "ais140", "sim112", "camera")},
    **{f"POST /api/incidents/{{incident_id}}/{a}": OPS for a in (
        "verify", "prioritise", "patients", "decision-checks", "feedback", "assign", "cancel", "dedup", "close", "referrals", "lead")},
    **{f"GET /api/incidents/{{incident_id}}/{a}": OPS for a in ("candidates", "facility-options", "media")},
    "GET /api/assignments": CREW, "POST /api/assignments/{assignment_id}/{action}": CREW,
    "POST /api/assignments/{assignment_id}/reject": CREW, "POST /api/assignments/{assignment_id}/reroute": CREW,
    "POST /api/referrals/{referral_id}/mist": CREW,
    "GET /api/referrals": HOSPITAL, "POST /api/referrals/{referral_id}/response": HOSPITAL,
    "POST /api/referrals/{referral_id}/team-ready": HOSPITAL, "POST /api/incidents/{incident_id}/handover": HOSPITAL,
    "PATCH /api/cameras/{camera_id}": ADMIN,
    **dict.fromkeys(("GET /api/admin/users", "GET /api/admin/decisions", "GET /api/admin/alerts", "POST /api/admin/alerts/kill-switch",
                     "GET /api/admin/overview", "GET /api/admin/cameras", "GET /api/admin/record.csv", "PATCH /api/admin/playback",
                     "PATCH /api/admin/config", "PATCH /api/admin/facilities/{facility_id}", "PATCH /api/admin/resources/{resource_id}",
                     "DELETE /api/admin/media/{media_id}", "GET /api/admin/media-retention"), ADMIN),
}


def test_the_matrix_lists_every_endpoint(client):
    real = {f"{m.upper()} {p}" for p, ops in client.app.openapi()["paths"].items() for m in ops}
    assert real == set(MATRIX), {"not in the matrix": real - set(MATRIX), "gone": set(MATRIX) - real}


@pytest.mark.parametrize("role", ["anonymous", *USERS])
def test_every_endpoint_allows_or_refuses(client, role):
    """999999 exists nowhere, so an allowed call ends in 2xx, 400, 404 or 422, never in 401 or 403."""
    headers = auth(client, USERS[role]) if role in USERS else {}
    wrong = {}
    for endpoint, roles in MATRIX.items():
        method, path = endpoint.split(" ")
        if endpoint == "GET /api/stream" and role in USERS:
            continue  # an allowed stream never ends; test_auth.py and scripts/sse_check.py cover it
        for name, value in (("{key}", "no-such-key"), ("{action}", "depart")):
            path = path.replace(name, value)
        path = "/".join("999999" if part.startswith("{") else part for part in path.split("/"))
        code = client.request(method, path, headers=headers, **({} if method in ("GET", "DELETE") else {"json": {}})).status_code
        refused = 401 if role == "anonymous" else 403
        if endpoint == "POST /api/auth/login":
            ok = code == 422  # reaches the input check
        else:
            ok = code == refused if role not in roles else code not in (401, 403) and code < 500
        if not ok:
            wrong[endpoint] = code
    assert not wrong, (role, wrong)


SCREENS = {"/": OPS, "/incidents": OPS, "/map": OPS, "/map/NHAI-AMB-01": OPS, "/cameras": OPS, "/cameras/1": OPS, "/analytics": OPS, "/shift": OPS,
           "/incidents/1": STAFF, "/incidents/1/facility": OPS, "/responder": CREW, "/hospital": HOSPITAL, "/admin": ADMIN,
           "/unknown": OPS}
ROOT = Path(__file__).resolve().parents[2]


def test_every_screen_allows_or_refuses():
    """Runs the real guard of the web app in Node (22.12 or newer strips the types)."""
    guard = (ROOT / "frontend" / "src" / "state" / "access.ts").as_uri()
    names = {"operator": "operator", "crew": "responder", "hospital": "hospital", "admin": "admin"}
    js = (f"import {{ allowed }} from {json.dumps(guard)};"
          f"const r = {json.dumps(list(SCREENS))}, u = {json.dumps(names)};"
          "console.log(JSON.stringify(Object.fromEntries(r.map(p => [p, Object.keys(u).filter(k => allowed(p, u[k]))]))));")
    out = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", js],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert {p: set(roles) for p, roles in json.loads(out.stdout).items()} == SCREENS


def test_every_guarded_route_is_in_the_screen_matrix():
    import re
    app = (ROOT / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
    routes = set(re.findall(r'route(?: === |\.startsWith\()"(/[a-z]*)"', app.split("let page;")[1].split("return (")[0]))
    assert routes - {"/sos", "/help", "/login"} <= set(SCREENS), routes - set(SCREENS)
