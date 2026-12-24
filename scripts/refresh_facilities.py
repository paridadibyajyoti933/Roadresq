"""One-off: list corridor hospitals, ambulance stations and fire stations from OpenStreetMap (Overpass API). Run by hand; never used at runtime.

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
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BBOX = (20.20, 85.72, 20.55, 85.97)  # south, west, north, east: same area as the road graph
URL = "https://overpass-api.de/api/interpreter"
UA = "RoadResQ-demo-facility-refresh/1.0 (educational prototype; run by hand)"


def main() -> int:
    s, w, n, e = BBOX
    box = f"({s},{w},{n},{e})"
    q = (f'[out:json][timeout:60];(nwr["amenity"="hospital"]{box};nwr["emergency"="ambulance_station"]{box};'
         f'nwr["amenity"="fire_station"]{box};);out center tags;')
    req = urllib.request.Request(URL, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        elements = json.load(r)["elements"]
    out, unnamed = [], 0
    for el in elements:
        lat, lon = (el["lat"], el["lon"]) if "lat" in el else (el["center"]["lat"], el["center"]["lon"])
        tags = el.get("tags", {})
        kind = ("ambulance_station" if tags.get("emergency") == "ambulance_station" else tags["amenity"])
        if not tags.get("name"):
            unnamed += 1
            continue
        out.append({"kind": kind, "osm": f"{el['type']}/{el['id']}", "name": tags["name"], "lat": round(lat, 5), "lon": round(lon, 5),
                    "emergency_tag": tags.get("emergency"), "last_verified": "never"})
    out.sort(key=lambda f: (f["kind"], f["name"]))
    doc = {"_note": f"Hospitals, ambulance stations and fire stations tagged in OpenStreetMap inside the corridor, fetched "
                    f"{date.today()}. Unverified: "
                    "names, positions and emergency tags may be wrong or out of date. Review by hand before use. "
                    "Data © OpenStreetMap contributors, ODbL 1.0.", "facilities": out}
    (ROOT / "data" / "facilities_osm.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{dict(Counter(f['kind'] for f in out))} written to data/facilities_osm.json; {unnamed} unnamed objects skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
