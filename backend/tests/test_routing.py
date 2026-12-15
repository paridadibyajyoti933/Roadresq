from __future__ import annotations

import random
from datetime import timedelta

import pytest

from app.config import settings
from app.db import SessionLocal
from app.models import Resource, RouteRecord
from app.services import allocation, routing, sim_gps
from app.services.clock import clock, iso
from app.services.freshness import classify
from app.services.geo import haversine_m
from tests.conftest import auth, new_incident, to_search

CRASH = (20.36, 85.885)


@pytest.fixture(scope="module")
def graph():
    return routing.OsmGraphProvider(settings.graph_path)


def test_single_source_matches_point_to_point(graph):
    """One reversed search from the incident equals a separate forward search from each start."""
    starts = [graph.pos[i] for i in random.Random(7).sample(graph._snappable, 6)]
    many = graph.matrix(CRASH, starts, "to_origin", with_path=True)
    for start, leg in zip(starts, many.legs):
        one = graph.matrix(start, [CRASH], "from_origin", with_path=True).legs[0]
        assert leg.eta_s == pytest.approx(one.eta_s) and leg.eta_s > 0
        assert leg.path[0] == one.path[0] and leg.path[-1] == one.path[-1]


def test_snap_is_nearest_node(graph):
    rng = random.Random(3)
    for _ in range(5):
        p = (rng.uniform(20.21, 20.54), rng.uniform(85.73, 85.96))
        assert graph.snap(p)[1] == min(haversine_m(*p, *graph.pos[n]) for n in graph._snappable)


def test_outside_mapped_area(graph):
    far = (19.0, 84.0)
    assert "rough estimate" in graph.matrix(far, [CRASH], "from_origin").provider
    assert graph.matrix(CRASH, [far], "from_origin").legs == [None]


def test_fallback_when_graph_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "graph_path", tmp_path / "none.json.gz")
    monkeypatch.setattr(settings, "routing_provider", "auto")
    routing.get_provider.cache_clear()
    try:
        r = routing.matrix(CRASH, [(20.3, 85.85)], "to_origin")
        assert "rough estimate" in r.provider and r.legs[0].eta_s > 0
        monkeypatch.setattr(settings, "routing_provider", "osm")
        routing.get_provider.cache_clear()
        with pytest.raises(OSError):
            routing.get_provider()
    finally:
        routing.get_provider.cache_clear()


@pytest.mark.parametrize("age,expected", [(0, "FRESH"), (29, "FRESH"), (30, "DELAYED"), (120, "DELAYED"),
                                          (121, "STALE"), (300, "STALE"), (301, "UNAVAILABLE"), (None, "UNAVAILABLE")])
def test_freshness_classes(age, expected):
    now = clock.now()
    assert classify(None if age is None else now - timedelta(seconds=age), now)[0] == expected


def test_each_penalty_worsens_the_score():
    def total(*a):
        return sum(allocation.score_parts(*a).values())
    base = total(300, 0, "AVAILABLE", 0, "FRESH")
    for worse in ((400, 0, "AVAILABLE", 0, "FRESH"), (300, 1, "AVAILABLE", 0, "FRESH"),
                  (300, 0, "RETURNING", 0, "FRESH"), (300, 0, "AVAILABLE", 50, "FRESH"),
                  (300, 0, "AVAILABLE", 0, "STALE")):
        assert base < total(*worse)


def get_candidates(client, op, inc):
    r = client.get(f"/api/incidents/{inc['id']}/candidates", headers=op)
    assert r.status_code == 200, r.text
    d = r.json()
    return d, {c["resource"]["code"]: c for c in d["candidates"]}, {c["resource"]["code"]: c for c in d["excluded"]}


def test_candidates_gate(client, op):
    """M3 gate: 3+ ranked, one unavailable, one STALE, each with a reason; provider and no-traffic label."""
    d, ok, out = get_candidates(client, op, to_search(client, op))
    assert len(ok) >= 3 and all(c["why"] for c in ok.values())
    assert [c["rank"] for c in d["candidates"]] == list(range(1, len(ok) + 1))
    assert [c["score"] for c in d["candidates"]] == sorted(c["score"] for c in d["candidates"])
    assert ok["NHAI-AMB-04"]["resource"]["freshness"] == "STALE" and "STALE" in ok["NHAI-AMB-04"]["why"]
    assert "Unavailable: off duty" in out["108-AMB-03"]["why_not"] and not out["108-AMB-03"]["overridable"]
    assert "ALS" in out["108-AMB-01"]["why_not"][0]
    assert "no fix received" in out["108-AMB-06"]["why_not"][-1] and out["108-AMB-06"]["eta_s"] is None
    assert not out["CRANE-01"]["overridable"]
    assert len(ok) + len(out) == 13
    assert d["provider"] == "OSM road graph" and "no live traffic" in d["traffic_note"] and d["computed_at"]


def test_als_unit_covers_bls(client, op):
    inc = to_search(client, op)
    client.post(f"/api/incidents/{inc['id']}/prioritise", json={"priority": "P2", "reason": "downgraded"}, headers=op)
    _, ok, _ = get_candidates(client, op, inc)
    assert {"108-AMB-01", "108-AMB-02"} <= set(ok)  # a BLS unit and an ALS unit


def test_candidates_need_priority_and_role(client, op):
    url = f"/api/incidents/{new_incident(client, op)['id']}/candidates"
    assert client.get(url, headers=op).status_code == 409
    assert client.get(url, headers=auth(client, "hospital1")).status_code == 403


def assign(client, op, inc, unit, reason=None):
    return client.post(f"/api/incidents/{inc['id']}/assign", headers=op,
                       json={"resource_id": unit["resource"]["id"], "override_reason": reason})


def test_assign_override_and_reassign(client, op):
    inc = to_search(client, op)
    d, _, out = get_candidates(client, op, inc)
    first, second = d["candidates"][:2]
    assert assign(client, op, inc, second).status_code == 400  # not rank 1: reason needed
    assert assign(client, op, inc, out["108-AMB-03"], "try anyway").status_code == 409  # off duty
    assert client.get(f"/api/incidents/{inc['id']}", headers=op).json()["workflow_state"] == "RESOURCE_SEARCH"

    r = assign(client, op, inc, first)
    assert r.status_code == 200 and r.json()["workflow_state"] == "RESOURCE_ASSIGNED"
    assert r.json()["assignment"]["resource"]["availability"] == "ASSIGNED"
    next_best = get_candidates(client, op, inc)[0]["candidates"][0]
    assert assign(client, op, inc, next_best).status_code == 400  # replacing needs a reason, even for rank 1
    units = {u["code"]: u for u in client.get("/api/resources", headers=op).json()}
    assert units[next_best["resource"]["code"]]["availability"] == "AVAILABLE"  # the refused claim was rolled back

    r = assign(client, op, inc, out["108-AMB-01"], "ALS units needed elsewhere")  # soft exclusion, overridden
    assert r.json()["assignment"]["resource"]["code"] == "108-AMB-01"
    units = {u["code"]: u for u in client.get("/api/resources", headers=op).json()}
    assert units[first["resource"]["code"]]["availability"] == "AVAILABLE"

    tl = client.get(f"/api/incidents/{inc['id']}/timeline", headers=op).json()
    types = [e["event_type"] for e in tl]
    for t in ("RESOURCE_ASSIGNED", "RESOURCE_RELEASED", "RESOURCE_REASSIGNED"):
        assert types.count(t) == 1
    last = next(e for e in tl if e["event_type"] == "RESOURCE_REASSIGNED")
    assert last["note"] == "ALS units needed elsewhere" and last["data"]["override"] is True
    assert "no live traffic" in last["data"]["traffic_note"]
    with SessionLocal() as db:
        assert db.query(RouteRecord).count() == 2


def test_unit_cannot_serve_two_incidents(client, op):
    a, b = to_search(client, op), to_search(client, op)
    first = get_candidates(client, op, a)[0]["candidates"][0]
    assert assign(client, op, a, first).status_code == 200
    assert assign(client, op, b, first, "want it").status_code == 409
    r = client.patch(f"/api/resources/{first['resource']['id']}/availability", headers=op,
                     json={"availability": "AVAILABLE", "reason": "free it"})
    assert r.status_code == 409


def test_location_updates(client, op):
    crew = auth(client, "resp-nhai-amb-01")
    units = {u["code"]: u["id"] for u in client.get("/api/resources", headers=op).json()}
    mine, other = (f"/api/resources/{units[c]}/location" for c in ("NHAI-AMB-01", "NHAI-AMB-02"))
    clock.advance(60)
    r = client.patch(mine, json={"lat": 20.33, "lon": 85.88}, headers=crew)
    assert r.json()["last_lat"] == 20.33 and r.json()["freshness"] == "FRESH"
    old = iso(clock.now() - timedelta(seconds=30))
    r = client.patch(mine, json={"lat": 20.1, "lon": 85.8, "fix_at": old}, headers=crew)
    assert r.json()["last_lat"] == 20.33  # late fix ignored
    future = iso(clock.now() + timedelta(hours=1))
    assert client.patch(mine, json={"lat": 20.1, "lon": 85.8, "fix_at": future}, headers=crew).status_code == 400
    assert client.patch(other, json={"lat": 20.1, "lon": 85.8}, headers=crew).status_code == 403


def test_simulated_gps_profiles(client):
    clock.advance(3600)
    with SessionLocal() as db:
        sim_gps.tick(db)
        got = {r.code: classify(r.last_fix_at, clock.now())[0] for r in db.query(Resource)}
        assert sim_gps.tick(db) == 0  # nothing new to report yet
    assert got["NHAI-AMB-01"] == "FRESH" and got["NHAI-AMB-04"] == "STALE" and got["108-AMB-06"] == "UNAVAILABLE"


def test_route_endpoints(client, op):
    body = {"from_lat": 20.3196, "from_lon": 85.8789, "to_lat": CRASH[0], "to_lon": CRASH[1]}
    r = client.post("/api/routes/compute", json=body, headers=op).json()
    assert len(r["geometry"]) > 2 and r["eta_s"] > 0 and "no live traffic" in r["traffic_note"]
    m = client.post("/api/routes/matrix", headers=op, json={
        "origin": {"lat": 20.3196, "lon": 85.8789}, "targets": [{"lat": CRASH[0], "lon": CRASH[1]}]}).json()
    assert m["results"][0]["eta_s"] == r["eta_s"]
    assert client.post("/api/routes/compute", json=body).status_code == 401
