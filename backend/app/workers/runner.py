"""Background asyncio workers started at app startup."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from app.db import SessionLocal
from app.services import metrics

log = logging.getLogger("roadresq.workers")


async def every(seconds: float, name: str, fn: Callable[[], None]) -> None:
    """Run a sync DB job in a thread every N seconds, so the event loop never blocks."""
    while True:
        try:
            await asyncio.to_thread(fn)
        except Exception:  # keep the worker alive; log and continue
            log.exception("worker %s failed", name)
        await asyncio.sleep(seconds)


def _flush_metrics() -> None:
    with SessionLocal() as db:
        metrics.flush(db)


def start_all() -> list[asyncio.Task]:
    return [asyncio.create_task(every(5, "metrics", _flush_metrics))]
