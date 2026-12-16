"""Incident workflow state machine: explicit transition table with roles and guards.

Illegal moves raise 409 and change nothing.
"""
from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import update
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from app.errors import ApiError, conflict
from app.models import Incident
from app.services.events import Actor, record

OP, RESP, HOSP, SYS = "operator", "responder", "hospital", "system"

MAIN_FLOW = ["RECEIVED", "VERIFYING", "VERIFIED", "PRIORITISED", "RESOURCE_SEARCH", "RESOURCE_ASSIGNED",
             "DISPATCHED", "ACKNOWLEDGED", "EN_ROUTE", "ON_SCENE", "PATIENT_TRANSFER", "HANDOVER", "CLOSED"]
SIDE_STATES = ["CANCELLED", "REJECTED", "RESOURCE_UNAVAILABLE", "REASSIGNMENT_REQUIRED", "ESCALATED",
               "TRACKING_STALE", "HOSPITAL_REJECTED"]
TERMINAL = {"CLOSED", "CANCELLED", "REJECTED"}
# States where an assignment is live and may be replaced by the operator.
REASSIGNABLE = {"RESOURCE_ASSIGNED", "DISPATCHED", "ESCALATED", "ACKNOWLEDGED", "EN_ROUTE",
                "TRACKING_STALE", "REASSIGNMENT_REQUIRED", "RESOURCE_UNAVAILABLE", "RESOURCE_SEARCH"}

# from_state -> {to_state: roles allowed}. admin may perform any listed move.
TRANSITIONS: dict[str, dict[str, set[str]]] = {
    "RECEIVED": {"VERIFYING": {OP}, "REJECTED": {OP}},
    "VERIFYING": {"VERIFIED": {OP}, "REJECTED": {OP}},
    "VERIFIED": {"PRIORITISED": {OP}},
    "PRIORITISED": {"RESOURCE_SEARCH": {OP, SYS}},
    "RESOURCE_SEARCH": {"RESOURCE_ASSIGNED": {OP}, "RESOURCE_UNAVAILABLE": {OP, SYS}},
    "RESOURCE_UNAVAILABLE": {"RESOURCE_SEARCH": {OP, SYS}, "RESOURCE_ASSIGNED": {OP}},
    "RESOURCE_ASSIGNED": {"DISPATCHED": {OP, SYS}, "REASSIGNMENT_REQUIRED": {OP, SYS, RESP}},
    "DISPATCHED": {"ACKNOWLEDGED": {RESP}, "ESCALATED": {SYS}, "REASSIGNMENT_REQUIRED": {OP, SYS, RESP}},
    "ESCALATED": {"ACKNOWLEDGED": {RESP}, "REASSIGNMENT_REQUIRED": {OP, SYS, RESP},
                  "RESOURCE_ASSIGNED": {OP}},
    "REASSIGNMENT_REQUIRED": {"RESOURCE_SEARCH": {OP, SYS}, "RESOURCE_ASSIGNED": {OP}},
    "ACKNOWLEDGED": {"EN_ROUTE": {RESP}, "REASSIGNMENT_REQUIRED": {OP, RESP}, "RESOURCE_ASSIGNED": {OP}},
    "EN_ROUTE": {"ON_SCENE": {RESP}, "TRACKING_STALE": {SYS}, "REASSIGNMENT_REQUIRED": {OP, RESP},
                 "RESOURCE_ASSIGNED": {OP}},
    "TRACKING_STALE": {"EN_ROUTE": {SYS, RESP}, "ON_SCENE": {RESP}, "REASSIGNMENT_REQUIRED": {OP},
                       "RESOURCE_ASSIGNED": {OP}},
    "ON_SCENE": {"PATIENT_TRANSFER": {RESP}, "CLOSED": {OP}},
    "PATIENT_TRANSFER": {"HANDOVER": {HOSP}, "HOSPITAL_REJECTED": {HOSP, SYS},
                         "CLOSED": {OP}},  # without a handover the guard demands a justified exception
    "HOSPITAL_REJECTED": {"PATIENT_TRANSFER": {OP, SYS}, "CLOSED": {OP}},
    "HANDOVER": {"CLOSED": {OP}},
}
# Cancellation is allowed from any non-terminal state by the operator (reason required by API).
for _s in MAIN_FLOW + SIDE_STATES:
    if _s not in TERMINAL:
        TRANSITIONS.setdefault(_s, {})["CANCELLED"] = {OP}

Guard = Callable[[Session, Incident], list[str]]
GUARDS: dict[str, Guard] = {}


def register_guard(to_state: str, fn: Guard) -> None:
    GUARDS[to_state] = fn


def allowed_from(state: str) -> list[str]:
    return sorted(TRANSITIONS.get(state, {}))


def can(state: str, to: str) -> bool:
    return to in TRANSITIONS.get(state, {})


def transition(db: Session, inc: Incident, to: str, actor: Actor, *, note: str | None = None,
               source: str = "api", data: dict | None = None) -> None:
    frm = inc.workflow_state
    roles = TRANSITIONS.get(frm, {}).get(to)
    if roles is None:
        raise conflict(f"Illegal transition {frm} -> {to}",
                       {"from": frm, "to": to, "allowed": allowed_from(frm)})
    if actor.role not in roles and actor.role != "admin":
        raise ApiError(403, "forbidden", f"Role '{actor.role}' may not move {frm} -> {to}",
                       {"required_roles": sorted(roles)})
    guard = GUARDS.get(to)
    missing = guard(db, inc) if guard else []
    if missing:
        raise conflict(f"Cannot move to {to}: required steps missing", {"missing": missing})
    # Conditional update: a writer holding an outdated state gets 409 instead of overwriting the newer one.
    db.flush()
    if not db.execute(update(Incident).where(Incident.id == inc.id, Incident.workflow_state == frm)
                      .values(workflow_state=to).execution_options(synchronize_session=False)).rowcount:
        raise conflict(f"Incident changed while moving {frm} -> {to}; reload and try again")
    set_committed_value(inc, "workflow_state", to)
    record(db, inc, "STATE_CHANGED", actor, field="workflow_state", prev=frm, new=to, note=note,
           source=source, data=data)
