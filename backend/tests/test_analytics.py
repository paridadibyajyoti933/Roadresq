from __future__ import annotations

from app.db import SessionLocal
from app.services import metrics
from app.services.clock import clock
from simulator.experiment.run import run_all, summarise
from simulator.scenario_runner.runner import Runner
from tests.conftest import auth, new_incident
from tests.test_scenarios import tick


def test_waterfall_adds_up_and_shows_the_late_step(client, op):
    """M7 gate data: the demo incident whose first crew never acknowledged."""
    Runner(client, "demo1234", speed=60, sleep=tick).play("02")
    w = client.get("/api/analytics/waterfall/1", headers=op).json()
    assert abs(sum(s["seconds"] for s in w["stages"]) - w["total_s"]) < 1 and not w["open"]
    assert [s["state"] for s in w["stages"]][-1] == "HANDOVER"
    assert any(x["title"] == "Acknowledge dispatch" for x in w["late_steps"])
    steps = {s["key"]: s for s in client.get("/api/analytics/sla", headers=op).json()["steps"]}
    assert (steps["alert_accepted"]["met"], steps["alert_accepted"]["measured"]) == (1, 2)
    life = client.get("/api/analytics/lifecycle", headers=op).json()
    assert life["by_state"] == {"CLOSED": 1} and life["acknowledgement"]["ended_without"] == 1


def test_open_incident_and_unfinished_steps(client, op):
    inc = new_incident(client, op)
    url = f"/api/analytics/waterfall/{inc['id']}"
    clock.advance(30)
    w = client.get(url, headers=op).json()
    assert w["open"] and w["total_s"] == 30 and w["late_steps"] == []
    sla = lambda: client.get("/api/analytics/sla", headers=op).json()["steps"]  # noqa: E731
    assert next(s for s in sla() if s["key"] == "verification")["pass_rate"] is None  # still running: not counted
    clock.advance(600)
    assert next(s for s in sla() if s["key"] == "verification")["pass_rate"] == 0  # overdue and open: missed
    assert client.get(url, headers=auth(client, "hospital1")).status_code == 403


def test_kept_open_is_counted(client, op):
    Runner(client, "demo1234", speed=60, sleep=tick).play("08")
    kept = client.get("/api/analytics/lifecycle", headers=op).json()["kept_open"]
    assert len(kept) == 1 and "Inform police" in kept[0]["missing"][0]


def test_latency_table(client, op):
    assert client.post("/api/metrics/event-delay", json={"ms": 12.5}, headers=op).status_code == 204
    assert client.post("/api/metrics/event-delay", json={"ms": -1}, headers=op).status_code == 422
    with SessionLocal() as db:
        metrics.flush(db)
    rows = {r["name"]: r for r in client.get("/api/metrics/latency", headers=op).json()}
    assert rows["event_to_dashboard"]["p50_ms"] == 12.5 and rows["api_latency"]["samples"] >= 2


def test_percentile_is_nearest_rank():
    assert metrics.percentile([4, 1, 3, 2], 50) == 2 and metrics.percentile([1, 2], 95) == 2
    assert metrics.percentile([], 50) is None


def test_experiment_repeats_exactly():
    """M7 gate: same seed, same table."""
    first, again = (summarise(run_all(seed=5, n=10)[0]) for _ in range(2))
    assert first == again
    assert summarise(run_all(seed=6, n=10)[0]) != first
