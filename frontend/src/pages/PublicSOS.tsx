import { useEffect, useRef, useState } from "react";
import { api, errorText } from "../api/client";
import { send } from "../state/outbox";
import { go } from "../state/router";

type Status = { id: number; steps: { label: string; done: boolean }[]; eta: { minutes: number; note: string } | null; closed: boolean; media: { photo: number; voice: number } };
const KEY_STORE = "rrq_sos_keys";

/** Shrink a photo in the browser before upload; the server still validates and re-encodes it. */
async function compress(f: File): Promise<Blob> {
  const bmp = await createImageBitmap(f);
  const s = Math.min(1, 1280 / Math.max(bmp.width, bmp.height));
  const c = document.createElement("canvas");
  [c.width, c.height] = [Math.round(bmp.width * s), Math.round(bmp.height * s)];
  c.getContext("2d")!.drawImage(bmp, 0, 0, c.width, c.height);
  return new Promise((ok, fail) => c.toBlob((b) => (b ? ok(b) : fail(new Error("Could not read the photo"))), "image/jpeg", 0.8));
}

async function upload(key: string, kind: "photo" | "voice", body: Blob) {
  const r = await fetch(`/api/public/sos/${encodeURIComponent(key)}/media?kind=${kind}`, { method: "POST", body, headers: { "Content-Type": "application/octet-stream" } });
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.error?.message ?? `Upload failed (${r.status})`);
}

const CallBar = () => (
  <div className="row">
    <a className="button-like danger big" href="tel:112">Call 112</a>
    <span className="small">This is a demo. It does not reach any real emergency service.</span>
  </div>
);

/** SOS v2: one button, 5 s to cancel, send first (queued offline), details later on the same report. */
export function PublicSOS({ statusKey }: { statusKey?: string }) {
  const [phase, setPhase] = useState<"idle" | "count" | "sent">(statusKey ? "sent" : "idle");
  const [left, setLeft] = useState(5);
  const [key, setKey] = useState(statusKey ?? "");
  const [manual, setManual] = useState<{ lat: string; lon: string } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const pos = useRef<GeolocationPosition | null>(null);
  const geoErr = useRef<string | null>(null);

  function press() {
    setErr(null);
    setPhase("count");
    setLeft(5);
    pos.current = null;
    if (!navigator.geolocation) geoErr.current = "This browser cannot share location.";
    else navigator.geolocation.getCurrentPosition((p) => (pos.current = p), (e) => (geoErr.current = e.code === 1 ? "Location permission denied." : "Location not available."), { enableHighAccuracy: true, timeout: 8000 });
  }

  useEffect(() => {
    if (phase !== "count") return;
    if (left === 0) return void fire();
    const t = setTimeout(() => setLeft((n) => n - 1), 1000);
    return () => clearTimeout(t);
  }, [phase, left]);

  async function fire(m = manual) {
    const lat = pos.current?.coords.latitude ?? (m ? Number(m.lat) : NaN);
    const lon = pos.current?.coords.longitude ?? (m ? Number(m.lon) : NaN);
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
      setErr(`${geoErr.current ?? "Still waiting for your location."} Type the coordinates below, then send.`);
      setManual(m ?? { lat: "", lon: "" });
      setPhase("idle");
      return;
    }
    const k = `sos-${crypto.randomUUID()}`;
    localStorage.setItem(KEY_STORE, JSON.stringify([k, ...JSON.parse(localStorage.getItem(KEY_STORE) ?? "[]")].slice(0, 5)));
    // Stored in IndexedDB first, then sent; retried every 5 s and when the signal returns. The key makes a replay harmless.
    await send({ assignment: 0, action: "sos", label: "SOS report", path: "/public/sos", raw: true,
      body: { idempotency_key: k, lat, lon, reported_injured_count: 1, location_text: pos.current ? `Phone location ±${Math.round(pos.current.coords.accuracy)} m` : "Typed by reporter" } });
    setKey(k);
    setPhase("sent");
    go(`/sos/${k}`);
  }

  if (phase === "sent" && key) return <SosStatus k={key} />;
  return (
    <div className="stack mobile">
      <h1>Report a road crash (demo)</h1>
      <CallBar />
      {phase === "count" ? (
        <div className="card stack" role="alert">
          <p className="big-number">Sending in {left} s</p>
          <button className="secondary big" onClick={() => setPhase("idle")}>Cancel</button>
        </div>
      ) : (
        <button className="sos" onClick={press} aria-label="SOS: report a crash at my location">SOS</button>
      )}
      <p className="small muted">Pressing SOS shares your phone location with the demo control room after a 5-second countdown. You can add details afterwards.</p>
      {err && <div className="alert warn" role="alert">{err}</div>}
      {manual && (
        <form className="row" onSubmit={(e) => (e.preventDefault(), fire(manual))}>
          <label>Latitude<input inputMode="decimal" value={manual.lat} onChange={(e) => setManual({ ...manual, lat: e.target.value })} required /></label>
          <label>Longitude<input inputMode="decimal" value={manual.lon} onChange={(e) => setManual({ ...manual, lon: e.target.value })} required /></label>
          <button style={{ alignSelf: "flex-end" }}>Send report</button>
        </form>
      )}
      <section className="card small" aria-label="What to do while you wait">
        <h2>While you wait</h2>
        <p>Official guidance to be added. RoadResQ shows only text copied from official sources, with the source linked, and does not write its own first-aid advice.</p>
        <p>Emergency number: <a href="https://112.gov.in/" target="_blank" rel="noreferrer">112, Emergency Response Support System (official site)</a>.</p>
      </section>
    </div>
  );
}

function SosStatus({ k }: { k: string }) {
  const [s, setS] = useState<Status | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [injured, setInjured] = useState("");
  const [busy, setBusy] = useState(false);
  const load = () => api<Status>(`/public/sos/${encodeURIComponent(k)}/status`).then(setS, () => setS(null));
  useEffect(() => {
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [k]);

  async function act(f: () => Promise<unknown>, ok: string) {
    setBusy(true);
    setMsg(null);
    try {
      await f();
      setMsg(ok);
      load();
    } catch (e) {
      setMsg(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack mobile">
      <h1>{s ? `Report #${s.id}` : "Report saved on this phone"}</h1>
      <CallBar />
      {!s ? (
        <div className="alert warn" role="status">Not received yet. It is stored on this phone and sent automatically when there is a signal.</div>
      ) : (
        <ol className="steps" aria-label="Progress">
          {s.steps.map((st) => <li key={st.label} className={st.done ? "done" : ""}>{st.done ? "✓" : "○"} {st.label}</li>)}
        </ol>
      )}
      {s?.eta && <p><strong>About {s.eta.minutes} min</strong> <span className="muted small">({s.eta.note})</span></p>}
      <p className="small">Status link for this report: <a href={`#/sos/${k}`}>keep this page</a>.</p>
      {s && !s.closed && (
        <section className="card stack" aria-label="Add details">
          <h2>Add details (optional)</h2>
          <form className="row" onSubmit={(e) => (e.preventDefault(), act(() => api(`/public/sos/${encodeURIComponent(k)}/details`, { body: { reported_injured_count: Number(injured) } }), "Injured count saved."))}>
            <label>People hurt<input type="number" min={0} max={200} value={injured} onChange={(e) => setInjured(e.target.value)} required /></label>
            <button disabled={busy} style={{ alignSelf: "flex-end" }}>Save</button>
          </form>
          <div className="alert warn small"><strong>Demo:</strong> do not photograph real faces or number plates. Photos lose their location and camera data on the server; nobody's software analyses them, a person looks.</div>
          <label>Photos ({s.media.photo} of 3)
            <input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" multiple disabled={busy || s.media.photo >= 3}
              onChange={(e) => {
                const files = [...(e.target.files ?? [])].slice(0, 3 - s.media.photo);
                e.target.value = "";
                act(async () => { for (const f of files) await upload(k, "photo", await compress(f)); }, `${files.length} photo(s) sent.`);
              }} />
          </label>
          <Voice disabled={busy || s.media.voice >= 1} onDone={(b) => act(() => upload(k, "voice", b), "Voice note sent.")} />
          {msg && <div className="alert ok" role="status">{msg}</div>}
        </section>
      )}
      <button className="secondary" onClick={() => go("/sos")}>Report another crash</button>
    </div>
  );
}

/** Up to 30 s. WebM/Opus where supported, else audio/mp4 (Safari). Nobody transcribes it by machine. */
function Voice({ disabled, onDone }: { disabled: boolean; onDone: (b: Blob) => void }) {
  const [rec, setRec] = useState<MediaRecorder | null>(null);
  const [left, setLeft] = useState(30);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (!rec) return;
    if (left <= 0) return void rec.stop();
    const t = setTimeout(() => setLeft((n) => n - 1), 1000);
    return () => clearTimeout(t);
  }, [rec, left]);

  async function start() {
    setErr(null);
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined")
      return setErr("Voice notes need HTTPS and a browser with a microphone recorder. Use the photos or call 112.");
    const type = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"].find((t) => MediaRecorder.isTypeSupported(t));
    if (!type) return setErr("This browser cannot record a supported audio format.");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const r = new MediaRecorder(stream, { mimeType: type });
      const parts: Blob[] = [];
      r.ondataavailable = (e) => parts.push(e.data);
      r.onstop = () => (stream.getTracks().forEach((t) => t.stop()), setRec(null), onDone(new Blob(parts, { type })));
      r.start();
      setLeft(30);
      setRec(r);
    } catch {
      setErr("Microphone permission denied or no microphone.");
    }
  }
  return (
    <div className="row">
      {rec ? <button type="button" className="danger" onClick={() => rec.stop()}>Stop and send ({left} s left)</button>
        : <button type="button" className="secondary" disabled={disabled} onClick={start}>Record a voice note (max 30 s)</button>}
      {err && <span className="small" role="alert">{err}</span>}
    </div>
  );
}
