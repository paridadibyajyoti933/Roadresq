"""Admin panel endpoints (admin role only)."""
from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, update
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import require
from app.db import get_db
from app.models import Alert, AppSetting, AuditLog, User
from app.auth.deps import actor_of
from app.config import settings
from app.errors import bad_request, conflict, not_found
from app.models import Camera, Facility, Resource
from app.schemas import ConfigIn, FacilityEditIn, KillSwitchIn, PlaybackIn, UnitStatusIn
from app.services import admin_config, cameras, alerts, analytics, decision, playback, shift_report, views
from app.services.bus import enqueue
from app.services.clock import clock, naive_utc
from app.services.views import row

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require("admin"))])


@router.get("/users")
def users(db: Session = Depends(get_db)) -> list[dict]:
    return [{k: v for k, v in row(u).items() if k != "password_hash"}
            for u in db.scalars(select(User).order_by(User.role, User.username))]


@router.get("/decisions")
def decisions(db: Session = Depends(get_db)) -> dict:
    """Override rate, reasons, time to decision, close calls, urgent skips, usefulness: from the event log."""
    return decision.analytics(db)


@router.get("/alerts")
def alert_log(db: Session = Depends(get_db)) -> dict:
    """Alerts log for the panel. Recipients are masked; no credentials are returned."""
    counts = dict(db.execute(select(Alert.status, func.count(Alert.id)).group_by(Alert.status)).all())
    rows = db.scalars(select(Alert).order_by(Alert.id.desc()).limit(100))
    return {"channel": settings.alert_channel, "kill_switch": alerts.kill_switch(db), "cap_per_hour": settings.alert_max_per_hour,
            "allowlist_size": len(settings.alert_allowlist), "sms_enabled": settings.alert_sms_enabled, "counts": counts,
            "rows": [{**row(a), "recipient": alerts.mask(a.recipient)} for a in rows]}


@router.post("/alerts/kill-switch")
def set_kill_switch(body: KillSwitchIn, db: Session = Depends(get_db), user: User = Depends(require("admin"))) -> dict:
    old = alerts.kill_switch(db)
    s = db.get(AppSetting, alerts.KILL) or AppSetting(key=alerts.KILL, value="off")
    s.value = "on" if body.on else "off"
    db.add(s)
    db.add(AuditLog(at=clock.now(), actor=actor_of(user).name, target="alerts.kill_switch",
                    old_value="on" if old else "off", new_value=s.value))
    db.commit()
    return {"kill_switch": body.on}


def _audit(db: Session, user: User, target: str, old: object, new: object) -> None:
    db.add(AuditLog(at=clock.now(), actor=user.username, target=target, old_value=str(old), new_value=str(new)))


@router.patch("/playback")
def set_playback(body: PlaybackIn, db: Session = Depends(get_db), user: User = Depends(require("admin"))) -> dict:
    """Demo control: how fast the scenario runner moves SIMULATED units. Shown on every screen when it is not 1."""
    if (old := playback.speed(db)) != body.speed:
        db.merge(AppSetting(key=playback.KEY, value=str(body.speed)))
        _audit(db, user, playback.KEY, old, body.speed)
        enqueue(db, "playback.updated", {"speed": body.speed})
        db.commit()
    return {"speed": body.speed}


@router.get("/record.csv")
def record_csv(incident_id: int | None = None, start: datetime | None = Query(None, alias="from"),
               end: datetime | None = Query(None, alias="to"), db: Session = Depends(get_db),
               user: User = Depends(require("admin"))) -> Response:
    """Audit export: the append-only record of one case, or of a period (UTC, end excluded). The export itself is logged."""
    if incident_id is None and not (start and end):
        raise bad_request("Give incident_id, or both from and to")
    evs = shift_report.events(db, start and naive_utc(start), end and naive_utc(end), incident_id)
    rows = [row(e) for e in evs]
    head = ["id", "incident_id", "at", "actor", "role", "event_type", "field", "prev_value", "new_value", "source", "note", "data"]
    _audit(db, user, "record.export", None, f"case {incident_id}" if incident_id is not None else f"{start} to {end}")
    db.commit()
    text = shift_report.to_csv([head, *[[json.dumps(r[k], ensure_ascii=False) if k == "data" and r[k] else r[k] for k in head] for r in rows]])
    return Response(text, media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="record-{f"case-{incident_id}" if incident_id is not None else "period"}.csv"'})


@router.get("/overview")
def overview(db: Session = Depends(get_db)) -> dict:
    """Read-only panel: units, facilities, editable config with safe ranges, audit log, latency."""
    return {"units": [views.resource(r) for r in db.scalars(select(Resource).order_by(Resource.id))],
            "facilities": [row(f) for f in db.scalars(select(Facility).order_by(Facility.id))],
            "config": [{"path": p, "value": v, "min": admin_config.ranges()[p][0], "max": admin_config.ranges()[p][1]}
                       for p, v in admin_config.current().items()],
            "audit": [row(a) for a in db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(100))],
            "latency": analytics.latency(db)}


@router.get("/cameras")
def camera_log(db: Session = Depends(get_db)) -> dict:
    """Read-only: simulated cameras, detection log and what people did with the leads (demo numbers)."""
    log_ = cameras.leads(db)
    return {"cameras": [cameras.view(c) for c in db.scalars(select(Camera).order_by(Camera.id))], "leads": log_,
            "counts": {"leads": len(log_), "opened": sum(lead["action"] == "OPENED" for lead in log_),
                       "dismissed": sum(lead["action"] == "DISMISSED" for lead in log_),
                       "confirmed": sum(lead["verification_status"] == "VERIFIED" for lead in log_),
                       "false_alarms": sum(lead["verification_status"] == "REJECTED" for lead in log_)},
            "note": "Demo numbers from simulated clips and synthetic detection labels; not a measure of real detection accuracy."}


@router.patch("/config")
def edit_config(body: ConfigIn, db: Session = Depends(get_db), user: User = Depends(require("admin"))) -> dict:
    return {"path": body.path, "value": admin_config.set_value(db, body.path, body.value, user.username)}


@router.patch("/facilities/{facility_id}")
def edit_facility(facility_id: int, body: FacilityEditIn, db: Session = Depends(get_db),
                  user: User = Depends(require("admin"))) -> dict:
    f = db.get(Facility, facility_id)
    if not f:
        raise not_found("Facility")
    if body.capability_tags is not None and sorted(body.capability_tags) != sorted(f.capability_tags):
        _audit(db, user, f"facility:{f.code}.capability_tags", f.capability_tags, sorted(set(body.capability_tags)))
        f.capability_tags = sorted(set(body.capability_tags))
    if body.scheme_designated is not None and body.scheme_designated != f.scheme_designated:
        _audit(db, user, f"facility:{f.code}.scheme_designated", f.scheme_designated, body.scheme_designated)
        f.scheme_designated = body.scheme_designated
    if body.verified_now:
        _audit(db, user, f"facility:{f.code}.last_verified_at", f.last_verified_at, clock.now())
        f.last_verified_at = clock.now()
    db.commit()
    return row(f)


@router.patch("/resources/{resource_id}")
def edit_unit(resource_id: int, body: UnitStatusIn, db: Session = Depends(get_db),
              user: User = Depends(require("admin"))) -> dict:
    r = db.get(Resource, resource_id)
    if not r:
        raise not_found("Unit")
    old = r.availability
    if not db.execute(update(Resource).where(Resource.id == r.id, Resource.availability != "ASSIGNED")
                      .values(availability=body.availability)).rowcount:
        raise conflict(f"{r.code} is assigned to an incident; replace it there first")
    _audit(db, user, f"unit:{r.code}.availability", old, f"{body.availability} ({body.reason})")
    enqueue(db, "resource.updated", {"id": r.id})
    db.commit()
    db.refresh(r)
    return views.resource(r)
