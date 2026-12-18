"""Seed synthetic demo data. Usage: python -m app.seed [--reset]"""
from __future__ import annotations

import json
import sys
from datetime import timedelta

from sqlalchemy import select

from app.auth.security import hash_password
from app.config import DATA_DIR, policy, settings
from app.db import Base, SessionLocal, engine, init_db
from app.models import Camera, Facility, Resource, User
from app.services.clock import clock
from app.services.sim_gps import LAG_S


def seed(reset: bool = False) -> dict:
    if reset:
        Base.metadata.drop_all(engine)
    init_db()
    now = clock.now()
    with SessionLocal() as db:
        if db.scalars(select(User)).first():
            return {"seeded": False, "reason": "already seeded (use --reset)"}
        res = json.loads((DATA_DIR / "seed_resources.json").read_text(encoding="utf-8"))["resources"]
        for r in res:
            fix = {"ok": now, "stale": now - timedelta(seconds=LAG_S), "none": None}[r["sim_gps"]]
            db.add(Resource(code=r["code"], name=r["name"], type=r["type"], agency=r["agency"],
                            capability_tags=r["capability_tags"], availability=r["availability"],
                            base_lat=r["lat"], base_lon=r["lon"],
                            last_lat=r["lat"] if fix else None, last_lon=r["lon"] if fix else None,
                            last_fix_at=fix, sim_gps=r["sim_gps"], is_synthetic=True))
        fac = json.loads((DATA_DIR / "seed_facilities.json").read_text(encoding="utf-8"))["facilities"]
        for f in fac:
            db.add(Facility(code=f["code"], name=f["name"], lat=f["lat"], lon=f["lon"],
                            capability_tags=f["capability_tags"], scheme_designated=f["scheme_designated"],
                            contact_ref=f"SIM-DESK-{f['code']}",
                            source="Seed sample: name from public listing; capability/scheme SYNTHETIC",
                            last_verified_at=None, is_synthetic=True))
        cams = json.loads((DATA_DIR / "cameras" / "cameras.json").read_text(encoding="utf-8"))["cameras"]
        for c in cams:
            db.add(Camera(code=c["code"], name=c["name"], road=c["road"], lat=c["lat"], lon=c["lon"], heading=c["heading"],
                          clip=c["clip"], detections=c["detections"], status="ONLINE", source_type="SIMULATED_CLIP",
                          started_at=now, last_frame_at=now, is_synthetic=True))
        db.flush()
        pw = hash_password(settings.demo_password)
        for u in policy("roles")["demo_users"]:
            db.add(User(username=u["username"], role=u["role"], display_name=u["display_name"], password_hash=pw))
        for r in db.scalars(select(Resource).where(Resource.type.like("%AMBULANCE"))):
            db.add(User(username=f"resp-{r.code.lower()}", role="responder", display_name=f"Crew {r.code} (demo)",
                        password_hash=pw, resource_id=r.id))
        for f in db.scalars(select(Facility)):
            db.add(User(username=f"hosp-{f.code.lower()}", role="hospital", display_name=f"Desk {f.code} (demo)",
                        password_hash=pw, facility_id=f.id))
        db.commit()
        return {"seeded": True, "resources": len(res), "facilities": len(fac), "cameras": len(cams)}


if __name__ == "__main__":
    print(seed(reset="--reset" in sys.argv))
