"""Shift report and record export: every figure is checked against a hand calculation."""
from __future__ import annotations

import csv
import io

from app.db import SessionLocal
from app.models import Incident
from app.services.clock import clock, iso
from app.services.events import SYSTEM, Actor, record
from tests.conftest import auth, new_incident

OP, CREW, HOSP = Actor("op", "operator"), Actor("crew", "responder"), Actor("desk", "hospital")


def _case(db, key: str, steps: list[tuple[float, Actor, str, dict]]) -> None:
    """Write a case whose events lie at the given seconds after the report."""
    now = clock.now()
    inc = Incident(idempotency_key=key, received_at=now, updated_at=now, source_type="OPERATOR", lat=20.3, lon=85.8)
    db.add(inc)
    db.flush()
    at = 0.0
    for t, actor, kind, kw in [(0, OP, "INCIDENT_CREATED", {"field": "workflow_state", "new": "RECEIVED"}), *steps]:
        clock.advance(t - at)
        at = t
        record(db, inc, kind, actor, **kw)
    db.commit()
    clock.advance(-at)


def _state(s: str, **kw) -> tuple[str, dict]:
    return "STATE_CHANGED", {"field": "workflow_state", "new": s, **kw}


def _hand_example() -> None:
    """Three cases reported at the same moment.
              verified dispatched acknowledged on scene hospital accepted closed
    A             60       100         140        740        800            3000
    B            120       200         300       1000         -             2000 (exception; one timer, two levels)
    C            300        -           -          -          -               -  (open, duplicate flag, one manual escalation)
    """
    esc = lambda task: {"data": {"task_id": task}}  # noqa: E731
    ok = {"field": "verification_status", "new": "VERIFIED"}
    with SessionLocal() as db:
        _case(db, "case-aaaa", [(60, OP, "VERIFICATION_RECORDED", ok), (100, SYSTEM, *_state("DISPATCHED")),
                                (140, CREW, *_state("ACKNOWLEDGED")), (740, CREW, *_state("ON_SCENE", data={"playback_speed": 60})),
                                (800, HOSP, "REFERRAL_ACCEPTED", {}), (3000, OP, *_state("CLOSED"))])
        _case(db, "case-bbbb", [(120, OP, "VERIFICATION_RECORDED", ok), (200, SYSTEM, *_state("DISPATCHED")),
                                (260, SYSTEM, "ESCALATED", esc(7)), (260, SYSTEM, *_state("ESCALATED")),
                                (299, SYSTEM, "ESCALATED", esc(7)), (300, CREW, *_state("ACKNOWLEDGED")),
                                (900, SYSTEM, *_state("DISPATCHED")),  # a second dispatch does not count again
                                (1000, CREW, *_state("ON_SCENE")), (1900, OP, "CLOSURE_EXCEPTION", {}), (2000, OP, *_state("CLOSED"))])
        _case(db, "case-cccc", [(1, SYSTEM, "DUPLICATE_FLAGGED", {"field": "dup_status", "new": "FLAGGED"}),
                                (300, OP, "VERIFICATION_RECORDED", ok), (310, OP, "ESCALATED", esc(9))])


def test_figures_match_the_hand_calculation(client, op):
    start = iso(clock.now())
    _hand_example()
    clock.advance(1)
    end = iso(clock.now())
    clock.advance(5000)  # events after the period still belong to the cases reported in it
    q = {"from": start, "to": end}
    r = client.get("/api/analytics/shift", params=q, headers=op).json()
    assert {s["key"]: (s["count"], s["median_s"]) for s in r["steps"]} == {
        "verified": (3, 120), "dispatched": (2, 150), "acknowledged": (2, 220), "on_scene": (2, 870),
        "hospital_accepted": (1, 800), "closed": (2, 2500)}
    assert {c["key"]: c["count"] for c in r["counts"]} == {
        "cases": 3, "timers_passed": 1, "escalations": 3, "closed_with_exception": 1, "duplicate_flags": 1,
        "never_owned": 1, "never_owned_open": 1, "fast_forward": 1}

    out = client.get("/api/analytics/shift/export", params={**q, "format": "csv"}, headers=op)
    rows = {row[0]: row[1:] for row in csv.reader(io.StringIO(out.content.decode("utf-8-sig"))) if row}
    assert rows["Crew acknowledged"] == ["2", "220.0"] and rows["Escalations"] == ["3", ""]
    pdf = client.get("/api/analytics/shift/export", params={**q, "format": "pdf"}, headers=op)
    assert pdf.headers["content-type"] == "application/pdf" and pdf.content.startswith(b"%PDF") and len(pdf.content) > 5000


def test_period_is_half_open_and_checked(client, op):
    start = iso(clock.now())
    new_incident(client, op)
    count = lambda q: client.get("/api/analytics/shift", params=q, headers=op).json()["counts"][0]["count"]  # noqa: E731
    clock.advance(60)
    assert count({}) == 1 and count({"from": start, "to": iso(clock.now())}) == 1
    clock.advance(-120)
    before = iso(clock.now())
    clock.advance(120)
    assert count({"from": before, "to": start}) == 0
    assert client.get("/api/analytics/shift", params={"from": iso(clock.now()), "to": start}, headers=op).status_code == 400


def test_record_export_is_complete_logged_and_safe_in_a_spreadsheet(client, op):
    admin = auth(client, "admin1")
    a, b = new_incident(client, op), new_incident(client, op, lat=20.27, lon=85.80, description="other")
    client.patch(f"/api/incidents/{a['id']}", json={"description": "=HYPERLINK(1)", "reason": "test edit"}, headers=op)
    r = client.get("/api/admin/record.csv", params={"incident_id": a["id"]}, headers=admin)
    rows = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    timeline = client.get(f"/api/incidents/{a['id']}/timeline", headers=op).json()
    assert [int(x["id"]) for x in rows] == [e["id"] for e in timeline]
    assert rows[-1]["new_value"] == "'=HYPERLINK(1)"
    assert client.get("/api/admin/record.csv", headers=admin).status_code == 400
    r = client.get("/api/admin/record.csv", params={"from": "2000-01-01T00:00:00Z", "to": "2100-01-01T00:00:00Z"}, headers=admin)
    assert {int(x["incident_id"]) for x in csv.DictReader(io.StringIO(r.content.decode("utf-8-sig")))} == {a["id"], b["id"]}
    assert client.get("/api/admin/overview", headers=admin).json()["audit"][0]["target"] == "record.export"
