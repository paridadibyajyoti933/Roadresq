"""Password hashing (PBKDF2) and HMAC-signed bearer tokens (stdlib only)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

from app.config import settings


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 100_000)
    return f"pbkdf2${salt.hex()}${dk.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, salt, dk = stored.split("$")
    except ValueError:
        return False
    calc = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 100_000)
    return hmac.compare_digest(calc.hex(), dk)


_tickets: dict[str, tuple[int, float]] = {}
TICKET_TTL_S = 30


def make_ticket(user_id: int) -> str:
    """One-time, short-lived SSE ticket so the login token never goes into a URL (or an access log).
    shortcut: in-memory, single API process; move to the DB or Redis if scaled out."""
    now = time.time()
    for k in [k for k, (_, exp) in _tickets.items() if exp < now]:
        del _tickets[k]
    t = secrets.token_urlsafe(24)
    _tickets[t] = (user_id, now + TICKET_TTL_S)
    return t


def use_ticket(ticket: str) -> int | None:
    uid, exp = _tickets.pop(ticket, (None, 0.0))
    return uid if exp > time.time() else None


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def make_token(user_id: int, role: str) -> str:
    body = _b64(json.dumps({"uid": user_id, "role": role, "exp": int(time.time()) + settings.token_ttl_s}).encode())
    sig = _b64(hmac.new(settings.secret_key.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def read_token(token: str) -> dict | None:
    try:
        body, sig = token.split(".")
    except ValueError:
        return None
    good = _b64(hmac.new(settings.secret_key.encode(), body.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, good):
        return None
    data = json.loads(_unb64(body))
    return data if data.get("exp", 0) > time.time() else None
