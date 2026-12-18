"""Append-only incident event log. The timeline is the truth."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import event as sa_event
from sqlalchemy.orm import Session

from app.models import Incident, IncidentEvent
from app.services import alerts
from app.services.bus import enqueue
from app.services.clock import clock


@dataclass(frozen=True)
class Actor:
    name: str
    role: str


SYSTEM = Actor("system", "system")


def _s(v: Any) -> str | None:
    if v is None or isinstance(v, str):
        return v
    return json.dumps(v, default=str)


def record(db: Session, inc: Incident, event_type: str, actor: Actor, *, field: str | None = None,
           prev: Any = None, new: Any = None, note: str | None = None, data: dict | None = None,
           source: str = "api") -> IncidentEvent:
    ev = IncidentEvent(incident_id=inc.id, at=clock.now(), actor=actor.name, role=actor.role,
                       event_type=event_type, field=field, prev_value=_s(prev), new_value=_s(new),
                       note=note, data=data, source=source)
    db.add(ev)
    inc.updated_at = ev.at
    enqueue(db, "incident.updated", {"id": inc.id})
    alerts.on_event(db, inc, ev)
    return ev


@sa_event.listens_for(Session, "before_flush")
def _append_only(session: Session, _ctx, _instances) -> None:
    for obj in list(session.dirty) + list(session.deleted):
        if isinstance(obj, IncidentEvent) and (obj in session.deleted or session.is_modified(obj)):
            raise PermissionError("incident_events is append-only")
