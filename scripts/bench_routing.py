"""Routing benchmark and ranking snapshot (P8). Same method as the M3 figure: 40 seeded random origins, 13 targets.

Usage: python scripts/bench_routing.py [out.json]. Prints load time, uncached and cached search p50/p95,
and the unit order by road ETA for every seeded scenario location, so two versions can be compared.
"""
from __future__ import annotations

import glob
import json
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services import routing  # noqa: E402


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(q * len(xs)))], 1)


def main() -> int:
    t0 = time.perf_counter()
    p = routing.OsmGraphProvider(routing.settings.graph_path)
    load_ms = (time.perf_counter() - t0) * 1000
    units = json.loads((ROOT / "data" / "seed_resources.json").read_text())["resources"]
    units = [u for u in units if u.get("lat") is not None][:13]
    targets = [(u["lat"], u["lon"]) for u in units]
    rnd = random.Random(42)
    origins = [(rnd.uniform(20.25, 20.48), rnd.uniform(85.78, 85.93)) for _ in range(40)]
    cold, warm = [], []
    for o in origins:
        p._cache.clear()
        t = time.perf_counter(); p.matrix(o, targets, "to_origin", with_path=True); cold.append((time.perf_counter() - t) * 1000)
        t = time.perf_counter(); p.matrix(o, targets, "to_origin", with_path=True); warm.append((time.perf_counter() - t) * 1000)
    ranking = {}
    for f in sorted(glob.glob(str(ROOT / "data" / "scenarios" / "[0-9]*.json"))):
        v = json.loads(Path(f).read_text())["vars"]
        legs = p.matrix((v["lat"], v["lon"]), targets, "to_origin").legs
        order = sorted((round(lg.eta_s), units[i]["code"]) for i, lg in enumerate(legs) if lg)
        ranking[Path(f).stem] = [c for _, c in order]
    out = {"graph_load_ms": round(load_ms), "nodes": len(p.pos), "targets": len(targets), "origins": len(origins),
           "uncached_ms": {"p50": pct(cold, .5), "p95": pct(cold, .95)},
           "cached_ms": {"p50": pct(warm, .5), "p95": pct(warm, .95)}, "ranking": ranking}
    print(json.dumps({k: v for k, v in out.items() if k != "ranking"}))
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
