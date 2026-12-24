"""SOS v2 follow-up (SIMULATED DEMO): status, details and media for a citizen report, and staff media access.

A citizen proves ownership of a report with its idempotency key: a random value only their device knows.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import actor_of, details_rate_limit, require, upload_rate_limit
from app.config import settings
from app.db import get_db
from app.errors import ApiError, conflict, not_found
from app.models import AuditLog, Incident, Media, User
from app.schemas import SosDetailsIn, TranscriptIn
from app.services import media, views
from app.services.clock import clock, iso
from app.services.events import Actor, record

router = APIRouter(prefix="/api", tags=["sos"])
PUBLIC = Actor("public", "public")
STAFF = require("operator")  # admin always passes
ON_THE_WAY = {"EN_ROUTE", "TRACKING_STALE", "ON_SCENE", "PATIENT_TRANSFER", "HANDOVER", "CLOSED"}


def _by_key(db: Session, key: str) -> Incident:
    inc = db.scalars(select(Incident).where(Incident.idempotency_key == key,
                                            Incident.source_type == "CITIZEN_SOS")).first()
    if not inc:
        raise not_found("Report")
    return inc


@router.get("/public/sos/{key}/status")
def sos_status(key: str, db: Session = Depends(get_db)) -> dict:
    """Progress for the reporter. An ETA estimate, never the unit's live position."""
    inc = _by_key(db, key)
    a = views.active_assignment(db, inc.id)
    eta = None
    if a and a.eta_s is not None and inc.workflow_state not in ("ON_SCENE", "PATIENT_TRANSFER", "HANDOVER", "CLOSED"):
        left = (a.assigned_at + timedelta(seconds=a.eta_s) - clock.now()).total_seconds()
        eta = {"minutes": max(0, round(left / 60)), "note": "estimate from assignment time; static road speeds, no traffic"}
    steps = [("Received", True), ("Verified", inc.verification_status == "VERIFIED"),
             ("Unit assigned", a is not None or inc.workflow_state in ON_THE_WAY),
             ("On the way", inc.workflow_state in ON_THE_WAY)]
    return {"id": inc.id, "steps": [{"label": k, "done": v} for k, v in steps], "eta": eta,
            "closed": inc.workflow_state in ("CLOSED", "CANCELLED", "REJECTED"),
            "media": {k: db.query(Media).filter_by(incident_id=inc.id, kind=k).count() for k in ("photo", "voice")}}


@router.post("/public/sos/{key}/details", dependencies=[Depends(details_rate_limit)])
def sos_details(key: str, body: SosDetailsIn, db: Session = Depends(get_db)) -> dict:
    inc = _by_key(db, key)
    if inc.workflow_state in ("CLOSED", "CANCELLED", "REJECTED"):
        raise conflict("This report is closed")
    if inc.reported_injured_count != body.reported_injured_count:
        record(db, inc, "FIELD_EDITED", PUBLIC, field="reported_injured_count", prev=inc.reported_injured_count,
               new=body.reported_injured_count, note="Updated by the reporter", source="public_form")
        inc.reported_injured_count = body.reported_injured_count
    db.commit()
    return {"ok": True}


@router.post("/public/sos/{key}/media", status_code=201, dependencies=[Depends(upload_rate_limit)])
async def sos_media(key: str, kind: Literal["photo", "voice"], request: Request, db: Session = Depends(get_db)) -> dict:
    """Raw body upload (one file per request). Validated, photos re-encoded without metadata."""
    data = await request.body()  # shortcut: whole body in memory; capped by main.refuse_body, stream if caps grow
    if not data:
        raise ApiError(400, "empty", "No file received")
    m = media.add(db, _by_key(db, key), kind, data, PUBLIC)
    db.commit()
    return {"id": m.id, "kind": m.kind, "size": m.size}


def _media(db: Session, media_id: int) -> Media:
    m = db.get(Media, media_id)
    if not m:
        raise not_found("Media")
    return m


def _media_row(m: Media) -> dict:
    return {k: v for k, v in views.row(m).items() if k != "filename"}


@router.get("/incidents/{incident_id}/media")
def list_media(incident_id: int, db: Session = Depends(get_db), _: User = Depends(STAFF)) -> list[dict]:
    return [_media_row(m) for m in db.scalars(select(Media).where(Media.incident_id == incident_id).order_by(Media.id))]


@router.get("/media/{media_id}")
def get_media(media_id: int, db: Session = Depends(get_db), _: User = Depends(STAFF)) -> FileResponse:
    m = _media(db, media_id)
    return FileResponse(settings.media_dir / m.filename, media_type=m.mime,
                        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/media/{media_id}/transcript")
def transcript(media_id: int, body: TranscriptIn, db: Session = Depends(get_db), user: User = Depends(STAFF)) -> dict:
    """Typed by a person who listened. There is no automatic transcription (R13)."""
    m = _media(db, media_id)
    m.transcript, m.transcript_by = body.text, user.username
    record(db, db.get(Incident, m.incident_id), "TRANSCRIPT_TYPED", actor_of(user), data={"media_id": m.id})
    db.commit()
    return _media_row(m)


@router.delete("/admin/media/{media_id}", status_code=204)
def delete_media(media_id: int, db: Session = Depends(get_db), user: User = Depends(require("admin"))) -> None:
    m = _media(db, media_id)
    db.add(AuditLog(at=clock.now(), actor=user.username, target=f"media:{m.id}", old_value=f"{m.kind} of case #{m.incident_id}",
                    new_value="deleted"))
    media.delete(db, m)
    db.commit()


@router.get("/admin/media-retention")
def retention(_: User = Depends(require("admin"))) -> dict:
    return {"days": settings.media_retention_days, "now": iso(clock.now()),
            "reference": "ERSS 2.0 (documented reference only, not a compliance claim): 1 year live, 3 years archive"}
