"""Destination and handover: options, referral, MIST card, team ready, handover. Nothing is auto-selected.

Contacted, accepted, team ready and handover confirmed are separate facts, each recorded by the role that did it.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.adapters import sim_notify
from app.config import policy
from app.errors import conflict, not_found
from app.models import Facility, FacilityReferral, Incident, RouteRecord
from app.services import checklist, routing, state_machine, views
from app.services.allocation import eta_text
from app.services.clock import clock
from app.services.events import Actor, record
from app.services.lifecycle import release_assignment, withdraw_referral
from app.services.tasks import complete_key

# From crew acknowledgement on: a facility may be warned before the patient is on board.
REFERRABLE = {"ACKNOWLEDGED", "EN_ROUTE", "TRACKING_STALE", "ON_SCENE", "PATIENT_TRANSFER", "HOSPITAL_REJECTED"}
MIST = ("mist_mechanism", "mist_injuries", "mist_signs", "mist_treatment", "mist_submitted_at")


def _lock(db: Session, inc: Incident, r: FacilityReferral | None = None) -> None:
    """Take the write lock first, then re-read: operator, crew and hospital may act at the same moment."""
    db.execute(update(Incident).where(Incident.id == inc.id).values(updated_at=clock.now()))
    db.refresh(inc)
    if r:
        db.refresh(r)


def _require_live(r: FacilityReferral) -> None:
    if r.handover_at:
        raise conflict("Handover is already confirmed")
    if not r.selected:
        raise conflict(f"This referral has ended (last answer: {r.status.lower()})")


def options(db: Session, inc: Incident) -> dict[str, Any]:
    """Facilities side by side, nearest first; those that rejected this incident come last."""
    if inc.workflow_state in state_machine.TERMINAL:
        raise conflict(f"Incident is {inc.workflow_state}")
    if not inc.priority:
        raise conflict("Set the priority first: it decides which capabilities are compared")
    wanted = set(policy("scoring")["facility_capability_by_priority"][inc.priority])
    rows = list(db.scalars(select(Facility).order_by(Facility.id)))
    route = routing.matrix((inc.lat, inc.lon), [(f.lat, f.lon) for f in rows], "from_origin")
    rejected = {r.facility_id: r.reason for r in db.scalars(select(FacilityReferral).where(
        FacilityReferral.incident_id == inc.id, FacilityReferral.status == "REJECTED"))}
    nearest = min((leg.eta_s for leg in route.legs if leg), default=0.0)
    out = []
    for f, leg in zip(rows, route.legs):
        lacks = sorted(wanted - set(f.capability_tags))
        if not leg:
            trade = ["no road route found"]
        elif leg.eta_s == nearest:
            trade = ["nearest by road"]
        else:
            trade = [f"{eta_text(leg.eta_s - nearest)} farther than the nearest"]
        if wanted:
            trade.append(f"lacks {', '.join(lacks)}" if lacks else f"has every capability compared for {inc.priority}")
        trade.append("scheme-designated" if f.scheme_designated else "not scheme-designated")
        if f.id in rejected:
            trade.insert(0, f"REJECTED this incident: {rejected[f.id]}")
        out.append({"facility": views.row(f), "eta_s": leg and round(leg.eta_s, 1),
                    "distance_m": leg and round(leg.distance_m), "lacks": lacks,
                    "rejected": f.id in rejected, "trade_off": "; ".join(trade)})
    out.sort(key=lambda o: (o["rejected"], o["eta_s"] is None, o["eta_s"] or 0))
    return {**route.meta(), "origin": "crash site", "compared_capabilities": sorted(wanted), "options": out}


def contact(db: Session, inc: Incident, facility_id: int, reason: str, actor: Actor) -> FacilityReferral:
    """Contact a facility (SIMULATED message). Replaces the current referral if there is one."""
    f = db.get(Facility, facility_id)
    if not f:
        raise not_found(f"Facility {facility_id}")
    route = routing.matrix((inc.lat, inc.lon), [(f.lat, f.lon)], "from_origin")
    leg = route.legs[0]
    _lock(db, inc)
    if inc.workflow_state not in REFERRABLE:
        raise conflict(f"Cannot contact a facility while the incident is {inc.workflow_state}")
    old = views.live_referral(db, inc.id)
    if old and old.facility_id == f.id:
        raise conflict(f"{f.code} is already contacted for this incident")
    if old:
        withdraw_referral(db, inc, actor, f"Replaced by {f.code}: {reason}")
    r = FacilityReferral(incident_id=inc.id, facility_id=f.id, contacted_at=clock.now(), contacted_by=actor.name,
                         status="PENDING", selected=True, eta_s=leg and leg.eta_s)
    # Same patient, so the crew's card goes along to the next facility.
    card = db.scalars(select(FacilityReferral).where(
        FacilityReferral.incident_id == inc.id, FacilityReferral.mist_submitted_at.is_not(None))
        .order_by(FacilityReferral.id.desc())).first()
    if card:
        for k in MIST:
            setattr(r, k, getattr(card, k))
    db.add(r)
    db.add(RouteRecord(incident_id=inc.id, purpose="facility", provider=route.provider, computed_at=route.computed_at,
                       search_ms=route.search_ms, snap_distance_m=leg and leg.snap_m, targets=1,
                       result={"facility_id": f.id, "eta_s": leg and leg.eta_s, "distance_m": leg and leg.distance_m}))
    db.flush()
    record(db, inc, "FACILITY_CONTACTED", actor, field="facility",
           prev=db.get(Facility, old.facility_id).code if old else None, new=f.code, note=reason,
           data={"referral_id": r.id, "facility_id": f.id, "eta_s": r.eta_s, "mist_carried_over": bool(card),
                 **route.meta()})
    complete_key(db, inc.id, "select_facility", actor, f"{f.code} contacted")
    if inc.workflow_state == "HOSPITAL_REJECTED":
        state_machine.transition(db, inc, "PATIENT_TRANSFER", actor, note=f"Next facility contacted: {f.code}")
    checklist.generate(db, inc, "on_referral_selected", referral_id=r.id, timed_keys={"hospital_accept"})
    a = views.active_assignment(db, inc.id)
    if a and a.acknowledged_at:  # this limit runs from the crew's acceptance of the alert
        checklist.start_timer(db, inc.id, "confirm_handover", a.acknowledged_at)
    sim_notify.queue(db, inc, "REFERRAL", "hospital", f.code, {"referral_id": r.id})
    return r


def respond(db: Session, r: FacilityReferral, decision: str, reason: str, actor: Actor) -> None:
    """Accept or reject. A facility that accepted may still reject until the handover, e.g. if it lost capacity."""
    inc = db.get(Incident, r.incident_id)
    _lock(db, inc, r)
    _require_live(r)
    if r.status == decision:
        raise conflict(f"Referral is already {decision}")
    code, prev = db.get(Facility, r.facility_id).code, r.status
    r.status, r.reason, r.response_at = decision, reason, clock.now()
    if n := sim_notify.latest(db, inc.id, "REFERRAL"):
        n.acknowledged_at, n.delivery_status = n.acknowledged_at or r.response_at, "ACKED"
    record(db, inc, f"REFERRAL_{decision}", actor, field="referral", prev=prev, new=decision,
           note=f"{code}: {reason}", data={"referral_id": r.id, "facility_id": r.facility_id})
    complete_key(db, inc.id, "hospital_accept", actor, f"{code} answered: {decision.lower()}")
    if decision == "ACCEPTED":
        return
    withdraw_referral(db, inc, actor, f"{code} rejected: {reason}")
    if inc.workflow_state == "PATIENT_TRANSFER":
        state_machine.transition(db, inc, "HOSPITAL_REJECTED", actor, note=f"{code} rejected: {reason}")
    checklist.generate(db, inc, "on_destination_needed")


def submit_mist(db: Session, r: FacilityReferral, card: dict[str, str], actor: Actor) -> None:
    """Free text from the crew; may be corrected until the handover. Every version stays in the timeline."""
    inc = db.get(Incident, r.incident_id)
    _lock(db, inc, r)
    _require_live(r)
    if inc.workflow_state not in ("ON_SCENE", "PATIENT_TRANSFER"):
        raise conflict(f"A MIST card needs the crew to be with the patient; the incident is {inc.workflow_state}")
    prev = {k: getattr(r, f"mist_{k}") for k in card} if r.mist_submitted_at else None
    for k, v in card.items():
        setattr(r, f"mist_{k}", v)
    r.mist_submitted_at = clock.now()
    record(db, inc, "MIST_UPDATED" if prev else "MIST_SUBMITTED", actor, field="mist_card", prev=prev, new=card,
           data={"referral_id": r.id})
    complete_key(db, inc.id, "submit_mist", actor, "MIST card submitted")


def team_ready(db: Session, r: FacilityReferral, actor: Actor) -> None:
    inc = db.get(Incident, r.incident_id)
    _lock(db, inc, r)
    _require_live(r)
    if r.status != "ACCEPTED":
        raise conflict("Accept the referral first: accepted and team ready are separate steps")
    if r.team_ready_at:
        raise conflict("Team ready is already recorded")
    r.team_ready_at = clock.now()
    note = f"{db.get(Facility, r.facility_id).code}: acknowledged, team ready"
    record(db, inc, "TEAM_READY", actor, field="team_ready", new="READY", note=note, data={"referral_id": r.id})
    complete_key(db, inc.id, "team_ready", actor, note)


def handover(db: Session, inc: Incident, r: FacilityReferral, note: str | None, actor: Actor) -> None:
    """The hospital confirms it has the patient. Releases the ambulance; the case stays open until closure."""
    _lock(db, inc, r)
    _require_live(r)
    missing = [text for ok, text in (
        (r.status == "ACCEPTED", "Referral not accepted"), (r.team_ready_at, "Team ready not recorded"),
        (r.mist_submitted_at, "MIST card not submitted by the crew")) if not ok]
    if missing:
        raise conflict("Cannot confirm the handover yet", {"missing": missing})
    code = db.get(Facility, r.facility_id).code
    state_machine.transition(db, inc, "HANDOVER", actor, note=note or f"Patient received by {code}")
    r.handover_at, r.handover_confirmed_by = clock.now(), actor.name
    record(db, inc, "HANDOVER_CONFIRMED", actor, field="handover", new=code, note=note, data={"referral_id": r.id})
    complete_key(db, inc.id, "confirm_handover", actor, f"Handover confirmed by {code}")
    if a := views.active_assignment(db, inc.id):
        release_assignment(db, a, actor, f"Patient handed over to {code}", "COMPLETED")
