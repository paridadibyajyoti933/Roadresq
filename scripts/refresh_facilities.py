"""One-off: list corridor hospitals from OpenStreetMap (Overpass API). Run by hand; never used at runtime.

Writes data/facilities_osm.json for a person to review. It does NOT replace data/seed_facilities.json.
Every entry gets last_verified = never and no capability: OSM tags say nothing reliable about trauma care.
One query per run with a descriptive User-Agent, per the Overpass and OSM usage policies.
Data © OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright).
"""
from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BBOX = (20.20, 85.72, 20.55, 85.97)  # south, west, north, east: same area as the road graph
URL = "https://overpass-api.de/api/interpreter"
UA = "RoadResQ-demo-facility-refresh/1.0 (educational prototype; run by hand)"


def main() -> int:
    s, w, n, e = BBOX
    q = f'[out:json][timeout:60];nwr["amenity"="hospital"]({s},{w},{n},{e});out center tags;'
    req = urllib.request.Request(URL, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        elements = json.load(r)["elements"]
    out = []
    for el in elements:
        lat, lon = (el["lat"], el["lon"]) if "lat" in el else (el["center"]["lat"], el["center"]["lon"])
        name = el.get("tags", {}).get("name")
        if not name:
            continue
        out.append({"osm": f"{el['type']}/{el['id']}", "name": name, "lat": round(lat, 5), "lon": round(lon, 5),
                    "emergency_tag": el["tags"].get("emergency"), "last_verified": "never"})
    out.sort(key=lambda f: f["name"])
    doc = {"_note": f"Hospitals tagged in OpenStreetMap inside the corridor, fetched {date.today()}. Unverified: "
                    "names, positions and emergency tags may be wrong or out of date. Review by hand before use. "
                    "Data © OpenStreetMap contributors, ODbL 1.0.", "facilities": out}
    (ROOT / "data" / "facilities_osm.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(out)} named hospitals written to data/facilities_osm.json (of {len(elements)} OSM objects)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
