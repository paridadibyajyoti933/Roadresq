"""Write docs/openapi.json: the intake and status endpoints a partner system would use.

  python scripts/export_openapi.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "docs" / "openapi.json"
PATHS = ["/api/auth/login", "/api/adapters/sim112", "/api/adapters/ais140", "/api/adapters/sensor-msd", "/api/public/sos",
         "/api/public/sos/{key}/status", "/api/public/sos/{key}/details", "/api/incidents/{incident_id}",
         "/api/incidents/{incident_id}/timeline", "/api/health"]
ERROR = {"type": "object", "required": ["error"], "properties": {"error": {
    "type": "object", "required": ["code", "message"], "properties": {"code": {"type": "string"}, "message": {"type": "string"}, "details": {}}}}}


def contract(app) -> dict:
    doc = json.loads(json.dumps(app.openapi()))
    doc["info"]["title"] = "RoadResQ intake and status API (SIMULATED DEMO)"
    doc["paths"] = {p: doc["paths"][p] for p in PATHS}
    error = {"description": "Error; codes in docs/integration.md", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Error"}}}}
    for ops in doc["paths"].values():
        for op in ops.values():
            op["responses"].pop("422", None)  # FastAPI describes its own default body here, not the one this API sends
            op["responses"]["4XX"] = op["responses"]["5XX"] = error
    schemas, keep, text = doc["components"]["schemas"], {"Error": ERROR}, json.dumps(doc["paths"])
    while new := set(re.findall(r"#/components/schemas/(\w+)", text)) - set(keep):
        keep |= {k: schemas[k] for k in new}
        text = json.dumps(keep)
    doc["components"] = {"schemas": dict(sorted(keep.items())), "securitySchemes": {"bearer": {"type": "http", "scheme": "bearer"}}}
    for p, ops in doc["paths"].items():
        if not p.startswith(("/api/public/", "/api/health", "/api/auth/login")):
            for op in ops.values():
                op["security"] = [{"bearer": []}]
    return doc


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "backend"))
    from app.main import app
    FILE.write_text(json.dumps(contract(app), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {FILE}")
