"""Every scenario plays to its end through the HTTP API; the frozen clock replaces real waiting."""
from __future__ import annotations

import pytest

from app.adapters import sim_notify
from app.db import SessionLocal
from app.services import escalation, rerouting, sim_gps
from app.services.clock import clock
from simulator.scenario_runner.runner import SCENARIOS, Runner, ScenarioError, along
from tests.conftest import auth


def tick(seconds: float) -> None:
    clock.advance(seconds)
    for job in (sim_notify.tick, sim_gps.tick, escalation.tick, rerouting.tick):
        with SessionLocal() as db:
            job(db)


@pytest.mark.parametrize("number", [p.name[:2] for p in sorted(SCENARIOS.glob("[0-9]*.json"))])
def test_scenario(client, op, number):
    Runner(client, "demo1234", speed=60, sleep=tick).play(number)
    open_cases = client.get("/api/incidents?active=true", headers=op).json()
    assert [i["workflow_state"] for i in open_cases] == (["HANDOVER"] if number == "08" else [])


def test_runner_reports_an_unmet_expectation(client, op):
    r = Runner(client, "demo1234", sleep=tick)
    with pytest.raises(ScenarioError, match="expected"):
        r.step({"as": "operator1", "call": "GET /health", "expect": {"ok": False}})
    with pytest.raises(ScenarioError, match="404"):
        r.step({"as": "operator1", "call": "GET /incidents/999"})


def test_drive_follows_the_road_to_the_target(client):
    crew, seen = auth(client, "resp-nhai-amb-01"), []

    def sleep(s: float) -> None:
        tick(s)
        seen.append(client.get("/api/resources", headers=crew).json()[0])
    Runner(client, "demo1234", speed=60, sleep=sleep).drive("NHAI-AMB-01", [20.36, 85.885])
    assert len(seen) > 3 and all(u["freshness"] == "FRESH" for u in seen)
    assert (seen[-1]["last_lat"], seen[-1]["last_lon"]) == (20.36, 85.885)
    assert along([[0, 0], [1, 0], [1, 0], [3, 0]], [0, 10, 10, 20], 15) == [2, 0]


def test_real_time_movement_matches_the_eta(client):
    """Default speed is 1. Stated tolerance: arrival within 2 s of the ETA. On the way, at every road node the time
    driven plus a newly computed ETA equals the first ETA within 2 s. Between nodes the app snaps to the nearest one,
    which may be on the other carriageway, so a fresh ETA can jump there (docs/limitations.md)."""
    crew, target = auth(client, "resp-nhai-amb-01"), [20.36, 85.885]
    route = lambda lat, lon: client.post("/api/routes/compute", headers=crew, json={  # noqa: E731
        "from_lat": lat, "from_lon": lon, "to_lat": target[0], "to_lon": target[1]}).json()
    unit = client.get("/api/resources", headers=crew).json()[0]
    first, start = route(unit["last_lat"], unit["last_lon"]), clock.now()
    r = Runner(client, "demo1234", sleep=lambda s: clock.advance(s), now=lambda: clock.now().timestamp())
    assert r.speed == 1
    r.drive("NHAI-AMB-01", target)
    assert abs((clock.now() - start).total_seconds() - first["eta_s"]) <= 2
    checked = 0
    for (lon, lat), t in zip(first["geometry"][::5], first["times_s"][::5]):
        again = route(lat, lon)
        if again["origin_snap_m"] == 0:  # a node, not a bend of the road
            assert abs(t + again["eta_s"] - first["eta_s"]) <= 2
            checked += 1
    assert checked >= 5


def test_fast_forward_is_shown_and_recorded(client, op):
    admin = auth(client, "admin1")
    assert client.get("/api/health").json()["playback_speed"] == 1
    assert client.patch("/api/admin/playback", json={"speed": 61}, headers=admin).status_code == 422
    r = Runner(client, "demo1234", speed=60, sleep=tick)
    r.playback(60)
    r.play("01")
    assert client.get("/api/health").json()["playback_speed"] == 60
    steps = [e for e in client.get("/api/incidents/1/timeline", headers=op).json() if e["new_value"] == "ON_SCENE"]
    assert steps[0]["data"] == {"playback_speed": 60}
    r.playback(1)
    assert client.get("/api/health").json()["playback_speed"] == 1
