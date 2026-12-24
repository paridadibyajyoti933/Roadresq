"""Incident intake. Persist first (idempotent), then everything else."""
from __future__ import annotations

import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Incident
from app.services import dedup, lifecycle, metrics
from app.services.clock import clock
from app.services.events import Actor, record


def create_incident(db: Session, fields: dict[str, Any], actor: Actor, source: str = "api") -> tuple[Incident, bool]:
    """Return (incident, created). Same idempotency_key => same record, nothing new written."""
    key = fields["idempotency_key"]
    existing = db.scalars(select(Incident).where(Incident.idempotency_key == key)).first()
    if existing:
        return existing, False
    t0 = time.perf_counter()
    now = clock.now()
    inc = Incident(**fields, received_at=now, updated_at=now, verification_status="UNVERIFIED",
                   workflow_state="RECEIVED", is_synthetic=True)
    db.add(inc)
    try:
        db.flush()
    except IntegrityError:  # concurrent duplicate POST won the race
        db.rollback()
        return db.scalars(select(Incident).where(Incident.idempotency_key == key)).one(), False
    record(db, inc, "INCIDENT_CREATED", actor, field="workflow_state", new="RECEIVED", source=source,
           data={"source_type": inc.source_type})
    lifecycle.on_created(db, inc)  # same transaction: a crash must never leave a case without its first timer
    db.commit()
    metrics.observe("incident_persist", (time.perf_counter() - t0) * 1000)
    with metrics.timed("dedup_check"):
        if dedup.check(db, inc):
            db.commit()
    return inc, True
