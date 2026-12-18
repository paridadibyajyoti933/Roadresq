from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import current_user
from app.auth.security import make_token, verify_password
from app.config import DEFAULT_PASSWORD, DEFAULT_SECRET, settings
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


def check_credentials(db: Session) -> None:
    """Refuse to start outside DEMO_MODE while the public default secret or password still works."""
    if settings.demo_mode:
        return
    if settings.secret_key == DEFAULT_SECRET:
        raise RuntimeError("DEMO_MODE=false but SECRET_KEY is the public default; set a real SECRET_KEY")
    weak = [u.username for u in db.scalars(select(User)) if verify_password(DEFAULT_PASSWORD, u.password_hash)
            or verify_password(settings.demo_password, u.password_hash)]
    if weak:
        raise RuntimeError(f"DEMO_MODE=false but {len(weak)} account(s) still use a default password; reset them")


@router.get("/demo-users")
def demo_users(db: Session = Depends(get_db)) -> dict:
    """Synthetic demo accounts for the quick-login buttons. Empty unless DEMO_MODE=true."""
    if not settings.demo_mode:
        return {"demo_mode": False, "password_hint": None, "users": []}
    return {"demo_mode": True, "password_hint": "see DEMO_PASSWORD in .env (default demo1234)" if settings.demo_password else None,
            "users": [_user(u) for u in db.scalars(select(User).order_by(User.role, User.username))]}
