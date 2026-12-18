"""P6: alerts are team notifications for the demo (R12)."""
from __future__ import annotations

import logging

import httpx
import pytest
from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.models import Alert, AuditLog
from app.services import alerts
from tests.conftest import auth, new_incident, to_search

TEAM = "+919990001111"
SECRET = "tok-should-never-appear"


@pytest.fixture()
def twilio(monkeypatch):
    sent: list[dict] = []
    monkeypatch.setattr(settings, "alert_channel", "whatsapp")
    monkeypatch.setattr(settings, "alert_allowlist", [TEAM])
    monkeypatch.setattr(settings, "twilio_sid", "AC123")
    monkeypatch.setattr(settings, "twilio_token", SECRET)
    state = {"code": 201}

    def post(url, data, auth):
        sent.append({"url": url, **data})
        return httpx.Response(state["code"])
    monkeypatch.setattr(alerts, "twilio_post", post)
    return sent, state


def flush():
    with SessionLocal() as db:
        alerts.tick(db)
        return list(db.scalars(select(Alert).order_by(Alert.id)))


def test_new_case_alert_has_prefix_id_and_link_only(client, op, twilio):
    sent, _ = twilio
    inc = new_incident(client, op, description="Rahul Sharma, bleeding, plate OD02AB1234")
    rows = flush()
    assert [r.trigger for r in rows] == ["new_unverified_case"] and rows[0].status == "SENT"
    body = sent[0]["Body"]
    assert body == f"[DEMO] RoadResQ case #{inc['id']}: {settings.alert_link_base}/#/incidents/{inc['id']}"
    assert "Rahul" not in body and "OD02" not in body and sent[0]["To"] == f"whatsapp:{TEAM}"


def test_assignment_and_triggers_queue(client, op, twilio):
    from tests.test_response import assign
    assign(client, op, to_search(client, op)["id"])
    assert {r.trigger for r in flush()} >= {"new_unverified_case", "crew_assignment"}


def test_allowlist_enforced(client, op, twilio, monkeypatch):
    new_incident(client, op)
    monkeypatch.setattr(settings, "alert_allowlist", ["+910000000000"])  # number removed before sending
    rows = flush()
    assert rows[0].status == "BLOCKED" and "allowlist" in rows[0].note and not twilio[0]


def test_no_allowlist_means_nothing_sent_on_real_channel(client, op, twilio, monkeypatch):
    monkeypatch.setattr(settings, "alert_allowlist", [])
    new_incident(client, op)
    assert flush() == [] and not twilio[0]


def test_hourly_cap(client, op, twilio, monkeypatch):
    monkeypatch.setattr(settings, "alert_max_per_hour", 2)
    for _ in range(3):
        new_incident(client, op)
    assert [r.status for r in flush()] == ["SENT", "SENT", "BLOCKED"] and len(twilio[0]) == 2


def test_kill_switch(client, op, twilio):
    admin = auth(client, "admin1")
    assert client.post("/api/admin/alerts/kill-switch", json={"on": True}, headers=op).status_code == 403
    assert client.post("/api/admin/alerts/kill-switch", json={"on": True}, headers=admin).json() == {"kill_switch": True}
    new_incident(client, op)
    assert flush()[0].note == "kill switch on" and not twilio[0]
    with SessionLocal() as db:
        a = db.scalars(select(AuditLog)).one()
        assert (a.actor, a.old_value, a.new_value) == ("admin1", "off", "on")


def test_failure_falls_back_and_hides_secrets(client, op, twilio, caplog):
    twilio[1]["code"] = 500
    caplog.set_level(logging.DEBUG)
    inc = new_incident(client, op)  # the workflow call itself succeeded
    rows = flush()
    assert [(r.channel, r.status) for r in rows] == [("whatsapp", "FAILED"), ("simulated", "DELIVERED")]
    assert rows[1].fallback_of == rows[0].id and inc["id"]
    log = client.get("/api/admin/alerts", headers=auth(client, "admin1")).text
    assert SECRET not in caplog.text and SECRET not in log and TEAM not in log  # recipients masked
    assert all(SECRET not in (r.note or "") for r in rows)


def test_simulated_default_needs_no_credentials(client, op):
    assert settings.alert_channel == "simulated"
    new_incident(client, op)
    rows = flush()
    assert rows[0].status == "DELIVERED" and rows[0].recipient == "team (simulated)"


def test_sms_disabled_by_default(client, op, twilio, monkeypatch):
    monkeypatch.setattr(settings, "alert_channel", "sms")
    new_incident(client, op)
    rows = flush()
    assert rows[0].status == "FAILED" and "DLT" in rows[0].note and not twilio[0]
