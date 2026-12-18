"""Humans decide, software advises: pre-decision checks, close-call flag, override analytics from the event log."""
from __future__ import annotations

from collections import Counter
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import policy
from app.errors import bad_request, conflict
from app.models import Incident, IncidentEvent
from app.services.events import Actor, record

GATE_EVENTS = ("DECISION_CHECKS_CONFIRMED", "URGENT_SKIP")
ASSIGN_EVENTS = ("RESOURCE_ASSIGNED", "RESOURCE_REASSIGNED")


def cfg() -> dict:
    return policy("scoring")["decision"]


def gate_passed(db: Session, incident_id: int) -> bool:
    return db.scalar(select(IncidentEvent.id).where(IncidentEvent.incident_id == incident_id,
                                                    IncidentEvent.event_type.in_(GATE_EVENTS)).limit(1)) is not None


def pass_gate(db: Session, inc: Incident, checks: list[str] | None, skip_reason: str | None, actor: Actor) -> None:
    """Non-urgent: confirm every check. P1: may skip with a reason code instead. Never blocks a P1 case."""
    if skip_reason:
        if inc.priority != "P1":
            raise conflict("Skip is only for P1 cases; confirm the checks instead")
        if skip_reason not in cfg()["urgent_skip_reasons"]:
            raise bad_request(f"Unknown reason code; use one of {', '.join(cfg()['urgent_skip_reasons'])}")
        record(db, inc, "URGENT_SKIP", actor, new=skip_reason, note=cfg()["urgent_skip_reasons"][skip_reason])
        return
    missing = [c for c in cfg()["checks"] if c not in (checks or [])]
    if missing:
        raise bad_request(f"Confirm every check first: {', '.join(missing)} missing")
    record(db, inc, "DECISION_CHECKS_CONFIRMED", actor, new=",".join(cfg()["checks"]))


def require_gate(db: Session, inc: Incident) -> None:
    if inc.priority != "P1" and not gate_passed(db, inc.id):
        raise conflict("Confirm location, injured count and callback number before choosing a unit")


def close_call(candidates: list[dict]) -> dict:
    gap = None if len(candidates) < 2 else round(candidates[1]["score"] - candidates[0]["score"], 1)
    return {"flag": gap is not None and gap < cfg()["close_call_gap"], "gap": gap, "threshold": cfg()["close_call_gap"]}


def analytics(db: Session) -> dict:
    """Every number is recomputed from incident_events, so it can be checked against the log."""
    evs = list(db.scalars(select(IncidentEvent).where(IncidentEvent.event_type.in_(
        (*ASSIGN_EVENTS, *GATE_EVENTS, "PRIORITY_SET", "SUGGESTION_FEEDBACK"))).order_by(IncidentEvent.id)))
    assigns = [e for e in evs if e.event_type in ASSIGN_EVENTS]
    overrides = [e for e in assigns if (e.data or {}).get("override")]
    start: dict[int, IncidentEvent] = {}  # options unlocked: gate passed, else priority set
    times, seen = [], set()
    for e in evs:
        if e.event_type in GATE_EVENTS or (e.event_type == "PRIORITY_SET" and e.incident_id not in start):
            start[e.incident_id] = e
        elif e.event_type == "RESOURCE_ASSIGNED" and e.incident_id not in seen and e.incident_id in start:
            seen.add(e.incident_id)
            times.append((e.at - start[e.incident_id].at).total_seconds())
    fb = Counter((e.data or {}).get("useful") for e in evs if e.event_type == "SUGGESTION_FEEDBACK")
    n = len(assigns)
    return {
        "assignments": n,
        "overrides": len(overrides),
        "override_rate": round(len(overrides) / n, 3) if n else None,
        "override_reasons": Counter(e.note for e in overrides).most_common(),
        "close_calls": sum(1 for e in assigns if (e.data or {}).get("close_call")),
        "close_call_rate": round(sum(1 for e in assigns if (e.data or {}).get("close_call")) / n, 3) if n else None,
        "decisions_timed": len(times),
        "median_time_to_decision_s": round(median(times), 1) if times else None,
        "urgent_skips": Counter(e.new_value for e in evs if e.event_type == "URGENT_SKIP").most_common(),
        "checks_confirmed": sum(1 for e in evs if e.event_type == "DECISION_CHECKS_CONFIRMED"),
        "useful_yes": fb.get(True, 0), "useful_no": fb.get(False, 0),
    }
