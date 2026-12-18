"""Team alerts for the demo (R12). Not emergency dispatch.

Every text is "[DEMO] RoadResQ case #<id>: <link>" and nothing else: no names, no patient details.
Only numbers in ALERT_ALLOWLIST receive anything; an hourly cap and an admin kill switch apply.
Rows are queued inside the workflow transaction and sent by a worker, so a slow or failing
channel never blocks the workflow. A Twilio error falls back to the simulated channel and is logged.
"""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import TYPE_CHECKING

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Alert, AppSetting
from app.services.clock import clock

if TYPE_CHECKING:
    from app.models import Incident, IncidentEvent

log = logging.getLogger("roadresq.alerts")
PREFIX = "[DEMO]"
KILL = "alerts_kill_switch"
SIM_RECIPIENT = "team (simulated)"


def text_for(incident_id: int) -> str:
    return f"{PREFIX} RoadResQ case #{incident_id}: {settings.alert_link_base}/#/incidents/{incident_id}"


def mask(n: str) -> str:
    return n if n == SIM_RECIPIENT else n[:3] + "*" * max(0, len(n) - 7) + n[-4:]


def trigger_of(inc: Incident, ev: IncidentEvent) -> str | None:
    t = ev.event_type
    if t == "INCIDENT_CREATED" and inc.verification_status == "UNVERIFIED":
        return "new_unverified_case"
    if t in ("RESOURCE_ASSIGNED", "RESOURCE_REASSIGNED"):
        return "crew_assignment"
    if t == "ESCALATED" and 1 <= (ev.data or {}).get("level", 0) <= 3:
        return f"escalation_level_{ev.data['level']}"
    if t == "MIST_UPDATED":
        return "hospital_pre_arrival"
    if t == "STATE_CHANGED" and ev.new_value == "TRACKING_STALE":
        return "stale_unit"
    return None


def on_event(db: Session, inc: Incident, ev: IncidentEvent) -> None:
    """Queue alerts for a trigger event. Never raises: an alert must not undo a workflow step."""
    try:
        trig = trigger_of(inc, ev)
        if not trig:
            return
        channel = settings.alert_channel
        recipients = settings.alert_allowlist or ([SIM_RECIPIENT] if channel == "simulated" else [])
        for r in recipients:
            db.add(Alert(created_at=clock.now(), trigger=trig, incident_id=inc.id, channel=channel, recipient=r,
                         text=text_for(inc.id)))
    except Exception:
        log.exception("alert queueing failed; workflow continues")


def kill_switch(db: Session) -> bool:
    s = db.get(AppSetting, KILL)
    return bool(s and s.value == "on")


def _sent_last_hour(db: Session) -> int:
    return db.scalar(select(func.count(Alert.id)).where(
        Alert.sent_at >= clock.now() - timedelta(hours=1), Alert.status.in_(("SENT", "DELIVERED")))) or 0


def twilio_post(url: str, data: dict, auth: tuple[str, str]) -> httpx.Response:
    """The only network call; tests replace it."""
    return httpx.post(url, data=data, auth=auth, timeout=10)


def _send_twilio(a: Alert) -> None:
    if a.channel == "sms" and not settings.alert_sms_enabled:
        raise RuntimeError("SMS channel disabled (Indian SMS needs DLT registration)")
    if not (settings.twilio_sid and settings.twilio_token):
        raise RuntimeError("Twilio credentials not set")
    to, frm = (f"whatsapp:{a.recipient}", settings.twilio_whatsapp_from) if a.channel == "whatsapp" \
        else (a.recipient, settings.twilio_sms_from)
    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_sid}/Messages.json"
    r = twilio_post(url, {"From": frm, "To": to, "Body": a.text}, (settings.twilio_sid, settings.twilio_token))
    if r.status_code >= 300:
        raise RuntimeError(f"Twilio HTTP {r.status_code}")  # body may echo account data: not logged


def tick(db: Session) -> int:
    """Send queued alerts. Returns how many were handled."""
    rows = list(db.scalars(select(Alert).where(Alert.status == "QUEUED").order_by(Alert.id).limit(20)))
    for a in rows:
        now = clock.now()
        assert a.text.startswith(PREFIX)
        if kill_switch(db):
            a.status, a.note = "BLOCKED", "kill switch on"
        elif a.recipient != SIM_RECIPIENT and a.recipient not in settings.alert_allowlist:
            a.status, a.note = "BLOCKED", "recipient not in allowlist"
        elif _sent_last_hour(db) >= settings.alert_max_per_hour:
            a.status, a.note = "BLOCKED", f"hourly cap of {settings.alert_max_per_hour} reached"
        elif a.channel == "simulated":
            a.status, a.sent_at, a.delivered_at, a.note = "DELIVERED", now, now, "simulated: nothing left this computer"
        else:
            try:
                _send_twilio(a)
                a.status, a.sent_at, a.note = "SENT", now, "accepted by Twilio; delivery not confirmed (no status callback)"
            except Exception as e:  # noqa: BLE001: any channel error falls back
                a.status, a.note = "FAILED", str(e)[:300]
                log.warning("alert %s via %s failed (%s); simulated fallback", a.id, a.channel, a.note)
                db.add(Alert(created_at=now, trigger=a.trigger, incident_id=a.incident_id, channel="simulated",
                             recipient=a.recipient, text=a.text, status="DELIVERED", sent_at=now, delivered_at=now,
                             note=f"fallback after {a.channel} failure", fallback_of=a.id))
        db.flush()
    db.commit()
    return len(rows)
