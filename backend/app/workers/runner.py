"""Background asyncio workers started at app startup."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from app.adapters import sim_notify
from app.db import SessionLocal
from app.services import alerts, cameras, escalation, media, metrics, rerouting, sim_gps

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


def _sim_gps() -> None:
    with SessionLocal() as db:
        sim_gps.tick(db)


def _notify() -> None:
    with SessionLocal() as db:
        sim_notify.tick(db)


def _escalate() -> None:
    with SessionLocal() as db:
        escalation.tick(db)


def _reroute() -> None:
    with SessionLocal() as db:
        rerouting.tick(db)


def _alerts() -> None:
    with SessionLocal() as db:
        alerts.tick(db)


def _cameras() -> None:
    with SessionLocal() as db:
        cameras.tick(db)


def _purge_media() -> None:
    with SessionLocal() as db:
        media.purge(db)


def start_all() -> list[asyncio.Task]:
    return [asyncio.create_task(every(5, "metrics", _flush_metrics)),
            asyncio.create_task(every(5, "sim_gps", _sim_gps)),
            asyncio.create_task(every(1, "notify", _notify)),
            asyncio.create_task(every(2, "escalation", _escalate)),
            asyncio.create_task(every(2, "reroute", _reroute)),
            asyncio.create_task(every(2, "alerts", _alerts)),
            asyncio.create_task(every(2, "cameras", _cameras)),
            asyncio.create_task(every(600, "media_retention", _purge_media))]
