"""Incident-level actions shared by API, adapters and workers."""
from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.adapters import sim_notify
from app.errors import conflict
from app.models import Facility, Incident, Resource, ResourceAssignment, Task
from app.services import checklist, priority, state_machine, views
from app.services.bus import enqueue
from app.services.clock import clock
from app.services.events import SYSTEM, Actor, record
from app.services.tasks import complete, complete_key


def on_created(db: Session, inc: Incident) -> None:
    checklist.generate(db, inc, "on_received", start=inc.received_at)


def mark_verified(db: Session, inc: Incident, reason: str, actor: Actor) -> None:
    if inc.workflow_state == "RECEIVED":
        state_machine.transition(db, inc, "VERIFYING", actor, note="Verification started")
    state_machine.transition(db, inc, "VERIFIED", actor, note=reason)
    prev, inc.verification_status = inc.verification_status, "VERIFIED"
    record(db, inc, "VERIFICATION_RECORDED", actor, field="verification_status", prev=prev, new="VERIFIED", note=reason)
    complete_key(db, inc.id, "verify_incident", actor, reason)
    checklist.generate(db, inc, "on_verified")


def set_priority(db: Session, inc: Incident, level: str, reason: str, actor: Actor) -> None:
    """A human sets the priority; the rule-based suggestion is only recorded next to it."""
    sp, sr = priority.suggest(inc)
    prev, prev_reason = inc.priority, inc.priority_reason
    inc.priority, inc.priority_reason = level, reason
    record(db, inc, "PRIORITY_SET", actor, field="priority", prev=prev, new=level, note=reason,
           data={"suggested": sp, "suggested_reason": sr, "override": level != sp, "previous_reason": prev_reason})
    if inc.workflow_state == "VERIFIED":
        state_machine.transition(db, inc, "PRIORITISED", actor, note=reason)
        state_machine.transition(db, inc, "RESOURCE_SEARCH", SYSTEM, note="Searching for resources")
        checklist.generate(db, inc, "on_resource_needed")


def add_patient(db: Session, inc: Incident, key: str, level: str, reason: str, actor: Actor) -> tuple[Incident, bool]:
    """A linked case for one more patient of the same crash, with its own unit, hospital, tasks and closure."""
    db.execute(update(Incident).where(Incident.id == inc.id).values(updated_at=clock.now()))  # write lock first
    db.refresh(inc)
    root = inc.parent_id or inc.id
    if existing := db.scalars(select(Incident).where(Incident.idempotency_key == key)).first():
        if existing.parent_id != root:
            raise conflict("This idempotency key belongs to another incident")
        return existing, False
    if inc.workflow_state in state_machine.TERMINAL or inc.verification_status != "VERIFIED":
        raise conflict("A patient can be added only to a verified, open incident")
    now = clock.now()
    case = Incident(idempotency_key=key, source_type="OPERATOR", lat=inc.lat, lon=inc.lon, parent_id=root,
                    location_text=inc.location_text, highway_ref=inc.highway_ref, description=inc.description,
                    location_confidence=inc.location_confidence, reported_injured_count=1, patients_count=1,
                    received_at=now, updated_at=now, workflow_state="RECEIVED", verification_status="UNVERIFIED",
                    is_synthetic=True)
    db.add(case)
    db.flush()
    record(db, case, "INCIDENT_CREATED", actor, field="workflow_state", new="RECEIVED",
           note=f"Another patient of the crash in #{inc.id}: {reason}", data={"parent_id": root})
    record(db, inc, "PATIENT_CASE_ADDED", actor, new=case.id, note=reason, data={"incident_id": case.id})
    if inc.patients_count > 1:  # that patient is now counted in the new case
        record(db, inc, "FIELD_EDITED", actor, field="patients_count", prev=inc.patients_count,
               new=inc.patients_count - 1, note=f"One patient moved to #{case.id}")
        inc.patients_count -= 1
    mark_verified(db, case, f"Same crash as #{inc.id}, already verified", actor)
    set_priority(db, case, level, reason, actor)
    return case, True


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


def withdraw_referral(db: Session, inc: Incident, actor: Actor, why: str) -> None:
    """End the current referral, if any. The row stays as history; its open tasks become not applicable."""
    r = views.live_referral(db, inc.id)
    if not r:
        return
    r.selected = False
    code = db.get(Facility, r.facility_id).code
    for t in db.scalars(select(Task).where(Task.referral_id == r.id,
                                          Task.status.in_(["PENDING", "IN_PROGRESS", "BLOCKED"]))):
        complete(db, t, SYSTEM, f"Referral ended: {why}", status="NOT_APPLICABLE")
    record(db, inc, "REFERRAL_ENDED", actor, field="facility", prev=code, note=why, data={"referral_id": r.id})
    if r.status != "REJECTED":
        sim_notify.queue(db, inc, "REFERRAL_WITHDRAWN", "hospital", code, {"referral_id": r.id, "reason": why})


def end_case(db: Session, inc: Incident, to: str, actor: Actor, reason: str) -> None:
    """CANCELLED or REJECTED: release resources, mark open tasks not applicable."""
    state_machine.transition(db, inc, to, actor, note=reason)
    withdraw_referral(db, inc, actor, f"Incident {to.lower()}: {reason}")
    for a in db.scalars(select(ResourceAssignment).where(ResourceAssignment.incident_id == inc.id,
                                                          ResourceAssignment.active.is_(True))):
        release_assignment(db, a, actor, f"Incident {to.lower()}: {reason}", "CANCELLED")
    for t in db.scalars(select(Task).where(Task.incident_id == inc.id,
                                          Task.status.in_(["PENDING", "IN_PROGRESS", "BLOCKED"]))):
        complete(db, t, actor, f"Incident {to.lower()}: {reason}", status="NOT_APPLICABLE")
