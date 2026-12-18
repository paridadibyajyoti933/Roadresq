import { useState } from "react";
import { api, errorText } from "../api/client";
import { LazyMap as MapView } from "../components/LazyMap";

const newKey = () => `sos-${crypto.randomUUID()}`;

/** Public crash report. Creates an UNVERIFIED incident for an operator to check; dispatches nothing. */
export function PublicSOS() {
  const [key, setKey] = useState(newKey); // kept across retries, so a double submit is one report
  const [lat, setLat] = useState("20.3600");
  const [lon, setLon] = useState("85.8850");
  const [text, setText] = useState("");
  const [injured, setInjured] = useState(1);
  const [desc, setDesc] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [done, setDone] = useState<{ id: number; message: string; idempotent_replay: boolean } | null>(null);

  function locate() {
    if (!navigator.geolocation) return setErr("This browser cannot share location. Type the coordinates instead.");
    navigator.geolocation.getCurrentPosition(
      (p) => (setLat(p.coords.latitude.toFixed(5)), setLon(p.coords.longitude.toFixed(5))),
      () => setErr("Location permission denied. Type the coordinates or a landmark instead."),
    );
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      setDone(await api("/public/sos", {
        body: { idempotency_key: key, lat: Number(lat), lon: Number(lon), location_text: text || null, reported_injured_count: injured, description: desc || null },
      }));
    } catch (x) {
      setErr(errorText(x));
    } finally {
      setBusy(false);
    }
  }

  if (done)
    return (
      <div className="card stack" style={{ maxWidth: 640, margin: "0 auto" }}>
        <h1>Report #{done.id} received</h1>
        <div className="alert ok">{done.message}</div>
        {done.idempotent_replay && <p className="small muted">This report was already received; no duplicate was created.</p>}
        <button className="secondary" onClick={() => (setDone(null), setKey(newKey()), setDesc(""), setText(""))}>Report another crash</button>
      </div>
    );

  return (
    <form className="card stack" style={{ maxWidth: 640, margin: "0 auto" }} onSubmit={submit}>
      <h1>Report a road crash (demo)</h1>
      <div className="alert warn"><strong>This is a demo.</strong> It does not reach any real emergency service. In a real emergency dial <strong>112</strong>.</div>
      <section className="card small" aria-label="What to do while you wait">
        <h2>While you wait</h2>
        <p>Official guidance to be added. RoadResQ shows only text copied from official sources, with the source linked, and does not write its own first-aid advice.</p>
        <p>Emergency number: <a href="https://112.gov.in/" target="_blank" rel="noreferrer">112, Emergency Response Support System (official site)</a>.</p>
      </section>
      <div className="row">
        <label>Latitude<input inputMode="decimal" value={lat} onChange={(e) => setLat(e.target.value)} required /></label>
        <label>Longitude<input inputMode="decimal" value={lon} onChange={(e) => setLon(e.target.value)} required /></label>
        <button type="button" className="secondary" onClick={locate} style={{ alignSelf: "flex-end" }}>Use my location</button>
      </div>
      <MapView small zoom={12} points={Number.isFinite(+lat) && Number.isFinite(+lon) ? [{ id: 0, lat: +lat, lon: +lon, color: "#d55e00", label: "Reported location" }] : []} />
      <label>Landmark or road (optional)<input value={text} onChange={(e) => setText(e.target.value)} maxLength={300} placeholder="e.g. NH-16 near Pahala flyover" /></label>
      <label>People hurt (best guess)<input type="number" min={0} max={200} value={injured} onChange={(e) => setInjured(Number(e.target.value))} /></label>
      <label>What happened (optional)<textarea value={desc} onChange={(e) => setDesc(e.target.value)} maxLength={1000} /></label>
      {err && <div className="alert error" role="alert">{err}</div>}
      <button disabled={busy}>{busy ? "Sending…" : "Send report"}</button>
    </form>
  );
}
