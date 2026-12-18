"""Rank ambulances for an incident: filter, road ETA, score. The operator decides; nothing is auto-assigned."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.adapters import sim_notify
from app.config import policy
from app.errors import bad_request, conflict, not_found
from app.models import Incident, Resource, ResourceAssignment, RouteRecord
from app.services import checklist, decision, metrics, routing, state_machine, views
from app.services.bus import enqueue
from app.services.clock import clock, iso
from app.services.events import Actor, record
from app.services.lifecycle import release_assignment
from app.services.tasks import complete_key

ASSIGNABLE = ("AVAILABLE", "RETURNING")


@dataclass
class Evaluation:
    route: routing.RouteResult
    candidates: list[dict[str, Any]]
    excluded: list[dict[str, Any]]


def eta_text(s: float) -> str:
    return f"{int(s // 60)} min {int(s % 60):02d} s"


def capabilities(tags: list[str]) -> set[str]:
    """Tags plus what they imply (an ALS unit also covers BLS)."""
    implies = policy("scoring")["capability_implies"]
    return set(tags) | {x for t in tags for x in implies.get(t, [])}


def score_parts(eta_s: float, missing_preferred: int, availability: str, snap_m: float, freshness: str) -> dict:
    """Seconds-equivalent parts; lower total is better."""
    w = policy("scoring")["weights"]
    return {"eta": round(w["eta"] * eta_s, 1),
            "capability": w["capability_mismatch"] * missing_preferred,
            "availability": w["availability_penalty"] if availability != "AVAILABLE" else 0,
            "uncertainty": round(w["location_uncertainty"] * snap_m
                                 + (w["stale_penalty"] if freshness == "STALE" else 0), 1)}


def evaluate(db: Session, inc: Incident) -> Evaluation:
    if not inc.priority:
        raise conflict("Set the priority first: it decides which capability is required")
    with metrics.timed("matching"):
        return _evaluate(db, inc)


def _past_failures(db: Session, incident_id: int) -> dict[int, str]:
    """Units that already rejected or never acknowledged this incident: do not rank them first again."""
    out = {}
    for a in db.scalars(select(ResourceAssignment).where(ResourceAssignment.incident_id == incident_id,
                                                          ResourceAssignment.active.is_(False))):
        if a.rejected_at:
            out[a.resource_id] = f"Crew rejected this incident: {a.reject_reason}"
        elif a.dispatched_at and not a.acknowledged_at:
            out[a.resource_id] = "Crew did not acknowledge an earlier dispatch for this incident"
    return out


def _evaluate(db: Session, inc: Incident) -> Evaluation:
    cfg = policy("scoring")
    required = set(cfg["required_capability_by_priority"][inc.priority])
    preferred = set(cfg["preferred_capability_by_priority"][inc.priority])
    own = views.active_assignment(db, inc.id)
    rows = list(db.scalars(select(Resource).order_by(Resource.id)))
    shown = {r.id: views.resource(r) for r in rows}
    located = [r for r in rows if r.last_lat is not None and shown[r.id]["freshness"] != "UNAVAILABLE"]
    route = routing.matrix((inc.lat, inc.lon), [(r.last_lat, r.last_lon) for r in located], "to_origin")
    legs = {r.id: leg for r, leg in zip(located, route.legs)}

    past = _past_failures(db, inc.id)
    candidates, excluded = [], []
    for r in rows:
        v, leg, caps = shown[r.id], legs.get(r.id), capabilities(r.capability_tags)
        hard, soft = [], []  # hard: never assignable; soft: operator may override with a reason
        if r.type not in cfg["assignable_types"]:
            hard.append(f"Not an ambulance ({r.type.replace('_', ' ').lower()})")
        if own and own.resource_id == r.id:
            hard.append("Already assigned to this incident")
        elif r.availability not in ASSIGNABLE:
            hard.append(f"Unavailable: {r.availability.replace('_', ' ').lower()}")
        if r.id in past:
            soft.append(past[r.id])
        if required - caps:
            soft.append(f"Missing required capability for {inc.priority}: {', '.join(sorted(required - caps))}")
        if v["freshness"] == "UNAVAILABLE":
            soft.append("No usable GPS: "
                        + (f"last fix {v['fix_age_s']:.0f} s ago" if r.last_fix_at else "no fix received"))
        elif leg is None:
            soft.append("No road route found from its last position")
        item = {"resource": v, "eta_s": None if leg is None else round(leg.eta_s, 1),
                "distance_m": None if leg is None else round(leg.distance_m),
                "snap_m": None if leg is None else round(leg.snap_m)}
        if hard or soft:
            excluded.append({**item, "why_not": hard + soft, "overridable": not hard})
            continue
        missing_pref = sorted(preferred - caps)
        parts = score_parts(leg.eta_s, len(missing_pref), r.availability, leg.snap_m, v["freshness"])
        why = [f"ETA {eta_text(leg.eta_s)}, {leg.distance_m / 1000:.1f} km", f"has {', '.join(r.capability_tags)}"]
        if missing_pref:
            why.append(f"lacks preferred {', '.join(missing_pref)} (+{parts['capability']})")
        why.append("idle" if r.availability == "AVAILABLE" else f"returning, not idle (+{parts['availability']})")
        gps = f"GPS {v['freshness']}"
        if v["freshness"] == "STALE":
            gps += f": position may be wrong (+{cfg['weights']['stale_penalty']})"
        why.append(gps)
        why.append(f"{leg.snap_m:.0f} m from nearest mapped road point")
        item["quality"] = {"freshness": v["freshness"], "fix_age_s": v["fix_age_s"], "snap_m": item["snap_m"],
                           "eta_source": route.provider}
        candidates.append({**item, "score": round(sum(parts.values()), 1), "score_parts": parts,
                           "why": "; ".join(why)})
    candidates.sort(key=lambda c: (c["score"], c["resource"]["id"]))
    for i, c in enumerate(candidates, 1):
        c["rank"] = i
    return Evaluation(route, candidates, excluded)


def assign(db: Session, inc: Incident, resource_id: int, reason: str | None, actor: Actor) -> ResourceAssignment:
    """Assign or reassign. Any choice other than rank 1, and any reassignment, needs a recorded reason.
    The caller commits; raising leaves nothing changed. The simulated dispatch message is only queued here."""
    if inc.workflow_state not in state_machine.REASSIGNABLE:
        raise conflict(f"Cannot assign a resource while the incident is {inc.workflow_state}")
    decision.require_gate(db, inc)
    ev = evaluate(db, inc)
    pick = next((c for c in ev.candidates + ev.excluded if c["resource"]["id"] == resource_id), None)
    if not pick:
        raise not_found(f"Resource {resource_id}")
    code, rank, why_not = pick["resource"]["code"], pick.get("rank"), pick.get("why_not", [])
    if why_not and not pick["overridable"]:
        raise conflict(f"{code} cannot be assigned: {'; '.join(why_not)}")
    if rank != 1 and not reason:
        raise bad_request("A reason is required to assign a unit that is not ranked first")

    # Atomic claim: two operators cannot take the same unit. It also takes the write lock for the checks below.
    claimed = db.execute(update(Resource).where(Resource.id == resource_id, Resource.availability.in_(ASSIGNABLE))
                         .values(availability="ASSIGNED")).rowcount
    if not claimed:
        raise conflict(f"{code} was just taken or went off duty; refresh the candidates")
    db.refresh(inc)
    if inc.workflow_state not in state_machine.REASSIGNABLE:
        raise conflict(f"Cannot assign a resource while the incident is {inc.workflow_state}")
    old = views.active_assignment(db, inc.id)
    if old and not reason:
        raise bad_request("A reason is required to replace the assigned unit")

    if old:
        release_assignment(db, old, actor, f"Replaced by {code}: {reason}", "SUPERSEDED")
        if state_machine.can(inc.workflow_state, "REASSIGNMENT_REQUIRED"):
            state_machine.transition(db, inc, "REASSIGNMENT_REQUIRED", actor, note=reason)
    a = ResourceAssignment(incident_id=inc.id, resource_id=resource_id, status="ASSIGNED", active=True,
                           assigned_at=clock.now(), assigned_by=actor.name, rank=rank, score=pick.get("score"),
                           eta_s=pick["eta_s"], distance_m=pick["distance_m"], override_reason=reason)
    db.add(a)
    db.add(RouteRecord(incident_id=inc.id, purpose="assignment", provider=ev.route.provider,
                       computed_at=ev.route.computed_at, search_ms=ev.route.search_ms,
                       snap_distance_m=pick["snap_m"], targets=len(ev.route.legs),
                       result={"resource_id": resource_id, "eta_s": pick["eta_s"], "distance_m": pick["distance_m"]}))
    db.flush()
    eta = "ETA unknown" if pick["eta_s"] is None else (
        f"ETA {eta_text(pick['eta_s'])} ({ev.route.provider}, {routing.TRAFFIC_NOTE}, "
        f"computed {iso(ev.route.computed_at)})")
    state_machine.transition(db, inc, "RESOURCE_ASSIGNED", actor, note=f"{code} assigned; {eta}")
    record(db, inc, "RESOURCE_REASSIGNED" if old else "RESOURCE_ASSIGNED", actor, field="resource",
           prev=db.get(Resource, old.resource_id).code if old else None, new=code,
           note=reason or f"Ranked first: {pick['why']}",
           data={"assignment_id": a.id, "resource_id": resource_id, "rank": rank, "score": pick.get("score"),
                 "override": rank != 1, "close_call": decision.close_call(ev.candidates)["flag"], "why_not": why_not, "eta_s": pick["eta_s"],
                 "top_ranked": ev.candidates[0]["resource"]["code"] if ev.candidates else None,
                 **ev.route.meta()})
    complete_key(db, inc.id, "assign_unit", actor, f"{code} assigned")
    # The acknowledgement timer runs from the assignment, so a message that never gets out still escalates.
    checklist.generate(db, inc, "on_assigned", start=a.assigned_at, assignment_id=a.id, timed_keys={"acknowledge_dispatch"})
    sim_notify.queue(db, inc, "DISPATCH", "responder", code, {"assignment_id": a.id})
    enqueue(db, "resource.updated", {"id": resource_id})
    return a
