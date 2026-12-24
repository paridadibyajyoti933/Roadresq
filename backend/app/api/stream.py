"""Server-Sent Events: incident.updated, resource.updated, task.updated, escalation.created."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.auth.deps import current_user
from app.auth.security import make_ticket, use_ticket
from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.services.bus import bus

router = APIRouter(prefix="/api", tags=["stream"])
KEEPALIVE_S = 15


@router.post("/stream/ticket")
def stream_ticket(user: User = Depends(current_user)) -> dict:
    """EventSource cannot send headers: trade the bearer token for a one-time ticket valid 30 s."""
    return {"ticket": make_ticket(user.id)}


@router.get("/stream")
def stream(request: Request, ticket: str = "", db: Session = Depends(get_db)) -> StreamingResponse:
    """Open with ?ticket= (from POST /api/stream/ticket) or an Authorization header.
    Not async: the login check waits for the database, which must never block the event loop."""
    uid = use_ticket(ticket) if ticket else None
    if uid is None:
        current_user(request, db)  # raises 401 without a valid bearer token
    elif not db.get(User, uid):
        raise ApiError(401, "unauthorized", "Login required")
    db.close()  # do not hold a DB connection for the life of the stream
    q = bus.subscribe()

    async def gen() -> AsyncIterator[str]:
        try:
            yield "retry: 2000\n\n"
            while not await request.is_disconnected():
                try:
                    msg = await asyncio.wait_for(q.get(), KEEPALIVE_S)
                    yield f"data: {msg}\n\n"
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            bus.unsubscribe(q)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
