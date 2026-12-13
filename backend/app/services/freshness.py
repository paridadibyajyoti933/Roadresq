"""GPS fix freshness classification (config/freshness.yaml). Never show stale GPS as live."""
from __future__ import annotations

from datetime import datetime

from app.config import policy


def classify(last_fix_at: datetime | None, now: datetime) -> tuple[str, float | None]:
    """Return (FRESH|DELAYED|STALE|UNAVAILABLE, age_seconds)."""
    if last_fix_at is None:
        return "UNAVAILABLE", None
    age = max(0.0, (now - last_fix_at).total_seconds())
    p = policy("freshness")
    if age < p["fresh_max_s"]:
        return "FRESH", age
    if age <= p["delayed_max_s"]:
        return "DELAYED", age
    if age <= p["stale_max_s"]:
        return "STALE", age
    return "UNAVAILABLE", age
