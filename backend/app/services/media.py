"""Citizen media (R13, R14): never trusted, never analysed by software.

Photos: signature check, size and dimension limits, decoded and re-encoded as a plain JPEG, which drops
EXIF (GPS, device) and any other metadata. Voice: signature and size check only; there is no audio
encoder in this project, so a voice note is stored as received under a server-made name.
"""
from __future__ import annotations

import io
import secrets
from datetime import timedelta

from PIL import Image, ImageOps
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.errors import ApiError, bad_request, conflict
from app.models import Incident, Media
from app.services.clock import clock
from app.services.events import Actor, record

MAX_PHOTOS, MAX_VOICE = 3, 1
PHOTO_MAX_BYTES, VOICE_MAX_BYTES, CASE_MAX_BYTES = 3_000_000, 1_000_000, 6_000_000
MIN_DIM, MAX_DIM, STORED_MAX_DIM = 64, 6000, 1600
Image.MAX_IMAGE_PIXELS = MAX_DIM * MAX_DIM  # decompression-bomb guard


def _photo_type(b: bytes) -> bool:
    return b[:3] == b"\xff\xd8\xff" or b[:8] == b"\x89PNG\r\n\x1a\n" or (b[:4] == b"RIFF" and b[8:12] == b"WEBP")


def _voice_mime(b: bytes) -> str | None:
    if b[:4] == b"\x1a\x45\xdf\xa3":
        return "audio/webm"
    if b[:4] == b"OggS":
        return "audio/ogg"
    if b[4:8] == b"ftyp":
        return "audio/mp4"
    return None


def reencode_photo(data: bytes) -> tuple[bytes, int, int]:
    if len(data) > PHOTO_MAX_BYTES:
        raise ApiError(413, "too_large", f"Photo over {PHOTO_MAX_BYTES // 1_000_000} MB")
    if not _photo_type(data):
        raise ApiError(415, "unsupported_type", "Photos must be JPEG, PNG or WebP")
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as e:  # noqa: BLE001: any decode failure is a bad upload
        raise bad_request("The photo could not be read") from e
    if min(img.size) < MIN_DIM or max(img.size) > MAX_DIM:
        raise bad_request(f"Photo must be between {MIN_DIM} and {MAX_DIM} pixels per side")
    img = ImageOps.exif_transpose(img).convert("RGB")  # keep the visible orientation, then drop EXIF
    img.thumbnail((STORED_MAX_DIM, STORED_MAX_DIM))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=82)  # no exif= argument: nothing is copied over
    return out.getvalue(), img.width, img.height


def add(db: Session, inc: Incident, kind: str, data: bytes, actor: Actor) -> Media:
    if inc.workflow_state in ("CLOSED", "CANCELLED", "REJECTED"):
        raise conflict("This report is closed")
    count, total = db.execute(select(func.count(Media.id), func.coalesce(func.sum(Media.size), 0))
                              .where(Media.incident_id == inc.id, Media.kind == kind)).one()
    case_total = db.scalar(select(func.coalesce(func.sum(Media.size), 0)).where(Media.incident_id == inc.id))
    if count >= (MAX_PHOTOS if kind == "photo" else MAX_VOICE):
        raise conflict(f"At most {MAX_PHOTOS} photos and {MAX_VOICE} voice note per report")
    if kind == "photo":
        body, w, h = reencode_photo(data)
        mime, ext = "image/jpeg", "jpg"
    else:
        if len(data) > VOICE_MAX_BYTES:
            raise ApiError(413, "too_large", "Voice note over 1 MB (about 30 s)")
        mime = _voice_mime(data)
        if not mime:
            raise ApiError(415, "unsupported_type", "Voice notes must be WebM, Ogg or MP4 audio")
        body, w, h, ext = data, None, None, mime.split("/")[1]
    if case_total + len(body) > CASE_MAX_BYTES:
        raise ApiError(413, "too_large", "Upload limit for this report reached")
    settings.media_dir.mkdir(parents=True, exist_ok=True)
    name = f"{secrets.token_hex(16)}.{ext}"
    (settings.media_dir / name).write_bytes(body)
    m = Media(incident_id=inc.id, kind=kind, mime=mime, size=len(body), width=w, height=h, filename=name,
              created_at=clock.now())
    db.add(m)
    db.flush()
    record(db, inc, "MEDIA_ADDED", actor, new=kind, data={"media_id": m.id, "bytes": len(body)})
    return m


def delete(db: Session, m: Media) -> None:
    (settings.media_dir / m.filename).unlink(missing_ok=True)
    db.delete(m)


def purge(db: Session) -> int:
    """Retention: remove media older than MEDIA_RETENTION_DAYS."""
    old = list(db.scalars(select(Media).where(
        Media.created_at < clock.now() - timedelta(days=settings.media_retention_days))))
    for m in old:
        delete(db, m)
    db.commit()
    return len(old)
