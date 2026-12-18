"""Gate check: time from POST /api/incidents to the matching SSE incident.updated event."""
from __future__ import annotations

import json
import sys
import threading
import time
import uuid

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"


def main() -> int:
    tok = httpx.post(f"{BASE}/api/auth/login", json={"username": "operator1", "password": "demo1234"}).json()["token"]
    got: dict = {}
    seen: dict[int, float] = {}  # incident id -> first event time (may arrive before POST returns)
    ready = threading.Event()

    def listen() -> None:
        with httpx.stream("GET", f"{BASE}/api/stream", headers={"Authorization": f"Bearer {tok}"}, timeout=10) as r:
            for line in r.iter_lines():
                ready.set()
                if line.startswith("data: "):
                    msg = json.loads(line[6:])
                    if msg["topic"] == "incident.updated":
                        seen.setdefault(msg["data"]["id"], time.perf_counter())

    threading.Thread(target=listen, daemon=True).start()
    ready.wait(5)
    client = httpx.Client()  # built before t0: a one-off httpx.post spends ~400 ms creating an SSL context
    got["t0"] = time.perf_counter()
    r = client.post(f"{BASE}/api/incidents", headers={"Authorization": f"Bearer {tok}"}, json={"idempotency_key": uuid.uuid4().hex, "lat": 20.30, "lon": 85.82,
                                                  "location_text": "SSE check", "reported_injured_count": 1})
    got["id"] = r.json()["id"]
    for _ in range(50):
        if got["id"] in seen:
            got["dt"] = seen[got["id"]] - got["t0"]
            break
        time.sleep(0.05)
    dt = got.get("dt")
    print(f"incident {got['id']}: SSE event after {dt * 1000:.0f} ms" if dt else "NO SSE EVENT within 2.5 s")
    return 0 if dt is not None and dt < 1.0 else 1


if __name__ == "__main__":
    sys.exit(main())
