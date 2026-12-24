# Data notes

Everything in this folder is for a SIMULATED DEMO.

- `seed_resources.json`: synthetic ambulances, patrol and crane. Codes, bases and capabilities are invented.
  `sim_gps` drives the simulated GPS feed: `ok` (regular fixes), `stale` (fixes arrive 200 s late), `none` (never reports).
- `seed_facilities.json`: hospital names come from public listings. Coordinates are approximate and unverified.
  Capability tags and the scheme flag are **synthetic**. They are not real capability, bed or scheme data.
  Each facility has a `source`. `last_verified_at` stays empty, because nobody has verified this data; the UI shows "never".
- `facilities_osm.json`: hospitals and fire stations tagged in OpenStreetMap on the corridor (© OpenStreetMap contributors, ODbL 1.0),
  written by `scripts/refresh_facilities.py`. Last verified: never. For review only: the app does not load it. No ambulance station is mapped there.
- `graph/bbsr_ctc.json.gz`: drive road graph of Bhubaneswar–Cuttack from OpenStreetMap
  (© OpenStreetMap contributors, ODbL 1.0), built by `scripts/build_graph.py` with OSMnx.
  Edge travel time uses static speeds (OSM `maxspeed` or `config/speeds.yaml`). It has no live traffic.
- `scenarios/*.json`: scripted demo scenarios played through the real HTTP API by `simulator/scenario_runner`.
