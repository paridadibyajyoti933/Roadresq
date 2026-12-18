"""One-command SIMULATED demo: fresh demo database, API, web app, then scenarios with moving ambulances.

Uses demo.db, never the normal database. Servers keep running afterwards unless --exit is given.
"""
from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.config import settings  # noqa: E402  (reads .env)
from simulator.scenario_runner.runner import Runner, ScenarioError  # noqa: E402

API, WEB = "http://127.0.0.1:8000", "http://localhost:5173"
LOG = ROOT / "demo.log"
VITE = ROOT / "frontend" / "node_modules" / "vite" / "bin" / "vite.js"


def wait_up(url: str, proc: subprocess.Popen) -> None:
    for _ in range(120):
        if proc.poll() is not None:
            break
        try:
            if httpx.get(url, timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    sys.exit(f"{url} did not start; see {LOG}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("scenarios", nargs="*", default=["1", "2", "5", "8"])
    ap.add_argument("--speed", type=float, default=60, help="how many times faster than the ETA units move")
    ap.add_argument("--pause", type=float, default=1, help="seconds after each caption")
    ap.add_argument("--delay", type=float, default=15, help="seconds to open the browser before the story starts")
    ap.add_argument("--exit", action="store_true", help="stop the servers at the end")
    a = ap.parse_args()

    node = shutil.which("node")
    if not node or not VITE.exists():
        sys.exit("Web app not installed: run scripts/setup first")
    for host, port in (("127.0.0.1", 8000), ("localhost", 5173)):
        try:
            socket.create_connection((host, port), timeout=1).close()
        except OSError:
            continue
        sys.exit(f"Port {port} is in use: stop the other server first")

    env = {**os.environ, "DATABASE_URL": f"sqlite:///{(ROOT / 'demo.db').as_posix()}", "START_WORKERS": "true"}
    subprocess.run([sys.executable, "-m", "app.seed", "--reset"], cwd=ROOT / "backend", env=env, check=True)
    procs = []
    log = LOG.open("w", encoding="utf-8")
    try:
        procs.append(subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port",
                                       "8000", "--log-level", "warning", "--no-access-log"], cwd=ROOT / "backend", env=env,
                                      stdout=log, stderr=log))
        wait_up(f"{API}/api/health", procs[0])  # before the web app: an open tab reconnects at once
        # the port check above already ensures no other dev server; a force-killed Vite leaves a lock whose PID may be reused
        procs.append(subprocess.Popen([node, str(VITE), "--strictPort", "--bypass-lock"], cwd=ROOT / "frontend", stdout=log,
                                      stderr=log))
        wait_up(WEB, procs[1])
        print(f"\nSIMULATED DEMO / SYNTHETIC DATA. Nothing real is dispatched.\nOpen {WEB} and sign in as operator1. "
              f"The story starts in {a.delay:g} s. Units move at {a.speed:g}x playback speed.", flush=True)
        time.sleep(a.delay)
        with httpx.Client(base_url=API, timeout=30) as client:
            runner = Runner(client, settings.demo_password, a.speed, a.pause)
            for n in a.scenarios:
                runner.play(n)
        print("\nDemo finished: every scenario ended as expected.", flush=True)
        if not a.exit:
            print("Servers are still running. Press Ctrl+C to stop.", flush=True)
            procs[0].wait()
    except ScenarioError as e:
        print(f"DEMO FAILED: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            p.terminate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
