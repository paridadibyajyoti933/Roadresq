# Decisions

Simplest option that obeys the hard rules (brief section 2), recorded as made.

| # | Decision | Why |
|---|----------|-----|
| 1 | Python 3.12 in the venv (brief says 3.11). | Installed interpreter; code uses nothing 3.12-only beyond 3.11 features. |
| 2 | Road graph stored as compact gzipped JSON (`data/graph/bbsr_ctc.json.gz`, ~1 MB) instead of GraphML. | Small enough to commit; loads without OSMnx at runtime, so only `build_graph` needs OSMnx. |
| 3 | Signed tokens are HMAC-signed JSON (stdlib), not a JWT library. | No extra dependency; demo-only accounts. |
| 4 | SSE auth by `?token=` query parameter. | Browser `EventSource` cannot send headers. Tokens therefore appear in access logs: acceptable for synthetic demo only. |
| 5 | In-process pub/sub bus; events published only after the DB commit. | No Redis allowed; a rolled-back change never reaches the dashboard. Single-process only. |
| 6 | Frontend uses a ~10-line hash router instead of react-router. | Five pages; no dependency needed. |
| 7 | Dashboard upserts a single incident on each `incident.updated` event (GET by id) rather than pushing full rows over SSE. | One source of truth (the REST view, role-checked); SSE stays tiny. |
| 8 | `maplibre-gl` excluded from Vite dependency pre-bundling. | Its ESM build loads its worker by relative URL; pre-bundling broke it ("Worker failed to load"). |
| 9 | Session token kept in `localStorage`. | Demo with synthetic accounts; would be an httpOnly cookie in production. |
| 10 | Map tiles from tile.openstreetmap.org (needs internet). Everything else runs offline. | Brief requires OSM raster tiles with attribution; no offline tile server in scope. |
