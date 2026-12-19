import { useEffect, useRef, useState } from "react";
import { api, errorText } from "../api/client";
import { useNow } from "./Chips";

const EVERY_MS = 10_000;

/** This phone reports the unit's position. The simulated feed stops for the unit; if fixes stop,
 * the unit turns STALE through the normal freshness rules. Needs HTTPS (or localhost). */
export function PhoneGps({ resourceId, code }: { resourceId: number; code: string }) {
  const [on, setOn] = useState(false);
  const [fix, setFix] = useState<GeolocationPosition | null>(null);
  const [sentAt, setSentAt] = useState<number | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const latest = useRef<GeolocationPosition | null>(null);
  const now = useNow();

  useEffect(() => {
    if (!on) return;
    if (!window.isSecureContext || !navigator.geolocation) {
      setErr("Location needs HTTPS and a browser with GPS. See the tunnel note in docs/technical.md.");
      setOn(false);
      return;
    }
    const w = navigator.geolocation.watchPosition((p) => ((latest.current = p), setFix(p), setErr(null)),
      (e) => setErr(e.code === 1 ? "Location permission denied: the unit will turn STALE." : "No GPS fix: the unit will turn STALE if this lasts."),
      { enableHighAccuracy: true, maximumAge: 5000 });
    const t = setInterval(() => {
      const p = latest.current;
      if (!p) return;
      api(`/resources/${resourceId}/location`, { method: "PATCH", body: { lat: p.coords.latitude, lon: p.coords.longitude, fix_at: new Date(p.timestamp).toISOString(), source: "device" } })
        .then(() => setSentAt(Date.now()), (e) => setErr(errorText(e)));
    }, EVERY_MS);
    return () => (navigator.geolocation.clearWatch(w), clearInterval(t));
  }, [on, resourceId]);

  return (
    <section className="card stack small" aria-label="Phone GPS">
      <div className="row">
        <strong>Phone as GPS for {code}</strong>
        <button className={on ? "danger" : "secondary"} onClick={() => setOn(!on)}>{on ? "Stop sharing" : "Share this phone's location"}</button>
      </div>
      {on && (fix
        ? <span>Fix {Math.round((now - fix.timestamp) / 1000)} s old, accuracy ±{Math.round(fix.coords.accuracy)} m{sentAt ? `, last sent ${Math.round((now - sentAt) / 1000)} s ago` : ", not sent yet"}. Sent every {EVERY_MS / 1000} s.</span>
        : <span>Waiting for the first fix…</span>)}
      {err && <span role="alert">{err}</span>}
    </section>
  );
}
