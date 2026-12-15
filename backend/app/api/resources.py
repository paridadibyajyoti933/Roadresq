from __future__ import annotations

import logging
from datetime import timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth.deps import current_user, require
from app.db import get_db
from app.errors import ApiError, bad_request, conflict, not_found
from app.models import Resource, User
from app.schemas import AvailabilityIn, LocationIn
from app.services import views
from app.services.bus import enqueue
from app.services.clock import clock

router = APIRouter(prefix="/api/resources", tags=["resources"])
log = logging.getLogger("roadresq.resources")
CREW = require("operator", "responder")


def _own_resource(db: Session, resource_id: int, user: User) -> Resource:
    r = db.get(Resource, resource_id)
    if not r:
        raise not_found(f"Resource {resource_id}")
    if user.role == "responder" and user.resource_id not in (None, resource_id):
        raise ApiError(403, "forbidden", "Responders may update only their own unit")
    return r


@router.get("")
def list_resources(db: Session = Depends(get_db), _: User = Depends(current_user)) -> list[dict]:
    return [views.resource(r) for r in db.scalars(select(Resource).order_by(Resource.id))]


@router.patch("/{resource_id}/location")
def update_location(resource_id: int, body: LocationIn, db: Session = Depends(get_db),
                    user: User = Depends(CREW)) -> dict:
    """Record a GPS fix. A fix older than the stored one is ignored, so late replays never move a unit back."""
    r, now = _own_resource(db, resource_id, user), clock.now()
    fix = body.fix_at or now
    if fix.tzinfo:
        fix = fix.astimezone(timezone.utc).replace(tzinfo=None)
    if fix > now + timedelta(seconds=5):
        raise bad_request("fix_at is in the future")
    if r.last_fix_at is None or fix >= r.last_fix_at:
        r.last_lat, r.last_lon, r.last_fix_at = body.lat, body.lon, fix
        enqueue(db, "resource.updated", {"id": r.id})
        db.commit()
    return views.resource(r)


@router.patch("/{resource_id}/availability")
def update_availability(resource_id: int, body: AvailabilityIn, db: Session = Depends(get_db),
                        user: User = Depends(CREW)) -> dict:
    r = _own_resource(db, resource_id, user)
    prev = r.availability
    # Conditional update: must not race with an assignment claiming the unit.
    if not db.execute(update(Resource).where(Resource.id == r.id, Resource.availability != "ASSIGNED")
                      .values(availability=body.availability)).rowcount:
        raise conflict(f"{r.code} is assigned to an incident; replace it there first")
    enqueue(db, "resource.updated", {"id": r.id})
    db.commit()
    db.refresh(r)
    log.info("availability %s %s -> %s by %s: %s", r.code, prev, r.availability, user.username, body.reason)
    return views.resource(r)
