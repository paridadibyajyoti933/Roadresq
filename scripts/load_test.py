"""Load and soak test against a throwaway server (own port and database).

  python scripts/load_test.py                             # 3 min at 100 and 250 incidents/h, then 5 min at 500; a case takes 2 to 3 min
  python scripts/load_test.py --name soak --steps 60 --last-min 240 --sample-s 30

50 signed-in users: 20 operators, 20 crews, 8 hospital desks, 2 admins. Each keeps the live stream open and reloads the same
endpoints as the web app after each live message. Each incident is worked from report to closure by those users, with short
pauses instead of real waiting times. The first minute of each step is not counted. The virtual users run in 4 processes on the
same machine: one process alone was busier than the API and made it look slower.
Writes results/<name>_summary.json, results/<name>_endpoints.csv and results/<name>_samples.csv (CPU and memory).
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import platform
import random
import re
import sys
import time
import uuid
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

import httpx
import psutil

from _server import PASSWORD, ROOT, Server
from backup import problems, backup

UNITS, OPERATORS, CREWS, HOSPITALS, ADMINS = 60, 20, 20, 8, 2
PAUSE_S = (1.0, 5.0)   # between two steps of a case
DRIVE_S = 30           # shortened drive; the crew phone sends its position every 10 s, as in PhoneGps.tsx
TERMINAL = {"CLOSED", "CANCELLED", "REJECTED"}


def pct(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))]


class Load:
    def __init__(self, url: str, seed: int) -> None:
        # One client per user with 6 connections, as a browser has. One big shared pool made the generator the bottleneck.
        # Idle connections end after 2 s, before the server closes them at 5 s: a browser hides that race, httpx reports it.
        ssl = httpx.create_ssl_context()
        self.http = defaultdict(lambda: httpx.AsyncClient(base_url=f"{url}/api", timeout=60, verify=ssl,
                                                          limits=httpx.Limits(max_connections=6, keepalive_expiry=2)))
        self.rng = random.Random(seed)
        self.calls: list[tuple[float, str, float]] = []  # wall-clock time of the answer, endpoint, ms
        self.errors: dict[str, int] = defaultdict(int)
        self.sse: list[tuple[float, float]] = []
        self.started = self.closed = self.failed = 0
        self.tokens: dict[str, str] = {}
        self.background: set[asyncio.Task] = set()
        self.busy: set[tuple[str, str]] = set()
        self.again: set[tuple[str, str]] = set()

    async def call(self, user: str | None, method: str, path: str, body=None, ok=(200, 201), parse=True):
        name = f"{method} /api{re.sub(r'/[0-9]+', '/{id}', path.split('?')[0])}"
        t = time.perf_counter()
        try:
            r = await self.http[user].request(method, path, json=body, headers={"Authorization": f"Bearer {self.tokens[user]}"} if user else {})
        except httpx.HTTPError as e:
            self.errors[f"{name} {type(e).__name__}"] += 1
            raise
        self.calls.append((time.time(), name, (time.perf_counter() - t) * 1000))
        if r.status_code not in ok:
            self.errors[f"{name} {r.status_code}"] += 1
            raise RuntimeError(f"{name} {r.status_code} {r.text[:200]}")
        return r.json() if parse else None

    def soon(self, user: str, path: str) -> None:
        """coalesce() of the web app: at most one reload of a list in flight, and one more if messages came meanwhile."""
        if (user, path) in self.busy:
            self.again.add((user, path))
            return
        self.busy.add((user, path))

        async def reload() -> None:
            try:
                while True:
                    await asyncio.sleep(0.2)
                    self.again.discard((user, path))
                    await self.call(user, "GET", path, parse=False)
                    if (user, path) not in self.again:
                        return
            finally:
                self.busy.discard((user, path))
        self.spawn(reload())

    def spawn(self, coro) -> None:
        t = asyncio.create_task(self.quiet(coro))
        self.background.add(t)
        t.add_done_callback(self.background.discard)

    async def quiet(self, coro) -> None:
        try:
            await coro
        except (httpx.HTTPError, RuntimeError):
            pass  # already counted

    async def login(self, user: str) -> None:
        self.tokens[user] = (await self.call(None, "POST", "/auth/login", {"username": user, "password": PASSWORD}))["token"]

    async def viewer(self, user: str, role: str) -> None:
        """One open browser tab: the live stream plus the reloads of Dashboard, Responder or Hospital."""
        page = {"operator": ["/incidents?active=true", "/resources", "/escalations"], "crew": ["/assignments"],
                "hospital": ["/referrals"], "admin": ["/admin/overview"]}[role]
        for p in page:
            self.spawn(self.call(user, "GET", p, parse=False))
        while True:
            try:
                ticket = (await self.call(user, "POST", "/stream/ticket"))["ticket"]
                async with self.http[user].stream("GET", f"/stream?ticket={ticket}", timeout=60) as r:
                    async for line in r.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        m = json.loads(line[6:])
                        sent = datetime.fromisoformat(m["published_at"].replace("Z", "+00:00"))
                        self.sse.append((time.time(), (datetime.now(timezone.utc) - sent).total_seconds() * 1000))
                        if role == "operator":
                            if m["topic"] == "resource.updated":
                                self.soon(user, "/resources")
                            elif m["topic"] in ("escalation.created", "task.updated"):
                                self.soon(user, "/escalations")
                            elif m["topic"] == "incident.updated":
                                self.spawn(self.call(user, "GET", f"/incidents/{m['data']['id']}", parse=False))
                        elif role in ("crew", "hospital") and m["topic"] == "incident.updated":
                            self.soon(user, page[0])
            except (httpx.HTTPError, RuntimeError):
                self.errors["stream dropped"] += 1
                await asyncio.sleep(3)

    async def think(self) -> None:
        await asyncio.sleep(self.rng.uniform(*PAUSE_S))

    async def case(self, n: int) -> None:
        self.started += 1
        try:
            await self.work(n)
            self.closed += 1
        except (httpx.HTTPError, RuntimeError, LookupError) as e:
            self.failed += 1
            print(f"case {n} failed: {type(e).__name__} {e}", file=sys.stderr, flush=True)

    async def work(self, n: int) -> None:
        op, rng = f"operator1#{n % OPERATORS}", self.rng
        lat, lon = 20.25 + rng.random() * .2, 85.80 + rng.random() * .1
        if n % 3 == 0:
            i = (await self.call(op, "POST", "/adapters/sim112", {"event_id": uuid.uuid4().hex, "timestamp": datetime.now(timezone.utc).isoformat(),
                                                                  "lat": lat, "lon": lon, "reported_injured_count": 1}))["id"]
        elif n % 3 == 1:
            i = (await self.call(None, "POST", "/public/sos", {"idempotency_key": uuid.uuid4().hex, "lat": lat, "lon": lon}))["id"]
        else:
            i = (await self.call(op, "POST", "/incidents", {"idempotency_key": uuid.uuid4().hex, "lat": lat, "lon": lon}))["id"]
        why = {"reason": "load test"}
        for part in ("", "/timeline", "/tasks"):  # the operator opens the case page
            await self.call(op, "GET", f"/incidents/{i}{part}")
        await self.think()
        await self.call(op, "POST", f"/incidents/{i}/verify", {"decision": "VERIFIED", **why})
        await self.think()
        await self.call(op, "POST", f"/incidents/{i}/prioritise", {"priority": rng.choice(["P1", "P2", "P3"]), **why})
        await self.call(op, "POST", f"/incidents/{i}/decision-checks", {"checks": ["location", "injured_count", "callback"]})
        for _ in range(3):  # another operator may take the first unit in between
            cands = (await self.call(op, "GET", f"/incidents/{i}/candidates"))["candidates"]
            unit = next(c["resource"] for c in cands if c["resource"]["code"].startswith("LOAD"))
            try:
                got = await self.call(op, "POST", f"/incidents/{i}/assign", {"resource_id": unit["id"], "override_reason": "load test"}, ok=(200, 409))
                a = got["assignment"]["id"]
                break
            except KeyError:
                continue
        crew = f"resp-{unit['code'].lower()}"
        if crew not in self.tokens:
            await self.login(crew)
        while (await self.call(op, "GET", f"/incidents/{i}"))["workflow_state"] != "DISPATCHED":
            await asyncio.sleep(0.5)
        await self.think()
        for step in ("acknowledge", "depart"):
            await self.call(crew, "POST", f"/assignments/{a}/{step}", {"key": uuid.uuid4().hex})
            await self.think()
        for k in range(DRIVE_S // 10):
            await self.call(crew, "PATCH", f"/resources/{unit['id']}/location", {"lat": lat + .001 * (3 - k), "lon": lon})
            await asyncio.sleep(10)
        await self.call(crew, "POST", f"/assignments/{a}/arrive", {"key": uuid.uuid4().hex})
        options = await self.call(op, "GET", f"/incidents/{i}/facility-options")
        await self.think()
        fac = rng.choice(options["options"])["facility"]
        desk = f"hosp-{fac['code'].lower()}"
        if desk not in self.tokens:
            await self.login(desk)
        r = (await self.call(op, "POST", f"/incidents/{i}/referrals", {"facility_id": fac["id"], **why}))["id"]
        await self.think()
        await self.call(desk, "POST", f"/referrals/{r}/response", {"decision": "ACCEPTED", **why})
        await self.call(desk, "POST", f"/referrals/{r}/team-ready")
        await self.call(crew, "POST", f"/referrals/{r}/mist", {k: "synthetic" for k in ("mechanism", "injuries", "signs", "treatment")})
        await self.call(crew, "POST", f"/assignments/{a}/transfer", {"key": uuid.uuid4().hex})
        await asyncio.sleep(10)
        await self.call(desk, "POST", f"/incidents/{i}/handover", {"referral_id": r})
        for t in await self.call(op, "GET", f"/incidents/{i}/tasks"):
            if t["key"] in ("confirm_location", "inform_police") and t["status"] == "PENDING":
                await self.call(op, "POST", f"/tasks/{t['id']}/complete", {"evidence": "load test"})
        await self.call(op, "POST", f"/incidents/{i}/close", {"disposition": "load test", "confirm": True})


async def view(url: str, users: list[tuple[str, str]], tokens: dict[str, str], stop: Path) -> Load:
    load = Load(url, 0)
    load.tokens = tokens
    tabs = [asyncio.create_task(load.viewer(*u)) for u in users]
    while not stop.exists():
        await asyncio.sleep(.5)
    for t in tabs:
        t.cancel()
    await asyncio.gather(*tabs, return_exceptions=True)
    if load.background:  # answers still on their way are not errors of the server
        await asyncio.wait(load.background, timeout=60)
    return load


def view_process(*args) -> tuple[list, list, dict]:
    load = asyncio.run(view(*args))
    return load.calls, load.sse, dict(load.errors)


async def run(a: argparse.Namespace, srv: Server) -> tuple[Load, list[dict], list[tuple[float, float, float]]]:
    load, proc = Load(srv.url, a.seed), srv.process()
    for u in ("operator1", "admin1"):
        await load.login(u)
    users = [(f"operator1#{k}", "operator") for k in range(OPERATORS)] + [(f"admin1#{k}", "admin") for k in range(ADMINS)]
    for u, _ in users:  # each tab signs in as the shared demo account
        load.tokens[u] = load.tokens[u.split("#")[0]]
    crews = [f"resp-load-{k:03}" for k in range(CREWS)]
    desks = [f"hosp-{f['code'].lower()}" for f in (await load.call("operator1", "GET", "/facilities"))][:HOSPITALS]
    for u in crews + desks:
        await load.login(u)
    users += [(u, "crew") for u in crews] + [(desks[k % len(desks)], "hospital") for k in range(HOSPITALS)]
    stop, samples, begin = srv.dir / "stop", [], time.time()
    pool = ProcessPoolExecutor(3)
    tabs = [asyncio.wrap_future(pool.submit(view_process, srv.url, users[k::3], dict(load.tokens), stop)) for k in range(3)]

    async def sample() -> None:
        api = {p.pid for p in [psutil.Process(srv.proc.pid), *psutil.Process(srv.proc.pid).children(recursive=True)]}
        me = psutil.Process()
        mine = [me, *(p for p in me.children(recursive=True) if p.pid not in api)]
        [p.cpu_percent() for p in [proc, *mine]]
        while True:
            await asyncio.sleep(a.sample_s)
            samples.append({"t_s": round(time.time() - begin), "api_cpu_pct": proc.cpu_percent(), "api_rss_mb": round(proc.memory_info().rss / 1e6, 1),
                            "busiest_generator_cpu_pct": max(p.cpu_percent() for p in mine), "machine_cpu_pct": psutil.cpu_percent(),
                            "cases_started": load.started, "cases_closed": load.closed, "errors": sum(load.errors.values()),
                            "db_mb": round(sum(f.stat().st_size for f in srv.dir.glob("check.db*")) / 1e6, 1), "rate_per_h": rate})
            if len(samples) % 10 == 0:
                print(samples[-1], flush=True)
    rates = [float(x) for x in a.steps.split(",")]
    rate = rates[0]
    await asyncio.sleep(5)
    sampler = asyncio.create_task(sample())
    cases, n, windows = [], 0, []
    for k, rate in enumerate(rates):  # noqa: B007: sample() reads it
        minutes, t0, w0 = a.last_min if k == len(rates) - 1 else a.step_min, time.perf_counter(), time.time()
        for j in range(round(rate / 60 * minutes)):
            await asyncio.sleep(max(0, t0 + j * 3600 / rate - time.perf_counter()))
            cases.append(asyncio.create_task(load.case(n)))
            n += 1
        await asyncio.sleep(max(0, t0 + minutes * 60 - time.perf_counter()))
        windows.append((rate, w0 + 60, time.time()))
    done, late = await asyncio.wait(cases, timeout=300)
    print(f"{len(late)} cases still open 5 minutes after the last step", flush=True)
    sampler.cancel()
    stop.touch()
    for calls, sse, errors in await asyncio.gather(*tabs):
        load.calls += calls
        load.sse += sse
        for k, v in errors.items():
            load.errors[k] += v
    pool.shutdown()
    return load, samples, windows


def stats(xs: list[float]) -> dict:
    return {"n": len(xs), "p50_ms": round(median(xs), 1), "p95_ms": round(pct(xs, .95), 1), "max_ms": round(max(xs), 1)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="load")
    ap.add_argument("--steps", default="100,250,500", help="incidents per hour, one step each")
    ap.add_argument("--step-min", type=float, default=3)
    ap.add_argument("--last-min", type=float, default=5, help="length of the last step")
    ap.add_argument("--sample-s", type=float, default=2)
    ap.add_argument("--port", type=int, default=8101)
    ap.add_argument("--seed", type=int, default=2027)
    a = ap.parse_args()
    srv = Server(a.port, units=UNITS).start()
    print(f"server pid {srv.proc.pid}, folder {srv.dir}", flush=True)
    try:
        load, samples, windows = asyncio.run(run(a, srv))
        backup(srv.db, srv.dir / "none", srv.dir / "copy")
        record = problems(srv.dir / "copy")
    finally:
        srv.kill()
    out = ROOT / "results"
    unhandled = srv.log.read_text(encoding="utf-8", errors="replace").count("Traceback")
    steps = []
    for rate, t0, t1 in windows:
        during = [s for s in samples if s["rate_per_h"] == rate]
        ms = [x for t, _, x in load.calls if t0 <= t < t1]
        steps.append({"incidents_per_h": rate, "measured_min": round((t1 - t0) / 60, 1), "requests_per_s": round(len(ms) / (t1 - t0), 1),
                      "http": stats(ms), "sse": stats([x for t, x in load.sse if t0 <= t < t1]),
                      "api_cpu_pct_of_one_core": round(sum(s["api_cpu_pct"] for s in during) / len(during), 1),
                      "busiest_generator_cpu_pct": round(sum(s["busiest_generator_cpu_pct"] for s in during) / len(during), 1)})
    rss = [s["api_rss_mb"] for s in samples]
    q = max(1, len(rss) // 4)
    doc = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "machine": f"{platform.processor()}, {psutil.cpu_count()} logical CPUs, {psutil.virtual_memory().total / 1e9:.1f} GB RAM, {platform.platform()}, Python {platform.python_version()}",
           "users": OPERATORS + CREWS + HOSPITALS + ADMINS,
           "cases": {"started": load.started, "closed": load.closed, "failed": load.failed},
           "requests": len(load.calls), "errors": dict(load.errors), "server_tracebacks": unhandled, "steps": steps,
           "api_rss_mb": {"first": rss[0], "first_quarter_median": median(rss[:q]), "last_quarter_median": median(rss[-q:]), "max": max(rss)},
           "db_mb": samples[-1]["db_mb"], "record_problems": record}
    (out / f"{a.name}_summary.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    with (out / f"{a.name}_endpoints.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["incidents_per_h", "endpoint", "requests", "p50_ms", "p95_ms", "max_ms"])
        for rate, t0, t1 in windows:
            by = defaultdict(list)
            for t, name, ms in load.calls:
                if t0 <= t < t1:
                    by[name].append(ms)
            for name, xs in sorted(by.items()):
                w.writerow([rate, name, *stats(xs).values()])
    with (out / f"{a.name}_samples.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, samples[0])
        w.writeheader()
        w.writerows(samples)
    print(json.dumps(doc, indent=1))
    return 0 if not load.errors and not load.failed and not unhandled and not record else 1


if __name__ == "__main__":
    sys.exit(main())
