"""Admin edits of reference config, validated against safe ranges and written to the audit log.

YAML files stay the reference defaults; edits are stored in app_settings and applied over them in memory,
also after a restart. No editable value can switch escalation off: every SLA step keeps a time limit
and at least one escalation level.
"""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.config import policy
from app.errors import bad_request
from app.models import AppSetting, AuditLog
from app.services.clock import clock

KEY = "config_overrides"
WEIGHTS = ("eta", "capability_mismatch", "availability_penalty", "location_uncertainty", "stale_penalty")


def ranges() -> dict[str, tuple[float, float]]:
    r: dict[str, tuple[float, float]] = {"freshness.fresh_max_s": (10, 120), "freshness.delayed_max_s": (30, 600),
                                         "freshness.stale_max_s": (60, 1800), "scoring.decision.close_call_gap": (0, 600)}
    r |= {f"scoring.weights.{w}": ((0.1, 10) if w == "eta" else (0, 2000)) for w in WEIGHTS}
    for s in policy("sla")["steps"]:
        r[f"sla.{s['key']}.seconds"] = (10, 7200)
        r[f"sla.{s['key']}.max_level"] = (1, 5)  # minimum 1: escalation can never be disabled
    return r


def _slot(path: str) -> tuple[dict, str]:
    name, *rest = path.split(".")
    node = policy(name)
    if name == "sla":
        node = next(s for s in node["steps"] if s["key"] == rest[0])
        rest = rest[1:]
    for k in rest[:-1]:
        node = node[k]
    return node, rest[-1]


def current() -> dict[str, float]:
    return {p: _slot(p)[0][_slot(p)[1]] for p in ranges()}


def _apply(path: str, value: float) -> None:
    node, k = _slot(path)
    node[k] = int(value) if float(value).is_integer() else value


def set_value(db: Session, path: str, value: float, actor: str) -> float:
    rng = ranges().get(path)
    if not rng:
        raise bad_request(f"Not editable: {path}")
    lo, hi = rng
    if not lo <= value <= hi:
        raise bad_request(f"{path} must be between {lo} and {hi}")
    if path.startswith("freshness."):
        f = {**policy("freshness"), path.split(".")[1]: value}
        if not f["fresh_max_s"] < f["delayed_max_s"] < f["stale_max_s"]:
            raise bad_request("Freshness limits must stay in order: fresh < delayed < stale")
    old = current()[path]
    _apply(path, value)
    row = db.get(AppSetting, KEY) or AppSetting(key=KEY, value="{}")
    row.value = json.dumps({**json.loads(row.value), path: value})
    db.add(row)
    db.add(AuditLog(at=clock.now(), actor=actor, target=f"config:{path}", old_value=str(old), new_value=str(value)))
    db.commit()
    return value


def load_overrides(db: Session) -> None:
    """Startup: re-apply saved edits over the YAML defaults."""
    row = db.get(AppSetting, KEY)
    for path, value in (json.loads(row.value) if row else {}).items():
        if path in ranges():
            _apply(path, value)
