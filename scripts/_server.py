"""A throwaway API server on its own port and database, for the load and failure tests. Never touches the real database."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import psutil

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "demo1234"


class Server:
    def __init__(self, port: int, folder: Path | None = None, units: int = 0, **env: str) -> None:
        self.dir = folder or Path(tempfile.mkdtemp(prefix="roadresq-check-"))
        self.db, self.url, self.log = self.dir / "check.db", f"http://127.0.0.1:{port}", self.dir / "server.log"
        self.port, self.proc = port, None
        self.env = {**os.environ, "DATABASE_URL": f"sqlite:///{self.db.as_posix()}", "MEDIA_DIR": str(self.dir / "uploads"),
                    "START_WORKERS": "true", "DEMO_MODE": "true", "DEMO_PASSWORD": PASSWORD, "ALERT_CHANNEL": "simulated",
                    "SOS_RATE_LIMIT_PER_MIN": "100000", "WEATHER_MODE": "recorded", **env}
        if not self.db.exists():
            code = ("import random; from app.seed import seed; from app.db import SessionLocal; from app.models import Resource, User\n"
                    "from app.auth.security import hash_password; from app.services.clock import clock\n"
                    "seed(); rng = random.Random(1); pw = hash_password('" + PASSWORD + "')\n"
                    f"with SessionLocal() as db:\n    for i in range({units}):\n"
                    "        lat, lon = 20.25 + rng.random() * .22, 85.80 + rng.random() * .1\n"
                    "        r = Resource(code=f'LOAD-{i:03}', name=f'Load test unit {i}', type='108_AMBULANCE', agency='test',\n"
                    "                     capability_tags=['ALS', 'TRAUMA_KIT'], base_lat=lat, base_lon=lon, last_lat=lat, last_lon=lon,\n"
                    "                     last_fix_at=clock.now(), availability='AVAILABLE', sim_gps='ok')\n"
                    "        db.add(r); db.flush()\n"
                    "        db.add(User(username=f'resp-load-{i:03}', password_hash=pw, role='responder', display_name=r.name, resource_id=r.id))\n"
                    "    db.commit()\n")
            subprocess.run([sys.executable, "-c", code], cwd=ROOT / "backend", env=self.env, check=True)

    def start(self, **env: str) -> Server:
        with self.log.open("a", encoding="utf-8") as log:
            self.proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(self.port),
                                          "--log-level", "warning", "--no-access-log"], cwd=ROOT / "backend",
                                         env={**self.env, **env}, stdout=log, stderr=log)
        for _ in range(120):
            if self.proc.poll() is not None:
                break
            try:
                if httpx.get(f"{self.url}/api/health", timeout=2).status_code == 200:
                    return self
            except httpx.HTTPError:
                time.sleep(0.25)
        raise RuntimeError(f"server did not start; see {self.log}")

    def process(self) -> psutil.Process:
        """The process that does the work: on Windows the venv python.exe only starts another one."""
        p = psutil.Process(self.proc.pid)
        return max([p, *p.children(recursive=True)], key=lambda x: x.memory_info().rss)

    def kill(self) -> None:
        """Hard stop, like a power cut for this process: no shutdown code runs."""
        if self.proc and self.proc.poll() is None:
            for p in psutil.Process(self.proc.pid).children(recursive=True):
                p.kill()
            self.proc.kill()
            self.proc.wait()
