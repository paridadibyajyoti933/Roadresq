"""SIMULATED intake adapters (push). Each creates an UNVERIFIED incident; none is linked to a real system."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.adapters.sim_intake import Ais140Sos, CameraLead, IntakePayload, SensorMsd, Sim112
from app.api.incidents import create
from app.auth.deps import actor_of, require
from app.db import get_db
from app.models import User

router = APIRouter(prefix="/api/adapters", tags=["adapters (simulated)"])
OPS = require("operator")


def _ingest(db: Session, body: IntakePayload, response: Response, user: User) -> dict:
    return create(db, body.incident_fields(), actor_of(user), response, f"sim_{body.source_type.lower()}")


@router.post("/sensor-msd", status_code=201)
def sensor_msd(body: SensorMsd, response: Response, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    return _ingest(db, body, response, user)


@router.post("/ais140", status_code=201)
def ais140(body: Ais140Sos, response: Response, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    return _ingest(db, body, response, user)


@router.post("/sim112", status_code=201)
def sim112(body: Sim112, response: Response, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    return _ingest(db, body, response, user)


@router.post("/camera", status_code=201)
def camera(body: CameraLead, response: Response, db: Session = Depends(get_db), user: User = Depends(OPS)) -> dict:
    return _ingest(db, body, response, user)
