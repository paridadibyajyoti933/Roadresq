"""Speed at which SIMULATED units move: 1 = real time (default). Anything else is shown as "fast-forward" on every screen
and written into the crew events, so sped-up arrival times can never pass for real ones. Timers always run in real time."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AppSetting

KEY = "playback_speed"


def speed(db: Session) -> float:
    s = db.get(AppSetting, KEY)
    return float(s.value) if s else 1.0


def mark(db: Session) -> dict | None:
    """Event data for a crew step."""
    return {"playback_speed": v} if (v := speed(db)) != 1 else None
