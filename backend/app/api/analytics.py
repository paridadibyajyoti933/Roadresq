from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.incidents import get_incident
from app.auth.deps import current_user, require
from app.db import get_db
from app.errors import bad_request
from app.schemas import EventDelayIn
from app.services import analytics, metrics, shift_report
from app.services.clock import clock, naive_utc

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


def period(start: datetime | None = Query(None, alias="from"), end: datetime | None = Query(None, alias="to")) -> tuple[datetime, datetime]:
    """Half-open period in UTC; the default is the last 8 hours."""
    b = naive_utc(end) if end else clock.now()
    a = naive_utc(start) if start else b - timedelta(hours=8)
    if not a < b <= a + timedelta(days=31):
        raise bad_request("The period must start before it ends and last at most 31 days")
    return a, b


@router.get("/analytics/shift", dependencies=[OPS])
def shift(p: tuple[datetime, datetime] = Depends(period), db: Session = Depends(get_db)) -> dict:
    """Shift report, calculated from the append-only record."""
    return shift_report.build(db, *p)


@router.get("/analytics/shift/export", dependencies=[OPS])
def shift_export(format: Literal["csv", "pdf"], p: tuple[datetime, datetime] = Depends(period),
                 db: Session = Depends(get_db)) -> Response:
    r = shift_report.build(db, *p)
    body, mime = ((shift_report.report_csv(r), "text/csv; charset=utf-8") if format == "csv"
                  else (shift_report.report_pdf(r), "application/pdf"))
    return Response(body, media_type=mime, headers={
        "Content-Disposition": f'attachment; filename="shift-report-{p[0]:%Y%m%d-%H%M}.{format}"'})


@router.get("/metrics/latency", dependencies=[OPS])
def latency(db: Session = Depends(get_db)) -> list[dict]:
    return analytics.latency(db)


@router.post("/metrics/event-delay", status_code=204, dependencies=[Depends(current_user)])
def event_delay(body: EventDelayIn) -> None:
    """The browser reports how long a live event took to reach it."""
    metrics.observe("event_to_dashboard", body.ms)
