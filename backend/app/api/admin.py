"""Admin panel endpoints (admin role only)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import require
from app.db import get_db
from app.models import User
from app.services import decision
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
