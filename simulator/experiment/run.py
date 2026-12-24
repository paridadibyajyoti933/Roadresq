"""SIMULATION experiment: the same seeded incidents handled by three dispatch policies. Method: docs/metrics_method.md.

Usage: python simulator/experiment/run.py [--seed 2027] [--incidents 100]
Every human delay and failure rate below is an ASSUMPTION, not field data.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import simpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import DATA_DIR, policy  # noqa: E402
from app.services.allocation import capabilities, score_parts  # noqa: E402
from app.services.checklist import sla_seconds  # noqa: E402
from app.services.geo import haversine_m  # noqa: E402
from app.services.metrics import percentile  # noqa: E402
from app.services.routing import get_provider  # noqa: E402

BASELINE, ROAD, ROADRESQ = "BASELINE", "BASELINE_ROAD_ETA", "ROADRESQ"
POLICIES = {BASELINE: "Baseline: closest by straight line", ROAD: "Baseline with road ETA", ROADRESQ: "RoadResQ"}
COLORS = {BASELINE: "#257de0", ROAD: "#f47230", ROADRESQ: "#00b894"}

# Assumptions, identical for every policy.
MEAN_GAP_S = 720  # between incidents (Poisson)
PRIORITY = {"P1": 0.3, "P2": 0.5, "P3": 0.2}
ACK_S, TURNOUT_S = (25, 0.6), (50, 0.5)  # lognormal: median, sigma
GPS = {"FRESH": 0.85, "STALE": 0.10, "UNAVAILABLE": 0.05}  # for units whose seeded feed is "ok"
P_INCOMPLETE = 0.15  # a required step is still open after the handover
OPERATOR_S, SCENE_S, HANDOVER_S, ROAD_NOISE = (20, 60), (480, 1200), (300, 600), (0.9, 1.3)
# The published run; scenarios.py passes the calibrated values of config/simulation.yaml instead.
DEFAULTS = {"operator_s": OPERATOR_S, "ack_s": ACK_S, "turnout_s": TURNOUT_S, "scene_s": SCENE_S, "handover_s": HANDOVER_S,
            "road_noise": ROAD_NOISE, "checks_s": None, "hospital": None}
# Policy rules.
REASSIGN_S = 15  # RoadResQ: operator reaction after the acknowledgement limit
OVERRIDE_S = 120  # RoadResQ: with no eligible unit for this long, the operator overrides the filters
RESET_S = 1800  # baselines: a silent unit counts as busy until someone resets its status


@dataclass
class Unit:
    code: str
    caps: set[str]
    feed: str
    pos: tuple[float, float]  # where it is
    old_pos: tuple[float, float]  # what a feed that stopped still reports
    busy: bool = False


@dataclass
class World:
    env: simpy.Environment
    policy: str
    seed: int
    units: list[Unit]
    hospitals: list[tuple[float, float]]
    rows: list[dict[str, Any]] = field(default_factory=list)
    route_ms: list[float] = field(default_factory=list)
    match_ms: list[float] = field(default_factory=list)
    silent_rate: float = 0.15  # config/simulation.yaml
    p: dict[str, Any] = field(default_factory=lambda: DEFAULTS)

    def rng(self, *key: Any) -> random.Random:
        """Own stream per question, so every policy meets the same crew, the same luck and the same road."""
        return random.Random("|".join(map(str, (self.seed, *key))))

    def legs(self, origin, targets, direction):
        r = get_provider().matrix(origin, targets, direction)
        self.route_ms.append(r.search_ms)
        return r.legs


def lognormal(rng: random.Random, median_sigma: tuple[float, float]) -> float:
    return rng.lognormvariate(math.log(median_sigma[0]), median_sigma[1])


def seeded_world() -> tuple[list[Unit], list[tuple[float, float]]]:
    """The available ambulances and the TRAUMA_CENTRE facilities of the seed data."""
    res = json.loads((DATA_DIR / "seed_resources.json").read_text(encoding="utf-8"))["resources"]
    fac = json.loads((DATA_DIR / "seed_facilities.json").read_text(encoding="utf-8"))["facilities"]
    return ([Unit(r["code"], capabilities(r["capability_tags"]), r["sim_gps"], (r["lat"], r["lon"]), (r["lat"], r["lon"]))
             for r in res if r["type"] in policy("scoring")["assignable_types"] and r["availability"] == "AVAILABLE"],
            [(f["lat"], f["lon"]) for f in fac if "TRAUMA_CENTRE" in f["capability_tags"]])


def choose(w: World, inc: dict, tried: set[str], attempt: int, override: bool) -> tuple[Unit | None, str, int]:
    """(unit, freshness of its GPS, number of units flagged as stale or without GPS)."""
    free = [u for u in w.units if not u.busy]
    gps = {u.code: {"stale": "STALE", "none": "UNAVAILABLE"}.get(u.feed) or
           w.rng("gps", inc["id"], u.code, attempt).choices(list(GPS), GPS.values())[0] for u in free}
    shown = {u.code: u.pos if gps[u.code] == "FRESH" else u.old_pos for u in free}
    flagged, scored = 0, []
    if w.policy == BASELINE:
        scored = [(haversine_m(*inc["pos"], *shown[u.code]), u.code, u) for u in free]
    elif free:
        cfg = policy("scoring")
        required = set(cfg["required_capability_by_priority"][inc["priority"]])
        preferred = set(cfg["preferred_capability_by_priority"][inc["priority"]])
        for u, leg in zip(free, w.legs(inc["pos"], [shown[u.code] for u in free], "to_origin")):
            if not leg:
                continue
            if w.policy == ROAD:
                scored.append((leg.eta_s, u.code, u))
                continue
            flagged += gps[u.code] != "FRESH"
            if not override and (u.code in tried or required - u.caps or gps[u.code] == "UNAVAILABLE"):
                continue
            parts = score_parts(leg.eta_s, len(preferred - u.caps), "AVAILABLE", leg.snap_m, gps[u.code])
            scored.append((sum(parts.values()), u.code, u))
    if not scored:
        return None, "", flagged
    unit = min(scored)[2]
    return unit, gps[unit.code], flagged


def handle(w: World, inc: dict):
    env, me = w.env, inc["id"]
    yield env.timeout(inc["at"])
    t0 = env.now
    row = {"policy": w.policy, "incident": me, "priority": inc["priority"], "attempts": 0, "stale_flags": 0,
           **dict.fromkeys(("unit", "dispatch_s", "ack_s", "depart_s", "arrive_s", "arrival_limit_s", "deliver_s")),
           "operator_s": 0.0, "no_unit_wait_s": 0.0, "reassign_wait_s": 0.0, "crew_ack_s": None}  # parts of ack_s
    w.rows.append(row)
    row["operator_s"] = w.rng("operator", me).uniform(*w.p["operator_s"])
    if w.p["checks_s"] and w.policy == ROADRESQ and inc["priority"] != "P1":
        row["operator_s"] += w.rng("checks", me).uniform(*w.p["checks_s"])
    yield env.timeout(row["operator_s"])
    tried: set[str] = set()
    waiting_since = env.now
    while True:
        clock0 = time.perf_counter()
        unit, gps, flagged = choose(w, inc, tried, row["attempts"],
                                    w.policy == ROADRESQ and env.now - waiting_since >= OVERRIDE_S)
        w.match_ms.append((time.perf_counter() - clock0) * 1000)
        if not unit:
            yield env.timeout(15)
            row["no_unit_wait_s"] += 15
            continue
        row["stale_flags"] += flagged
        unit.busy = True
        if row["dispatch_s"] is None:
            row["dispatch_s"] = env.now - t0
        luck = w.rng("ack", me, unit.code, row["attempts"])
        row["attempts"] += 1
        silent, ack = luck.random() < w.silent_rate, lognormal(luck, w.p["ack_s"])
        if w.policy == ROADRESQ and (silent or ack > sla_seconds("alert_accepted") + REASSIGN_S):
            yield env.timeout(sla_seconds("alert_accepted") + REASSIGN_S)
            row["reassign_wait_s"] += sla_seconds("alert_accepted") + REASSIGN_S
            unit.busy = False
            tried.add(unit.code)
            waiting_since = env.now
            continue
        if silent:  # nothing in the baselines notices
            yield env.timeout(RESET_S)
            unit.busy = False
            return
        break
    yield env.timeout(ack)
    caps = set(policy("scoring")["required_capability_by_priority"][inc["priority"]])
    row |= {"unit": unit.code, "ack_s": env.now - t0, "crew_ack_s": ack, "capable": not caps - unit.caps, "fresh_gps": gps == "FRESH"}
    yield env.timeout(lognormal(w.rng("turnout", me), w.p["turnout_s"]))
    row["depart_s"] = env.now - t0
    leg = w.legs(inc["pos"], [unit.pos], "to_origin")[0]  # from where the unit really is
    row["arrival_limit_s"] = sla_seconds("arrival", leg.distance_m / 1000)
    yield env.timeout(leg.eta_s * w.rng("road", me).uniform(*w.p["road_noise"]))
    row["arrive_s"] = env.now - t0
    if w.p["hospital"]:
        yield from deliver(w, inc, row, unit, leg.distance_m, t0)
        return
    yield env.timeout(w.rng("scene", me).uniform(*w.p["scene_s"]))
    ways = w.legs(inc["pos"], w.hospitals, "from_origin")
    best = min((x.eta_s, k) for k, x in enumerate(ways) if x)
    yield env.timeout(best[0] * w.rng("road2", me).uniform(*w.p["road_noise"]) + w.rng("handover", me).uniform(*w.p["handover_s"]))
    row["deliver_s"] = env.now - t0
    row["incomplete"] = w.rng("task", me).random() < P_INCOMPLETE
    unit.old_pos, unit.pos, unit.busy = unit.pos, w.hospitals[best[1]], False


def deliver(w: World, inc: dict, row: dict, unit: Unit, distance_m: float, t0: float):
    """Calibrated runs only: a hospital has to accept. RoadResQ asks from the arrival on scene, one facility at a time;
    the baselines have no such step, so the crew asks at the door and drives on after a refusal."""
    env, me, h = w.env, inc["id"], w.p["hospital"]
    row |= {"distance_m": distance_m, "refusals": 0}
    leave = env.now + w.rng("scene", me).uniform(*w.p["scene_s"])
    here, left = inc["pos"], dict(enumerate(w.hospitals))
    while True:
        ways = w.legs(here, list(left.values()), "from_origin")
        eta, k = min((x.eta_s, k) for k, x in zip(left, ways) if x)
        ask = w.rng("hospital", me, k)
        answer, refused = lognormal(ask, h["answer_s"]), len(left) > 1 and ask.random() < h["reject_rate"]
        drive = eta * w.rng("road2", me).uniform(*w.p["road_noise"])
        if w.policy == ROADRESQ:
            yield env.timeout(w.rng("contact", me, k).uniform(*h["contact_s"]) + answer)
        else:
            yield env.timeout(max(0.0, leave - env.now) + drive + answer)
        if not refused:
            break
        row["refusals"] += 1
        here = here if w.policy == ROADRESQ else left[k]
        del left[k]
    row["accept_s"] = env.now - t0
    if w.policy == ROADRESQ:
        yield env.timeout(max(0.0, leave - env.now) + drive)
    yield env.timeout(w.rng("handover", me).uniform(*w.p["handover_s"]))
    row["deliver_s"] = env.now - t0
    unit.old_pos, unit.pos, unit.busy = unit.pos, left[k], False


def incidents(seed: int, n: int) -> list[dict]:
    rng, at, out = random.Random(seed), 0.0, []
    g = get_provider()
    for i in range(1, n + 1):
        at += rng.expovariate(1 / MEAN_GAP_S)
        out.append({"id": i, "at": at, "pos": g.pos[rng.choice(g._snappable)],
                    "priority": rng.choices(list(PRIORITY), PRIORITY.values())[0]})
    return out


def run_all(seed: int, n: int, silent_rate: float | None = None) -> tuple[list[dict], dict[str, list[float]]]:
    silent_rate = policy("simulation")["silent_rate"] if silent_rate is None else silent_rate
    rows, latency = [], {"route_search": [], "matching_roadresq": []}
    for name in POLICIES:
        units, hospitals = seeded_world()
        w = World(simpy.Environment(), name, seed, units, hospitals, silent_rate=silent_rate)
        for inc in incidents(seed, n):
            w.env.process(handle(w, inc))
        w.env.run()
        rows += sorted(w.rows, key=lambda r: r["incident"])
        latency["route_search"] += w.route_ms
        if name == ROADRESQ:
            latency["matching_roadresq"] += w.match_ms
    return rows, latency


SLA_LABELS = ["Acknowledged within 60 s", "Moving within 120 s", "On scene within limit", "Delivered within 60 min"]


def sla_rates(rows: list[dict]) -> list[float]:
    """Share of ALL incidents; a step that never happened is a miss."""
    done = [r for r in rows if r["ack_s"] is not None]
    return [100 * sum(ok) / len(rows) for ok in (
        [r["ack_s"] - r["dispatch_s"] <= sla_seconds("alert_accepted") for r in done],
        [r["depart_s"] - r["ack_s"] <= sla_seconds("ambulance_moving") for r in done],
        [r["arrive_s"] - r["depart_s"] <= r["arrival_limit_s"] for r in done],
        [r["deliver_s"] - r["ack_s"] <= sla_seconds("delivered_to_hospital") for r in done])]


def summarise(rows: list[dict]) -> list[dict]:
    """One line per metric, one column per policy."""
    table: dict[str, dict[str, float]] = {}
    for name in POLICIES:
        mine = [r for r in rows if r["policy"] == name]
        done = [r for r in mine if r["ack_s"] is not None]
        ack, arrive = [r["ack_s"] for r in done], [r["arrive_s"] for r in done]
        pct = lambda k: 100 * sum(bool(r[k]) for r in done) / len(done)  # noqa: E731
        unfinished = sum(r["incomplete"] for r in done)
        for metric, value in {
            "Incidents": len(mine),
            "Incidents stuck without an owner": len(mine) - len(done),
            "Report to acknowledgement, median s (acknowledged only)": percentile(ack, 50),
            "Report to acknowledgement, p95 s (acknowledged only)": percentile(ack, 95),
            "Acknowledged within 5 min of the report, % of all": 100 * sum(a <= 300 for a in ack) / len(mine),
            "Report to arrival, median s (arrived only)": percentile(arrive, 50),
            "Report to arrival, p95 s (arrived only)": percentile(arrive, 95),
            **{f"{label}, % of all": v for label, v in zip(SLA_LABELS, sla_rates(mine))},
            "Responding unit has the required capability, %": pct("capable"),
            "Responding unit chosen on a fresh GPS position, %": pct("fresh_gps"),
            "Stale or missing GPS flags raised": sum(r["stale_flags"] for r in mine),
            "Cases with an unfinished step, kept open": unfinished if name == ROADRESQ else 0,
            "Cases with an unfinished step, closed anyway": 0 if name == ROADRESQ else unfinished,
        }.items():
            table.setdefault(metric, {"metric": metric})[name] = round(value, 1)
    return list(table.values())


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fields, lineterminator="\n")
        out.writeheader()
        out.writerows({k: round(v, 1) if isinstance(v, float) else v for k, v in r.items()} for r in rows)


def charts(rows: list[dict], out: Path, seed: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "text.color": "#111418", "axes.labelcolor": "#4a5260", "axes.edgecolor": "#d5d9e0",
                         "xtick.color": "#4a5260", "ytick.color": "#4a5260", "axes.spines.top": False,
                         "axes.spines.right": False, "axes.axisbelow": True})
    by = {p: [r for r in rows if r["policy"] == p] for p in POLICIES}
    n = len(by[BASELINE])
    note = f"SIMULATION with assumed delays and failure rates. {n} synthetic incidents, seed {seed}. Not field data."

    def save(fig, name):
        fig.text(0.01, 0.01, note, fontsize=8, color="#4a5260")
        fig.savefig(out / name, dpi=150, metadata={"Software": None})
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.8), layout="constrained")
    fig.get_layout_engine().set(rect=(0, 0.05, 1, 0.95))
    for p, label in POLICIES.items():
        acked = [r["ack_s"] for r in by[p] if r["ack_s"] is not None]
        t = sorted(s for s in acked if s <= 600)
        x = [0, *t, 600]
        y = [0, *(100 * (k + 1) / n for k in range(len(t))), 100 * len(t) / n]
        ax.step(x, y, where="post", color=COLORS[p], lw=2, label=f"{label} ({100 * len(acked) / n:.0f}% ever acknowledged)")
    ax.set(xlim=(0, 600), ylim=(0, 102), xlabel="Seconds from report", ylabel="% of all incidents")
    ax.set_title("Incidents with a confirmed acknowledgement", loc="left", fontweight="bold")
    ax.grid(axis="y", color="#e6e9ee", lw=0.8)
    ax.legend(frameon=False, loc="lower right")
    save(fig, "acknowledgement.png")

    fig, ax = plt.subplots(figsize=(8, 4.8), layout="constrained")
    fig.get_layout_engine().set(rect=(0, 0.05, 1, 0.95))
    for k, (p, label) in enumerate(POLICIES.items()):
        bars = ax.bar([g + (k - 1) * 0.27 for g in range(len(SLA_LABELS))], sla_rates(by[p]), 0.25, color=COLORS[p], label=label)
        ax.bar_label(bars, fmt="%.0f", padding=2, fontsize=9, color="#111418")
    ax.set(ylim=(0, 118), yticks=range(0, 101, 25), ylabel="% of all incidents")
    ax.set_xticks(range(len(SLA_LABELS)), [s.replace(" within", "\nwithin") for s in SLA_LABELS])
    ax.set_title("Steps completed within the reference limit", loc="left", fontweight="bold")
    ax.grid(axis="y", color="#e6e9ee", lw=0.8)
    ax.legend(frameon=False, ncols=3, loc="upper center", fontsize=9)
    save(fig, "sla.png")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=2027)
    ap.add_argument("--incidents", type=int, default=100)
    ap.add_argument("--out", type=Path, default=ROOT / "simulator" / "results")
    a = ap.parse_args()
    rows, latency = run_all(a.seed, a.incidents)
    table = summarise(rows)
    a.out.mkdir(parents=True, exist_ok=True)
    write_csv(a.out / "incidents.csv", rows)
    write_csv(a.out / "summary.csv", table)
    # Wall-clock measurements of this machine: the only output that differs between runs.
    write_csv(a.out / "latency.csv", [{"name": k, "samples": len(v), "p50_ms": percentile(v, 50), "p95_ms": percentile(v, 95)}
                                      for k, v in latency.items()])
    charts(rows, a.out, a.seed)
    print(f"SIMULATION, seed {a.seed}, {a.incidents} incidents. Assumed delays and failure rates; not field data.\n")
    for r in table:
        print(f"{r['metric']:<58}" + "".join(f"{r[p]:>20}" for p in POLICIES))


if __name__ == "__main__":
    main()
