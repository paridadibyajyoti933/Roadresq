"""Suggest a new route when a driving unit leaves its planned one. Only a suggestion: the crew decides.

The plan of a leg (unit to crash, or unit to facility) is a route_records row with purpose "plan".
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import policy
from app.errors import conflict
from app.models import Facility, Incident, Resource, ResourceAssignment, RouteRecord
from app.services import freshness, routing, views
from app.services.allocation import eta_text
from app.services.clock import clock, iso
from app.services.events import SYSTEM, Actor, record
from app.services.geo import distance_to_line_m

DRIVING = ("EN_ROUTE", "TRANSPORTING")


def _target(db: Session, a: ResourceAssignment) -> routing.LatLon | None:
    if not a.active or a.status not in DRIVING:
        return None
    if a.status == "EN_ROUTE":
        inc = db.get(Incident, a.incident_id)
        return inc.lat, inc.lon
    r = views.live_referral(db, a.incident_id)
    f = r and db.get(Facility, r.facility_id)
    return (f.lat, f.lon) if f else None


def _plan(db: Session, a: ResourceAssignment, target: routing.LatLon) -> RouteRecord | None:
    p = db.scalars(select(RouteRecord).where(RouteRecord.incident_id == a.incident_id, RouteRecord.purpose == "plan")
                   .order_by(RouteRecord.id.desc()).execution_options(populate_existing=True)).first()
    current = p and not p.result["replaced"] and p.result["assignment_id"] == a.id and p.result["target"] == [*target]
    return p if current else None


def _hold(db: Session, a: ResourceAssignment) -> bool:
    """Take the write lock if the unit is still on the same leg, so worker and crew cannot overwrite each other."""
    return bool(db.execute(update(ResourceAssignment).where(
        ResourceAssignment.id == a.id, ResourceAssignment.active.is_(True), ResourceAssignment.status == a.status)
        .values(status=a.status).execution_options(synchronize_session=False)).rowcount)


def suggestion(db: Session, a: ResourceAssignment) -> dict[str, Any] | None:
    target = _target(db, a)
    p = target and _plan(db, a, target)
    return p.result["suggestion"] if p else None


def check(db: Session, a: ResourceAssignment) -> None:
    """Compare the newest GPS fix with the plan. The caller commits."""
    r, target = db.get(Resource, a.resource_id), _target(db, a)
    state, _ = freshness.classify(r.last_fix_at, clock.now())
    if not target or r.last_lat is None or state not in ("FRESH", "DELAYED"):
        return
    here = (r.last_lat, r.last_lon)
    p = _plan(db, a, target)
    if p and (p.result["muted"] or p.result["position"] == [*here]):
        return
    route = routing.matrix(target, [here], "to_origin", with_path=True)
    leg = route.legs[0]
    if not leg or not _hold(db, a):
        return
    p = _plan(db, a, target)
    if not p:
        db.add(RouteRecord(incident_id=a.incident_id, purpose="plan", provider=route.provider,
                           computed_at=route.computed_at, search_ms=route.search_ms, snap_distance_m=leg.snap_m,
                           result={"assignment_id": a.id, "target": [*target], "position": [*here],
                                   "path": leg.path, "best_eta_s": leg.eta_s, "suggestion": None,
                                   "muted": False, "replaced": False}))
        return
    cfg, res = policy("scoring")["reroute"], {**p.result, "position": [*here]}
    inc, best, shown = db.get(Incident, a.incident_id), res["best_eta_s"], res["suggestion"]
    off, later = distance_to_line_m(here, res["path"]), leg.eta_s - best
    # Both signs are needed: a bend leaves the drawn line, and the other carriageway raises the ETA.
    if not shown and off > cfg["off_route_m"] and later > cfg["eta_increase_s"]:
        res["suggestion"] = {"off_route_m": round(off), "later_s": round(later, 1), "eta_s": round(leg.eta_s, 1),
                             "distance_m": round(leg.distance_m), **route.meta()}
        record(db, inc, "REROUTE_SUGGESTED", SYSTEM, source="worker", data=res["suggestion"],
               note=f"{r.code} is {off:.0f} m off the planned route; its ETA rose by {eta_text(later)}. "
                    f"Suggested: new route from its position, ETA {eta_text(leg.eta_s)} "
                    f"({route.provider}, {routing.TRAFFIC_NOTE}, computed {iso(route.computed_at)})")
    elif shown and later <= 0:
        res["suggestion"] = None
        record(db, inc, "REROUTE_CLEARED", SYSTEM, source="worker", note=f"{r.code} has made up the lost time")
    res["best_eta_s"] = min(best, leg.eta_s)
    p.result = res


def decide(db: Session, a: ResourceAssignment, decision: str, reason: str | None, actor: Actor) -> None:
    """ACCEPTED: the next check plans from the current position. DECLINED: no more suggestions on this leg."""
    target = _target(db, a)
    p = _plan(db, a, target) if target and _hold(db, a) else None
    if not p or not p.result["suggestion"]:
        raise conflict("No reroute suggestion is open for this assignment")
    p.result = {**p.result, "suggestion": None, "replaced": decision == "ACCEPTED", "muted": decision == "DECLINED"}
    record(db, db.get(Incident, a.incident_id), f"REROUTE_{decision}", actor, note=reason,
           data={"assignment_id": a.id})


def tick(db: Session) -> None:
    for a in db.scalars(select(ResourceAssignment).where(
            ResourceAssignment.active.is_(True), ResourceAssignment.status.in_(DRIVING))).all():
        check(db, a)
        db.commit()
