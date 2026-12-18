import { useEffect, useRef, useState } from "react";
import { api, errorText } from "../api/client";
import { FCOLOR, useNow } from "../components/Chips";
import { WeatherChip } from "../components/WeatherChip";
import { LazyMap } from "../components/LazyMap";
import type { MapPoint } from "../components/MapView";
import type { Freshness } from "../api/types";
import { getToken } from "../state/auth";

export type Camera = {
  id: number; code: string; name: string; road: string; lat: number; lon: number; heading: number;
  status: "ONLINE" | "OFFLINE" | "DEGRADED"; clip: string; clip_duration_s: number; replay_s: number; loop: number;
  last_frame_at: string | null; frame_freshness: Freshness; frame_age_s: number | null; detections_enabled: boolean;
  label: string; credit: string;
};
type Lead = {
  incident_id: number; event_id: string; loop: number; start_s: number; end_s: number; confidence: number; label: string;
  note: string; received_at: string; workflow_state: string; verification_status: string; action: "OPENED" | "DISMISSED" | null;
};
type Detail = Camera & { leads: Lead[] };

const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
export const camPoint = (c: Camera): MapPoint => ({ id: c.id, lat: c.lat, lon: c.lon, heading: c.heading, label: `${c.code} (demo camera, simulated)`, color: c.status === "OFFLINE" ? "#9ca3af" : "#0072b2" });

/** Replay position now, from the server's position and the time since it was fetched. Frozen when OFFLINE. */
function replayNow(c: Camera, fetchedAt: number, now: number) {
  return c.status === "OFFLINE" ? c.replay_s : (c.replay_s + (now - fetchedAt) / 1000) % c.clip_duration_s;
}

function FrameChip({ c, fetchedAt, now }: { c: Camera; fetchedAt: number; now: number }) {
  const age = c.frame_age_s == null ? null : Math.round(c.frame_age_s + (c.status === "OFFLINE" ? (now - fetchedAt) / 1000 : 0));
  return (
    <span className="chip" style={{ borderColor: FCOLOR[c.frame_freshness], color: "var(--ink)" }}>
      <span className="dot" style={{ background: FCOLOR[c.frame_freshness] }} /> {c.status.toLowerCase()} · {c.frame_freshness.toLowerCase()}
      {age != null && ` · last frame ${age} s ago`}
    </span>
  );
}

/** The clip endpoint needs the bearer header: fetch it as a blob. A missing clip comes back as a labelled placeholder image. */
function useClip(id: number) {
  const [clip, setClip] = useState<{ url: string; video: boolean } | null>(null);
  useEffect(() => {
    let u: string | null = null;
    fetch(`/api/cameras/${id}/clip`, { headers: { Authorization: `Bearer ${getToken()}` } })
      .then((r) => (r.ok ? r.blob() : null))
      .then((b) => b && setClip({ url: (u = URL.createObjectURL(b)), video: b.type.startsWith("video/") }));
    return () => void (u && URL.revokeObjectURL(u));
  }, [id]);
  return clip;
}

function Player({ c, fetchedAt }: { c: Camera; fetchedAt: number }) {
  const clip = useClip(c.id);
  const v = useRef<HTMLVideoElement>(null);
  const now = useNow(500);
  const pos = replayNow(c, fetchedAt, now);
  useEffect(() => {
    const el = v.current;
    if (!el) return;
    el.currentTime = replayNow(c, fetchedAt, Date.now());
    if (c.status === "OFFLINE") el.pause();
    else void el.play().catch(() => undefined);
  }, [clip, c, fetchedAt]);
  return (
    <div className={`feed${c.status === "OFFLINE" ? " offline" : ""}`}>
      {!clip ? <div className="feed-media muted">Loading recorded clip…</div>
        : clip.video ? <video ref={v} className="feed-media" src={clip.url} muted loop playsInline aria-label={`Recorded clip for ${c.name}`} />
          : <img className="feed-media" src={clip.url} alt={`Synthetic placeholder for ${c.name}: the recorded clip was not downloaded`} />}
      <span className="feed-label">{c.label}</span>
      <span className="feed-time">replay {mmss(pos)} / {mmss(c.clip_duration_s)} · loop {c.loop + 1}</span>
      {c.status !== "ONLINE" && <span className="feed-state">{c.status === "OFFLINE" ? "OFFLINE: frozen at the last frame" : "DEGRADED: frames arrive late"}</span>}
    </div>
  );
}

function LeadRow({ l, onDone }: { l: Lead; onDone: () => void }) {
  const [reason, setReason] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const act = (action: "OPEN" | "DISMISS") => api(`/incidents/${l.incident_id}/lead`, { method: "POST", body: { action, reason: action === "DISMISS" ? reason : null } })
    .then(() => (action === "OPEN" ? (location.hash = `/incidents/${l.incident_id}`) : onDone()), (e) => setErr(errorText(e)));
  const open = l.action === null && l.verification_status === "UNVERIFIED";
  return (
    <li className="card stack small">
      <div><strong>Lead: {l.label}</strong> at replay {mmss(l.start_s)}–{mmss(l.end_s)} (loop {l.loop + 1}), confidence {l.confidence.toFixed(2)} · case <a href={`#/incidents/${l.incident_id}`}>#{l.incident_id}</a></div>
      <div className="muted">{l.note}. Received {new Date(l.received_at).toLocaleTimeString()}. Watch the clip before you decide. Status: {l.action ? l.action.toLowerCase() : "waiting for a person"}, {l.verification_status.toLowerCase()}.</div>
      {open && (
        <div className="row">
          <button type="button" onClick={() => act("OPEN")}>Open case</button>
          <input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Reason to dismiss (required)" aria-label="Reason to dismiss" minLength={3} />
          <button type="button" className="secondary" disabled={reason.trim().length < 3} onClick={() => act("DISMISS")}>Dismiss with reason</button>
        </div>
      )}
      {err && <span role="alert">{err}</span>}
    </li>
  );
}

export function Cameras({ cameraId }: { cameraId?: number }) {
  const [list, setList] = useState<{ cams: Camera[]; at: number } | null>(null);
  const [detail, setDetail] = useState<{ d: Detail; at: number } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const now = useNow();
  useEffect(() => {
    const load = () => (cameraId
      ? api<Detail>(`/cameras/${cameraId}`).then((d) => setDetail({ d, at: Date.now() }))
      : api<Camera[]>("/cameras").then((cams) => setList({ cams, at: Date.now() }))).then(() => setErr(null), (e) => setErr(errorText(e)));
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [cameraId]);
  const reload = () => cameraId && api<Detail>(`/cameras/${cameraId}`).then((d) => setDetail({ d, at: Date.now() }));
  const credits = [...new Set((cameraId ? (detail ? [detail.d] : []) : list?.cams ?? []).map((c) => c.credit))];

  return (
    <section className="stack" aria-label="Camera feeds">
      <h1>Camera feeds <span className="chip state">SIMULATED: recorded clips, demo cameras</span></h1>
      <p className="small muted">No real camera is connected. A detection is only a lead: a person watches the clip and opens or dismisses it.</p>
      {err && <div className="alert error" role="alert">{err}</div>}
      {cameraId && detail ? (
        <div className="split">
          <div className="stack">
            <a href="#/cameras">← All cameras</a>
            <h2>{detail.d.name} · {detail.d.road}</h2>
            <div className="row"><FrameChip c={detail.d} fetchedAt={detail.at} now={now} /><WeatherChip lat={detail.d.lat} lon={detail.d.lon} /></div>
            <Player c={detail.d} fetchedAt={detail.at} />
            <h2>Leads from this camera</h2>
            {detail.d.leads.length ? <ul className="stack plain">{detail.d.leads.map((l) => <LeadRow key={l.incident_id} l={l} onDone={reload} />)}</ul> : <p className="muted">No leads yet.</p>}
          </div>
          <LazyMap points={[]} cameras={[camPoint(detail.d)]} small zoom={13} follow={{ lat: detail.d.lat, lon: detail.d.lon, label: detail.d.code }} />
        </div>
      ) : (
        <div className="cam-grid">
          {list?.cams.map((c) => (
            <a key={c.id} className="card stack cam-card" href={`#/cameras/${c.id}`}>
              <strong>{c.name}</strong>
              <span className="small">{c.road}</span>
              <FrameChip c={c} fetchedAt={list.at} now={now} />
              <span className="small mono">replay {mmss(replayNow(c, list.at, now))} / {mmss(c.clip_duration_s)}</span>
              {c.detections_enabled && <span className="small muted">Pre-computed detections attached (demo)</span>}
            </a>
          ))}
        </div>
      )}
      <footer className="small muted">Clips: {credits.join("; ")}. Licences and sources: data/cameras/LICENSES.md. Clips are shown unmodified (480p).</footer>
    </section>
  );
}
