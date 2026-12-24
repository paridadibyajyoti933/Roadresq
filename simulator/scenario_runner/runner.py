"""Play scripted scenarios (data/scenarios/*.json) through the real HTTP API, as SIMULATED actors.

Usage: python simulator/scenario_runner/runner.py 1 5 [--speed 1] [--pause 1]   (the API must be running)

A step may hold: say, include (another file), set (variables), as (username), call ("METHOD /path"), body,
status (expected HTTP status, default any 2xx), expect ({path: value or {"contains": [...]}}), save ({name: path}),
wait (repeat a GET until expect holds, up to N seconds), hold (seconds), drive (unit code) with to ([lat, lon]).
{run} is unique per scenario, {now} is the time of the current step.
A path is dotted: "candidates.0.resource.code"; "code=F-SCB.id" picks the list item whose code is F-SCB.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

SCENARIOS = Path(__file__).resolve().parents[2] / "data" / "scenarios"
TICK_S = 1.0  # one simulated GPS fix per second while a unit drives


class ScenarioError(Exception):
    pass


def pick(data: Any, path: str) -> Any:
    for part in path.split("."):
        if isinstance(data, list):
            key, eq, value = part.partition("=")
            data = next((x for x in data if str(x.get(key)) == value), None) if eq else data[int(part)]
        else:
            data = data[part]
    return data


def holds(actual: Any, want: Any) -> bool:
    if isinstance(want, dict) and "contains" in want:
        text = json.dumps(actual, ensure_ascii=False)
        return all(w in text for w in want["contains"])
    return actual == want


def along(line: list[list[float]], times: list[float], t: float) -> list[float]:
    """Point of a [lat, lon] line after t seconds, given the driving time to each of its points."""
    for a, b, ta, tb in zip(line, line[1:], times, times[1:]):
        if ta <= t < tb:
            return [a[0] + (b[0] - a[0]) * (t - ta) / (tb - ta), a[1] + (b[1] - a[1]) * (t - ta) / (tb - ta)]
    return line[-1]


class Runner:
    def __init__(self, client: httpx.Client, password: str, speed: float = 1, pause: float = 0,
                 sleep: Callable[[float], None] = time.sleep, now: Callable[[], float] = time.monotonic) -> None:
        self.client, self.password, self.speed, self.pause, self.sleep = client, password, speed, pause, sleep
        self.now = now
        self.tokens: dict[str, str] = {}
        self.vars: dict[str, Any] = {}

    def play(self, number: str) -> None:
        path = next(SCENARIOS.glob(f"{int(number):02d}_*.json"), None)
        if not path:
            raise ScenarioError(f"No scenario {number} in {SCENARIOS}")
        doc = json.loads(path.read_text(encoding="utf-8"))
        self.vars = {"run": uuid.uuid4().hex, **doc["vars"]}
        print(f"\n== Scenario {number}: {doc['title']} (SIMULATED)", flush=True)
        self.steps(doc["steps"])

    def steps(self, steps: list[dict]) -> None:
        for step in steps:
            try:
                self.step(step)
            except (KeyError, IndexError, TypeError, httpx.HTTPError) as e:
                raise ScenarioError(f"{type(e).__name__}: {e} in step {json.dumps(step)}") from e

    def fill(self, v: Any) -> Any:
        if isinstance(v, dict):
            return {k: self.fill(x) for k, x in v.items()}
        if isinstance(v, list):
            return [self.fill(x) for x in v]
        if not isinstance(v, str):
            return v
        if whole := re.fullmatch(r"\{(\w+)\}", v):
            return self.vars[whole[1]]  # keeps numbers as numbers
        return re.sub(r"\{(\w+)\}", lambda m: str(self.vars[m[1]]), v)

    def step(self, raw: dict) -> None:
        if "include" in raw:
            return self.steps(json.loads((SCENARIOS / f"{raw['include']}.json").read_text(encoding="utf-8")))
        self.vars["now"] = datetime.now(timezone.utc).isoformat()
        s = {k: v if k == "expect" else self.fill(v) for k, v in raw.items()}
        if "say" in s:
            print(f"  {s['say']}", flush=True)
            self.sleep(self.pause)
        self.vars.update(s.get("set", {}))
        self.sleep(s.get("hold", 0))
        if "drive" in s:
            self.drive(s["drive"], s["to"])
        if "call" not in s:
            return
        waited = 0.0
        while True:
            code, data = self.call(s.get("as"), s["call"], s.get("body"))
            if code != s["status"] if "status" in s else code >= 300:
                raise ScenarioError(f"{s['call']} gave {code}: {json.dumps(data)}")
            bad = {p: pick(data, self.fill(p)) for p, w in raw.get("expect", {}).items()
                   if not holds(pick(data, self.fill(p)), self.fill(w))}
            if not bad:
                break
            if waited >= s.get("wait", 0):
                raise ScenarioError(f"{s['call']}: expected {raw['expect']}, got {json.dumps(bad)[:1500]}")
            self.sleep(0.5)
            waited += 0.5
        self.vars.update({k: pick(data, p) for k, p in s.get("save", {}).items()})

    def call(self, user: str | None, call: str, body: Any = None) -> tuple[int, Any]:
        method, path = call.split(" ", 1)
        headers = {"Authorization": f"Bearer {self.token(user.lower())}"} if user else {}
        r = self.client.request(method, f"/api{path}", json=body, headers=headers)
        return r.status_code, r.json()

    def token(self, user: str) -> str:
        if user not in self.tokens:
            r = self.client.request("POST", "/api/auth/login", json={"username": user, "password": self.password})
            if r.status_code != 200:
                raise ScenarioError(f"Login as {user} failed: {r.text}")
            self.tokens[user] = r.json()["token"]
        return self.tokens[user]

    def playback(self, speed: float) -> None:
        """Tell the app, which shows a fast-forward badge unless the speed is 1."""
        code, data = self.call("admin1", "PATCH /admin/playback", {"speed": speed})
        if code != 200:
            raise ScenarioError(f"Playback speed refused: {json.dumps(data)}")

    def drive(self, unit: str, to: list[float]) -> None:
        """Move a unit along the computed road route at the speed of each road, so that it arrives after its ETA
        (divided by `speed`; 1 = real time). The gap between a point and the mapped road takes no time, as in the ETA."""
        crew = f"resp-{unit}"
        r = pick(self.call(crew, "GET /resources")[1], f"code={unit}")
        here = [r["last_lat"], r["last_lon"]]
        code, route = self.call(crew, "POST /routes/compute", {"from_lat": here[0], "from_lon": here[1],
                                                               "to_lat": to[0], "to_lon": to[1]})
        if code != 200:
            raise ScenarioError(f"No route for {unit}: {json.dumps(route)}")
        line = [here, *([lat, lon] for lon, lat in route["geometry"]), to]
        times = [0.0, *route["times_s"], route["eta_s"]]
        fixes = max(2, round(route["eta_s"] / self.speed / TICK_S))
        mode = "in real time" if self.speed == 1 else f"in {self.speed:g}x fast-forward"
        print(f"  {unit} drives {route['distance_m'] / 1000:.1f} km, ETA {route['eta_s'] / 60:.1f} min, {mode}", flush=True)
        start = self.now()
        for k in range(1, fixes + 1):
            lat, lon = along(line, times, route["eta_s"] * k / fixes)
            code, data = self.call(crew, f"PATCH /resources/{r['id']}/location", {"lat": lat, "lon": lon})
            if code != 200:
                raise ScenarioError(f"GPS fix for {unit} refused: {json.dumps(data)}")
            self.sleep(max(0.0, start + k * TICK_S - self.now()))  # by the clock, so API time does not add up


def main() -> int:
    ap = argparse.ArgumentParser(description="Play SIMULATED scenarios through the RoadResQ API")
    ap.add_argument("scenarios", nargs="+", help="scenario numbers, e.g. 1 2 5 8")
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--speed", type=float, default=1, help="1 = real time (default); up to 60 = fast-forward, shown as a badge in the app")
    ap.add_argument("--pause", type=float, default=1, help="seconds after each caption")
    a = ap.parse_args()
    with httpx.Client(base_url=a.url, timeout=30) as client:
        runner = Runner(client, os.environ.get("DEMO_PASSWORD", "demo1234"), a.speed, a.pause)
        try:
            runner.playback(a.speed)
            for n in a.scenarios:
                runner.play(n)
        except ScenarioError as e:
            print(f"FAILED: {e}", file=sys.stderr)
            return 1
        finally:
            runner.playback(1)
    print("\nAll scenarios finished as expected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
