"""SLA escalation and tracking checks. An escalation never completes or closes a task."""
from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.adapters import sim_notify
from app.config import policy
from app.errors import ApiError, conflict
from app.models import Escalation, Incident, Resource, ResourceAssignment, Task
from app.services import freshness, state_machine
from app.services.bus import enqueue
from app.services.clock import clock
from app.services.events import SYSTEM, Actor, record

OPEN = ("PENDING", "IN_PROGRESS", "BLOCKED")


def _rule(task: Task) -> dict:
    sla = policy("sla")
    return next((s for s in sla["steps"] if s["key"] == task.sla_key), sla["default_escalation"])


def _create(db: Session, task: Task, level: int, reason: str, actor: Actor, sla_key: str | None) -> Escalation | None:
    """None if the task was finished meanwhile."""
    if not db.execute(update(Task).where(Task.id == task.id, Task.status.in_(OPEN))
                      .values(escalation_level=max(level, task.escalation_level))).rowcount:
        return None
    inc = db.get(Incident, task.incident_id)
    db.refresh(inc)
    target = _rule(task)["escalation_target_role"]
    esc = Escalation(incident_id=inc.id, task_id=task.id, sla_key=sla_key, level=level, created_at=clock.now(),
                     target_role=target, reason=reason)
    db.add(esc)
    db.flush()
    record(db, inc, "ESCALATED", actor, field=f"task:{task.key}", prev=task.status, new=task.status,
           note=f"Level {level} to {target}: {reason}. The task stays open.",
           data={"escalation_id": esc.id, "task_id": task.id, "level": level, "target_role": target})
    sim_notify.queue(db, inc, "ESCALATION", target, payload={"escalation_id": esc.id})
    enqueue(db, "escalation.created", {"id": esc.id, "incident_id": inc.id})
    return esc


def manual(db: Session, task: Task, reason: str, actor: Actor) -> Escalation:
    level = task.escalation_level + 1
    if task.status in OPEN and level > _rule(task)["max_level"]:
        raise conflict(f"Task is already at its highest escalation level ({task.escalation_level})")
    # sla_key None marks it as manual, so it never replaces the automatic one at the due time.
    esc = _create(db, task, level, reason, actor, None)
    if not esc:
        raise conflict("Task is already finished")
    return esc


def check_overdue(db: Session) -> int:
    """Escalate every open task past its due time; next level every escalation_repeat_s."""
    now, repeat, made = clock.now(), policy("sla")["escalation_repeat_s"], 0
    due = select(Task).join(Incident, Incident.id == Task.incident_id).where(
        Task.status.in_(OPEN), Task.due_at <= now, Incident.workflow_state.not_in(state_machine.TERMINAL))
    for t in db.scalars(due).all():
        over = (now - t.due_at).total_seconds()
        level = min(1 + int(over // repeat), _rule(t)["max_level"])
        last = db.scalar(select(func.max(Escalation.level)).where(
            Escalation.task_id == t.id, Escalation.sla_key.is_not(None))) or 0
        if level <= last:
            continue
        if _create(db, t, level, f"'{t.title}' overdue by {int(over)} s", SYSTEM, t.sla_key or "due_at"):
            inc = db.get(Incident, t.incident_id)
            if t.key == "acknowledge_dispatch" and state_machine.can(inc.workflow_state, "ESCALATED"):
                state_machine.transition(db, inc, "ESCALATED", SYSTEM, source="worker",
                                         note="Dispatch not acknowledged in time; operator may replace the unit")
            made += 1
        db.commit()
    return made


def check_tracking(db: Session) -> None:
    """EN_ROUTE <-> TRACKING_STALE, from the age of the assigned unit's last GPS fix."""
    q = select(Incident, Resource).join(ResourceAssignment, ResourceAssignment.incident_id == Incident.id) \
        .join(Resource, Resource.id == ResourceAssignment.resource_id) \
        .where(ResourceAssignment.active.is_(True), Incident.workflow_state.in_(["EN_ROUTE", "TRACKING_STALE"]))
    for inc, r in db.execute(q).all():
        state, age = freshness.classify(r.last_fix_at, clock.now())
        to = "TRACKING_STALE" if state in ("STALE", "UNAVAILABLE") else "EN_ROUTE"
        if inc.workflow_state == to:
            continue
        fix = "no GPS fix" if age is None else f"last GPS fix {age:.0f} s ago ({state})"
        try:
            state_machine.transition(db, inc, to, SYSTEM, source="worker", note=f"{r.code}: {fix}")
        except ApiError:  # the crew or operator moved the incident first
            db.rollback()
            continue
        if to == "TRACKING_STALE":
            sim_notify.queue(db, inc, "TRACKING_STALE", "operator", payload={"resource_id": r.id})
        db.commit()


def tick(db: Session) -> None:
    check_overdue(db)
    check_tracking(db)
