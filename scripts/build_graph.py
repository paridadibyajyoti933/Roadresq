"""Build the Bhubaneswar-Cuttack drive graph from OpenStreetMap (ODbL) with OSMnx.

Output: data/graph/bbsr_ctc.json.gz -- compact {nodes:[[id,lat,lon]], edges:[[u,v,len_m,time_s,shape]]}.
shape: flat [lat,lon,...] of the bend points between u and v (empty for a straight edge), so routes follow the road.
The new file replaces the old one only after it was written completely; the old one is kept as .bak.
Edge time = length / speed; speed from OSM maxspeed tag, else config/speeds.yaml class default.
Static road speeds only: no live traffic.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "graph" / "bbsr_ctc.json.gz"
# (west, south, east, north)
BBOX = (85.72, 20.20, 85.97, 20.55)


def speed_kmh(data: dict, speeds: dict) -> float:
    ms = data.get("maxspeed")
    if isinstance(ms, list):
        ms = ms[0]
    if ms:
        m = re.match(r"\s*(\d+)", str(ms))
        if m and 5 <= int(m.group(1)) <= 130:
            return float(m.group(1))
    hw = data.get("highway")
    if isinstance(hw, list):
        hw = hw[0]
    return float(speeds["classes"].get(hw, speeds["default_kmh"]))


def main() -> int:
    import osmnx as ox

    speeds = yaml.safe_load((ROOT / "config" / "speeds.yaml").read_text())
    print(f"Downloading OSM drive network for bbox {BBOX} ...")
    g = ox.graph_from_bbox(BBOX, network_type="drive", simplify=True)
    nodes = [[int(n), round(d["y"], 6), round(d["x"], 6)] for n, d in g.nodes(data=True)]
    edges = []
    for u, v, d in g.edges(data=True):
        length = float(d.get("length", 0.0))
        t = length / (speed_kmh(d, speeds) / 3.6)
        shape = [c for x, y in list(d["geometry"].coords)[1:-1] for c in (round(y, 5), round(x, 5))] if "geometry" in d else []
        edges.append([int(u), int(v), round(length, 1), round(t, 2), shape])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        "source": "OpenStreetMap contributors (ODbL), downloaded via OSMnx",
        "bbox_wsen": BBOX,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "speeds": "OSM maxspeed tag else config/speeds.yaml class default; static, no live traffic",
    }
    tmp = OUT.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump({"meta": meta, "nodes": nodes, "edges": edges}, f, separators=(",", ":"))
    if OUT.exists():
        OUT.replace(OUT.with_suffix(".gz.bak"))  # previous graph kept as a fallback
    tmp.replace(OUT)
    print(f"Wrote {OUT} nodes={len(nodes)} edges={len(edges)} size={OUT.stat().st_size/1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
