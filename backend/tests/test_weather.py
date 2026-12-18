"""P10b: weather is advice only (R17)."""
from __future__ import annotations

import httpx
import pytest

from app.services import weather
from tests.conftest import auth, to_search


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    weather._cache.clear()
    monkeypatch.delenv("WEATHER_MODE", raising=False)
    yield
    weather._cache.clear()


RAINY = {"current": {"temperature_2m": 24.0, "precipitation": 2.4, "rain": 2.4, "wind_speed_10m": 12.0, "visibility": 800.0}}


def test_ranking_identical_with_and_without_weather(client, op, monkeypatch):
    inc = to_search(client, op)
    before = client.get(f"/api/incidents/{inc['id']}/candidates", headers=op).json()
    monkeypatch.setattr(weather, "fetch", lambda *a, **k: RAINY)
    w = client.get(f"/api/weather?lat={inc['lat']}&lon={inc['lon']}", headers=op).json()
    assert w["state"] == "FRESH" and "Wet road: ETAs are approximate" in w["advice"] and "Low visibility" in w["advice"]
    after = client.get(f"/api/incidents/{inc['id']}/candidates", headers=op).json()
    strip = lambda d: [(c["resource"]["code"], c["rank"], c["score"], c["eta_s"]) for c in d["candidates"]]  # noqa: E731
    assert strip(before) == strip(after)


def test_outbound_request_has_only_rounded_coordinates(client, op, monkeypatch):
    seen = []
    monkeypatch.setattr(weather, "fetch", lambda url, params, timeout: seen.append((url, params)) or RAINY)
    client.get("/api/weather?lat=20.36123&lon=85.88471", headers=op)
    url, params = seen[0]
    assert url == "https://api.open-meteo.com/v1/forecast"
    assert params["latitude"] == 20.4 and params["longitude"] == 85.9
    assert set(params) == {"latitude", "longitude", "current", "wind_speed_unit", "timezone"}


def test_failure_shows_stale_or_unavailable(client, op, monkeypatch):
    def down(*a, **k):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr(weather, "fetch", down)
    assert client.get("/api/weather?lat=20.3&lon=85.9", headers=op).json()["state"] == "UNAVAILABLE"
    weather._cache[(20.3, 85.9)] = (0.0, RAINY["current"])  # an old good value
    w = client.get("/api/weather?lat=20.3&lon=85.9", headers=op).json()
    assert w["state"] == "STALE" and w["age_s"] > 0 and w["rain_mm"] == 2.4


def test_recorded_sample_is_labelled(client, op, monkeypatch):
    monkeypatch.setenv("WEATHER_MODE", "recorded")
    monkeypatch.setattr(weather, "fetch", lambda *a, **k: pytest.fail("no network in recorded mode"))
    w = client.get("/api/weather?lat=20.3&lon=85.9", headers=op).json()
    assert w["state"] == "RECORDED" and "recorded sample" in w["source"]


def test_crew_cannot_read_weather(client):
    assert client.get("/api/weather?lat=20.3&lon=85.9", headers=auth(client, "resp-nhai-amb-01")).status_code == 403
