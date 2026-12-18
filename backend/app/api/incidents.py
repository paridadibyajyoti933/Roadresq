from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import actor_of, current_user, require, sos_rate_limit
from app.db import get_db
from app.errors import ApiError, bad_request, conflict, not_found
from app.models import Incident, IncidentEvent, User
from app.schemas import AddPatientIn, AssignIn, CloseIn, DedupIn, FeedbackIn, GateIn, IncidentCreate, IncidentPatch, PrioritiseIn, PublicSOS, ReasonIn, VerifyIn
from app.services import allocation, closure, decision, intake, lifecycle, state_machine, views
from app.services.events import Actor, record
from app.services.state_machine import TERMINAL

router = APIRouter(prefix="/api", tags=["incidents"])
OPS = require("operator")


def get_incident(db: Session, incident_id: int) -> Incident:
    inc = db.get(Incident, incident_id)
    if not inc:
        raise not_found(f"Incident {incident_id}")
    return inc


def create(db: Session, fields: dict, actor: Actor, response: Response, source: str) -> dict:
    inc, created = intake.create_incident(db, fields, actor, source=source)
    if created:
        lifecycle.on_created(db, inc)
        db.commit()
    response.status_code = 201 if created else 200
    return {**views.incident(db, inc), "idempotent_replay": not created}


@router.post("/incidents", status_code=201)
def create_incident(body: IncidentCreate, response: Response, db: Session = Depends(get_db),
                    user: User = Depends(require("operator", "responder"))) -> dict:
    return create(db, body.model_dump(), actor_of(user), response, "api")


@router.post("/public/sos", status_code=201, dependencies=[Depends(sos_rate_limit)])
def public_sos(body: PublicSOS, response: Response, request: Request, db: Session = Depends(get_db)) -> dict:
    """Public citizen SOS (SIMULATED DEMO). Creates an UNVERIFIED incident; dispatches nothing."""
    fields = {**body.model_dump(), "source_type": "CITIZEN_SOS", "location_confidence": "MEDIUM",
              "patients_count": max(1, body.reported_injured_count)}
    out = create(db, fields, Actor("public", "public"), response, "public_form")
    return {"id": out["id"], "status": out["verification_status"], "idempotent_replay": out["idempotent_replay"],
            "message": "Report received for operator verification. This is a demo: dial 112 in a real emergency."}


@router.get("/incidents")
def list_incidents(state: str | None = None, active: bool | None = None, priority: str | None = None,
                   source_type: str | None = None, limit: int = Query(200, ge=1, le=1000),
                   db: Session = Depends(get_db), _: User = Depends(current_user)) -> list[dict]:
    q = select(Incident).order_by(Incident.id.desc()).limit(limit)
    if state:
        q = q.where(Incident.workflow_state == state)
    if active is not None:
        q = q.where(Incident.workflow_state.not_in(TERMINAL) if active else Incident.workflow_state.in_(TERMINAL))
    if priority:
        q = q.where(Incident.priority == priority)
    if source_type:
        q = q.where(Incident.source_type == source_type)
    return [views.incident(db, i) for i in db.scalars(q)]


@router.get("/incidents/{incident_id}")
def get_one(incident_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)) -> dict:
    return views.incident(db, get_incident(db, incident_id), detail=True)


@router.patch("/incidents/{incident_id}")
def patch_incident(incident_id: int, body: IncidentPatch, db: Session = Depends(get_db),
                   user: User = Depends(OPS)) -> dict:
    inc = get_incident(db, incident_id)
    if inc.workflow_state in TERMINAL:
        raise conflict(f"Incident is {inc.workflow_state}; edits not allowed")
    changes = body.model_dump(exclude_unset=True, exclude={"reason"})
    for field, new in changes.items():
        prev = getattr(inc, field)
        if prev != new:
            setattr(inc, field, new)
            record(db, inc, "FIELD_EDITED", actor_of(user), field=field, prev=prev, new=new, note=body.reason)
    db.commit()
    return views.incident(db, inc, detail=True)


@router.post("/incidents/{incident_id}/verify")
def verify(incident_id: int, body: VerifyIn, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    inc, actor = get_incident(db, incident_id), actor_of(user)
    if body.decision == "START":
        state_machine.transition(db, inc, "VERIFYING", actor, note=body.reason)
    elif body.decision == "REJECTED":
        if not state_machine.can(inc.workflow_state, "REJECTED"):
            raise conflict(f"Illegal transition {inc.workflow_state} -> REJECTED")
        inc.verification_status = "REJECTED"
        lifecycle.end_case(db, inc, "REJECTED", actor, body.reason)
    else:
        lifecycle.mark_verified(db, inc, body.reason, actor)
    db.commit()
    return views.incident(db, inc, detail=True)


@router.post("/incidents/{incident_id}/prioritise")
def prioritise(incident_id: int, body: PrioritiseIn, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    """Human sets priority with a reason. The rule-based suggestion is only an aid."""
    inc = get_incident(db, incident_id)
    if inc.workflow_state in TERMINAL or inc.verification_status != "VERIFIED":
        raise conflict("Priority can be set only on a verified, open incident",
                       {"state": inc.workflow_state, "verification_status": inc.verification_status})
    lifecycle.set_priority(db, inc, body.priority, body.reason, actor_of(user))
    db.commit()
    return views.incident(db, inc, detail=True)


@router.post("/incidents/{incident_id}/patients", status_code=201)
def add_patient(incident_id: int, body: AddPatientIn, response: Response, db: Session = Depends(get_db),
                user: User = Depends(OPS)) -> dict:
    """Open a linked case for one more patient of this crash. It gets its own unit, hospital and closure."""
    case, created = lifecycle.add_patient(db, get_incident(db, incident_id), body.idempotency_key, body.priority,
                                          body.reason, actor_of(user))
    db.commit()
    response.status_code = 201 if created else 200
    return views.incident(db, case, detail=True)


@router.get("/incidents/{incident_id}/candidates")
def candidates(incident_id: int, db: Session = Depends(get_db), _: User = Depends(OPS)) -> dict:
    """Ranked units with "why" and excluded units with "why not". Never auto-selects."""
    inc = get_incident(db, incident_id)
    if inc.workflow_state in TERMINAL:
        raise conflict(f"Incident is {inc.workflow_state}")
    ev = allocation.evaluate(db, inc)
    d = decision.cfg()
    return {**ev.route.meta(), "candidates": ev.candidates, "excluded": ev.excluded,
            "close_call": decision.close_call(ev.candidates),
            "gate": {"passed": decision.gate_passed(db, inc.id), "required": inc.priority != "P1",
                     "checks": d["checks"], "skip_reasons": d["urgent_skip_reasons"]},
            "override_reasons": d["override_reasons"]}


@router.post("/incidents/{incident_id}/decision-checks")
def decision_checks(incident_id: int, body: GateIn, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    """Confirm location, injured count and callback before options unlock; P1 may skip with a reason code."""
    inc = get_incident(db, incident_id)
    if inc.workflow_state in TERMINAL:
        raise conflict(f"Incident is {inc.workflow_state}")
    decision.pass_gate(db, inc, body.checks, body.skip_reason, actor_of(user))
    db.commit()
    return {"passed": True}


@router.post("/incidents/{incident_id}/feedback", status_code=204)
def feedback(incident_id: int, body: FeedbackIn, db: Session = Depends(get_db), user: User = Depends(OPS)) -> None:
    """One tap after closure: was the ranked suggestion useful?"""
    inc = get_incident(db, incident_id)
    if inc.workflow_state != "CLOSED":
        raise conflict("Feedback is asked after closure")
    record(db, inc, "SUGGESTION_FEEDBACK", actor_of(user), new=str(body.useful).lower(), data={"useful": body.useful})
    db.commit()


@router.post("/incidents/{incident_id}/assign")
def assign(incident_id: int, body: AssignIn, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    """Assign or replace a unit. A SIMULATED dispatch message follows; no real service is contacted."""
    inc = get_incident(db, incident_id)
    allocation.assign(db, inc, body.resource_id, body.override_reason, actor_of(user))
    db.commit()
    return views.incident(db, inc, detail=True)


@router.post("/incidents/{incident_id}/cancel")
def cancel(incident_id: int, body: ReasonIn, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    inc = get_incident(db, incident_id)
    lifecycle.end_case(db, inc, "CANCELLED", actor_of(user), body.reason)
    db.commit()
    return views.incident(db, inc, detail=True)


@router.post("/incidents/{incident_id}/dedup")
def dedup_review(incident_id: int, body: DedupIn, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    """Operator decides on a flagged duplicate. CONFIRMED cancels THIS report as a duplicate; both stay on record."""
    inc, actor = get_incident(db, incident_id), actor_of(user)
    if inc.dup_status != "FLAGGED":
        raise conflict("Incident is not flagged as a possible duplicate")
    inc.dup_status = body.decision
    record(db, inc, "DUPLICATE_REVIEWED", actor, field="dup_status", prev="FLAGGED", new=body.decision,
           note=body.reason, data={"other_id": inc.dup_of_id})
    if body.decision == "CONFIRMED":
        lifecycle.end_case(db, inc, "CANCELLED", actor, f"Duplicate of #{inc.dup_of_id}: {body.reason}")
        other = db.get(Incident, inc.dup_of_id)
        record(db, other, "DUPLICATE_LINKED", actor, note=f"Report #{inc.id} confirmed as duplicate of this incident",
               data={"other_id": inc.id, "other_source": inc.source_type})
    db.commit()
    return views.incident(db, inc, detail=True)


@router.post("/incidents/{incident_id}/close")
def close(incident_id: int, body: CloseIn, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    """Closure guard: blocked until every required step is done. Fails atomically with the missing list."""
    inc, actor = get_incident(db, incident_id), actor_of(user)
    if not body.confirm:
        raise bad_request("Operator confirmation required (confirm=true)")
    try:
        if inc.disposition != body.disposition:
            record(db, inc, "DISPOSITION_RECORDED", actor, field="disposition", prev=inc.disposition,
                   new=body.disposition)
            inc.disposition = body.disposition
        if body.exception_reason:
            closure.record_exception(db, inc, body.exception_reason, actor)
        state_machine.transition(db, inc, "CLOSED", actor, note=body.disposition)
    except ApiError:
        db.rollback()
        raise
    db.commit()
    return views.incident(db, inc, detail=True)


@router.get("/incidents/{incident_id}/timeline")
def timeline(incident_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)) -> list[dict]:
    get_incident(db, incident_id)
    evs = db.scalars(select(IncidentEvent).where(IncidentEvent.incident_id == incident_id).order_by(IncidentEvent.id))
    return [views.row(e) for e in evs]
