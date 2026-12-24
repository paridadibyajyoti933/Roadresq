"""SIMULATION sensitivity: how the comparison moves with the silent-crew rate. Settings: config/simulation.yaml.

Usage: python simulator/experiment/sensitivity.py [--workers 8]
Writes results/sensitivity.csv and docs/simulation_sensitivity.md. The policies are those of run.py, unchanged.
Every delay and failure rate is an ASSUMPTION, not field data.
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402
from run import BASELINE, POLICIES, ROAD, ROADRESQ, ROOT  # noqa: E402

from app.config import policy  # noqa: E402

PARTS = ("operator_s", "no_unit_wait_s", "reassign_wait_s", "crew_ack_s")
PART_LABELS = {"operator_s": "Operator reads and prioritises the report", "no_unit_wait_s": "Waiting for an eligible unit",
               "reassign_wait_s": "Waiting out a silent or slow crew, then reassigning", "crew_ack_s": "Crew acknowledges the final dispatch"}


def one(task: tuple[str, float, int, int]) -> tuple[str, int, list[dict]]:
    setting, rate, seed, n = task
    rows, _ = run.run_all(seed, n, rate)
    keep = ("policy", "incident", "ack_s", "arrive_s", "attempts", *PARTS)
    for r in rows:  # self-check: the parts add up to the acknowledgement time
        assert r["ack_s"] is None or abs(sum(r[k] for k in PARTS) - r["ack_s"]) < 1e-6, r
    return setting, seed, [{k: r[k] for k in keep} for r in rows]


def med(xs: list[float]) -> float:
    return statistics.median(xs) if xs else float("nan")


def summarise(runs: dict[str, dict[int, list[dict]]], rates: dict[str, float]) -> list[dict]:
    out = []
    for setting, by_seed in runs.items():
        for p in POLICIES:
            stuck, ack, arrive = [], [], []
            for rows in by_seed.values():
                mine = [r for r in rows if r["policy"] == p]
                stuck.append(sum(r["ack_s"] is None for r in mine))
                ack.append(med([r["ack_s"] for r in mine if r["ack_s"] is not None]))
                arrive.append(med([r["arrive_s"] for r in mine if r["arrive_s"] is not None]))
            out.append({"setting": setting, "silent_rate": rates[setting], "policy": p, "seeds": len(by_seed),
                        "stuck_median": med(stuck), "stuck_min": min(stuck), "stuck_max": max(stuck),
                        "ack_median_s": round(med(ack), 1), "ack_min_s": round(min(ack), 1), "ack_max_s": round(max(ack), 1),
                        "arrival_median_s": round(med(arrive), 1), "arrival_min_s": round(min(arrive), 1),
                        "arrival_max_s": round(max(arrive), 1)})
    return out


def breakdown(by_seed: dict[int, list[dict]]) -> dict:
    """Why RoadResQ's median acknowledgement is slower than the straight-line baseline, pooled over seeds."""
    pooled = {p: {} for p in POLICIES}
    for seed, rows in by_seed.items():
        for r in rows:
            pooled[r["policy"]][(seed, r["incident"])] = r
    acked = {p: {k for k, r in d.items() if r["ack_s"] is not None} for p, d in pooled.items()}
    common = acked[BASELINE] & acked[ROAD] & acked[ROADRESQ]
    rq, base = pooled[ROADRESQ], pooled[BASELINE]
    rescued = acked[ROADRESQ] - acked[BASELINE]
    no_reassign = [rq[k]["ack_s"] for k in common if rq[k]["reassign_wait_s"] == 0]
    reassigned = [k for k in common if rq[k]["reassign_wait_s"] > 0]
    return {
        "n_incidents": len(rq), "n_common": len(common), "n_rescued": len(rescued),
        "median_all": {p: med([pooled[p][k]["ack_s"] for k in acked[p]]) for p in POLICIES},
        "median_common": {p: med([pooled[p][k]["ack_s"] for k in common]) for p in POLICIES},
        "median_rescued": med([rq[k]["ack_s"] for k in rescued]),
        "mean_parts": {p: {part: statistics.fmean(pooled[p][k][part] for k in common) for part in PARTS} for p in (BASELINE, ROADRESQ)},
        "share_reassigned": 100 * len(reassigned) / len(common),
        "median_no_reassign": med(no_reassign), "median_reassigned": med([rq[k]["ack_s"] for k in reassigned]),
        "share_no_unit_wait": 100 * sum(rq[k]["no_unit_wait_s"] > 0 for k in common) / len(common),
    }


def fmt_breakdown(b: dict) -> list[str]:
    a, c, mp = b["median_all"], b["median_common"], b["mean_parts"]
    gap = {part: mp[ROADRESQ][part] - mp[BASELINE][part] for part in PARTS}
    lines = [
        f"Pooled over all seeds: {b['n_incidents']} incidents per policy.",
        "",
        "| Step | Baseline (straight line) | RoadResQ |",
        "|---|---|---|",
        f"| Median acknowledgement, every acknowledged incident (the reported figure) | {a[BASELINE]:.1f} s | {a[ROADRESQ]:.1f} s |",
        f"| Median acknowledgement, only the {b['n_common']} incidents acknowledged under all three policies | {c[BASELINE]:.1f} s | {c[ROADRESQ]:.1f} s |",
        f"| Median acknowledgement of the {b['n_rescued']} incidents only RoadResQ acknowledged (stuck in the baseline) | not acknowledged | {b['median_rescued']:.1f} s |",
        "",
        f"Mean seconds per step, same {b['n_common']} incidents (means add up to the total; medians do not):",
        "",
        "| Step | Baseline | RoadResQ | Difference |",
        "|---|---|---|---|",
        *[f"| {PART_LABELS[part]} | {mp[BASELINE][part]:.1f} | {mp[ROADRESQ][part]:.1f} | {gap[part]:+.1f} |" for part in PARTS],
        f"| Total (report to acknowledgement) | {sum(mp[BASELINE].values()):.1f} | {sum(mp[ROADRESQ].values()):.1f} | {sum(gap.values()):+.1f} |",
        "",
        f"- RoadResQ waited out and replaced a crew on {b['share_reassigned']:.1f}% of these incidents: median acknowledgement "
        f"{b['median_no_reassign']:.1f} s without a reassignment, {b['median_reassigned']:.1f} s with one. A crew that would have answered "
        "after more than 75 s is also replaced, which can cost time.",
        f"- RoadResQ waited for an eligible unit (capability or GPS filters) on {b['share_no_unit_wait']:.1f}% of these incidents.",
        "- \"Crew acknowledges\" differs because RoadResQ often picks a different unit, and each unit draws its own answer time.",
        "- The operator step is the same draw for every policy. The decision checks of the real app (location, injured count, "
        "callback number before a non-P1 assignment) are NOT modelled; they would add a few seconds to RoadResQ only "
        "(3 to 15 s in the P4 browser walkthrough, STATUS.md).",
    ]
    return lines


def write_md(path: Path, table: list[dict], rates: dict[str, float], cfg: dict, bds: dict[str, dict]) -> None:
    by = {(r["setting"], r["policy"]): r for r in table}
    rows = [f"| {s} ({rates[s]:.2f}) | {POLICIES[p]} | {by[s, p]['stuck_median']:g} ({by[s, p]['stuck_min']}–{by[s, p]['stuck_max']}) | "
            f"{by[s, p]['ack_median_s']:.1f} ({by[s, p]['ack_min_s']:.1f}–{by[s, p]['ack_max_s']:.1f}) | "
            f"{by[s, p]['arrival_median_s']:.0f} ({by[s, p]['arrival_min_s']:.0f}–{by[s, p]['arrival_max_s']:.0f}) |"
            for s in rates for p in POLICIES]
    reading = []
    for s in rates:
        rq, b, rd = by[s, ROADRESQ], by[s, BASELINE], by[s, ROAD]
        best_base = min(b["stuck_median"], rd["stuck_median"])
        if rq["stuck_median"] < best_base:
            own = f"RoadResQ left a median of {rq['stuck_median']:g} incidents without an owner, the baselines {b['stuck_median']:g} and {rd['stuck_median']:g}."
        else:
            own = (f"**No advantage on ownership:** RoadResQ left {rq['stuck_median']:g}, the baselines {b['stuck_median']:g} and "
                   f"{rd['stuck_median']:g}.")
        reading.append(f"- **{s} ({rates[s]:.2f}):** {own} Median acknowledgement {rq['ack_median_s'] - b['ack_median_s']:+.1f} s "
                       f"and median arrival {rq['arrival_median_s'] - b['arrival_median_s']:+.0f} s against the straight-line baseline.")
    slower = [s for s in rates if by[s, ROADRESQ]["arrival_median_s"] > by[s, BASELINE]["arrival_median_s"]]
    later_arrival = [f"- Median arrival is later with RoadResQ than with the straight-line baseline in {len(slower)} of {len(rates)} "
                     "settings, because it often sends a capable unit that is farther away and serves every incident."]
    m = {k: v for k, v in run.__dict__.items() if k.isupper() and not k.startswith(("POLICIES", "COLORS", "SLA_LABELS"))}
    text = [
        "# Simulation sensitivity",
        "",
        "SIMULATION with invented delays and failure rates. Not field data. It does not show faster ambulances or lives saved.",
        "Generated by `scripts/sim_sensitivity` (`simulator/experiment/sensitivity.py`); do not edit by hand.",
        "",
        "## Question",
        "",
        "The comparison in [metrics_method.md](metrics_method.md) depends on one assumption above all: how often a crew never answers "
        "a dispatch (the silent rate). The baselines never notice a silent crew; RoadResQ replaces it after the acknowledgement limit. "
        "This run varies that rate and keeps everything else fixed. RoadResQ's logic is the same as in the published run.",
        "",
        "## Parameters",
        "",
        f"- Silent rate (`config/simulation.yaml`, `silent_rate`; the same crews serve every policy): "
        + ", ".join(f"{s} {v:.2f}" for s, v in rates.items()) + ".",
        "  - zero: a control. With no silent crews the baselines should leave nothing stuck.",
        "  - low 0.05: a well-run service where 1 dispatch in 20 goes unanswered.",
        "  - medium 0.15: the value used in the published run.",
        "  - high 0.30: a stressed service (night shifts, poor mobile coverage).",
        "  - All four values are guesses. We have no field data on unanswered dispatches.",
        f"- Seeds 1 to {cfg['seeds']} per setting, {cfg['incidents']} incidents per seed, three policies on the same incidents, crews and luck.",
        f"- Other assumptions (unchanged, `simulator/experiment/run.py`): incidents every {m['MEAN_GAP_S'] / 60:.0f} min on average (Poisson); "
        f"priority mix {m['PRIORITY']}; crew answer time lognormal, median {m['ACK_S'][0]} s; turnout median {m['TURNOUT_S'][0]} s; "
        f"GPS fresh/stale/unavailable {m['GPS']}; operator {m['OPERATOR_S'][0]}–{m['OPERATOR_S'][1]} s; road time = static ETA × "
        f"{m['ROAD_NOISE'][0]}–{m['ROAD_NOISE'][1]} (no traffic data); RoadResQ reassigns {m['REASSIGN_S']} s after the 60 s limit and "
        f"overrides its filters after {m['OVERRIDE_S']} s with no eligible unit; a baseline silent unit stays busy {m['RESET_S'] // 60} min.",
        "",
        "## Results",
        "",
        "Without an owner: incidents never acknowledged, out of 100 (median over seeds, min–max). Acknowledgement and arrival: median over "
        "seeds of each seed's median, in seconds from the report (min–max of the seed medians). Medians cover only incidents that reached "
        "that step, so the baselines' stuck incidents are left out of their medians.",
        "",
        "| Silent rate | Policy | Without an owner | Median acknowledgement, s | Median arrival, s |",
        "|---|---|---|---|---|",
        *rows,
        "",
        "## Why RoadResQ acknowledges later (medium setting)",
        "",
        *fmt_breakdown(bds["medium"]),
        "",
        "## Plain reading",
        "",
        *reading,
        "- Where RoadResQ leaves fewer incidents without an owner, the gap grows with the silent rate. This follows from the design: the "
        "baselines, as the brief defines them, have no timeout. Real services have callers who ring again and supervisors who step in, "
        "so a real baseline would do better than this one.",
        "- RoadResQ is not faster. Its median acknowledgement is slower, mostly because it waits out silent or slow crews (75 s each) "
        "and waits for a unit that passes its capability and GPS filters; a smaller part is that it serves incidents the baselines drop, "
        "which are slow and are left out of the baseline medians (see the breakdown).",
        *later_arrival,
        "- One city, 10 available units, synthetic incidents. No confidence intervals beyond the min–max across seeds.",
        "",
        "Files: `results/sensitivity.csv` (one row per setting and policy).",
        "",
    ]
    path.write_text("\n".join(text), encoding="utf-8", newline="\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    cfg = policy("simulation")["sensitivity"]
    rates = cfg["silent_rate"]
    tasks = [(s, r, seed, cfg["incidents"]) for s, r in rates.items() for seed in range(1, cfg["seeds"] + 1)]
    runs: dict[str, dict[int, list[dict]]] = {s: {} for s in rates}
    with ProcessPoolExecutor(a.workers) as pool:
        for setting, seed, rows in pool.map(one, tasks):
            runs[setting][seed] = rows
    table = summarise(runs, rates)
    (ROOT / "results").mkdir(exist_ok=True)
    with (ROOT / "results" / "sensitivity.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(table[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(table)
    bds = {s: breakdown(runs[s]) for s in rates}
    write_md(ROOT / "docs" / "simulation_sensitivity.md", table, rates, cfg, bds)
    print("SIMULATION sensitivity. Assumed delays and failure rates; not field data.\n")
    print(f"{'setting':<14}{'policy':<20}{'stuck med (min-max)':>22}{'ack med s':>12}{'arrival med s':>15}")
    for r in table:
        print(f"{r['setting'] + ' ' + str(r['silent_rate']):<14}{r['policy']:<20}"
              f"{str(r['stuck_median']) + ' (' + str(r['stuck_min']) + '-' + str(r['stuck_max']) + ')':>22}"
              f"{r['ack_median_s']:>12}{r['arrival_median_s']:>15}")
    for s in rates:
        print(f"\nWhy RoadResQ acknowledges later, {s} ({rates[s]}):")
        print("\n".join(fmt_breakdown(bds[s])))
    print("\nWrote results/sensitivity.csv and docs/simulation_sensitivity.md")


if __name__ == "__main__":
    main()
