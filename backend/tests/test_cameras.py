"""P10a: SIMULATED camera feeds and leads (R15, R16)."""
from __future__ import annotations

import io
import re
import subprocess
from pathlib import Path

from PIL import Image
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Camera, Incident, IncidentEvent
from app.services import cameras
from app.services.clock import clock
from tests.conftest import auth

ROOT = Path(__file__).resolve().parents[2]


def _tick() -> int:
    with SessionLocal() as db:
        return cameras.tick(db)


def _cam(client, op, code):
    return next(c for c in client.get("/api/cameras", headers=op).json() if c["code"] == code)


def test_crew_and_hospital_get_403(client, op):
    cam = _cam(client, op, "DEMO-CAM-01")
    for user in ("resp-nhai-amb-01", "hosp-f-aiims"):
        h = auth(client, user)
        for path in ("/api/cameras", f"/api/cameras/{cam['id']}", f"/api/cameras/{cam['id']}/clip", "/api/admin/cameras"):
            assert client.get(path, headers=h).status_code == 403, (user, path)
        assert client.post("/api/incidents/1/lead", headers=h, json={"action": "OPEN"}).status_code == 403
    assert client.get("/api/admin/cameras", headers=auth(client, "admin1")).status_code == 200


def test_feed_is_labelled_replay_never_live(client, op):
    for c in client.get("/api/cameras", headers=op).json():
        assert c["label"] == "SIMULATED FEED, recorded clip" and c["simulated"] and c["source_type"] == "SIMULATED_CLIP"
    clock.advance(40)  # past the end of the 31 s interchange clip: replay wraps, loop counts up
    c = _cam(client, op, "DEMO-CAM-01")
    assert c["loop"] == 1 and 8 <= c["replay_s"] <= 9


def test_detection_creates_one_unverified_lead_without_priority(client, op):
    clock.advance(13)  # inside the interchange detection (12-18 s); the lakeshore one starts at 20 s
    assert _tick() == 1
    assert _tick() == 0  # cooldown
    with SessionLocal() as db:  # replay of the same loop after a restart: idempotency key holds
        db.execute(Camera.__table__.update().values(last_lead_at=None))
        db.commit()
    assert _tick() == 0
    with SessionLocal() as db:
        leads = db.scalars(select(Incident).where(Incident.source_type == "CAMERA_SIMULATED")).all()
        assert len(leads) == 1
        inc = leads[0]
        assert inc.verification_status == "UNVERIFIED" and inc.priority is None
        assert inc.reported_injured_count in (0, None)
        p = inc.source_payload
        assert (p["camera_code"], p["clip"], p["start_s"], p["end_s"]) == ("DEMO-CAM-01", "interchange", 12.0, 18.0)
        assert p["note"] == "pre-computed, not live inference" and inc.idempotency_key == "CAMERA_SIMULATED:DEMO-CAM-01:ix-1:0"


def test_dismiss_needs_reason_and_is_logged(client, op):
    clock.advance(13)
    _tick()
    cam = _cam(client, op, "DEMO-CAM-01")
    lead = client.get(f"/api/cameras/{cam['id']}", headers=op).json()["leads"][0]
    url = f"/api/incidents/{lead['incident_id']}/lead"
    assert client.post(url, headers=op, json={"action": "DISMISS"}).status_code == 400
    assert client.post(url, headers=op, json={"action": "OPEN"}).status_code == 200
    r = client.post(url, headers=op, json={"action": "DISMISS", "reason": "clip shows normal traffic"})
    assert r.status_code == 200 and r.json()["workflow_state"] == "REJECTED"
    with SessionLocal() as db:
        types = db.scalars(select(IncidentEvent.event_type).where(IncidentEvent.incident_id == lead["incident_id"])).all()
    assert "CAMERA_LEAD_OPENED" in types and "CAMERA_LEAD_DISMISSED" in types
    counts = client.get("/api/admin/cameras", headers=auth(client, "admin1")).json()["counts"]
    assert counts["leads"] == 1 and counts["dismissed"] == 1 and counts["false_alarms"] == 1


def test_offline_camera_never_fresh_and_posts_nothing(client, op):
    admin = auth(client, "admin1")
    cam = _cam(client, op, "DEMO-CAM-01")
    r = client.patch(f"/api/cameras/{cam['id']}", headers=admin, json={"status": "OFFLINE", "reason": "demo: cable cut"})
    assert r.json()["frame_freshness"] == "STALE"
    clock.advance(13)
    assert _tick() == 0
    c = _cam(client, op, "DEMO-CAM-01")
    assert c["frame_freshness"] != "FRESH" and c["replay_s"] == 0 and c["frame_age_s"] == 13
    client.patch(f"/api/cameras/{cam['id']}", headers=admin, json={"status": "DEGRADED", "reason": "demo: slow link"})
    _tick()
    assert _cam(client, op, "DEMO-CAM-01")["frame_freshness"] == "DELAYED"


def test_placeholder_works_without_downloads(client, op, tmp_path, monkeypatch):
    monkeypatch.setattr(cameras, "CLIP_DIR", tmp_path)
    cam = _cam(client, op, "DEMO-CAM-01")
    r = client.get(f"/api/cameras/{cam['id']}/clip", headers=op)
    assert r.status_code == 200 and r.headers["content-type"] == "image/webp" and r.headers["x-placeholder"] == "true"
    im = Image.open(io.BytesIO(r.content))
    assert im.format == "WEBP" and im.n_frames == 31


def test_no_stream_credentials_in_repo():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    pat = re.compile(r"rtsp://|rtmp://|\b[a-z]+://[^/\s:@\"']+:[^/\s@\"']+@", re.I)
    hits = []
    for f in files:
        p = ROOT / f
        if p.suffix in {".png", ".jpg", ".gz", ".webp", ".ico", ".woff2", ".ttf"} or not p.is_file() or p.name == Path(__file__).name:
            continue
        hits += [f for line in p.read_text(encoding="utf-8", errors="ignore").splitlines() if pat.search(line)]
    assert hits == []
