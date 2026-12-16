"""Closure guard: list exactly what is missing before an incident may be CLOSED."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import bad_request, conflict
from app.models import FacilityReferral, Incident, ResourceAssignment, Task
from app.services import state_machine, views
from app.services.checklist import open_task
from app.services.events import Actor, record
from app.services.lifecycle import release_assignment, withdraw_referral
from app.services.tasks import complete


def missing_steps(db: Session, inc: Incident) -> list[str]:
    missing: list[str] = []
    if not inc.disposition:
        missing.append("Disposition not recorded")
    unreleased = db.scalars(select(ResourceAssignment).where(
        ResourceAssignment.incident_id == inc.id, ResourceAssignment.active.is_(True),
        ResourceAssignment.released_at.is_(None))).all()
    for a in unreleased:
        missing.append(f"Resource on assignment #{a.id} not released")
    handed = db.scalars(select(FacilityReferral).where(
        FacilityReferral.incident_id == inc.id, FacilityReferral.handover_at.is_not(None))).first()
    if not handed and not inc.closure_exception:
        missing.append("Handover not confirmed by hospital (or record a justified exception)")
    for t in db.scalars(select(Task).where(Task.incident_id == inc.id, Task.required.is_(True),
                                          Task.status.not_in(["DONE", "NOT_APPLICABLE"]))):
        missing.append(f"Task not done: {t.title} [{t.owner_role}]")
    return missing


def record_exception(db: Session, inc: Incident, reason: str, actor: Actor) -> None:
    """Justified exception: stands in for the hospital handover only. Every other required step still blocks."""
    if not state_machine.can(inc.workflow_state, "CLOSED"):
        raise conflict(f"Illegal transition {inc.workflow_state} -> CLOSED")
    if inc.workflow_state == "HANDOVER":
        raise bad_request("The handover is confirmed, so no exception is needed")
    record(db, inc, "CLOSURE_EXCEPTION", actor, field="closure_exception", prev=inc.closure_exception, new=reason,
           note="Justified exception in place of hospital handover")
    inc.closure_exception = reason
    why = f"Closure exception: {reason}"
    withdraw_referral(db, inc, actor, why)
    if a := views.active_assignment(db, inc.id):
        release_assignment(db, a, actor, why, "COMPLETED")
    if t := open_task(db, inc.id, "select_facility"):
        complete(db, t, actor, why, "NOT_APPLICABLE")


state_machine.register_guard("CLOSED", missing_steps)
