"""Crew actions on an assignment: acknowledge, depart, arrive, transfer, reject."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.adapters import sim_notify
from app.errors import conflict
from app.models import ClientAction, Incident, Resource, ResourceAssignment
from app.services import checklist, playback, state_machine, views
from app.services.clock import clock, iso, naive_utc
from app.services.events import Actor, record
from app.services.lifecycle import release_assignment
from app.services.tasks import complete_key


@dataclass(frozen=True)
class Step:
    frm: str  # assignment status before
    to: str  # assignment status after
    stamp: str
    state: str  # incident state after
    done_key: str | None = None
    next_key: str | None = None  # task whose SLA timer starts now


STEPS = {
    "acknowledge": Step("DISPATCHED", "ACKNOWLEDGED", "acknowledged_at", "ACKNOWLEDGED", "acknowledge_dispatch", "depart"),
    "depart": Step("ACKNOWLEDGED", "EN_ROUTE", "departed_at", "EN_ROUTE", "depart", "arrive_scene"),
    "arrive": Step("EN_ROUTE", "ON_SCENE", "arrived_at", "ON_SCENE", "arrive_scene"),
    "transfer": Step("ON_SCENE", "TRANSPORTING", "transfer_at", "PATIENT_TRANSFER"),
}
REJECTABLE = ("ASSIGNED", "DISPATCHED", "ACKNOWLEDGED", "EN_ROUTE")
LATE_S = 10  # an action received later than this after the tap is marked as recorded offline


def first_time(db: Session, a: ResourceAssignment, action: str, key: str | None, occurred_at: datetime | None,
               actor: Actor) -> bool:
    """False if this very tap is already recorded. The key is saved in the same transaction as the action."""
    if not key:
        return True
    now, at = clock.now(), occurred_at and naive_utc(occurred_at)
    assignment_id = a.id
    db.add(ClientAction(key=key, assignment_id=assignment_id, action=action, occurred_at=at, received_at=now))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        old = db.get(ClientAction, key)
        if (old.assignment_id, old.action) != (assignment_id, action):
            raise conflict("This action key was already used for another action") from None
        return False
    if at and (now - at).total_seconds() > LATE_S:
        record(db, db.get(Incident, a.incident_id), "RECORDED_OFFLINE", actor, source="crew_app",
               note=f"'{action}' was recorded on the crew device at {iso(at)} and received "
                    f"{(now - at).total_seconds():.0f} s later. Recorded times and limits use the time of receipt.",
               data={"assignment_id": a.id, "action": action, "occurred_at": iso(at)})
    return True


def _claim(db: Session, a: ResourceAssignment, action: str, from_: tuple[str, ...], values: dict) -> Incident:
    """Conditional update, so a crew action cannot race with the operator replacing the unit."""
    if not db.execute(update(ResourceAssignment).where(
            ResourceAssignment.id == a.id, ResourceAssignment.active.is_(True), ResourceAssignment.status.in_(from_))
            .values(**values)).rowcount:
        db.refresh(a)
        raise conflict(f"Cannot {action}: this assignment is {a.status}")
    db.refresh(a)
    inc = db.get(Incident, a.incident_id)
    db.refresh(inc)
    return inc


def advance(db: Session, a: ResourceAssignment, action: str, actor: Actor) -> None:
    s, now = STEPS[action], clock.now()
    inc = _claim(db, a, action, (s.frm,), {"status": s.to, s.stamp: now})
    note = f"{db.get(Resource, a.resource_id).code}: {action}"
    state_machine.transition(db, inc, s.state, actor, note=note, data=playback.mark(db))
    if s.done_key:
        complete_key(db, inc.id, s.done_key, actor, note)
    if s.next_key:
        checklist.start_timer(db, inc.id, s.next_key, now, a.distance_m and a.distance_m / 1000)
    if action == "arrive" and not views.live_referral(db, inc.id):
        checklist.generate(db, inc, "on_destination_needed")
    if action == "acknowledge" and (n := sim_notify.latest(db, inc.id, "DISPATCH")):
        n.acknowledged_at, n.delivery_status = now, "ACKED"


def reject(db: Session, a: ResourceAssignment, reason: str, actor: Actor) -> None:
    inc = _claim(db, a, "reject", REJECTABLE, {"rejected_at": clock.now(), "reject_reason": reason})
    code = db.get(Resource, a.resource_id).code
    release_assignment(db, a, actor, f"Rejected by crew: {reason}", "REJECTED")
    record(db, inc, "ASSIGNMENT_REJECTED", actor, field="assignment", prev=a.id, new="REJECTED", note=reason,
           data={"assignment_id": a.id, "resource_id": a.resource_id})
    state_machine.transition(db, inc, "REASSIGNMENT_REQUIRED", actor, note=f"{code} rejected: {reason}")
    checklist.generate(db, inc, "on_resource_needed")
