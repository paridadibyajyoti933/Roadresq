"""Generate role checklists (config/checklists.yaml) as tasks with SLA due times."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import policy
from app.models import Incident, Task
from app.services.bus import enqueue
from app.services.clock import clock


def sla_seconds(key: str, distance_km: float | None = None) -> float | None:
    for s in policy("sla")["steps"]:
        if s["key"] == key:
            sec = float(s["seconds"])
            if distance_km and "scale_km" in s and distance_km > s["scale_km"]:
                sec += (distance_km - s["scale_km"]) * s.get("per_km_beyond", 0)
            return sec
    return None


def generate(db: Session, inc: Incident, phase: str, *, start: datetime | None = None,
             assignment_id: int | None = None, referral_id: int | None = None,
             distance_km: float | None = None, timed_keys: set[str] | None = None) -> list[Task]:
    """Create tasks for a phase. Tasks are only timed (due_at) if their key is in timed_keys
    (or timed_keys is None); later steps get due_at when their predecessor completes."""
    now = start or clock.now()
    existing = {t.key for t in db.scalars(select(Task).where(
        Task.incident_id == inc.id, Task.status.in_(["PENDING", "IN_PROGRESS", "BLOCKED"])))}
    created = []
    for item in policy("checklists").get(phase, []):
        if item["key"] in existing:
            continue
        due = None
        if timed_keys is None or item["key"] in timed_keys:
            sec = item.get("due_s") or (sla_seconds(item["sla_key"], distance_km) if item.get("sla_key") else None)
            due = now + timedelta(seconds=sec) if sec else None
        t = Task(incident_id=inc.id, key=item["key"], owner_role=item["owner_role"], title=item["title"],
                 priority=inc.priority, required=item.get("required", True), status="PENDING",
                 created_at=clock.now(), due_at=due, sla_key=item.get("sla_key"),
                 assignment_id=assignment_id, referral_id=referral_id)
        db.add(t)
        created.append(t)
    if created:
        enqueue(db, "task.updated", {"incident_id": inc.id})
    return created


def by_action(key: str) -> bool:
    """True if only the workflow action itself may complete the task (a tick must never stand in for it)."""
    return any(i["key"] == key and i.get("by_action") for items in policy("checklists").values() for i in items)


def start_timer(db: Session, incident_id: int, key: str, start: datetime, distance_km: float | None = None) -> None:
    """Set the due time of a step when the step before it completes."""
    t = open_task(db, incident_id, key)
    sec = sla_seconds(t.sla_key, distance_km) if t and t.sla_key else None
    if sec:
        t.due_at = start + timedelta(seconds=sec)
        enqueue(db, "task.updated", {"incident_id": incident_id, "task_id": t.id})


def open_task(db: Session, incident_id: int, key: str) -> Task | None:
    return db.scalars(select(Task).where(
        Task.incident_id == incident_id, Task.key == key,
        Task.status.in_(["PENDING", "IN_PROGRESS", "BLOCKED"])).order_by(Task.id.desc())).first()
