from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.auth.security import read_token
from app.config import settings
from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.services.events import Actor


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("authorization", "")
    token = auth[7:] if auth.lower().startswith("bearer ") else ""
    data = read_token(token) if token else None
    user = db.get(User, data["uid"]) if data else None
    if not user:
        raise ApiError(401, "unauthorized", "Login required (Bearer token)")
    return user


def require(*roles: str) -> Callable[..., User]:
    """Dependency: user must hold one of roles (admin always allowed)."""
    def dep(user: User = Depends(current_user)) -> User:
        if user.role != "admin" and user.role not in roles:
            raise ApiError(403, "forbidden", f"Requires role: {', '.join(roles)}")
        return user
    return dep


def actor_of(user: User) -> Actor:
    return Actor(user.username, user.role)


class RateLimiter:
    """Sliding window per client IP. shortcut: in-memory, single process; use Redis if scaled out."""

    def __init__(self, limit: Callable[[], int] = lambda: settings.sos_rate_limit_per_min,
                 message: str = "Too many SOS reports from this device; dial 112.") -> None:
        self.limit, self.message = limit, message
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def __call__(self, request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        with self.lock:
            q = self.hits[ip]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.limit():
                raise ApiError(429, "rate_limited", self.message)
            q.append(now)
            if len(self.hits) > 10_000:  # one entry per address must not grow for ever
                self.hits = defaultdict(deque, {k: v for k, v in self.hits.items() if v and now - v[-1] <= 60})


sos_rate_limit = RateLimiter()
details_rate_limit = RateLimiter(message="Too many changes from this device; try again in a minute, or dial 112.")
upload_rate_limit = RateLimiter(lambda: settings.upload_rate_limit_per_min, "Too many uploads from this device; try again in a minute.")
