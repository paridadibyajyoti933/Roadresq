"""SIMULATED notification adapter: delay, loss, retry with backoff. Nothing reaches a real person or service.

Sent, delivered and acknowledged are separate facts: a message that was sent may still be lost.
"""
from __future__ import annotations

import logging
import random
from datetime import timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import policy
from app.errors import ApiError
from app.models import FacilityReferral, Incident, Notification, Resource, ResourceAssignment
from app.services import metrics, state_machine
from app.services.clock import clock
from app.services.events import SYSTEM, record

log = logging.getLogger("roadresq.sim_notify")


def queue(db: Session, inc: Incident, message_type: str, role: str, ref: str | None = None,
          payload: dict[str, Any] | None = None) -> Notification:
    n = Notification(incident_id=inc.id, channel="SIM_PUSH", recipient_role=role, recipient_ref=ref,
                     message_type=message_type, payload=payload, created_at=clock.now(), delivery_status="QUEUED")
    db.add(n)
    return n


def lost() -> bool:
    return random.random() < policy("notifications")["loss_rate"]


def latest(db: Session, incident_id: int, message_type: str) -> Notification | None:
    return db.scalars(select(Notification).where(
        Notification.incident_id == incident_id, Notification.message_type == message_type)
        .order_by(Notification.id.desc())).first()


def tick(db: Session) -> None:
    """Move every open message one step. Commits per message."""
    for n in db.scalars(select(Notification).where(Notification.delivery_status.in_(["QUEUED", "SENT"]))).all():
        try:
            _step(db, n)
            db.commit()
        except ApiError as e:  # the incident moved meanwhile; one message must not block the others
            db.rollback()
            log.warning("notification %s: %s", n.id, e)


def _step(db: Session, n: Notification) -> None:
    cfg, now = policy("notifications"), clock.now()
    inc = db.get(Incident, n.incident_id)
    dispatch = n.message_type == "DISPATCH"
    a = db.get(ResourceAssignment, n.payload["assignment_id"], populate_existing=True) if dispatch else None
    r = (db.get(FacilityReferral, n.payload["referral_id"], populate_existing=True)
         if n.message_type == "REFERRAL" else None)
    if (a and not a.active) or (r and not r.selected):
        n.delivery_status = "CANCELLED"
        return
    if n.delivery_status == "QUEUED":
        if n.retry_count and now < n.sent_at + timedelta(seconds=cfg["retry_base_s"] * 2 ** (n.retry_count - 1)):
            return
        if a and not _mark_dispatched(db, a, inc, n):
            return
        if not n.retry_count:
            metrics.observe("notification_dispatch", (now - n.created_at).total_seconds() * 1000)
        n.delivery_status, n.sent_at = "SENT", now
    elif now >= n.sent_at + timedelta(seconds=cfg["delay_s"]):
        if not lost():
            n.delivery_status, n.delivered_at = "DELIVERED", now
            who = "crew has not acknowledged" if a else "hospital has not answered"
            event, note = "DELIVERED", f"Simulated message delivered; {who} yet"
        elif n.retry_count >= cfg["max_retries"]:
            n.delivery_status = "FAILED"
            event, note = "FAILED", f"Simulated message lost {n.retry_count + 1} times; no more retries"
        else:
            n.retry_count += 1
            n.delivery_status = "QUEUED"
            event, note = "LOST", f"Simulated message lost; retry {n.retry_count} of {cfg['max_retries']}"
        if a or r:
            record(db, inc, f"{n.message_type}_{event}", SYSTEM, note=note, source="sim_notify",
                   data={**n.payload, "notification_id": n.id})


def _mark_dispatched(db: Session, a: ResourceAssignment, inc: Incident, n: Notification) -> bool:
    """First attempt only: ASSIGNED becomes DISPATCHED. False if the assignment ended meanwhile."""
    if n.retry_count:
        return True
    if not db.execute(update(ResourceAssignment).where(
            ResourceAssignment.id == a.id, ResourceAssignment.active.is_(True), ResourceAssignment.status == "ASSIGNED")
            .values(status="DISPATCHED", dispatched_at=clock.now())).rowcount:
        return False
    db.refresh(inc)
    code = db.get(Resource, a.resource_id).code
    state_machine.transition(db, inc, "DISPATCHED", SYSTEM, source="sim_notify",
                             note=f"Simulated dispatch message sent to {code}; not yet acknowledged")
    return True
