"""SIMULATED GPS feed for the seeded units. No real device is read.

ok: a new fix at the current position. stale: fixes arrive LAG_S late. none: never reports.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Resource
from app.services.bus import enqueue
from app.services.clock import clock

LAG_S = 200
REFRESH_AFTER_S = 15  # a unit that reports through the API more often than this is left alone


def tick(db: Session) -> int:
    now, n = clock.now(), 0
    for r in db.scalars(select(Resource).where(Resource.sim_gps.in_(["ok", "stale"]))):
        fix = now - timedelta(seconds=LAG_S if r.sim_gps == "stale" else 0)
        if r.last_fix_at and (fix - r.last_fix_at).total_seconds() < REFRESH_AFTER_S:
            continue
        r.last_fix_at = fix
        n += 1
    if n:
        enqueue(db, "resource.updated", {"id": None})  # one message for the whole batch
        db.commit()
    return n
