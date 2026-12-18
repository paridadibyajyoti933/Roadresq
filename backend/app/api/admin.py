"""Admin panel endpoints (admin role only)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import require
from app.db import get_db
from app.models import Alert, AppSetting, AuditLog, User
from app.auth.deps import actor_of
from app.config import settings
from app.schemas import KillSwitchIn
from app.services import alerts, decision
from app.services.clock import clock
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
