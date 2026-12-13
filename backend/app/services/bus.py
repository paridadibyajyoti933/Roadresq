"""In-process pub/sub for SSE. Publishes only after the DB commit succeeds."""
from __future__ import annotations

import asyncio
import json
import threading
from typing import Any

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.services.clock import clock, iso


class Bus:
    def __init__(self) -> None:
        self._subs: set[asyncio.Queue] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._lock = threading.Lock()

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        with self._lock:
            self._subs.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        with self._lock:
            self._subs.discard(q)

    def publish(self, topic: str, data: dict[str, Any]) -> None:
        msg = json.dumps({"topic": topic, "data": data, "published_at": iso(clock.now())})
        if self._loop is None or self._loop.is_closed():
            return
        with self._lock:
            subs = list(self._subs)
        for q in subs:
            self._loop.call_soon_threadsafe(_put, q, msg)


def _put(q: asyncio.Queue, msg: str) -> None:
    if not q.full():
        q.put_nowait(msg)


bus = Bus()


def enqueue(db: Session, topic: str, data: dict[str, Any]) -> None:
    """Queue a message on the session; sent after commit, dropped on rollback."""
    out = db.info.setdefault("outbox", [])
    if (topic, data) not in out:
        out.append((topic, data))


@event.listens_for(Session, "after_commit")
def _flush_outbox(session: Session) -> None:
    for topic, data in session.info.pop("outbox", []):
        bus.publish(topic, data)


@event.listens_for(Session, "after_rollback")
def _drop_outbox(session: Session) -> None:
    session.info.pop("outbox", None)
