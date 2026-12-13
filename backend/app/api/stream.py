"""Server-Sent Events: incident.updated, resource.updated, task.updated, escalation.created."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.auth.deps import current_user
from app.models import User
from app.services.bus import bus

router = APIRouter(prefix="/api", tags=["stream"])
KEEPALIVE_S = 15


@router.get("/stream")
async def stream(request: Request, _: User = Depends(current_user)) -> StreamingResponse:
    """EventSource cannot send headers, so pass the token as ?token=."""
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
