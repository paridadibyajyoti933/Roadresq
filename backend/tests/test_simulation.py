"""SIMULATION: the silent-crew rate is a config parameter and the acknowledgement breakdown adds up."""
from __future__ import annotations

import sys
from pathlib import Path

from app.config import policy

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "simulator" / "experiment"))
import run  # noqa: E402

PARTS = ("operator_s", "no_unit_wait_s", "reassign_wait_s", "crew_ack_s")


def test_silent_rate_comes_from_config():
    assert policy("simulation")["silent_rate"] == 0.15
    assert set(policy("simulation")["sensitivity"]["silent_rate"]) == {"zero", "low", "medium", "high"}


def test_no_silent_crews_means_nothing_stuck_and_parts_add_up():
    rows, _ = run.run_all(1, 30, silent_rate=0.0)
    assert all(r["ack_s"] is not None for r in rows)  # the baselines lose incidents only to silent crews
    for r in rows:
        assert abs(sum(r[k] for k in PARTS) - r["ack_s"]) < 1e-6

