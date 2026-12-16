"""Duplicate detection: FLAG for operator review. Never auto-merge; both reports are kept."""
from __future__ import annotations

import re
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import policy
from app.models import Incident
from app.services.events import SYSTEM, record
from app.services.geo import haversine_m
from app.services.state_machine import TERMINAL


def _words(s: str | None) -> set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", (s or "").lower()))


def _text(i: Incident) -> str:
    return f"{i.description or ''} {i.location_text or ''}"


def similarity(a: str | None, b: str | None) -> float | None:
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return None
    return len(wa & wb) / len(wa | wb)


def check(db: Session, inc: Incident) -> Incident | None:
    cfg = policy("scoring")["dedup"]
    since = inc.received_at - timedelta(seconds=cfg["window_s"])
    best: tuple[float, Incident, float | None] | None = None
    for other in db.scalars(select(Incident).where(
            Incident.id != inc.id, Incident.received_at >= since,
            Incident.workflow_state.not_in(list(TERMINAL)))):
        d = haversine_m(inc.lat, inc.lon, other.lat, other.lon)
        if d > cfg["radius_m"]:
            continue
        sim = similarity(_text(inc), _text(other))
        if sim is not None and sim < cfg["text_similarity_min"]:
            continue
        if best is None or d < best[0]:
            best = (d, other, sim)
    if not best:
        return None
    d, other, sim = best
    inc.dup_of_id, inc.dup_status = other.id, "FLAGGED"
    sim_txt = "text n/a" if sim is None else f"text similarity {sim:.2f}"
    reason = f"Possible duplicate of #{other.id}: {d:.0f} m apart, {sim_txt}, sources {other.source_type}/{inc.source_type}"
    record(db, inc, "DUPLICATE_FLAGGED", SYSTEM, field="dup_status", prev="NONE", new="FLAGGED", note=reason,
           data={"other_id": other.id, "distance_m": round(d), "similarity": sim})
    record(db, other, "DUPLICATE_FLAGGED", SYSTEM, note=f"Report #{inc.id} may duplicate this incident",
           data={"other_id": inc.id})
    return other
