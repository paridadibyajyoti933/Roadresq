"""RoadResQ 2.0 API. SIMULATED DEMO: no real services are integrated or dispatched."""
from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app import errors
from app.api import admin, adapters, cameras, sos, analytics, auth, incidents, referrals, resources, response, routes, stream
from app.config import settings
from app.db import SessionLocal, get_db, init_db
from app.services import admin_config, metrics, playback, routing
from app.services.bus import bus

logging.basicConfig(level=logging.INFO, format='{"t":"%(asctime)s","lvl":"%(levelname)s","log":"%(name)s","msg":"%(message)s"}')
log = logging.getLogger("roadresq")
MAX_BODY_BYTES = 4_000_000  # the largest allowed upload is a 3 MB photo


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        auth.check_credentials(db)
        admin_config.load_overrides(db)
    await asyncio.to_thread(routing.get_provider)  # load the graph now, not on the first request
    bus.bind_loop(asyncio.get_running_loop())
    tasks = []
    if settings.start_workers:
        from app.workers import runner
        tasks = runner.start_all()
    log.info("startup complete; workers=%d", len(tasks))
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title="RoadResQ 2.0 API (SIMULATED DEMO)", version="2.0.0", lifespan=lifespan,
              description="Coordination layer prototype. All external systems are SIMULATED adapters. "
                          "Synthetic data only. Demo only: dial 112 in a real emergency.")
errors.install(app)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


def refuse_body(request: Request):
    """Refuse a large or unannounced body before reading it: the SOS endpoints are open to anyone."""
    size = request.headers.get("content-length", "")
    if "transfer-encoding" in request.headers and not size:
        return errors.reply(411, "length_required", "Send a Content-Length header")
    if size.isdigit() and int(size) > MAX_BODY_BYTES:
        return errors.reply(413, "too_large", f"The request is larger than {MAX_BODY_BYTES // 1_000_000} MB")
    return None


@app.middleware("http")
async def latency(request: Request, call_next):
    if refused := refuse_body(request):  # here, not in a second middleware: each one costs time on every request
        return refused
    t0 = time.perf_counter()
    resp = await call_next(request)
    route = request.scope.get("route")
    path = getattr(route, "path", None)
    if path and path.startswith("/api") and path != "/api/stream":
        metrics.observe("api_latency", (time.perf_counter() - t0) * 1000,
                        {"route": f"{request.method} {path}", "status": resp.status_code})
    return resp


for r in (auth.router, incidents.router, adapters.router, resources.router, response.router, referrals.router,
          routes.router, analytics.router, stream.router, admin.router, sos.router, cameras.router):
    app.include_router(r)


@app.get("/api/health", tags=["meta"])
def health(db: Session = Depends(get_db)) -> dict:
    return {"ok": True, "simulated": True, "playback_speed": playback.speed(db), "notice": "SIMULATED DEMO / SYNTHETIC DATA"}
