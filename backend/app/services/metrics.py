"""Prototype latency measurements. In-memory buffer, flushed to the metrics table by a worker."""
from __future__ import annotations

import math
import threading
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from sqlalchemy.orm import Session

from app.models import Metric
from app.services.clock import clock

_pending: list[Metric] = []
_lock = threading.Lock()


def observe(name: str, ms: float, labels: dict | None = None) -> None:
    with _lock:
        _pending.append(Metric(name=name, value_ms=round(ms, 3), at=clock.now(), labels=labels))
        if len(_pending) > 20000:  # never grow without bound if the flusher is down
            del _pending[:10000]


@contextmanager
def timed(name: str, labels: dict | None = None) -> Iterator[None]:
    t0 = time.perf_counter()
    try:
        yield
    finally:
        observe(name, (time.perf_counter() - t0) * 1000, labels)


def flush(db: Session) -> int:
    with _lock:
        batch = _pending[:]
        _pending.clear()
    db.add_all(batch)
    db.commit()
    return len(batch)


def percentile(values: Sequence[float], p: float) -> float | None:
    """Nearest rank: always a value that was measured."""
    return sorted(values)[max(0, math.ceil(p / 100 * len(values)) - 1)] if values else None
