"""SIMULATION of calibrated weeks on the NH-16 corridor: four scenarios, three policies, 30 seeds each.

Usage: python simulator/experiment/scenarios.py [--workers 6]      (scripts/run_scenarios)
Writes results/scenarios.csv and docs/simulation.md. Parameters: config/simulation.yaml, "calibrated"; reasons: docs/assumptions.md.
The policies are those of run.py. Not field data.
"""
from __future__ import annotations

import argparse
import math
import random
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import simpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402
from run import BASELINE, POLICIES, ROAD, ROADRESQ, ROOT  # noqa: E402

from app.config import policy  # noqa: E402
from app.services.checklist import sla_seconds  # noqa: E402
from app.services.routing import get_provider  # noqa: E402

LABELS = {"weekday_normal": "Weekday normal", "night_low_visibility": "Night, low visibility", "heavy_rain": "Heavy rain",
          "unit_shortage": "Unit shortage"}
NEAR_M = 10_000  # the NHAI 10-minute rule is stated for crashes within 10 km
METRICS = {  # key: (heading, unit)
    "no_owner": ("Without an owner, % of incidents", "%"), "ack_s": ("Report to acknowledgement, min", "min"),
    "arrive_s": ("Report to arrival, min", "min"), "accept_s": ("Report to hospital acceptance, min", "min"),
    "nhai_near": ("Within the 10 min target, % of arrivals up to 10 km", "%"),
    "nhai_all": ("Within the target, % of all incidents", "%")}


def params(scenario: str) -> dict:
    cfg = policy("simulation")["calibrated"]
    return {**cfg, **cfg["scenarios"][scenario]}


def week(seed: int, p: dict) -> list[dict]:
    """Poisson arrivals with the MoRTH time-of-day weights, uniformly along the corridor road."""
    rng, (a, b) = random.Random(f"week|{seed}"), p["corridor"]
    path = get_provider().matrix(tuple(a), [tuple(b)], "from_origin", with_path=True).legs[0].path
    legs = [math.dist(u, v) for u, v in zip(path, path[1:])]
    out = []
    for day in range(p["days"]):
        t = rng.expovariate(1)
        while t < p["incidents_per_day"]:  # unit-rate Poisson process on [0, incidents_per_day]
            weights = list(p["accidents_by_3h"])
            if h := p.get("hours"):  # e.g. [18, 6]: the evening and night intervals only
                weights = [w if k * 3 >= h[0] or k * 3 < h[1] else 0 for k, w in enumerate(weights)]
            hour = 3 * rng.choices(range(8), weights)[0] + rng.uniform(0, 3)
            k = rng.choices(range(len(legs)), legs)[0]
            f = rng.random()
            pos = tuple(path[k][i] + (path[k + 1][i] - path[k][i]) * f for i in (0, 1))
            out.append({"at": (day * 24 + hour) * 3600, "pos": pos,
                        "priority": rng.choices(list(run.PRIORITY), run.PRIORITY.values())[0]})
            t += rng.expovariate(1)
    out.sort(key=lambda i: i["at"])
    return [{"id": n, **i} for n, i in enumerate(out, 1)]


def play(scenario: str, seed: int) -> list[dict]:
    p = params(scenario)
    rows = []
    for name in POLICIES:
        units, hospitals = run.seeded_world()
        if p.get("units"):
            units = random.Random(f"units|{seed}").sample(units, p["units"])
        w = run.World(simpy.Environment(), name, seed, units, hospitals, silent_rate=policy("simulation")["silent_rate"], p=p)
        for inc in week(seed, p):
            w.env.process(run.handle(w, inc))
        w.env.run()
        rows += w.rows
    return rows


def measure(rows: list[dict]) -> dict[str, float | None]:
    """One week, one policy. Times are medians of the incidents that reached the step."""
    done = [r for r in rows if r["ack_s"] is not None]
    med = lambda k: statistics.median(r[k] for r in done) / 60 if done else None  # noqa: E731
    met = [r["arrive_s"] - r["ack_s"] <= sla_seconds("arrival", r["distance_m"] / 1000) for r in done]
    near = [ok for ok, r in zip(met, done) if r["distance_m"] <= NEAR_M]
    return {"incidents": len(rows), "no_owner": 100 * (len(rows) - len(done)) / len(rows), "ack_s": med("ack_s"),
            "arrive_s": med("arrive_s"), "accept_s": med("accept_s"),
            "nhai_near": 100 * sum(near) / len(near) if near else None, "nhai_all": 100 * sum(met) / len(rows)}


def one(task: tuple[str, int]) -> tuple[str, int, list[dict]]:
    return *task, play(*task)


def spread(xs: list[float | None]) -> tuple[float, float, float]:
    xs = [x for x in xs if x is not None]
    return statistics.median(xs), min(xs), max(xs)


def table(runs: dict[str, dict[int, list[dict]]]) -> list[dict]:
    out = []
    for scenario, by_seed in runs.items():
        for p in POLICIES:
            weeks = [measure([r for r in rows if r["policy"] == p]) for rows in by_seed.values()]
            pooled = [r for rows in by_seed.values() for r in rows if r["policy"] == p]
            row = {"scenario": scenario, "policy": p, "seeds": len(weeks), "incidents": len(pooled),
                   "never_owned": sum(r["ack_s"] is None for r in pooled),
                   "over_30_min_pct": round(100 * sum((r["arrive_s"] or 0) > 1800 for r in pooled)
                                            / sum(r["arrive_s"] is not None for r in pooled), 1)}
            for k in METRICS:
                row |= dict(zip((f"{k}_median", f"{k}_min", f"{k}_max"), (round(x, 1) for x in spread([w[k] for w in weeks]))))
            out.append(row)
    return out


def reading(rows: list[dict]) -> list[str]:
    by, out = {(r["scenario"], r["policy"]): r for r in rows}, []
    for s in dict.fromkeys(r["scenario"] for r in rows):
        rq, base, road = by[s, ROADRESQ], by[s, BASELINE], by[s, ROAD]
        diff = lambda k: rq[f"{k}_median"] - base[f"{k}_median"]  # noqa: E731
        out.append(f"- **{LABELS[s]}:** never acknowledged, all seeds together: RoadResQ {rq['never_owned']} of {rq['incidents']}, "
                   f"straight line {base['never_owned']}, road ETA {road['never_owned']}. Against the straight-line baseline, RoadResQ's "
                   f"median acknowledgement is {diff('ack_s'):+.1f} min, arrival {diff('arrive_s'):+.1f} min, hospital acceptance "
                   f"{diff('accept_s'):+.1f} min; share of all incidents within the arrival target {diff('nhai_all'):+.1f} points.")
    return out


def write_md(path: Path, rows: list[dict]) -> None:
    c = policy("simulation")["calibrated"]
    cell = lambda r, k: f"{r[f'{k}_median']:g} ({r[f'{k}_min']:g}–{r[f'{k}_max']:g})"  # noqa: E731
    normal = [r for r in rows if r["scenario"] == "weekday_normal"]
    path.write_text("\n".join([
        "# Calibrated scenario simulation", "",
        "**SIMULATION, not field data.** It does not show faster ambulances or lives saved. Generated by `scripts/run_scenarios` "
        "(`simulator/experiment/scenarios.py`); do not edit by hand.", "",
        "## Assumptions", "",
        "Every parameter with its value, source and reason: [assumptions.md](assumptions.md). In short:", "",
        f"- {c['seeds']} seeds per scenario, one {c['days']}-day week per seed, {c['incidents_per_day']} incidents a day on average, on the "
        "NH-16 corridor from Khandagiri to Jagatpur. Every policy meets the same incidents, crews and luck.",
        "- Call handling, crew answer and turnout together, time on scene and handover follow the means published for the Maharashtra 108 service.",
        f"- **The silent-crew rate ({policy('simulation')['silent_rate']:.0%} of dispatches never answered) is a guess** and drives the ownership "
        "result. How the result moves with it: [simulation_sensitivity.md](simulation_sensitivity.md).",
        "- Night: incidents 18:00 to 06:00 only, slower turnout and driving. Heavy rain: slower driving for every policy; ranking and ETAs do "
        "not change, as in the app, where rain only adds advice text. Unit shortage: 3 of the 10 ambulances on duty.", "",
        "## Results", "",
        "Median over the seeds, with the lowest and highest seed in brackets. Time cells are each week's median. Times cover only incidents that "
        "reached the step, so incidents a baseline lost are missing from its times.", "",
        "| Scenario | Policy | " + " | ".join(h for h, _ in METRICS.values()) + " |", "|---|---|" + "---|" * len(METRICS),
        *[f"| {LABELS[r['scenario']]} | {POLICIES[r['policy']]} | " + " | ".join(cell(r, k) for k in METRICS) + " |" for r in rows], "",
        "The target is the NHAI rule: on scene within 10 minutes of accepting the job for crashes up to 10 km, in proportion beyond "
        "(`config/sla.yaml`). \"% of all incidents\" counts an incident nobody accepted as a miss.", "",
        "## Plain reading", "", *reading(rows),
        "- Hospital acceptance comes earlier with RoadResQ **by design**: its operator asks while the crew is on scene; the baselines ask at the "
        "door. A service that already phones ahead would not see this gain.",
        "- The ownership gain also follows from the design: the baselines have no timeout. Real control rooms have callers who ring again and "
        "supervisors who step in.", "",
        "## Check against published figures", "",
        "- The CAG found that Odisha's 108 service took more than 30 minutes in 6.21 of 19.97 lakh attended cases (31%, 2019-22, whole state, all "
        f"emergencies). In the weekday scenario {min(r['over_30_min_pct'] for r in normal):g} to {max(r['over_30_min_pct'] for r in normal):g}% of "
        "simulated arrivals took that long. **The model is more optimistic than the audited service**, so compare policies with each other, not "
        "with real response times.", "",
        "## Limits", "",
        f"- About {c['incidents_per_day'] * c['days']:.0f} incidents per week: a single seed is noisy, so the ranges are wide.",
        "- The ambulances wait for crashes only. Real 108 units mostly carry other patients, so real availability is worse.",
        "- Static road speeds times a guessed factor; no traffic data. Hospital refusals and answer times are guesses.",
        "- Police-reported accidents only, estimated from district totals; no location-level data was found under an open licence.",
        "- No difference between weekdays and weekends is modelled: no source was found for it.", "",
        "File: `results/scenarios.csv` (one row per scenario and policy).", ""]), encoding="utf-8", newline="\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    cfg = policy("simulation")["calibrated"]
    tasks = [(s, seed) for s in cfg["scenarios"] for seed in range(1, cfg["seeds"] + 1)]
    runs: dict[str, dict[int, list[dict]]] = {s: {} for s in cfg["scenarios"]}
    with ProcessPoolExecutor(a.workers) as pool:
        for scenario, seed, rows in pool.map(one, tasks):
            runs[scenario][seed] = rows
    rows = table(runs)
    (ROOT / "results").mkdir(exist_ok=True)
    run.write_csv(ROOT / "results" / "scenarios.csv", rows)
    write_md(ROOT / "docs" / "simulation.md", rows)
    print("\n".join(reading(rows)) + "\n\nSIMULATION, not field data. Wrote results/scenarios.csv and docs/simulation.md")


if __name__ == "__main__":
    main()
