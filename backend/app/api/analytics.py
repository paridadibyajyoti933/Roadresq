from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.incidents import get_incident
from app.auth.deps import current_user, require
from app.db import get_db
from app.schemas import EventDelayIn
from app.services import analytics, metrics

router = APIRouter(prefix="/api", tags=["analytics"])
OPS = Depends(require("operator"))


@router.get("/analytics/lifecycle", dependencies=[OPS])
def lifecycle(db: Session = Depends(get_db)) -> dict:
    return analytics.lifecycle(db)


@router.get("/analytics/sla", dependencies=[OPS])
def sla(db: Session = Depends(get_db)) -> dict:
    return analytics.sla(db)


@router.get("/analytics/waterfall/{incident_id}", dependencies=[OPS])
def waterfall(incident_id: int, db: Session = Depends(get_db)) -> dict:
    return analytics.waterfall(db, get_incident(db, incident_id))


@router.get("/metrics/latency", dependencies=[OPS])
def latency(db: Session = Depends(get_db)) -> list[dict]:
    return analytics.latency(db)


@router.post("/metrics/event-delay", status_code=204, dependencies=[Depends(current_user)])
def event_delay(body: EventDelayIn) -> None:
    """The browser reports how long a live event took to reach it."""
    metrics.observe("event_to_dashboard", body.ms)
