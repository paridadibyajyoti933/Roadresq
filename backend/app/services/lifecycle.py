"""Incident-level actions shared by API, adapters and workers."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters import sim_notify
from app.models import Incident, Resource, ResourceAssignment, Task
from app.services import checklist, state_machine
from app.services.bus import enqueue
from app.services.clock import clock
from app.services.events import SYSTEM, Actor, record
from app.services.tasks import complete


def on_created(db: Session, inc: Incident) -> None:
    checklist.generate(db, inc, "on_received", start=inc.received_at)


def release_assignment(db: Session, a: ResourceAssignment, actor: Actor, why: str, status: str) -> None:
    """End an assignment and free its resource (if not held by another active assignment)."""
    a.active, a.status, a.released_at = False, status, clock.now()
    r = db.get(Resource, a.resource_id)
    still_busy = db.scalars(select(ResourceAssignment).where(
        ResourceAssignment.resource_id == r.id, ResourceAssignment.active.is_(True),
        ResourceAssignment.id != a.id)).first()
    if not still_busy:
        r.availability = "AVAILABLE"
    for t in db.scalars(select(Task).where(Task.assignment_id == a.id,
                                          Task.status.in_(["PENDING", "IN_PROGRESS", "BLOCKED"]))):
        complete(db, t, SYSTEM, f"Assignment ended ({status}): {why}", status="NOT_APPLICABLE")
    inc = db.get(Incident, a.incident_id)
    record(db, inc, "RESOURCE_RELEASED", actor, field="assignment", prev=a.id, new=status, note=why,
           data={"resource_id": r.id, "assignment_id": a.id})
    if a.dispatched_at and status in ("SUPERSEDED", "CANCELLED"):
        sim_notify.queue(db, inc, "STAND_DOWN", "responder", r.code, {"assignment_id": a.id, "reason": why})
    enqueue(db, "resource.updated", {"id": r.id})


def end_case(db: Session, inc: Incident, to: str, actor: Actor, reason: str) -> None:
    """CANCELLED or REJECTED: release resources, mark open tasks not applicable."""
    state_machine.transition(db, inc, to, actor, note=reason)
    for a in db.scalars(select(ResourceAssignment).where(ResourceAssignment.incident_id == inc.id,
                                                          ResourceAssignment.active.is_(True))):
        release_assignment(db, a, actor, f"Incident {to.lower()}: {reason}", "CANCELLED")
    for t in db.scalars(select(Task).where(Task.incident_id == inc.id,
                                          Task.status.in_(["PENDING", "IN_PROGRESS", "BLOCKED"]))):
        complete(db, t, actor, f"Incident {to.lower()}: {reason}", status="NOT_APPLICABLE")
