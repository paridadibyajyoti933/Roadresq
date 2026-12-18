"""Weather context for a case or camera: ADVICE ONLY (R17). Nothing here feeds ranking, ETAs or timers.

Only rounded coordinates are sent. Results are cached per rounded cell. A failed fetch shows the last
value as STALE with its age, or UNAVAILABLE; WEATHER_MODE=recorded serves a labelled recorded sample.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time

import httpx

from app.config import DATA_DIR, policy

log = logging.getLogger("roadresq.weather")
VARS = "temperature_2m,precipitation,rain,wind_speed_10m,visibility"
_cache: dict[tuple[float, float], tuple[float, dict]] = {}  # cell -> (fetched epoch s, current block)
_lock = threading.Lock()


def fetch(url: str, params: dict, timeout: float) -> dict:
    """The only outbound call (mocked in tests)."""
    r = httpx.get(url, params=params, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _advice(cur: dict) -> list[str]:
    a, out = policy("weather")["advice"], []
    if (cur.get("rain") or cur.get("precipitation") or 0) >= a["wet_mm"]:
        out.append("Wet road: ETAs are approximate")
    if cur.get("visibility") is not None and cur["visibility"] < a["low_visibility_m"]:
        out.append("Low visibility")
    if (cur.get("wind_speed_10m") or 0) >= a["strong_wind_kmh"]:
        out.append("Strong wind")
    return out


def _view(cur: dict, state: str, age_s: float | None, source: str) -> dict:
    return {"state": state, "age_s": None if age_s is None else round(age_s), "source": source,
            "rain_mm": cur.get("rain"), "precipitation_mm": cur.get("precipitation"), "wind_kmh": cur.get("wind_speed_10m"),
            "visibility_m": cur.get("visibility"), "temperature_c": cur.get("temperature_2m"),
            "advice": _advice(cur), "advisory_only": True,
            "note": "Advice only: not used in ranking, ETAs or timers"}


def context(lat: float, lon: float) -> dict:
    p = policy("weather")
    if os.environ.get("WEATHER_MODE", "live") == "recorded":
        cur = json.loads((DATA_DIR / "weather" / "sample.json").read_text(encoding="utf-8"))["current"]
        return _view(cur, "RECORDED", None, "Open-Meteo, recorded sample")
    cell = (round(round(lat / p["round_deg"]) * p["round_deg"], 2), round(round(lon / p["round_deg"]) * p["round_deg"], 2))
    now = time.time()
    with _lock:
        hit = _cache.get(cell)
    if hit and now - hit[0] < p["cache_s"]:
        return _view(hit[1], "FRESH", now - hit[0], "Open-Meteo")
    try:
        data = fetch(p["url"], {"latitude": cell[0], "longitude": cell[1], "current": VARS,
                                "wind_speed_unit": "kmh", "timezone": "UTC"}, p["timeout_s"])
        with _lock:
            _cache[cell] = (now, data["current"])
        return _view(data["current"], "FRESH", 0, "Open-Meteo")
    except (httpx.HTTPError, KeyError, ValueError) as e:
        log.warning("weather fetch failed: %s", type(e).__name__)
        if hit:
            age = now - hit[0]
            return _view(hit[1], "STALE", age, "Open-Meteo (last good value)")  # fetch failed: never shown as current
        return {"state": "UNAVAILABLE", "age_s": None, "source": "Open-Meteo", "advice": [], "advisory_only": True,
                "note": "Weather unavailable; advice only, nothing else depends on it"}
