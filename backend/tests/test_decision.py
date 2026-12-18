"""P4: humans decide, software advises."""
from __future__ import annotations

from sqlalchemy import select

from app.db import SessionLocal
from app.models import IncidentEvent
from tests.conftest import auth, to_search
from tests.test_response import get


def prio(client, op, inc, level):
    assert client.post(f"/api/incidents/{inc['id']}/prioritise", headers=op,
                       json={"priority": level, "reason": "operator judgement"}).status_code == 200


def checks(client, op, inc, body):
    return client.post(f"/api/incidents/{inc['id']}/decision-checks", headers=op, json=body)


def test_no_option_is_selected_or_recommended(client, op):
    d = get(client, op, f"/incidents/{to_search(client, op)['id']}/candidates")
    assert d["candidates"]
    for c in d["candidates"] + d["excluded"]:
        assert not {"selected", "recommended", "default", "preselected"} & set(c)
    assert all({"freshness", "snap_m", "eta_source"} <= set(c["quality"]) for c in d["candidates"])
    assert set(d["close_call"]) == {"flag", "gap", "threshold"}


def test_non_urgent_needs_all_checks_before_assign(client, op):
    inc = to_search(client, op)
    prio(client, op, inc, "P2")
    unit = get(client, op, f"/incidents/{inc['id']}/candidates")["candidates"][0]["resource"]["id"]
    assert client.post(f"/api/incidents/{inc['id']}/assign", headers=op, json={"resource_id": unit}).status_code == 409
    assert checks(client, op, inc, {"checks": ["location", "callback"]}).status_code == 400
    assert checks(client, op, inc, {"skip_reason": "LIFE_THREAT"}).status_code == 409  # skip is P1 only
    assert checks(client, op, inc, {"checks": ["location", "injured_count", "callback"]}).status_code == 200
    assert client.post(f"/api/incidents/{inc['id']}/assign", headers=op, json={"resource_id": unit}).status_code == 200


def test_p1_is_never_blocked_and_skip_logs_reason(client, op):
    inc = to_search(client, op)  # P1
    d = get(client, op, f"/incidents/{inc['id']}/candidates")
    assert d["gate"]["required"] is False
    assert checks(client, op, inc, {"skip_reason": "NOT_A_CODE"}).status_code == 400
    assert checks(client, op, inc, {"skip_reason": "MULTI_CASUALTY"}).status_code == 200
    ev = [e for e in get(client, op, f"/incidents/{inc['id']}/timeline") if e["event_type"] == "URGENT_SKIP"]
    assert ev and ev[0]["new_value"] == "MULTI_CASUALTY" and ev[0]["actor"] == "operator1" and ev[0]["at"]
    unit = d["candidates"][0]["resource"]["id"]
    assert client.post(f"/api/incidents/{inc['id']}/assign", headers=op, json={"resource_id": unit}).status_code == 200


def test_override_without_reason_rejected_and_reason_logged(client, op):
    inc = to_search(client, op)
    d = get(client, op, f"/incidents/{inc['id']}/candidates")
    second = d["candidates"][1]["resource"]["id"]
    url = f"/api/incidents/{inc['id']}/assign"
    assert client.post(url, headers=op, json={"resource_id": second}).status_code == 400
    assert client.post(url, headers=op, json={"resource_id": second, "override_reason": ""}).status_code == 422
    assert client.post(url, headers=op, json={"resource_id": second,
                                              "override_reason": "Better equipped for these injuries"}).status_code == 200
    ev = [e for e in get(client, op, f"/incidents/{inc['id']}/timeline") if e["event_type"] == "RESOURCE_ASSIGNED"][0]
    assert ev["note"] == "Better equipped for these injuries" and ev["data"]["override"] and ev["actor"] == "operator1"


def test_analytics_match_event_log(client, op):
    for i in range(3):
        inc = to_search(client, op)
        d = get(client, op, f"/incidents/{inc['id']}/candidates")
        checks(client, op, inc, {"skip_reason": "LIFE_THREAT"})
        pick = d["candidates"][1 if i == 0 else 0]["resource"]["id"]
        client.post(f"/api/incidents/{inc['id']}/assign", headers=op,
                    json={"resource_id": pick, "override_reason": "Crew known to be closer than its GPS shows" if i == 0 else None})
    a = get(client, auth(client, "admin1"), "/admin/decisions")
    with SessionLocal() as db:
        evs = list(db.scalars(select(IncidentEvent).where(IncidentEvent.event_type == "RESOURCE_ASSIGNED")))
    overrides = [e for e in evs if e.data["override"]]
    assert a["assignments"] == len(evs) == 3
    assert a["overrides"] == len(overrides) == 1 and a["override_rate"] == round(1 / 3, 3)
    assert a["override_reasons"] == [["Crew known to be closer than its GPS shows", 1]]
    assert a["close_calls"] == sum(1 for e in evs if e.data["close_call"])
    assert a["urgent_skips"] == [["LIFE_THREAT", 3]] and a["decisions_timed"] == 3
    assert a["median_time_to_decision_s"] == 0.0  # frozen clock in tests


def test_feedback_only_after_closure(client, op):
    inc = to_search(client, op)
    assert client.post(f"/api/incidents/{inc['id']}/feedback", headers=op, json={"useful": True}).status_code == 409
