"""Crew actions, tasks and escalations."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.incidents import get_incident
from app.auth.deps import actor_of, current_user, require
from app.db import get_db
from app.errors import ApiError, conflict, not_found
from app.models import Escalation, Incident, ResourceAssignment, Task, User
from app.schemas import ReasonIn, TaskCompleteIn
from app.services import checklist, escalation, response, tasks, views

router = APIRouter(prefix="/api", tags=["response"])
CREW = require("responder")


def own_unit(user: User, a: ResourceAssignment) -> None:
    if user.role == "responder" and user.resource_id not in (None, a.resource_id):
        raise ApiError(403, "forbidden", "This assignment belongs to another unit")


def _assignment(db: Session, assignment_id: int, user: User) -> ResourceAssignment:
    a = db.get(ResourceAssignment, assignment_id)
    if not a:
        raise not_found(f"Assignment {assignment_id}")
    own_unit(user, a)
    return a


@router.get("/assignments")
def my_assignments(db: Session = Depends(get_db), user: User = Depends(CREW)) -> list[dict]:
    """Active assignments of the caller's unit (all units for accounts not tied to one)."""
    q = select(ResourceAssignment).where(ResourceAssignment.active.is_(True)).order_by(ResourceAssignment.id.desc())
    if user.resource_id:
        q = q.where(ResourceAssignment.resource_id == user.resource_id)
    return [views.incident(db, db.get(Incident, a.incident_id)) for a in db.scalars(q)]


@router.post("/assignments/{assignment_id}/reject")
def reject(assignment_id: int, body: ReasonIn, db: Session = Depends(get_db), user: User = Depends(CREW)) -> dict:
    a = _assignment(db, assignment_id, user)
    response.reject(db, a, body.reason, actor_of(user))
    db.commit()
    return views.incident(db, db.get(Incident, a.incident_id))


@router.post("/assignments/{assignment_id}/{action}")
def advance(assignment_id: int, action: Literal["acknowledge", "depart", "arrive", "transfer"],
            db: Session = Depends(get_db), user: User = Depends(CREW)) -> dict:
    a = _assignment(db, assignment_id, user)
    response.advance(db, a, action, actor_of(user))
    db.commit()
    return views.incident(db, db.get(Incident, a.incident_id))


@router.get("/incidents/{incident_id}/tasks")
def list_tasks(incident_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)) -> list[dict]:
    get_incident(db, incident_id)
    return [views.task(t) for t in db.scalars(select(Task).where(Task.incident_id == incident_id).order_by(Task.id))]


def _task(db: Session, task_id: int, user: User) -> Task:
    """Operators may act on any task; other roles only on their own."""
    t = db.get(Task, task_id)
    if not t:
        raise not_found(f"Task {task_id}")
    if user.role not in ("operator", "admin", t.owner_role):
        raise ApiError(403, "forbidden", f"This task belongs to role: {t.owner_role}")
    if t.assignment_id:
        own_unit(user, db.get(ResourceAssignment, t.assignment_id))
    return t


@router.post("/tasks/{task_id}/complete")
def complete_task(task_id: int, body: TaskCompleteIn, db: Session = Depends(get_db),
                  user: User = Depends(current_user)) -> dict:
    t = _task(db, task_id, user)
    if checklist.by_action(t.key):
        raise conflict(f"'{t.title}' is completed only by the action itself, not by ticking it off")
    tasks.complete(db, t, actor_of(user), body.evidence, body.status)
    db.commit()
    return views.task(t)


@router.post("/tasks/{task_id}/escalate")
def escalate_task(task_id: int, body: ReasonIn, db: Session = Depends(get_db),
                  user: User = Depends(current_user)) -> dict:
    esc = escalation.manual(db, _task(db, task_id, user), body.reason, actor_of(user))
    db.commit()
    return views.escalation(db, esc)


@router.get("/escalations")
def list_escalations(open: bool = True, incident_id: int | None = None, db: Session = Depends(get_db),
                     _: User = Depends(current_user)) -> list[dict]:
    q = select(Escalation).order_by(Escalation.id.desc()).limit(200)
    if open:
        q = q.where(Escalation.resolved_at.is_(None))
    if incident_id:
        q = q.where(Escalation.incident_id == incident_id)
    return [views.escalation(db, e) for e in db.scalars(q)]
