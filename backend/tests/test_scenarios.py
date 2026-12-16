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
    assert along([[0, 0], [1, 0], [1, 0], [3, 0]], 0.5) == [1.5, 0]
