"""Shift report: counts and medians for the cases reported in a period. Every figure comes from incident_events only."""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime
from statistics import median
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import IncidentEvent
from app.services.clock import clock, iso
from app.services.state_machine import TERMINAL

# Status map: the plain label of each milestone, and the event that proves it.
STEPS = [
    ("verified", "Report verified", lambda e: e.event_type == "VERIFICATION_RECORDED" and e.new_value == "VERIFIED"),
    ("dispatched", "Dispatch sent", lambda e: _state(e) == "DISPATCHED"),
    ("acknowledged", "Crew acknowledged", lambda e: _state(e) == "ACKNOWLEDGED"),
    ("on_scene", "On scene", lambda e: _state(e) == "ON_SCENE"),
    ("hospital_accepted", "Hospital accepted", lambda e: e.event_type == "REFERRAL_ACCEPTED"),
    ("closed", "Case closed", lambda e: _state(e) == "CLOSED"),
]
NOTE = "Prototype on simulated cases, not real service levels."


def _state(e: IncidentEvent) -> str | None:
    return e.new_value if e.field == "workflow_state" else None


def events(db: Session, start: datetime | None = None, end: datetime | None = None,
           incident_id: int | None = None) -> Iterable[IncidentEvent]:
    q = select(IncidentEvent).order_by(IncidentEvent.id)
    if incident_id is not None:
        q = q.where(IncidentEvent.incident_id == incident_id)
    if start:
        q = q.where(IncidentEvent.at >= start)
    if end:
        q = q.where(IncidentEvent.at < end)
    return db.scalars(q)


def build(db: Session, start: datetime, end: datetime) -> dict[str, Any]:
    """Cases whose report arrived in [start, end). Their later events count too, up to now."""
    created = {e.incident_id: e.at for e in events(db, start, end) if e.event_type == "INCIDENT_CREATED"}
    cases: dict[int, list[IncidentEvent]] = defaultdict(list)
    for e in events(db, start):  # the later steps of these cases may fall after the period
        if e.incident_id in created:
            cases[e.incident_id].append(e)
    took: dict[str, list[float]] = {key: [] for key, _, _ in STEPS}
    c = dict.fromkeys(("escalations", "timers", "exceptions", "duplicates", "unowned", "unowned_open", "fast_forward"), 0)
    for i, evs in cases.items():
        for key, _, proves in STEPS:
            if hit := next((e for e in evs if proves(e)), None):
                took[key].append((hit.at - created[i]).total_seconds())
        states = {_state(e) for e in evs}
        escalated = [e for e in evs if e.event_type == "ESCALATED"]
        c["escalations"] += len(escalated)
        c["timers"] += len({e.data["task_id"] for e in escalated if e.role == "system"})
        c["exceptions"] += "CLOSED" in states and any(e.event_type == "CLOSURE_EXCEPTION" for e in evs)
        c["duplicates"] += any(e.event_type == "DUPLICATE_FLAGGED" and e.field == "dup_status" for e in evs)
        c["unowned"] += "ACKNOWLEDGED" not in states
        c["unowned_open"] += "ACKNOWLEDGED" not in states and not states & TERMINAL
        c["fast_forward"] += any("playback_speed" in (e.data or {}) for e in evs)
    counts = [
        ("cases", "Cases reported", len(cases)),
        ("timers_passed", "Timers passed", c["timers"]),
        ("escalations", "Escalations", c["escalations"]),
        ("closed_with_exception", "Cases closed with a justified exception", c["exceptions"]),
        ("duplicate_flags", "Reports flagged as a possible duplicate", c["duplicates"]),
        ("never_owned", "Cases no crew ever acknowledged", c["unowned"]),
        ("never_owned_open", "of these, still open", c["unowned_open"]),
        ("fast_forward", "Cases with units in fast-forward (times too short)", c["fast_forward"]),
    ]
    return {"from": iso(start), "to": iso(end), "generated_at": iso(clock.now()), "note": NOTE,
            "steps": [{"key": k, "label": label, "count": len(took[k]),
                       "median_s": round(median(took[k]), 1) if took[k] else None} for k, label, _ in STEPS],
            "counts": [{"key": k, "label": label, "count": n} for k, label, n in counts]}


def to_csv(rows: Iterable[Iterable[Any]]) -> str:
    """Text that a spreadsheet would run as a formula is quoted: case text comes from the public."""
    out = io.StringIO()
    csv.writer(out, lineterminator="\r\n").writerows(
        [f"'{v}" if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v for v in row] for row in rows)
    return "\ufeff" + out.getvalue()  # the byte-order mark lets Excel read UTF-8


def table(r: dict[str, Any]) -> list[list[Any]]:
    return [["Measure", "Cases", "Median seconds from the report"],
            *[[s["label"], s["count"], "" if s["median_s"] is None else s["median_s"]] for s in r["steps"]],
            *[[c["label"], c["count"], ""] for c in r["counts"]]]


def report_csv(r: dict[str, Any]) -> str:
    return to_csv([["RoadResQ shift report"], ["From (UTC)", r["from"]], ["To (UTC)", r["to"]],
                   ["Generated (UTC)", r["generated_at"]], ["Note", r["note"]], [], *table(r)])


def report_pdf(r: dict[str, Any]) -> bytes:
    from matplotlib.backends.backend_pdf import FigureCanvasPdf  # slow import, needed only here
    from matplotlib.figure import Figure
    fig = Figure(figsize=(8.27, 11.69))  # A4
    fig.text(0.08, 0.94, "RoadResQ shift report", fontsize=18, fontweight="bold")
    fig.text(0.08, 0.90, f"Cases reported from {r['from']} to {r['to']} (UTC)\nGenerated {r['generated_at']}. {r['note']}", fontsize=9)
    ax = fig.add_axes((0.08, 0.40, 0.84, 0.47))
    ax.axis("off")
    head, *rows = table(r)
    t = ax.table(cellText=rows, colLabels=head, loc="upper left", cellLoc="left", colWidths=[0.58, 0.12, 0.30])
    t.auto_set_font_size(False)
    t.set_fontsize(9)
    t.scale(1, 1.6)
    fig.text(0.08, 0.36, "All figures are calculated from the append-only case record. Times run from the arrival of the report.\n"
                         "In a real emergency, dial 112.", fontsize=8)
    out = io.BytesIO()
    FigureCanvasPdf(fig).print_pdf(out)
    return out.getvalue()
