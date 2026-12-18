"""P7: SOS v2 follow-up and media (R13, R14)."""
from __future__ import annotations

import io
import uuid

import pytest
from PIL import Image

from app.config import settings
from tests.conftest import auth

@pytest.fixture(autouse=True)
def media_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_dir", tmp_path)
    monkeypatch.setattr(settings, "upload_rate_limit_per_min", 1000)
    return tmp_path

def sos(client, key=None):
    key = key or f"sos-{uuid.uuid4()}"
    r = client.post("/api/public/sos", json={"idempotency_key": key, "lat": 20.36, "lon": 85.885, "reported_injured_count": 1})
    assert r.status_code in (200, 201)
    return key, r.json()

def jpeg_with_gps(w=800, h=600) -> bytes:
    img = Image.new("RGB", (w, h), (200, 30, 30))
    exif = Image.Exif()
    exif[0x8825] = {1: "N", 2: (20.0, 21.0, 36.0), 3: "E", 4: (85.0, 53.0, 6.0)}  # GPSInfo
    exif[0x010F] = "SecretPhoneMaker"
    out = io.BytesIO()
    img.save(out, "JPEG", exif=exif)
    return out.getvalue()

def upload(client, key, kind, data):
    return client.post(f"/api/public/sos/{key}/media?kind={kind}", content=data,
                       headers={"Content-Type": "application/octet-stream"})

def test_idempotent_retry_creates_one_case(client):
    key, a = sos(client)
    _, b = sos(client, key)
    assert a["id"] == b["id"] and b["idempotent_replay"]

def test_exif_gps_removed_from_stored_image(client, media_dir):
    key, _ = sos(client)
    raw = jpeg_with_gps()
    assert b"SecretPhoneMaker" in raw and Image.open(io.BytesIO(raw)).getexif().get(0x8825)
    assert upload(client, key, "photo", raw).status_code == 201
    stored = next(media_dir.iterdir()).read_bytes()
    img = Image.open(io.BytesIO(stored))
    assert not img.getexif() and b"SecretPhoneMaker" not in stored and b"Exif" not in stored[:200]

def test_bad_type_and_oversize_rejected(client):
    key, _ = sos(client)
    assert upload(client, key, "photo", b"<html>not an image</html>" * 10).status_code == 415
    assert upload(client, key, "voice", b"MZ\x90\x00 executable").status_code == 415
    assert upload(client, key, "photo", b"\xff\xd8\xff" + b"0" * 3_100_000).status_code == 413
    assert upload(client, key, "photo", jpeg_with_gps(20, 20)).status_code == 400  # below minimum size

def test_photo_count_and_case_caps(client):
    key, _ = sos(client)
    for _ in range(3):
        assert upload(client, key, "photo", jpeg_with_gps()).status_code == 201
    assert upload(client, key, "photo", jpeg_with_gps()).status_code == 409

def test_voice_accepted_and_transcript_typed_by_staff(client, op):
    key, rep = sos(client)
    voice = b"\x1a\x45\xdf\xa3" + b"\x00" * 2000
    assert upload(client, key, "voice", voice).status_code == 201
    m = client.get(f"/api/incidents/{rep['id']}/media", headers=op).json()[0]
    assert m["kind"] == "voice" and m["transcript"] is None and "filename" not in m  # no automatic transcript
    r = client.post(f"/api/media/{m['id']}/transcript", json={"text": "Caller says two hurt"}, headers=op)
    assert r.json()["transcript_by"] == "operator1"

def test_unauthorised_roles_get_403(client, op):
    key, rep = sos(client)
    upload(client, key, "photo", jpeg_with_gps())
    mid = client.get(f"/api/incidents/{rep['id']}/media", headers=op).json()[0]["id"]
    for who in ("responder1", "hospital1"):
        h = auth(client, who)
        assert client.get(f"/api/media/{mid}", headers=h).status_code == 403
        assert client.get(f"/api/incidents/{rep['id']}/media", headers=h).status_code == 403
    assert client.get(f"/api/media/{mid}").status_code == 401
    r = client.get(f"/api/media/{mid}", headers=op)
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert client.delete(f"/api/admin/media/{mid}", headers=op).status_code == 403
    assert client.delete(f"/api/admin/media/{mid}", headers=auth(client, "admin1")).status_code == 204

def test_status_shows_steps_and_no_position(client):
    key, rep = sos(client)
    s = client.get(f"/api/public/sos/{key}/status").json()
    assert [x["label"] for x in s["steps"]] == ["Received", "Verified", "Unit assigned", "On the way"]
    assert "lat" not in str(s) and client.get("/api/public/sos/sos-unknown/status").status_code == 404
    assert client.post(f"/api/public/sos/{key}/details", json={"reported_injured_count": 3}).json() == {"ok": True}

def test_retention_purges_old_media(client, media_dir, monkeypatch):

    from app.db import SessionLocal
    from app.services import media
    from app.services.clock import clock
    key, _ = sos(client)
    upload(client, key, "photo", jpeg_with_gps())
    clock.advance((settings.media_retention_days + 1) * 86400)
    with SessionLocal() as db:
        assert media.purge(db) == 1
    assert not list(media_dir.iterdir())

def test_upload_rate_limited(client, monkeypatch):
    from app.auth import deps
    monkeypatch.setattr(settings, "upload_rate_limit_per_min", 2)
    deps.upload_rate_limit.hits.clear()
    key, _ = sos(client)
    codes = [upload(client, key, "photo", b"x").status_code for _ in range(3)]
    assert codes[-1] == 429
