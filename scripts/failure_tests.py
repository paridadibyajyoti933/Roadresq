"""Failure tests against throwaway servers (own ports and databases). Takes about 2 minutes.

  python scripts/failure_tests.py

1. crash:    hard-kill the API (and its workers) while a crew has not answered; restart after the limit has passed.
2. workers:  run without background workers, then start them again.
3. replay:   50 crews send 200 stored steps, the API is killed half way, then every step is sent a second time.
4. lock:     another program locks the database for 5 s, then for longer than the 30 s wait.
5. backup:   back up the running server, restore into an empty folder and start from the copy.
Writes results/failure_tests.csv. Exit code 1 if any check fails.
"""
from __future__ import annotations

import csv
import shutil
import sqlite3
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import httpx

import backup as b
from _server import PASSWORD, ROOT, Server

STEPS = ("acknowledge", "depart", "arrive", "transfer")
LIMIT_S, WORKER_S = 60, 12  # acknowledgement limit (config/sla.yaml); time allowed for the workers to catch up
rows: list[dict] = []


def check(test: str, what: str, ok: bool, seen: object) -> None:
    rows.append({"test": test, "check": what, "result": "PASS" if ok else "FAIL", "measured": seen})
    print(f"{'PASS' if ok else 'FAIL'}  {test}: {what} ({seen})", flush=True)


class Api:
    def __init__(self, srv: Server, user: str = "operator1") -> None:
        self.c = httpx.Client(base_url=f"{srv.url}/api", timeout=90)
        self.c.headers["Authorization"] = "Bearer " + self.post("/auth/login", username=user, password=PASSWORD)["token"]

    def post(self, path: str, **body) -> dict:
        r = self.c.post(path, json=body)
        r.raise_for_status()
        return r.json()

    def get(self, path: str):
        r = self.c.get(path)
        r.raise_for_status()
        return r.json()

    def dispatched(self, unit: str, k: int = 0) -> tuple[int, int]:
        """(case, assignment) of a new case with this unit assigned."""
        why = {"reason": "failure test"}
        i = self.post("/incidents", idempotency_key=uuid.uuid4().hex, lat=20.26 + k * .004, lon=85.84)["id"]
        self.post(f"/incidents/{i}/verify", decision="VERIFIED", **why)
        self.post(f"/incidents/{i}/prioritise", priority="P2", **why)
        self.post(f"/incidents/{i}/decision-checks", checks=["location", "injured_count", "callback"])
        rid = next(r["id"] for r in self.get("/resources") if r["code"] == unit)
        return i, self.post(f"/incidents/{i}/assign", resource_id=rid, override_reason="failure test")["assignment"]["id"]

    def wait_state(self, i: int, state: str, seconds: float = 15) -> bool:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.get(f"/incidents/{i}")["workflow_state"] == state:
                return True
            time.sleep(.25)
        return False


def sql(srv: Server, q: str, *args) -> list[tuple]:
    con = sqlite3.connect(srv.db)
    try:
        return con.execute(q, args).fetchall()
    finally:
        con.close()


def ack_escalations(srv: Server, i: int) -> list[int]:
    return [n for (n,) in sql(srv, "SELECT e.level FROM escalations e JOIN tasks t ON t.id = e.task_id "
                                   "WHERE e.incident_id = ? AND t.key = 'acknowledge_dispatch' ORDER BY e.id", i)]


def record(srv: Server, first: int | None = None) -> tuple[int, str]:
    con = sqlite3.connect(srv.db)
    try:
        return b.chain(con, first)
    finally:
        con.close()


def crash(srv: Server) -> None:
    api = Api(srv.start())
    i, a = api.dispatched("LOAD-000")
    check("crash", "case dispatched before the crash", api.wait_state(i, "DISPATCHED"), "DISPATCHED")
    due = sql(srv, "SELECT due_at FROM tasks WHERE incident_id = ? AND key = 'acknowledge_dispatch'", i)
    srv.kill()
    n, h = record(srv)
    time.sleep(LIMIT_S + 3)
    t = time.monotonic()
    api = Api(srv.start())
    check("crash", "API answers again after a restart", True, f"{time.monotonic() - t:.1f} s")
    check("crash", "record before the crash is unchanged", record(srv, n) == (n, h), f"{n} events")
    check("crash", "the time limit kept its due time",
          due == sql(srv, "SELECT due_at FROM tasks WHERE incident_id = ? AND key = 'acknowledge_dispatch'", i), due[0][0])
    check("crash", "the limit that passed while down alerts after the restart", api.wait_state(i, "ESCALATED", WORKER_S), "ESCALATED")
    time.sleep(5)
    got = ack_escalations(srv, i)
    check("crash", "each level alerted once", len(got) == len(set(got)) >= 1, f"levels {got}")
    crew = Api(srv, "resp-load-000")
    crew.post(f"/assignments/{a}/acknowledge", key=uuid.uuid4().hex)
    check("crash", "the crew can continue the case", api.get(f"/incidents/{i}")["workflow_state"] == "ACKNOWLEDGED", "ACKNOWLEDGED")


def workers(srv: Server) -> None:
    api = Api(srv.start())
    i, _ = api.dispatched("LOAD-000")
    check("workers", "case dispatched", api.wait_state(i, "DISPATCHED"), "DISPATCHED")
    srv.kill()
    api = Api(srv.start(START_WORKERS="false"))
    time.sleep(LIMIT_S + 3)
    check("workers", "without workers nothing alerts and nothing is invented", ack_escalations(srv, i) == [], "0 alerts")
    r = api.c.get("/incidents")
    check("workers", "the API still answers without workers", r.status_code == 200, r.status_code)
    srv.kill()
    api = Api(srv.start())
    check("workers", "the missed limit alerts once the workers are back", api.wait_state(i, "ESCALATED", WORKER_S), "ESCALATED")
    time.sleep(5)
    got = ack_escalations(srv, i)
    check("workers", "each level alerted once", len(got) == len(set(got)) >= 1, f"levels {got}")


def replay(srv: Server) -> None:
    api = Api(srv.start())
    cases = [api.dispatched(f"LOAD-{k:03}", k) for k in range(50)]
    ok = all(api.wait_state(i, "DISPATCHED", 30) for i, _ in cases)
    check("replay", "50 cases dispatched", ok, len(cases))
    tapped = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    phones = [(Api(srv, f"resp-load-{k:03}"), a, [(s, uuid.uuid4().hex) for s in STEPS]) for k, (_, a) in enumerate(cases)]
    answered, lost, codes, half = [0], [0], [], threading.Event()
    lock = threading.Lock()

    def send(phone) -> None:
        crew, a, queue = phone
        for step, key in queue:  # in order, like the outbox of the crew page
            while True:
                try:
                    code = crew.c.post(f"/assignments/{a}/{step}", json={"key": key, "occurred_at": tapped}, timeout=30).status_code
                except httpx.HTTPError:
                    with lock:
                        lost[0] += 1
                    time.sleep(.5)
                    continue
                with lock:
                    codes.append(code)
                    answered[0] += 1
                    if answered[0] >= 100:
                        half.set()
                break

    with ThreadPoolExecutor(20) as pool:
        jobs = [pool.submit(send, p) for p in phones]
        half.wait(60)
        srv.kill()  # the network drops and the server dies with requests on the way
        time.sleep(2)
        srv.start()
        [j.result() for j in jobs]
    check("replay", "200 steps accepted although the server died half way", codes == [200] * 200, f"{lost[0]} requests without an answer were sent again")
    q = "SELECT count(*) FROM incident_events WHERE event_type = 'STATE_CHANGED' AND role = 'responder'"
    marks = lambda: (sql(srv, q)[0][0], sql(srv, "SELECT count(*) FROM client_actions")[0][0])  # noqa: E731
    first = marks()
    check("replay", "each step recorded once", first == (200, 200), f"{first[0]} state changes, {first[1]} stored keys")
    codes.clear()
    with ThreadPoolExecutor(20) as pool:
        list(pool.map(send, phones))
    check("replay", "the second replay of all 200 steps is accepted", codes == [200] * 200, len(codes))
    check("replay", "the second replay adds nothing", marks() == first, f"{marks()[0]} state changes")
    mine = {i for i, _ in cases}  # the simulated cameras add cases of their own
    states = {s for i, s in sql(srv, "SELECT id, workflow_state FROM incidents") if i in mine}
    check("replay", "every case is where its crew left it", states == {"PATIENT_TRANSFER"}, ", ".join(states))
    late = sql(srv, "SELECT count(*) FROM incident_events WHERE event_type = 'RECORDED_OFFLINE'")[0][0]
    check("replay", "every late step is marked as recorded offline", late == 200, late)
    restore(srv, api)


def restore(srv: Server, api: Api) -> None:
    i, _ = api.dispatched("LOAD-055", 55)
    api.wait_state(i, "DISPATCHED")
    doc = b.backup(srv.db, srv.dir / "uploads", srv.dir / "copy")
    check("backup", "backup of the running server verifies", b.problems(srv.dir / "copy") == [], f"{doc['events']} events")
    srv.kill()
    b.restore(srv.dir / "copy", srv.dir / "restored")
    clean = srv.dir / "clean"
    clean.mkdir()
    shutil.copy(srv.dir / "restored" / b.DB, clean / "check.db")
    time.sleep(LIMIT_S)
    new = Server(srv.port, folder=clean)
    try:
        api = Api(new.start())
        check("backup", "restored record has the same hash chain", record(new, doc["events"]) == (doc["events"], doc["chain_sha256"]), doc["chain_sha256"][:16])
        check("backup", "the running limit continues after the restore", api.wait_state(i, "ESCALATED", WORKER_S), "ESCALATED")
        try:
            con = sqlite3.connect(new.db)
            con.execute("DELETE FROM incident_events WHERE id = 1")
            guarded = "deleted"
        except sqlite3.DatabaseError as e:
            guarded = str(e)
        finally:
            con.close()
        check("backup", "the restored record still refuses deletion", "append-only" in guarded, guarded)
    finally:
        new.kill()


def lock(srv: Server) -> None:
    api = Api(srv.start(START_WORKERS="false"))  # so that nothing else writes
    count = lambda k: sql(srv, "SELECT count(*) FROM incidents WHERE idempotency_key = ?", k)[0][0]  # noqa: E731
    for seconds, status in ((5, 201), (33, 503)):
        body = {"idempotency_key": uuid.uuid4().hex, "lat": 20.3, "lon": 85.84}
        other = sqlite3.connect(srv.db, isolation_level=None)
        other.execute("BEGIN IMMEDIATE")
        with ThreadPoolExecutor(1) as pool:
            t = time.monotonic()
            job = pool.submit(api.c.post, "/incidents", json=body)
            time.sleep(1)
            r = Api.get(api, "/health")
            check("lock", f"reading works while the database is locked for {seconds} s", r["ok"], "ok")
            time.sleep(seconds - 1)
            other.execute("ROLLBACK")
            other.close()
            got = job.result()
        took = time.monotonic() - t
        check("lock", f"new case during a {seconds} s lock: " + ("waits, then saved" if status == 201 else "clear error, nothing saved"),
              got.status_code == status and count(body["idempotency_key"]) == (status == 201), f"HTTP {got.status_code} after {took:.1f} s")
        again = api.c.post("/incidents", json=body).status_code
        check("lock", "sending it again gives exactly one case", again in (200, 201) and count(body["idempotency_key"]) == 1, f"HTTP {again}")


def main() -> int:
    jobs = {crash: Server(8111, units=2), workers: Server(8112, units=2), replay: Server(8113, units=60), lock: Server(8114)}

    def run(fn, srv: Server) -> None:
        try:
            fn(srv)
            bad = b.describe(srv.db, srv.dir / "none")["events"]
            tracebacks = srv.log.read_text(encoding="utf-8", errors="replace").count("Traceback")
            check(fn.__name__, "no unhandled server error", tracebacks == 0, f"{tracebacks} tracebacks, {bad} events")
        except Exception as e:  # noqa: BLE001: a broken test is a failed test
            check(fn.__name__, "test ran to its end", False, f"{type(e).__name__}: {e}; log {srv.log}")
        finally:
            srv.kill()

    with ThreadPoolExecutor(len(jobs)) as pool:
        list(pool.map(run, jobs, jobs.values()))
    order = ["crash", "workers", "replay", "backup", "lock"]
    rows.sort(key=lambda r: order.index(r["test"]))
    with (ROOT / "results" / "failure_tests.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    failed = sum(r["result"] == "FAIL" for r in rows)
    print(f"{len(rows) - failed} of {len(rows)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
