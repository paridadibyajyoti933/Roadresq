"""SIMULATED camera feeds: operator and admin only. Recorded clips, never live (R15); leads only (R16)."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.incidents import get_incident
from app.auth.deps import actor_of, require
from app.db import get_db
from app.errors import bad_request, conflict, not_found
from app.models import AuditLog, Camera, User
from app.schemas import Strict
from app.services import cameras, lifecycle, state_machine, views, weather
from app.services.clock import clock
from app.services.events import record

router = APIRouter(prefix="/api", tags=["cameras (simulated)"])
OPS = require("operator")


class CameraStatusIn(Strict):
    status: Literal["ONLINE", "OFFLINE", "DEGRADED"]
    reason: str


class LeadIn(Strict):
    action: Literal["OPEN", "DISMISS"]
    reason: str | None = None


def _cam(db: Session, camera_id: int) -> Camera:
    cam = db.get(Camera, camera_id)
    if not cam:
        raise not_found("Camera")
    return cam


@router.get("/weather")
def weather_context(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180), _: User = Depends(OPS)) -> dict:
    """Advice only (R17): rounded coordinates go out, nothing else; never used in ranking, ETAs or timers."""
    return weather.context(lat, lon)


@router.get("/cameras")
def list_cameras(db: Session = Depends(get_db), _: User = Depends(OPS)) -> list[dict]:
    return [cameras.view(c) for c in db.scalars(select(Camera).order_by(Camera.id))]


@router.get("/cameras/{camera_id}")
def one_camera(camera_id: int, db: Session = Depends(get_db), _: User = Depends(OPS)) -> dict:
    cam = _cam(db, camera_id)
    return {**cameras.view(cam), "leads": cameras.leads(db, cam.code), "detections": cameras.detections(cam.clip)}


@router.get("/cameras/{camera_id}/clip")
def clip(camera_id: int, db: Session = Depends(get_db), _: User = Depends(OPS)) -> FileResponse:
    path, media_type, placeholder = cameras.clip_file(_cam(db, camera_id).clip)
    return FileResponse(path, media_type=media_type, headers={"X-Placeholder": str(placeholder).lower(),
                                                              "Cache-Control": "private, max-age=3600"})


@router.patch("/cameras/{camera_id}")
def set_status(camera_id: int, body: CameraStatusIn, db: Session = Depends(get_db),
               user: User = Depends(require("admin"))) -> dict:
    """Demo control: set a simulated camera OFFLINE or DEGRADED. Audited."""
    if len(body.reason.strip()) < 3:
        raise bad_request("A reason is required")
    cam = _cam(db, camera_id)
    db.add(AuditLog(at=clock.now(), actor=user.username, target=f"camera:{cam.code}.status",
                    old_value=cam.status, new_value=f"{body.status} ({body.reason})"))
    cam.status = body.status
    db.commit()
    return cameras.view(cam)


@router.post("/incidents/{incident_id}/lead")
def act_on_lead(incident_id: int, body: LeadIn, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    """A person watched the clip: open the case for normal verification, or dismiss it with a reason."""
    inc, actor = get_incident(db, incident_id), actor_of(user)
    if inc.source_type != cameras.SOURCE:
        raise conflict("Not a camera lead")
    if body.action == "OPEN":
        record(db, inc, "CAMERA_LEAD_OPENED", actor, note="Clip watched; case opened for verification")
    else:
        reason = (body.reason or "").strip()
        if len(reason) < 3:
            raise bad_request("Dismissing a lead needs a reason")
        if not state_machine.can(inc.workflow_state, "REJECTED"):
            raise conflict(f"Cannot dismiss a lead in state {inc.workflow_state}")
        record(db, inc, "CAMERA_LEAD_DISMISSED", actor, note=reason)
        inc.verification_status = "REJECTED"
        lifecycle.end_case(db, inc, "REJECTED", actor, f"Camera lead dismissed: {reason}")
    db.commit()
    return views.incident(db, inc, detail=True)
