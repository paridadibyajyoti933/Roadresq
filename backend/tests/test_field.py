"""M8: replay after lost connectivity, several patients, reroute suggestions."""
from __future__ import annotations

from datetime import timedelta

from app.db import SessionLocal, init_db, make_engine
from app.services import rerouting
from app.services.clock import clock, iso
from app.services.geo import distance_to_line_m
from tests.conftest import auth, new_incident, to_search
from tests.test_referral import answer, contact, post
from tests.test_response import act, assign, crew, dispatched, get, run  # noqa: F401

MIST = {"mechanism": "synthetic", "injuries": "synthetic", "signs": "synthetic", "treatment": "synthetic"}


def types(client, op, inc_id):
    return [e["event_type"] for e in get(client, op, f"/incidents/{inc_id}/timeline")]


def test_replay_with_the_same_key_changes_nothing(client, op, dispatched):  # noqa: F811
    h, tapped = crew(client, dispatched), iso(clock.now())
    early = act(client, h, dispatched, "arrive", key="tap-arrive-1")
    assert early.status_code == 409  # refused, so this key is still free
    clock.advance(40)
    stamp = {"key": "tap-ack-0001", "occurred_at": tapped}
    assert act(client, h, dispatched, "acknowledge", **stamp).json()["workflow_state"] == "ACKNOWLEDGED"
    before = types(client, op, dispatched["id"])
    assert before.count("RECORDED_OFFLINE") == 1
    again = act(client, h, dispatched, "acknowledge", **stamp)
    assert (again.status_code, again.json()["workflow_state"]) == (200, "ACKNOWLEDGED")
    assert types(client, op, dispatched["id"]) == before
    assert act(client, h, dispatched, "depart", **stamp).status_code == 409  # one key, one action
    assert act(client, h, dispatched, "acknowledge").status_code == 409  # a new tap is not a replay
    assert act(client, h, dispatched, "depart", key="tap-depart-1").status_code == 200
    assert act(client, h, dispatched, "arrive", key="tap-arrive-1").json()["workflow_state"] == "ON_SCENE"
    assert types(client, op, dispatched["id"]).count("RECORDED_OFFLINE") == 1  # the others came in time


def test_mist_and_reject_replay(client, op, dispatched):  # noqa: F811
    h = crew(client, dispatched)
    for action in ("acknowledge", "depart", "arrive"):
        assert act(client, h, dispatched, action).status_code == 200
    ref = contact(client, op, dispatched["id"], "F-CAPITAL")
    hosp = auth(client, "hosp-f-capital")
    body = {**MIST, "key": "tap-mist-001"}
    assert client.post(f"/api/referrals/{ref['id']}/mist", headers=h, json=body).status_code == 200
    act(client, h, dispatched, "transfer")
    answer(client, hosp, ref, "ACCEPTED")
    client.post(f"/api/referrals/{ref['id']}/team-ready", headers=hosp)
    done = client.post(f"/api/incidents/{dispatched['id']}/handover", headers=hosp, json={"referral_id": ref["id"]})
    assert done.status_code == 200, done.text
    before = types(client, op, dispatched["id"])
    assert client.post(f"/api/referrals/{ref['id']}/mist", headers=h, json=body).status_code == 200
    assert types(client, op, dispatched["id"]) == before


def test_reject_replay(client, op, dispatched):  # noqa: F811
    h, body = crew(client, dispatched), {"reason": "vehicle breakdown", "key": "tap-reject-1"}
    assert [act(client, h, dispatched, "reject", **body).status_code for _ in range(2)] == [200, 200]
    assert types(client, op, dispatched["id"]).count("ASSIGNMENT_REJECTED") == 1


def test_second_patient_gets_an_own_case(client, op):
    unverified = new_incident(client, op)
    body = {"idempotency_key": "patient-two", "priority": "P2", "reason": "second patient"}
    path = f"/api/incidents/{unverified['id']}/patients"
    assert client.post(path, headers=op, json=body).status_code == 409
    inc = assign(client, op, to_search(client, op, patients_count=3)["id"])
    path = f"/api/incidents/{inc['id']}/patients"
    assert client.post(path, headers=auth(client, "responder1"), json=body).status_code == 403
    r = client.post(path, headers=op, json=body)
    assert r.status_code == 201, r.text
    case = r.json()
    assert (case["parent_id"], case["workflow_state"], case["priority"]) == (inc["id"], "RESOURCE_SEARCH", "P2")
    again = client.post(path, headers=op, json=body)
    assert (again.status_code, again.json()["id"]) == (200, case["id"])
    first = get(client, op, f"/incidents/{inc['id']}")
    assert first["patients_count"] == 2 and [c["id"] for c in first["same_crash"]] == [case["id"]]
    unit = assign(client, op, case["id"])["assignment"]["resource"]["id"]
    assert unit != inc["assignment"]["resource"]["id"]
    # A third case, added from the second one, still belongs to the same crash.
    third = client.post(f"/api/incidents/{case['id']}/patients", headers=op,
                        json={**body, "idempotency_key": "patient-three"}).json()
    assert third["parent_id"] == inc["id"] and [c["id"] for c in third["same_crash"]] == [inc["id"], case["id"]]
    # Cancelling one case leaves the others running.
    client.post(f"/api/incidents/{inc['id']}/cancel", headers=op, json={"reason": "walked away"})
    assert get(client, op, f"/incidents/{case['id']}")["assignment"]["resource"]["id"] == unit


def moved(client, h, inc, lat, lon):
    clock.advance(5)
    unit = inc["assignment"]["resource"]["id"]
    assert client.patch(f"/api/resources/{unit}/location", headers=h, json={"lat": lat, "lon": lon}).status_code == 200
    run(rerouting.tick)
    return get(client, h, f"/incidents/{inc['id']}")["assignment"]["reroute"]


def test_reroute_is_suggested_and_the_crew_decides(client, op, dispatched):  # noqa: F811
    h = crew(client, dispatched)
    for action in ("acknowledge", "depart"):
        act(client, h, dispatched, action)
    inc = get(client, op, f"/incidents/{dispatched['id']}")
    start = inc["assignment"]["resource"]
    assert inc["assignment"]["reroute"] is None
    assert act(client, h, inc, "reroute", decision="ACCEPTED").status_code == 409  # nothing suggested yet
    s = moved(client, h, inc, 20.3005, 85.8702)
    assert s["off_route_m"] > 300 and s["later_s"] > 60 and s["traffic_note"] == "static road speeds, no live traffic"
    assert get(client, op, f"/incidents/{inc['id']}")["workflow_state"] == "EN_ROUTE"  # nothing applied by itself
    assert moved(client, h, inc, start["last_lat"], start["last_lon"]) is None  # back where it started: cleared
    assert moved(client, h, inc, 20.3005, 85.8702)
    assert act(client, h, inc, "reroute", decision="ACCEPTED").json()["assignment"]["reroute"] is None
    assert moved(client, h, inc, 20.2700, 85.8432)  # off the new route as well
    assert act(client, h, inc, "reroute", decision="DECLINED", reason="known shortcut").status_code == 200
    assert moved(client, h, inc, 20.2405, 85.8351) is None  # declined: quiet for the rest of this leg
    seen = types(client, op, inc["id"])
    assert [t for t in seen if t.startswith("REROUTE")] == [
        "REROUTE_SUGGESTED", "REROUTE_CLEARED", "REROUTE_SUGGESTED", "REROUTE_ACCEPTED",
        "REROUTE_SUGGESTED", "REROUTE_DECLINED"]


def test_distance_to_line():
    line = [[20.0, 85.0], [20.0, 85.01]]
    assert abs(distance_to_line_m((20.001, 85.005), line) - 111.2) < 0.5
    assert abs(distance_to_line_m((20.0, 85.011), line) - 104.5) < 0.5  # beyond the end
    assert distance_to_line_m((20.0, 85.0), line[:1]) == 0


def test_database_from_before_m8_is_upgraded(tmp_path):
    eng = make_engine(f"sqlite:///{(tmp_path / 'old.db').as_posix()}")
    with eng.begin() as c:
        c.exec_driver_sql("CREATE TABLE incidents (id INTEGER PRIMARY KEY)")
    for _ in range(2):  # and a second start changes nothing
        init_db(eng)
    with eng.begin() as c:
        assert "parent_id" in {col[1] for col in c.exec_driver_sql("PRAGMA table_info(incidents)")}
    eng.dispose()
