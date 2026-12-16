"""Injectable clock. Production uses wall time; tests/sim can freeze or advance it."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Clock:
    """All times are naive UTC."""

    def __init__(self) -> None:
        self.offset = timedelta(0)
        self.frozen: datetime | None = None

    def now(self) -> datetime:
        return (self.frozen or _utcnow()) + self.offset

    def advance(self, seconds: float) -> datetime:
        self.offset += timedelta(seconds=seconds)
        return self.now()

    def freeze(self, at: datetime | None = None) -> None:
        self.frozen, self.offset = at or _utcnow(), timedelta(0)

    def reset(self) -> None:
        self.frozen, self.offset = None, timedelta(0)


clock = Clock()


def iso(dt: datetime | None) -> str | None:
    return None if dt is None else dt.isoformat(timespec="milliseconds") + "Z"


def naive_utc(dt: datetime) -> datetime:
    """Client times may carry an offset; without one they are taken as UTC."""
    return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt
