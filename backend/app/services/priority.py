"""Transparent rule-based priority SUGGESTION. Not triage, not diagnosis. A human confirms."""
from __future__ import annotations

from app.config import policy
from app.models import Incident


def suggest(inc: Incident) -> tuple[str, str]:
    occupants = int((inc.source_payload or {}).get("occupants") or 0)
    for rule in policy("scoring")["priority_rules"]:
        w = rule["when"]
        if "min_injured" in w and inc.reported_injured_count < w["min_injured"]:
            continue
        if "source_in" in w and inc.source_type not in w["source_in"]:
            continue
        if "min_occupants" in w and occupants < w["min_occupants"]:
            continue
        return rule["priority"], f"Rule: {rule['reason']}"
    return "P3", "Rule: default"
