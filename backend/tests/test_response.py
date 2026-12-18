from __future__ import annotations

import pytest

from app.adapters import sim_notify
from app.config import policy
from app.db import SessionLocal
from app.models import Incident, Notification
from app.services import escalation, sim_gps, state_machine
from app.services.checklist import sla_seconds
from app.services.clock import clock
from app.services.events import SYSTEM
from tests.conftest import auth, to_search


def run(fn) -> None:
    with SessionLocal() as db:
        fn(db)


def get(client, h, path):
    r = client.get(f"/api{path}", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def task(client, h, inc_id, key):
    return [t for t in get(client, h, f"/incidents/{inc_id}/tasks") if t["key"] == key][-1]


def assign(client, op, inc_id, code=None, reason=None):
    d = get(client, op, f"/incidents/{inc_id}/candidates")
    if not d["gate"]["passed"]:
        client.post(f"/api/incidents/{inc_id}/decision-checks", headers=op, json={"checks": d["gate"]["checks"]})
    unit = next(c for c in d["candidates"] + d["excluded"] if code in (None, c["resource"]["code"]))
    r = client.post(f"/api/incidents/{inc_id}/assign", headers=op,
                    json={"resource_id": unit["resource"]["id"], "override_reason": reason})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture()
def dispatched(client, op, monkeypatch):
    """Incident whose first-ranked unit has been sent (and delivered) the simulated dispatch."""
    monkeypatch.setattr(sim_notify, "lost", lambda: False)
    inc = assign(client, op, to_search(client, op)["id"])
    run(sim_notify.tick)
    clock.advance(2)
    run(sim_notify.tick)
    return get(client, op, f"/incidents/{inc['id']}")


def crew(client, inc):
    return auth(client, f"resp-{inc['assignment']['resource']['code'].lower()}")


def act(client, h, inc, action, **body):
    return client.post(f"/api/assignments/{inc['assignment']['id']}/{action}", headers=h, json=body or None)


def test_unacknowledged_dispatch_escalates_and_task_stays_open(client, op, dispatched):
    """M4 gate: escalates exactly at the configured time; the task stays open; the operator can replace the unit."""
    i, limit = dispatched["id"], sla_seconds("alert_accepted")
    assert dispatched["workflow_state"] == "DISPATCHED" and dispatched["assignment"]["dispatch"]["delivery_status"] == "DELIVERED"
    clock.advance(limit - 2 - 1)  # one second before the limit (2 s already passed)
    run(escalation.tick)
    assert [e for e in get(client, op, "/escalations") if e["sla_key"] == "alert_accepted"] == []
    clock.advance(1)
    run(escalation.tick)
    run(escalation.tick)  # a second run at the same time adds nothing
    esc = [e for e in get(client, op, "/escalations") if e["sla_key"] == "alert_accepted"]
    assert len(esc) == 1 and esc[0]["level"] == 1 and esc[0]["target_role"] == "operator"
    assert task(client, op, i, "acknowledge_dispatch")["status"] == "PENDING"
    assert get(client, op, f"/incidents/{i}")["workflow_state"] == "ESCALATED"

    clock.advance(policy("sla")["escalation_repeat_s"])
    run(escalation.tick)
    assert task(client, op, i, "acknowledge_dispatch")["escalation_level"] == 2

    new = assign(client, op, i, reason="no acknowledgement")
    assert new["workflow_state"] == "RESOURCE_ASSIGNED"
    assert new["assignment"]["resource"]["code"] != dispatched["assignment"]["resource"]["code"]
    assert [e for e in get(client, op, "/escalations") if e["sla_key"] == "alert_accepted"] == []  # old task ended
    assert task(client, op, i, "acknowledge_dispatch")["status"] == "PENDING"  # new unit, new task
    excluded = {x["resource"]["code"]: x["why_not"] for x in get(client, op, f"/incidents/{i}/candidates")["excluded"]}
    assert any("did not acknowledge" in w for w in excluded[dispatched["assignment"]["resource"]["code"]])


def test_escalation_limited_to_max_level(client, op, dispatched):
    clock.advance(3600)
    run(escalation.tick)
    clock.advance(3600)
    run(escalation.tick)
    rows = [e for e in get(client, op, "/escalations") if e["sla_key"] == "alert_accepted"]
    assert [e["level"] for e in rows] == [3]


def test_crew_flow_and_timers(client, op, dispatched):
    h, i = crew(client, dispatched), dispatched["id"]
    assert act(client, h, dispatched, "depart").status_code == 409  # not acknowledged yet
    assert act(client, op, dispatched, "acknowledge").status_code == 403
    assert act(client, auth(client, "resp-108-amb-02"), dispatched, "acknowledge").status_code == 403
    assert task(client, op, i, "depart")["due_at"] is None
    for action, state, nxt in (("acknowledge", "ACKNOWLEDGED", "depart"), ("depart", "EN_ROUTE", "arrive_scene"),
                               ("arrive", "ON_SCENE", None), ("transfer", "PATIENT_TRANSFER", None)):
        r = act(client, h, dispatched, action)
        assert r.status_code == 200 and r.json()["workflow_state"] == state, r.text
        assert act(client, h, dispatched, action).status_code == 409  # repeat changes nothing
        if nxt:
            assert task(client, op, i, nxt)["seconds_left"] > 0
    assert task(client, op, i, "arrive_scene")["status"] == "DONE"
    with SessionLocal() as db:
        assert sim_notify.latest(db, i, "DISPATCH").delivery_status == "ACKED"


def test_late_acknowledgement_after_escalation(client, op, dispatched):
    clock.advance(120)
    run(escalation.tick)
    r = act(client, crew(client, dispatched), dispatched, "acknowledge")
    assert r.status_code == 200 and r.json()["workflow_state"] == "ACKNOWLEDGED"
    assert [e for e in get(client, op, "/escalations") if e["sla_key"] == "alert_accepted"] == []


def test_arrival_limit_scales_with_distance():
    assert sla_seconds("arrival", 8) == 600 and sla_seconds("arrival", 15) == 900


def test_reject_needs_reason_and_asks_for_a_new_unit(client, op, dispatched):
    h, i, code = crew(client, dispatched), dispatched["id"], dispatched["assignment"]["resource"]["code"]
    assert act(client, h, dispatched, "reject", reason="").status_code == 422
    r = act(client, h, dispatched, "reject", reason="tyre burst")
    assert r.json()["workflow_state"] == "REASSIGNMENT_REQUIRED" and r.json()["assignment"] is None
    assert task(client, op, i, "acknowledge_dispatch")["status"] == "NOT_APPLICABLE"
    assert task(client, op, i, "assign_unit")["status"] == "PENDING"
    d = get(client, op, f"/incidents/{i}/candidates")
    why = next(x for x in d["excluded"] if x["resource"]["code"] == code)["why_not"]
    assert any("tyre burst" in w for w in why)
    assign(client, op, i)
    assert task(client, op, i, "assign_unit")["status"] == "DONE"


def test_lost_messages_retry_then_fail(client, op, monkeypatch):
    monkeypatch.setattr(sim_notify, "lost", lambda: True)
    i = assign(client, op, to_search(client, op)["id"])["id"]
    for _ in range(60):
        run(sim_notify.tick)
        clock.advance(1)
    n = get(client, op, f"/incidents/{i}")["assignment"]["dispatch"]
    assert n["delivery_status"] == "FAILED" and n["retry_count"] == policy("notifications")["max_retries"]
    assert n["delivered_at"] is None
    types = [e["event_type"] for e in get(client, op, f"/incidents/{i}/timeline")]
    assert types.count("DISPATCH_LOST") == 3 and types.count("DISPATCH_FAILED") == 1
    run(escalation.tick)
    assert get(client, op, f"/incidents/{i}")["workflow_state"] == "ESCALATED"


def test_replaced_unit_gets_no_dispatch(client, op):
    i = assign(client, op, to_search(client, op)["id"])["id"]
    assign(client, op, i, "PVT-AMB-01", "closer by phone")
    run(sim_notify.tick)
    with SessionLocal() as db:
        rows = db.query(Notification).filter_by(incident_id=i, message_type="DISPATCH").order_by(Notification.id)
        assert [n.delivery_status for n in rows] == ["CANCELLED", "SENT"]


def test_cancel_stands_down_a_dispatched_unit(client, op, dispatched):
    client.post(f"/api/incidents/{dispatched['id']}/cancel", json={"reason": "false alarm"}, headers=op)
    with SessionLocal() as db:
        assert db.query(Notification).filter_by(message_type="STAND_DOWN").count() == 1


def test_tracking_stale_and_recovery(client, op, dispatched):
    h, i = crew(client, dispatched), dispatched["id"]
    act(client, h, dispatched, "acknowledge")
    act(client, h, dispatched, "depart")
    run(escalation.tick)
    assert get(client, op, f"/incidents/{i}")["workflow_state"] == "EN_ROUTE"
    clock.advance(150)
    run(escalation.tick)
    assert get(client, op, f"/incidents/{i}")["workflow_state"] == "TRACKING_STALE"
    run(sim_gps.tick)
    run(escalation.tick)
    assert get(client, op, f"/incidents/{i}")["workflow_state"] == "EN_ROUTE"
    clock.advance(150)
    run(escalation.tick)
    assert act(client, h, dispatched, "arrive").json()["workflow_state"] == "ON_SCENE"  # arrival possible while stale


def test_tasks_complete_and_manual_escalation(client, op, dispatched):
    i = dispatched["id"]
    ack, police = task(client, op, i, "acknowledge_dispatch"), task(client, op, i, "inform_police")
    done = {"evidence": "called station"}
    assert client.post(f"/api/tasks/{ack['id']}/complete", json=done, headers=op).status_code == 409  # only by the crew
    assert client.post(f"/api/tasks/{police['id']}/complete", json=done, headers=crew(client, dispatched)).status_code == 403
    r = client.post(f"/api/tasks/{ack['id']}/escalate", json={"reason": "crew not answering"}, headers=op)
    assert r.status_code == 200 and r.json()["level"] == 1
    clock.advance(60)
    run(escalation.tick)  # the automatic one still fires at the due time
    assert get(client, op, f"/incidents/{i}")["workflow_state"] == "ESCALATED"
    assert client.post(f"/api/tasks/{police['id']}/complete", json=done, headers=op).json()["status"] == "DONE"
    assert client.post(f"/api/tasks/{police['id']}/escalate", json={"reason": "late"}, headers=op).status_code == 409


def test_transition_refuses_a_stale_state(client, op):
    """Two writers: the one holding an outdated state gets 409 instead of overwriting."""
    i = to_search(client, op)["id"]
    with SessionLocal() as db:
        inc = db.get(Incident, i)
        client.post(f"/api/incidents/{i}/cancel", json={"reason": "hoax"}, headers=op)
        with pytest.raises(Exception, match="changed"):
            state_machine.transition(db, inc, "RESOURCE_UNAVAILABLE", SYSTEM)
    assert get(client, op, f"/incidents/{i}")["workflow_state"] == "CANCELLED"
