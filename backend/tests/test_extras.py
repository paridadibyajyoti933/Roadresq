"""P9 extras: phone GPS (A), reach area (B), dark-mode contrast (C), admin read-only and edits (E)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.config import policy
from app.db import SessionLocal
from app.services import admin_config, sim_gps
from app.services.clock import clock
from tests.conftest import auth
from tests.test_response import get


@pytest.fixture()
def restore_config():
    yield
    policy.cache_clear()  # edits live in memory; reload the YAML defaults for other tests


def test_phone_gps_stops_simulated_feed_and_goes_stale(client):
    crew = auth(client, "resp-nhai-amb-01")
    unit = next(r for r in get(client, crew, "/resources") if r["code"] == "NHAI-AMB-01")
    r = client.patch(f"/api/resources/{unit['id']}/location", headers=crew,
                     json={"lat": 20.33, "lon": 85.88, "source": "device"})
    assert r.status_code == 200 and r.json()["freshness"] == "FRESH"
    clock.advance(policy("freshness")["stale_max_s"] - 10)
    with SessionLocal() as db:
        sim_gps.tick(db)  # must not refresh a phone-reported unit
    unit = next(r for r in get(client, crew, "/resources") if r["code"] == "NHAI-AMB-01")
    assert unit["freshness"] == "STALE" and unit["last_lat"] == 20.33


def test_reach_area_is_one_cached_search(client, op):
    unit = next(r for r in get(client, op, "/resources") if r["last_lat"] is not None)
    a = get(client, op, f"/resources/{unit['id']}/reach")
    b = get(client, op, f"/resources/{unit['id']}/reach")
    assert a["segments"] and len(a["segments"][0]) == 4 and "no traffic" in a["note"]
    assert a["segments"] == b["segments"] and b["ms"] <= a["ms"]
    assert client.get(f"/api/resources/{unit['id']}/reach", headers=auth(client, "responder1")).status_code == 403


def _hex(c: str) -> tuple[float, ...]:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))


def contrast(a: str, b: str) -> float:
    def lum(c):
        r, g, bl = (x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in _hex(c))
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_text_contrast_meets_wcag_aa_in_both_themes():
    styles = Path(__file__).resolve().parents[2] / "frontend/src/styles"
    var = r"--([\w-]+):\s*(#[0-9a-fA-F]{6})"
    light = dict(re.findall(var, (styles / "tokens.css").read_text()))
    dark_block = (styles / "app.css").read_text().split("[data-theme=dark] {")[1].split("}")[0]
    dark = {**light, **dict(re.findall(var, dark_block))}
    pairs = [("ink", "bg"), ("ink", "surface"), ("ink-2", "surface"), ("accent", "surface"), ("danger", "surface"),
             ("warn-ink", "warn-bg"), ("ok", "surface")]
    for theme, v in (("light", light), ("dark", dark)):
        for fg, bg in pairs:
            assert contrast(v[fg], v[bg]) >= 4.5, (theme, fg, bg, round(contrast(v[fg], v[bg]), 2))
    assert contrast("#0f1216", dark["accent"]) >= 4.5 and contrast("#ffffff", light["accent"]) >= 4.5  # button text


def test_admin_read_only_overview(client):
    o = get(client, auth(client, "admin1"), "/admin/overview")
    assert o["units"] and o["facilities"] and o["config"] and "latency" in o and o["audit"] == []
    assert client.get("/api/admin/overview", headers=auth(client, "operator1")).status_code == 403


def test_config_edit_validated_and_audited(client, restore_config):
    admin = auth(client, "admin1")
    p = lambda path, v: client.patch("/api/admin/config", headers=admin, json={"path": path, "value": v})  # noqa: E731
    assert p("sla.alert_accepted.max_level", 0).status_code == 400  # escalation can never be disabled
    assert p("sla.alert_accepted.seconds", 0).status_code == 400
    assert p("freshness.fresh_max_s", 200).status_code == 400  # out of range
    assert p("freshness.delayed_max_s", 20 + 10).status_code == 400  # would break fresh < delayed
    assert p("scoring.weights.unknown", 1).status_code == 400
    assert p("sla.alert_accepted.seconds", 90).status_code == 200
    assert next(s for s in policy("sla")["steps"] if s["key"] == "alert_accepted")["seconds"] == 90
    a = get(client, admin, "/admin/overview")["audit"][0]
    assert (a["actor"], a["target"], a["old_value"], a["new_value"]) == ("admin1", "config:sla.alert_accepted.seconds", "60", "90.0")
    policy.cache_clear()
    with SessionLocal() as db:
        admin_config.load_overrides(db)  # survives a restart
    assert next(s for s in policy("sla")["steps"] if s["key"] == "alert_accepted")["seconds"] == 90


def test_facility_and_unit_edits_audited(client):
    admin = auth(client, "admin1")
    o = get(client, admin, "/admin/overview")
    f, u = o["facilities"][0], next(x for x in o["units"] if x["availability"] == "AVAILABLE")
    r = client.patch(f"/api/admin/facilities/{f['id']}", headers=admin, json={"capability_tags": ["ICU"], "verified_now": True})
    assert r.json()["capability_tags"] == ["ICU"] and r.json()["last_verified_at"]
    assert client.patch(f"/api/admin/facilities/{f['id']}", headers=admin, json={"capability_tags": ["MAGIC"]}).status_code == 422
    r = client.patch(f"/api/admin/resources/{u['id']}", headers=admin, json={"availability": "OFF_DUTY", "reason": "crew sick"})
    assert r.json()["availability"] == "OFF_DUTY"
    targets = [a["target"] for a in get(client, admin, "/admin/overview")["audit"]]
    assert f"unit:{u['code']}.availability" in targets and any(t.startswith("facility:") for t in targets)
