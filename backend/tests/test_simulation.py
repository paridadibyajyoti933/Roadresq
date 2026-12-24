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



def test_calibrated_week_is_reproducible_and_on_the_corridor():
    import scenarios
    from app.services.geo import haversine_m
    p = scenarios.params("weekday_normal")
    weeks = [scenarios.week(s, p) for s in range(1, 31)]
    assert weeks[0] == scenarios.week(1, p) != weeks[1]
    per_day = sum(map(len, weeks)) / (30 * p["days"])
    assert abs(per_day - p["incidents_per_day"]) < 0.4  # 4 standard errors
    assert all(20.24 < i["pos"][0] < 20.51 and 85.77 < i["pos"][1] < 85.95 for w in weeks for i in w)
    assert haversine_m(*p["corridor"][0], *p["corridor"][1]) > 25_000
    night = scenarios.week(1, scenarios.params("night_low_visibility"))
    assert all(not 6 <= i["at"] / 3600 % 24 < 18 for i in night)


def test_calibrated_policies_share_luck_and_steps_are_in_order():
    import scenarios
    rows = scenarios.play("unit_shortage", 2)
    assert rows == scenarios.play("unit_shortage", 2)
    for r in rows:
        if r["ack_s"] is not None:
            assert r["ack_s"] < r["depart_s"] < r["arrive_s"] < r["accept_s"] < r["deliver_s"], r
    by = {p: {r["incident"]: r for r in rows if r["policy"] == p} for p in run.POLICIES}
    assert by[run.ROADRESQ].keys() == by[run.BASELINE].keys()
    assert all(r["ack_s"] is not None for r in by[run.ROADRESQ].values())


def test_calibrated_config_matches_its_derivation():
    c = policy("simulation")["calibrated"]
    assert round((1189 + 855) * 2358 / 6142 / 366, 2) == c["incidents_per_day"]
    import math
    mean = lambda m, s: m * math.exp(s * s / 2)  # noqa: E731
    assert abs(sum(c["operator_s"]) / 2 + mean(*c["ack_s"]) + mean(*c["turnout_s"]) - 3.53 * 60) < 2
    assert abs(sum(c["scene_s"]) / 2 / 60 - 12.12) < 0.02 and abs(sum(c["handover_s"]) / 2 / 60 - 10.85) < 0.02
