"""Closure guard: list exactly what is missing before an incident may be CLOSED."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import FacilityReferral, Incident, ResourceAssignment, Task
from app.services import state_machine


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


state_machine.register_guard("CLOSED", missing_steps)
