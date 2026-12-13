"""Task completion. Escalations are resolved by completing the task, never the reverse."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import conflict
from app.models import Escalation, Incident, Task
from app.services.bus import enqueue
from app.services.clock import clock
from app.services.events import Actor, record


def complete(db: Session, task: Task, actor: Actor, evidence: str, status: str = "DONE") -> Task:
    if task.status in ("DONE", "NOT_APPLICABLE"):
        raise conflict(f"Task already {task.status}")
    inc = db.get(Incident, task.incident_id)
    prev = task.status
    task.status, task.completed_at, task.completed_by, task.completion_evidence = (
        status, clock.now(), actor.name, evidence)
    for esc in db.scalars(select(Escalation).where(Escalation.task_id == task.id,
                                                    Escalation.resolved_at.is_(None))):
        esc.resolved_at, esc.resolution = clock.now(), f"Task {status} by {actor.name}"
    record(db, inc, "TASK_COMPLETED", actor, field=f"task:{task.key}", prev=prev, new=status, note=evidence,
           data={"task_id": task.id})
    enqueue(db, "task.updated", {"incident_id": inc.id, "task_id": task.id})
    return task


def complete_key(db: Session, incident_id: int, key: str, actor: Actor, evidence: str) -> Task | None:
    from app.services.checklist import open_task

    t = open_task(db, incident_id, key)
    return complete(db, t, actor, evidence) if t else None
