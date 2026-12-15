"""JSON views of ORM rows. Times are ISO UTC with 'Z'."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters import sim_notify
from app.config import policy
from app.db import Base
from app.models import Escalation, Incident, Resource, ResourceAssignment, Task
from app.services import freshness, priority
from app.services.checklist import by_action
from app.services.clock import clock, iso
from app.services.state_machine import allowed_from


def row(obj: Base) -> dict[str, Any]:
    out = {}
    for col in obj.__table__.columns:
        v = getattr(obj, col.key)
        out[col.key] = iso(v) if isinstance(v, datetime) else v
    return out


def resource(r: Resource, now: datetime | None = None) -> dict[str, Any]:
    fr, age = freshness.classify(r.last_fix_at, now or clock.now())
    return {**row(r), "freshness": fr, "fix_age_s": None if age is None else round(age, 1),
            "freshness_policy": policy("freshness"), "simulated": True}


def task(t: Task) -> dict[str, Any]:
    return {**row(t), "by_action": by_action(t.key),
            "seconds_left": t.due_at and round((t.due_at - clock.now()).total_seconds())}


def escalation(db: Session, e: Escalation) -> dict[str, Any]:
    t, inc = db.get(Task, e.task_id), db.get(Incident, e.incident_id)
    return {**row(e), "task_title": t.title, "task_status": t.status, "owner_role": t.owner_role,
            "incident_state": inc.workflow_state, "priority": inc.priority, "location_text": inc.location_text}


def active_assignment(db: Session, incident_id: int) -> ResourceAssignment | None:
    return db.scalars(select(ResourceAssignment).where(
        ResourceAssignment.incident_id == incident_id, ResourceAssignment.active.is_(True))
        .order_by(ResourceAssignment.id.desc())).first()


def incident(db: Session, inc: Incident, detail: bool = False) -> dict[str, Any]:
    sp, sr = priority.suggest(inc)
    open_tasks = db.scalars(select(Task).where(Task.incident_id == inc.id,
                                               Task.status.in_(["PENDING", "IN_PROGRESS", "BLOCKED"]))).all()
    dues = [t for t in open_tasks if t.due_at]
    nxt = min(dues, key=lambda t: t.due_at) if dues else None
    esc = db.scalar(select(func.count()).select_from(Escalation).where(
        Escalation.incident_id == inc.id, Escalation.resolved_at.is_(None)))
    a = active_assignment(db, inc.id)
    out = {**row(inc), "suggested_priority": sp, "suggested_priority_reason": sr,
           "allowed_transitions": allowed_from(inc.workflow_state),
           "open_escalations": esc,
           "next_due": None if not nxt else {"task": nxt.title, "key": nxt.key, "owner_role": nxt.owner_role,
                                             "due_at": iso(nxt.due_at),
                                             "seconds_left": round((nxt.due_at - clock.now()).total_seconds())},
           "assignment": None}
    if a:
        r = db.get(Resource, a.resource_id)
        n = sim_notify.latest_dispatch(db, inc.id)
        out["assignment"] = {**row(a), "resource": resource(r), "dispatch": n and row(n)}
    if detail:
        from app.services.closure import missing_steps
        out["closure_missing"] = missing_steps(db, inc)
    return out
