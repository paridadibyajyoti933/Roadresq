"""SIMULATED camera feeds (R15, R16). Each camera loops a recorded clip; nothing connects to a real camera.

The replay position is derived from the clock, so no frames are decoded on the server. Pre-computed
detections post leads through the same intake path as the other simulated adapters.
"""
from __future__ import annotations

import json
import logging
from datetime import timedelta
from functools import lru_cache
from pathlib import Path

from fastapi import Response
from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.sim_intake import CameraLead
from app.config import DATA_DIR, policy
from app.models import Camera, Incident, IncidentEvent
from app.services import freshness
from app.services.clock import clock, iso
from app.services.events import SYSTEM

log = logging.getLogger("roadresq.cameras")
CAM_DIR = DATA_DIR / "cameras"
CLIP_DIR = CAM_DIR / "clips"
SOURCE = "CAMERA_SIMULATED"
LABEL = "SIMULATED FEED, recorded clip"


@lru_cache
def clips() -> dict[str, dict]:
    return {c["id"]: c for c in json.loads((CAM_DIR / "clips.json").read_text(encoding="utf-8"))["clips"]}


@lru_cache
def detections(clip: str) -> list[dict]:
    p = CAM_DIR / "detections" / f"{clip}.json"
    return json.loads(p.read_text(encoding="utf-8"))["detections"] if p.exists() else []


def clip_file(clip: str) -> tuple[Path, str, bool]:
    """(path, media type, is_placeholder). Makes a labelled placeholder if the clip was not downloaded."""
    real = CLIP_DIR / f"{clip}.webm"
    if real.exists():
        return real, "video/webm", False
    ph = CLIP_DIR / f"{clip}.placeholder.webp"
    if not ph.exists():
        _placeholder(ph, clips()[clip]["duration_s"])
    return ph, "image/webp", True


def _placeholder(path: Path, duration_s: float) -> None:
    """Animated WebP, one frame per second: grey road, moving boxes, a permanent text label."""
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = []
    for i in range(max(1, round(duration_s))):
        im = Image.new("RGB", (480, 270), (38, 42, 48))
        d = ImageDraw.Draw(im)
        d.polygon([(200, 270), (280, 270), (250, 80), (230, 80)], fill=(70, 74, 80))
        for k in range(3):
            y = 90 + ((i * 18 + k * 60) % 180)
            d.rectangle([224 + k * 8, y, 236 + k * 8, y + 10], fill=(150, 156, 164))
        d.rectangle([0, 0, 480, 22], fill=(0, 0, 0))
        d.text((8, 5), "SYNTHETIC PLACEHOLDER - no recorded clip downloaded", fill=(255, 210, 80))
        d.text((8, 250), f"placeholder frame {i + 1}/{round(duration_s)}", fill=(220, 220, 220))
        frames.append(im)
    tmp = path.with_suffix(".tmp")
    frames[0].save(tmp, format="WEBP", save_all=True, append_images=frames[1:], duration=1000, loop=0, quality=60)
    tmp.replace(path)


def position(cam: Camera) -> tuple[float, int]:
    """(replay seconds into the clip, loop count). Frozen at the last frame when the camera is OFFLINE."""
    at = cam.last_frame_at if cam.status == "OFFLINE" and cam.last_frame_at else clock.now()
    elapsed = max(0.0, (at - cam.started_at).total_seconds())
    dur = clips()[cam.clip]["duration_s"]
    return elapsed % dur, int(elapsed // dur)


def frame_state(cam: Camera) -> tuple[str, float | None]:
    """Freshness of the last frame. An OFFLINE camera is never FRESH or DELAYED."""
    state, age = freshness.classify(cam.last_frame_at, clock.now())
    if cam.status == "OFFLINE" and state in ("FRESH", "DELAYED"):
        state = "STALE"
    return state, age


def view(cam: Camera) -> dict:
    pos, loop = position(cam)
    state, age = frame_state(cam)
    c = clips()[cam.clip]
    return {"id": cam.id, "code": cam.code, "name": cam.name, "road": cam.road, "lat": cam.lat, "lon": cam.lon,
            "heading": cam.heading, "status": cam.status, "source_type": cam.source_type, "clip": cam.clip,
            "clip_duration_s": c["duration_s"], "replay_s": round(pos, 2), "loop": loop,
            "last_frame_at": iso(cam.last_frame_at) if cam.last_frame_at else None,
            "frame_freshness": state, "frame_age_s": None if age is None else round(age),
            "detections_enabled": cam.detections, "label": LABEL, "simulated": True,
            "credit": f"\"{c['commons_file'].removesuffix('.webm')}\" by {c['author']}, {c['licence']}, via Wikimedia Commons"}


def leads(db: Session, code: str | None = None) -> list[dict]:
    """Camera leads with what a person did about them (from the append-only event log)."""
    q = select(Incident).where(Incident.source_type == SOURCE).order_by(Incident.id.desc())
    out = []
    for inc in db.scalars(q):
        p = inc.source_payload or {}
        if code and p.get("camera_code") != code:
            continue
        acts = db.scalars(select(IncidentEvent.event_type).where(
            IncidentEvent.incident_id == inc.id,
            IncidentEvent.event_type.in_(["CAMERA_LEAD_OPENED", "CAMERA_LEAD_DISMISSED"]))).all()
        out.append({"incident_id": inc.id, "camera_code": p.get("camera_code"), "event_id": p.get("event_id"),
                    "loop": p.get("loop"), "clip": p.get("clip"), "start_s": p.get("start_s"), "end_s": p.get("end_s"),
                    "confidence": p.get("confidence"), "label": p.get("label"), "note": p.get("note"),
                    "received_at": iso(inc.received_at), "workflow_state": inc.workflow_state,
                    "verification_status": inc.verification_status,
                    "action": "DISMISSED" if "CAMERA_LEAD_DISMISSED" in acts else "OPENED" if "CAMERA_LEAD_OPENED" in acts else None})
    return out


def tick(db: Session) -> int:
    """Advance every camera; post at most one lead per camera per cooldown. Returns leads posted."""
    from app.api.incidents import create  # late import: api imports services

    p, now, posted = policy("cameras"), clock.now(), 0
    for cam in db.scalars(select(Camera).where(Camera.source_type.in_(p["enabled_sources"]))):
        if cam.status != "OFFLINE":
            cam.last_frame_at = now - timedelta(seconds=p["degraded_lag_s"] if cam.status == "DEGRADED" else 0)
        if cam.status == "OFFLINE" or not cam.detections:
            continue
        if cam.last_lead_at and (now - cam.last_lead_at).total_seconds() < p["lead_cooldown_s"]:
            continue
        pos, loop = position(cam)
        for d in detections(cam.clip):
            if d["start_s"] <= pos <= d["end_s"] + p["detection_grace_s"]:
                body = CameraLead(timestamp=now, lat=cam.lat, lon=cam.lon, camera_code=cam.code, camera_name=cam.name,
                                  event_id=d["event_id"], loop=loop, clip=cam.clip, start_s=d["start_s"],
                                  end_s=d["end_s"], confidence=d["confidence"])
                cam.last_lead_at = now
                out = create(db, body.incident_fields(), SYSTEM, Response(), "sim_camera")
                posted += 0 if out["idempotent_replay"] else 1
                log.info("camera lead %s %s loop %d -> incident %s", cam.code, d["event_id"], loop, out["id"])
                break
    db.commit()
    return posted
