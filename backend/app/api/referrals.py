"""Facilities, referrals and handover. All facility data is synthetic sample data."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.incidents import get_incident
from app.api.response import own_unit
from app.auth.deps import actor_of, current_user, require
from app.db import get_db
from app.errors import ApiError, conflict, not_found
from app.models import ClientAction, Facility, FacilityReferral, Incident, User
from app.schemas import HandoverIn, MistIn, ReferralIn, ReferralResponseIn
from app.services import referral, response, views
from app.services.state_machine import TERMINAL

router = APIRouter(prefix="/api", tags=["referrals"])
OPS, CREW, HOSPITAL = require("operator"), require("responder"), require("hospital")


def _referral(db: Session, referral_id: int, user: User) -> FacilityReferral:
    r = db.get(FacilityReferral, referral_id)
    if not r:
        raise not_found(f"Referral {referral_id}")
    if user.role == "hospital" and user.facility_id not in (None, r.facility_id):
        raise ApiError(403, "forbidden", "This referral belongs to another facility")
    return r


@router.get("/facilities")
def list_facilities(db: Session = Depends(get_db), _: User = Depends(current_user)) -> list[dict]:
    return [views.row(f) for f in db.scalars(select(Facility).order_by(Facility.id))]


@router.get("/incidents/{incident_id}/facility-options")
def facility_options(incident_id: int, db: Session = Depends(get_db), _: User = Depends(OPS)) -> dict:
    """Facilities side by side with the trade-off. Never auto-selects."""
    return referral.options(db, get_incident(db, incident_id))


@router.post("/incidents/{incident_id}/referrals", status_code=201)
def create_referral(incident_id: int, body: ReferralIn, db: Session = Depends(get_db),
                    user: User = Depends(OPS)) -> dict:
    """Contact a facility through the SIMULATED adapter. No real hospital is contacted."""
    r = referral.contact(db, get_incident(db, incident_id), body.facility_id, body.reason, actor_of(user))
    db.commit()
    return views.referral(db, r)


@router.get("/referrals")
def list_referrals(db: Session = Depends(get_db), user: User = Depends(HOSPITAL)) -> list[dict]:
    """Open incidents referred to the caller's facility (to any facility for accounts not tied to one)."""
    q = select(Incident).join(FacilityReferral, FacilityReferral.incident_id == Incident.id).where(
        FacilityReferral.selected.is_(True), Incident.workflow_state.not_in(TERMINAL)).order_by(FacilityReferral.id.desc())
    if user.facility_id:
        q = q.where(FacilityReferral.facility_id == user.facility_id)
    return [views.incident(db, inc) for inc in db.scalars(q)]


@router.post("/referrals/{referral_id}/response")
def respond(referral_id: int, body: ReferralResponseIn, db: Session = Depends(get_db),
            user: User = Depends(HOSPITAL)) -> dict:
    r = _referral(db, referral_id, user)
    referral.respond(db, r, body.decision, body.reason, actor_of(user))
    db.commit()
    return views.referral(db, r)


@router.post("/referrals/{referral_id}/mist")
def mist(referral_id: int, body: MistIn, db: Session = Depends(get_db), user: User = Depends(CREW)) -> dict:
    r, actor = _referral(db, referral_id, user), actor_of(user)
    if body.key and db.get(ClientAction, body.key):  # a replay may arrive after the handover released the unit
        return views.referral(db, r)
    a = views.active_assignment(db, r.incident_id)
    if not a:
        raise conflict("No unit is assigned to this incident")
    own_unit(user, a)
    if response.first_time(db, a, "mist", body.key, body.occurred_at, actor):
        referral.submit_mist(db, r, body.model_dump(exclude={"key", "occurred_at"}), actor)
        db.commit()
    return views.referral(db, r)


@router.post("/referrals/{referral_id}/team-ready")
def team_ready(referral_id: int, db: Session = Depends(get_db), user: User = Depends(HOSPITAL)) -> dict:
    r = _referral(db, referral_id, user)
    referral.team_ready(db, r, actor_of(user))
    db.commit()
    return views.referral(db, r)


@router.post("/incidents/{incident_id}/handover")
def handover(incident_id: int, body: HandoverIn, db: Session = Depends(get_db), user: User = Depends(HOSPITAL)) -> dict:
    inc, r = get_incident(db, incident_id), _referral(db, body.referral_id, user)
    if r.incident_id != inc.id:
        raise not_found(f"Referral {r.id} on incident {inc.id}")
    referral.handover(db, inc, r, body.note, actor_of(user))
    db.commit()
    return views.incident(db, inc, detail=True)
