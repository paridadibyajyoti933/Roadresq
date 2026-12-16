"""Read-only figures from stored events, tasks and metrics. Prototype measurements on synthetic incidents."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import policy
from app.models import Escalation, Incident, IncidentEvent, Metric, ResourceAssignment, Task
from app.services.clock import clock, iso
from app.services.closure import missing_steps
from app.services.metrics import percentile
from app.services.state_machine import TERMINAL

LATENCY_SAMPLE = 5000


def _states(db: Session, incident_id: int | None = None) -> dict[int, list[tuple[str, datetime]]]:
    """(state, entered at) per incident, oldest first."""
    q = select(IncidentEvent.incident_id, IncidentEvent.new_value, IncidentEvent.at).where(
        IncidentEvent.field == "workflow_state").order_by(IncidentEvent.id)
    if incident_id:
        q = q.where(IncidentEvent.incident_id == incident_id)
    out = defaultdict(list)
    for i, state, at in db.execute(q):
        out[i].append((state, at))
    return out


def _lateness(t: Task, now: datetime) -> float | None:
    """Seconds past the limit (negative: in time). None: no limit, still running, or dropped before the limit."""
    if not t.due_at:
        return None
    late = ((t.completed_at or now) - t.due_at).total_seconds()
    return late if t.status == "DONE" or late >= 0 else None


def waterfall(db: Session, inc: Incident) -> dict[str, Any]:
    now, steps = clock.now(), _states(db, inc.id)[inc.id]
    start, closed = steps[0][1], inc.workflow_state in TERMINAL
    stages = []
    for k, (state, at) in enumerate(steps):
        if state in TERMINAL:
            continue
        end = steps[k + 1][1] if k + 1 < len(steps) else now
        stages.append({"state": state, "started_at": iso(at), "offset_s": round((at - start).total_seconds(), 1),
                       "seconds": round((end - at).total_seconds(), 1)})
    tasks = db.scalars(select(Task).where(Task.incident_id == inc.id).order_by(Task.id))
    late = [(t, s) for t in tasks if (s := _lateness(t, now)) is not None and (s > 0 or t.status != "DONE")]
    return {"incident_id": inc.id, "state": inc.workflow_state, "open": not closed, "stages": stages,
            "total_s": round(((steps[-1][1] if closed else now) - start).total_seconds(), 1),
            "late_steps": [{"title": t.title, "owner_role": t.owner_role, "late_s": round(s), "status": t.status}
                           for t, s in late]}


def sla(db: Session) -> dict[str, Any]:
    now, cfg = clock.now(), policy("sla")
    results = defaultdict(list)
    for t in db.scalars(select(Task).where(Task.sla_key.is_not(None), Task.due_at.is_not(None))):
        if (late := _lateness(t, now)) is not None:
            results[t.sla_key].append(t.status == "DONE" and late <= 0)
    steps = [{"key": s["key"], "limit_s": s["seconds"], "owner_role": s["owner_role"], "source_note": s["source_note"],
              "met": sum(r), "measured": len(r), "pass_rate": sum(r) / len(r) if r else None}
             for s in cfg["steps"] for r in [results[s["key"]]]]
    # ERSS-style stages: first time each state was reached.
    marks = [("call_taker_s", "RECEIVED", "PRIORITISED"), ("dispatcher_s", "PRIORITISED", "DISPATCHED"),
             ("vehicle_s", "DISPATCHED", "ON_SCENE")]
    firsts = [dict(reversed(s)) for s in _states(db).values()]
    erss = []
    for key, a, b in marks:
        took = [(f[b] - f[a]).total_seconds() for f in firsts if a in f and b in f]
        cap = cfg["erss_stages"][key]
        erss.append({"stage": key.removesuffix("_s"), "cap_s": cap, "measured": len(took),
                     "within_cap": sum(x <= cap for x in took), "p50_s": percentile(took, 50)})
    return {"note": cfg["note"], "steps": steps, "erss_stages": erss}


def lifecycle(db: Session) -> dict[str, Any]:
    by_state = Counter(db.scalars(select(Incident.workflow_state)))
    assigned = db.scalars(select(ResourceAssignment)).all()
    acks = [(a.acknowledged_at - a.assigned_at).total_seconds() for a in assigned if a.acknowledged_at]
    stale = db.scalar(select(func.count()).select_from(IncidentEvent).where(
        IncidentEvent.field == "workflow_state", IncidentEvent.new_value == "TRACKING_STALE"))
    # Patient delivered, so the case looks finished, but the closure guard still lists steps.
    kept = []
    for inc in db.scalars(select(Incident).where(Incident.workflow_state == "HANDOVER")):
        missing = [m for m in missing_steps(db, inc) if m.startswith("Task")]
        if missing:
            kept.append({"incident_id": inc.id, "missing": missing})
    return {"total": sum(by_state.values()), "by_state": by_state, "escalations": db.scalar(select(func.count(Escalation.id))),
            "acknowledgement": {"measured": len(acks), "p50_s": percentile(acks, 50), "p95_s": percentile(acks, 95),
                                "ended_without": sum(not a.acknowledged_at and not a.active for a in assigned)},
            "stale_gps_detections": stale, "kept_open": kept}


def latency(db: Session) -> list[dict[str, Any]]:
    out = []
    for name in db.scalars(select(Metric.name).distinct().order_by(Metric.name)).all():
        v = db.scalars(select(Metric.value_ms).where(Metric.name == name).order_by(Metric.id.desc())
                       .limit(LATENCY_SAMPLE)).all()
        out.append({"name": name, "samples": len(v), "p50_ms": percentile(v, 50), "p95_ms": percentile(v, 95),
                    "max_ms": max(v)})
    return out
