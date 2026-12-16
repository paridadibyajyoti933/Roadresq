from __future__ import annotations

import pytest

from app.adapters import sim_notify
from app.services import escalation
from app.services.checklist import sla_seconds
from app.services.clock import clock
from tests.conftest import auth, new_incident
from tests.test_response import act, crew, dispatched, get, run, task  # noqa: F401  (dispatched is a fixture)

MIST = {"mechanism": "truck hit two-wheeler", "injuries": "leg", "signs": "awake", "treatment": "splint"}


def drive(client, inc, *actions):
    h = crew(client, inc)
    for a in actions:
        r = act(client, h, inc, a)
        assert r.status_code == 200, r.text
    return h


@pytest.fixture()
def transfer(client, op, dispatched):  # noqa: F811
    drive(client, dispatched, "acknowledge", "depart", "arrive", "transfer")
    return get(client, op, f"/incidents/{dispatched['id']}")


def contact(client, op, i, code, status=201):
    f = next(f for f in get(client, op, "/facilities") if f["code"] == code)
    r = client.post(f"/api/incidents/{i}/referrals", json={"facility_id": f["id"], "reason": "best trade-off"}, headers=op)
    assert r.status_code == status, r.text
    return r.json()


def post(client, h, path, body=None):
    return client.post(f"/api{path}", headers=h, json=body)


def answer(client, h, ref, decision):
    return post(client, h, f"/referrals/{ref['id']}/response", {"decision": decision, "reason": "no theatre free"})


def close(client, op, i, **kw):
    return post(client, op, f"/incidents/{i}/close", {"disposition": "Handed over", "confirm": True, **kw})


def tick_off(client, op, i, *keys):
    for k in keys:
        r = post(client, op, f"/tasks/{task(client, op, i, k)['id']}/complete", {"evidence": "done by phone"})
        assert r.status_code == 200, r.text


def test_options_show_trade_off_and_select_nothing(client, op, transfer):
    i = transfer["id"]
    d = get(client, op, f"/incidents/{i}/facility-options")
    assert len(d["options"]) == 8 and d["provider"] and "no live traffic" in d["traffic_note"]
    etas = [o["eta_s"] for o in d["options"]]
    assert etas == sorted(etas) and "nearest by road" in d["options"][0]["trade_off"]
    by = {o["facility"]["code"]: o for o in d["options"]}
    assert "lacks" in by["F-CHC-PHUL"]["trade_off"] and by["F-AIIMS"]["lacks"] == []
    assert all(o["facility"]["source"] and o["facility"]["last_verified_at"] is None for o in d["options"])
    assert get(client, op, f"/incidents/{i}")["referral"] is None
    assert client.get(f"/api/incidents/{i}/facility-options", headers=auth(client, "hospital1")).status_code == 403


def test_happy_path_closes_only_after_handover_and_tasks(client, op, transfer):
    """M5 gate: CLOSED only after the handover and every required task."""
    i, hosp, unit = transfer["id"], auth(client, "hosp-f-capital"), transfer["assignment"]["resource"]
    h = crew(client, transfer)
    assert any("Handover not confirmed" in m for m in close(client, op, i).json()["error"]["details"]["missing"])
    ref = contact(client, op, i, "F-CAPITAL")
    assert ref["status"] == "PENDING" and ref["team_ready_at"] is None
    assert ref["eta_source"]["provider"] == "OSM road graph" and "no live traffic" in ref["eta_source"]["traffic_note"]
    give = {"referral_id": ref["id"]}
    assert post(client, hosp, f"/referrals/{ref['id']}/team-ready").status_code == 409  # not accepted yet
    assert answer(client, auth(client, "hosp-f-scb"), ref, "ACCEPTED").status_code == 403  # another facility
    assert answer(client, hosp, ref, "ACCEPTED").json()["team_ready_at"] is None  # accepted is not team ready
    r = post(client, hosp, f"/incidents/{i}/handover", give)
    assert r.status_code == 409 and len(r.json()["error"]["details"]["missing"]) == 2
    assert post(client, auth(client, "resp-108-amb-02"), f"/referrals/{ref['id']}/mist", MIST).status_code == 403
    assert post(client, h, f"/referrals/{ref['id']}/mist", MIST).json()["mist_signs"] == "awake"
    assert post(client, h, f"/referrals/{ref['id']}/mist", {**MIST, "signs": "drowsy"}).status_code == 200
    assert post(client, hosp, f"/referrals/{ref['id']}/team-ready").status_code == 200
    assert [x["id"] for x in get(client, hosp, "/referrals")] == [i]
    assert post(client, op, f"/incidents/{i}/handover", give).status_code == 403  # only the hospital confirms
    r = post(client, hosp, f"/incidents/{i}/handover", give).json()
    assert r["workflow_state"] == "HANDOVER" and r["assignment"] is None
    free = {u["code"]: u["availability"] for u in get(client, op, "/resources")}
    assert free[unit["code"]] == "AVAILABLE"

    # Incomplete tasks keep the case open, with the reason; a refused close changes nothing.
    before = get(client, op, f"/incidents/{i}/timeline")
    r = close(client, op, i)
    assert r.status_code == 409 and len(r.json()["error"]["details"]["missing"]) == 2
    assert any("Inform police" in m for m in r.json()["error"]["details"]["missing"])
    assert get(client, op, f"/incidents/{i}/timeline") == before
    tick_off(client, op, i, "confirm_location", "inform_police")
    assert close(client, op, i).json()["workflow_state"] == "CLOSED"
    types = [e["event_type"] for e in get(client, op, f"/incidents/{i}/timeline")]
    for t in ("FACILITY_CONTACTED", "REFERRAL_ACCEPTED", "MIST_SUBMITTED", "MIST_UPDATED", "TEAM_READY",
              "HANDOVER_CONFIRMED", "RESOURCE_RELEASED", "DISPOSITION_RECORDED"):
        assert types.count(t) == 1, t


def test_rejection_offers_next_facility_and_keeps_mist(client, op, transfer):
    """M5 gate: after a rejection the operator gets the remaining facilities first, and a timed task."""
    i, hosp = transfer["id"], auth(client, "hospital1")
    ref = contact(client, op, i, "F-CAPITAL")
    contact(client, op, i, "F-CAPITAL", status=409)
    post(client, crew(client, transfer), f"/referrals/{ref['id']}/mist", MIST)
    assert answer(client, hosp, ref, "ACCEPTED").status_code == 200
    assert answer(client, hosp, ref, "REJECTED").status_code == 200  # capacity lost after accepting
    assert answer(client, hosp, ref, "ACCEPTED").status_code == 409
    inc = get(client, op, f"/incidents/{i}")
    assert inc["workflow_state"] == "HOSPITAL_REJECTED" and inc["referral"] is None
    assert task(client, op, i, "select_facility")["seconds_left"] == sla_seconds("facility_selection")
    assert task(client, op, i, "confirm_handover")["status"] == "NOT_APPLICABLE"
    opts = get(client, op, f"/incidents/{i}/facility-options")["options"]
    assert opts[-1]["facility"]["code"] == "F-CAPITAL" and "no theatre free" in opts[-1]["trade_off"]
    nxt = contact(client, op, i, "F-SCB")
    assert nxt["mist_mechanism"] == MIST["mechanism"]
    assert get(client, op, f"/incidents/{i}")["workflow_state"] == "PATIENT_TRANSFER"
    assert task(client, op, i, "select_facility")["status"] == "DONE"
    assert task(client, op, i, "hospital_accept")["status"] == "PENDING"


def test_early_referral_replace_and_silent_hospital(client, op, dispatched, monkeypatch):  # noqa: F811
    i = dispatched["id"]
    contact(client, op, i, "F-SCB", status=409)  # crew has not acknowledged
    h = drive(client, dispatched, "acknowledge")
    first = contact(client, op, i, "F-SCB")
    second = contact(client, op, i, "F-AIIMS")
    run(sim_notify.tick)
    clock.advance(2)
    run(sim_notify.tick)
    inc = get(client, op, f"/incidents/{i}")
    assert inc["referral"]["message"]["delivery_status"] == "DELIVERED" and inc["referral"]["status"] == "PENDING"
    assert [r["selected"] for r in inc["referrals"]] == [True, False]
    assert answer(client, auth(client, "hospital1"), first, "ACCEPTED").status_code == 409
    assert post(client, h, f"/referrals/{second['id']}/mist", MIST).status_code == 409  # not with the patient yet
    clock.advance(sla_seconds("hospital_response"))
    run(escalation.tick)
    assert any(e["sla_key"] == "hospital_response" for e in get(client, op, "/escalations"))
    assert task(client, op, i, "hospital_accept")["status"] == "PENDING"
    for a in ("depart", "arrive"):
        act(client, h, dispatched, a)
    assert not [t for t in get(client, op, f"/incidents/{i}/tasks") if t["key"] == "select_facility"]


def test_justified_exception_replaces_only_the_handover(client, op, dispatched):  # noqa: F811
    i = dispatched["id"]
    why = {"exception_reason": "Patient refused transport, signed on scene"}
    assert close(client, op, i, **why).status_code == 409  # not from DISPATCHED
    drive(client, dispatched, "acknowledge", "depart", "arrive")
    r = close(client, op, i, **why)
    assert r.status_code == 409 and all("[operator]" in m for m in r.json()["error"]["details"]["missing"])
    assert get(client, op, f"/incidents/{i}")["assignment"] is not None  # rolled back
    tick_off(client, op, i, "confirm_location", "inform_police")
    r = close(client, op, i, **why).json()
    assert r["workflow_state"] == "CLOSED" and r["closure_exception"] == why["exception_reason"]
    assert task(client, op, i, "submit_mist")["status"] == "NOT_APPLICABLE"


def test_cancel_ends_the_referral(client, op, transfer):
    contact(client, op, transfer["id"], "F-SCB")
    r = post(client, op, f"/incidents/{transfer['id']}/cancel", {"reason": "entered in error"}).json()
    assert r["referral"] is None and get(client, auth(client, "hospital1"), "/referrals") == []


AT = {"timestamp": "2026-12-16T10:00:00Z", "lat": 20.36, "lon": 85.885}
PAYLOADS = [
    ("sensor-msd", "SENSOR_MSD", {"device_id": "SIM-1", "message_id": 7, "vehicle_type": "CAR", "occupants": 3, "trigger": "AUTOMATIC"}),
    ("ais140", "AIS140_SOS", {"device_id": "SIM-2", "emergency": True}),
    ("sim112", "SIM_112", {"event_id": "SIM112-0001", "description": "car overturned", "reported_injured_count": 1}),
]


@pytest.mark.parametrize("path,source,extra", PAYLOADS)
def test_adapters_create_unverified_once(client, op, path, source, extra):
    r = post(client, op, f"/adapters/{path}", {**AT, **extra})
    assert r.status_code == 201, r.text
    assert (r.json()["source_type"], r.json()["verification_status"]) == (source, "UNVERIFIED")
    again = post(client, op, f"/adapters/{path}", {**AT, **extra})
    assert again.status_code == 200 and again.json()["id"] == r.json()["id"]
    assert post(client, op, f"/adapters/{path}", {**AT, **extra, "lat": 999}).status_code == 422
    assert post(client, auth(client, "hospital1"), f"/adapters/{path}", {**AT, **extra}).status_code == 403


def test_adapter_rules(client, op):
    msd = post(client, op, "/adapters/sensor-msd", {**AT, **PAYLOADS[0][2], "position_trusted": False}).json()
    assert msd["suggested_priority"] == "P1" and msd["location_confidence"] == "LOW"
    assert post(client, op, "/adapters/ais140", {**AT, "device_id": "X", "emergency": False}).status_code == 422


def test_duplicate_from_another_channel_is_flagged_never_merged(client, op):
    first = new_incident(client, op)
    dup = post(client, op, "/adapters/sensor-msd", {**AT, **PAYLOADS[0][2]}).json()  # no text: distance and time decide
    assert dup["dup_status"] == "FLAGGED" and dup["dup_of_id"] == first["id"]
    assert len(get(client, op, "/incidents?active=true")) == 2
    review = {"decision": "CONFIRMED", "reason": "same crash"}
    r = post(client, op, f"/incidents/{dup['id']}/dedup", review).json()
    assert r["workflow_state"] == "CANCELLED" and r["source_payload"]["occupants"] == 3  # report kept
    assert get(client, op, f"/incidents/{first['id']}")["workflow_state"] == "RECEIVED"
    assert post(client, op, f"/incidents/{dup['id']}/dedup", review).status_code == 409


def test_dismissed_duplicate_continues(client, op):
    new_incident(client, op)
    dup = new_incident(client, op)
    r = post(client, op, f"/incidents/{dup['id']}/dedup", {"decision": "DISMISSED", "reason": "other lane"}).json()
    assert r["dup_status"] == "DISMISSED" and r["workflow_state"] == "RECEIVED"
