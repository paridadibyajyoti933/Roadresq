from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import current_user
from app.auth.security import make_token, verify_password
from app.config import settings
from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.schemas import LoginIn
from app.services.views import row

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _user(u: User) -> dict:
    d = row(u)
    d.pop("password_hash")
    return d


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)) -> dict:
    u = db.scalars(select(User).where(User.username == body.username)).first()
    if not u or not verify_password(body.password, u.password_hash):
        raise ApiError(401, "bad_credentials", "Wrong username or password")
    return {"token": make_token(u.id, u.role), "user": _user(u)}


@router.get("/me")
def me(user: User = Depends(current_user)) -> dict:
    return _user(user)


@router.get("/demo-users")
def demo_users(db: Session = Depends(get_db)) -> dict:
    """Synthetic demo accounts for the role switcher. All share DEMO_PASSWORD."""
    return {"password_hint": "see DEMO_PASSWORD in .env (default demo1234)" if settings.demo_password else None,
            "users": [_user(u) for u in db.scalars(select(User).order_by(User.role, User.username))]}
