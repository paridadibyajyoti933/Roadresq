import { useEffect, useState } from "react";
import { api } from "../api/client";

type W = { state: "FRESH" | "STALE" | "UNAVAILABLE" | "RECORDED"; age_s: number | null; source: string; rain_mm?: number | null;
  wind_kmh?: number | null; visibility_m?: number | null; temperature_c?: number | null; advice: string[] };

/** Weather near a point: advice only (R17). It never changes ranking, ETAs or timers. */
export function WeatherChip({ lat, lon }: { lat: number; lon: number }) {
  const [w, setW] = useState<W | null>(null);
  useEffect(() => {
    const load = () => api<W>(`/weather?lat=${lat}&lon=${lon}`).then(setW, () => setW({ state: "UNAVAILABLE", age_s: null, source: "Open-Meteo", advice: [] }));
    load();
    const t = setInterval(load, 300_000);
    return () => clearInterval(t);
  }, [lat, lon]);
  if (!w) return null;
  const age = w.age_s == null ? "" : w.age_s < 90 ? ", fetched just now" : `, fetched ${Math.round(w.age_s / 60)} min ago`;
  const text = w.state === "UNAVAILABLE" ? "Weather unavailable"
    : `${(w.rain_mm ?? 0) > 0 ? `Rain ${w.rain_mm} mm` : "No rain"}, wind ${Math.round(w.wind_kmh ?? 0)} km/h, visibility ${w.visibility_m == null ? "?" : `${(w.visibility_m / 1000).toFixed(1)} km`}, ${w.temperature_c ?? "?"} °C`;
  const tag = w.state === "RECORDED" ? "recorded sample" : w.state === "STALE" ? "STALE" : w.state === "UNAVAILABLE" ? "" : "";
  return (
    <span className="small" title="Advice only: not used in ranking, ETAs or timers">
      <span className={`chip ${w.state === "FRESH" || w.state === "RECORDED" ? "state" : "flag"}`}>{tag && `${tag} · `}{text}{w.state === "UNAVAILABLE" ? "" : age} · source {w.source}</span>
      {w.advice.map((a) => <span key={a} className="chip flag" style={{ marginLeft: 4 }}>{a}</span>)}
    </span>
  );
}
