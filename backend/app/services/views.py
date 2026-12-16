"""JSON views of ORM rows. Times are ISO UTC with 'Z'."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.adapters import sim_notify
from app.config import policy
from app.db import Base
from app.models import Escalation, Facility, FacilityReferral, Incident, Resource, ResourceAssignment, RouteRecord, Task
from app.services import freshness, priority
from app.services.checklist import by_action
from app.services.clock import clock, iso
from app.services.routing import TRAFFIC_NOTE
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


def live_referral(db: Session, incident_id: int) -> FacilityReferral | None:
    """The current referral, until it is rejected, withdrawn or handed over."""
    return db.scalars(select(FacilityReferral).where(
        FacilityReferral.incident_id == incident_id, FacilityReferral.selected.is_(True),
        FacilityReferral.handover_at.is_(None)).order_by(FacilityReferral.id.desc())).first()


def referral(db: Session, r: FacilityReferral) -> dict[str, Any]:
    n = sim_notify.latest(db, r.incident_id, "REFERRAL") if r.selected else None
    route = next((x for x in db.scalars(select(RouteRecord).where(
        RouteRecord.incident_id == r.incident_id, RouteRecord.purpose == "facility").order_by(RouteRecord.id.desc()))
        if x.result["facility_id"] == r.facility_id), None)
    return {**row(r), "eta_source": route and {"provider": route.provider, "computed_at": iso(route.computed_at),
                                               "traffic_note": TRAFFIC_NOTE},
            "facility": row(db.get(Facility, r.facility_id)), "message": n and row(n)}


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
           "assignment": None, "referral": None}
    if a:
        from app.services.rerouting import suggestion
        r = db.get(Resource, a.resource_id)
        n = sim_notify.latest(db, inc.id, "DISPATCH")
        out["assignment"] = {**row(a), "resource": resource(r), "dispatch": n and row(n),
                             "reroute": suggestion(db, a)}
    refs = db.scalars(select(FacilityReferral).where(FacilityReferral.incident_id == inc.id)
                      .order_by(FacilityReferral.id.desc())).all()
    out["referral"] = next((referral(db, r) for r in refs if r.selected), None)
    if detail:
        from app.services.closure import missing_steps
        out["closure_missing"] = missing_steps(db, inc)
        root = inc.parent_id or inc.id
        out["same_crash"] = [{"id": i.id, "workflow_state": i.workflow_state, "priority": i.priority,
                              "patients_count": i.patients_count} for i in db.scalars(select(Incident).where(
                                  or_(Incident.id == root, Incident.parent_id == root), Incident.id != inc.id)
                                  .order_by(Incident.id))]
        out["referrals"] = [referral(db, r) for r in refs]
    return out
