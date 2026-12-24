import { useCallback, useEffect, useState } from "react";
import { api, errorText } from "../api/client";
import type { Incident } from "../api/types";

interface Waterfall {
  open: boolean;
  total_s: number;
  stages: { state: string; started_at: string; offset_s: number; seconds: number }[];
  late_steps: { title: string; owner_role: string; late_s: number; status: string }[];
}
interface Lifecycle {
  total: number;
  by_state: Record<string, number>;
  escalations: number;
  acknowledgement: { measured: number; p50_s: number | null; p95_s: number | null; ended_without: number };
  stale_gps_detections: number;
  kept_open: { incident_id: number; missing: string[] }[];
}
interface Sla {
  note: string;
  steps: { key: string; limit_s: number; source_note: string; met: number; measured: number; pass_rate: number | null }[];
  erss_stages: { stage: string; cap_s: number; measured: number; within_cap: number; p50_s: number | null }[];
}
interface Latency { name: string; samples: number; p50_ms: number; p95_ms: number; max_ms: number }
interface Data { incidents: Incident[]; life: Lifecycle; sla: Sla; latency: Latency[] }

const words = (s: string) => s.replace(/_/g, " ");
const dur = (s: number | null) => s == null ? "-" : s < 60 ? `${Math.round(s * 10) / 10} s` : `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`;

/** One bar per stage, placed where it started. Every bar carries its time as text. */
function WaterfallChart({ w }: { w: Waterfall }) {
  const total = w.total_s || 1;
  return (
    <div className="wf" role="list" aria-label="Time per stage">
      {w.stages.map((s, i) => [
        <span key={`${i}l`} aria-hidden>{words(s.state)}</span>,
        <div key={i} className="track" role="listitem" tabIndex={0} aria-label={`${words(s.state)}: ${dur(s.seconds)}`}
          title={`${words(s.state)}: ${dur(s.seconds)} (${Math.round((100 * s.seconds) / total)}% of the total), from ${new Date(s.started_at).toLocaleTimeString()}`}>
          <div className="bar" style={{ left: `${(100 * s.offset_s) / total}%`, width: `${(100 * s.seconds) / total}%` }}><span>{dur(s.seconds)}</span></div>
        </div>,
      ])}
    </div>
  );
}

export function Analytics() {
  const [data, setData] = useState<Data | null>(null);
  const [id, setId] = useState<number | null>(null);
  const [w, setW] = useState<Waterfall | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [incidents, life, sla, latency] = await Promise.all([
        api<Incident[]>("/incidents"), api<Lifecycle>("/analytics/lifecycle"), api<Sla>("/analytics/sla"), api<Latency[]>("/metrics/latency"),
      ]);
      setData({ incidents, life, sla, latency });
      setId((old) => old ?? incidents[0]?.id ?? null);
      setErr(null);
    } catch (e) {
      setErr(errorText(e));
    }
  }, []);
  useEffect(() => void load(), [load]);
  useEffect(() => {
    if (id == null) return;
    let live = true;
    api<Waterfall>(`/analytics/waterfall/${id}`).then((r) => live && setW(r)).catch((e) => live && setErr(errorText(e)));
    return () => void (live = false);
  }, [id, data]);

  if (!data) return err ? <div className="alert error" role="alert">{err}</div> : <p className="muted">Loading analytics…</p>;
  const { life, sla, latency, incidents } = data;
  return (
    <div className="stack">
      <div className="row"><h1 style={{ margin: 0 }}>Analytics</h1><button className="secondary" onClick={load}>Refresh</button></div>
      <div className="alert warn">Prototype measurements on synthetic incidents. In fast-forward demos the units drive faster than real time, so arrival and delivery times of those cases are too short. Nothing here shows real service levels.</div>
      {err && <div className="alert error" role="alert">{err}</div>}

      <section className="tiles" aria-label="Summary">
        <div className="card">Incidents<strong>{life.total}</strong><span className="muted small">{Object.entries(life.by_state).map(([s, n]) => `${words(s)} ${n}`).join(", ")}</span></div>
        <div className="card">Acknowledgement delay, median<strong>{dur(life.acknowledgement.p50_s)}</strong><span className="muted small">p95 {dur(life.acknowledgement.p95_s)}, {life.acknowledgement.measured} measured. {life.acknowledgement.ended_without} ended without one.</span></div>
        <div className="card">Escalations<strong>{life.escalations}</strong></div>
        <div className="card">Stale GPS detected en route<strong>{life.stale_gps_detections}</strong></div>
        <div className="card">Correctly left open<strong>{life.kept_open.length}</strong><span className="muted small">{life.kept_open.length ? life.kept_open.map((k) => <span key={k.incident_id}><a href={`#/incidents/${k.incident_id}`}>#{k.incident_id}</a> {k.missing.join("; ")} </span>) : "Delivered patients with an unfinished step."}</span></div>
      </section>

      <section className="card stack">
        <h2>Where the time went</h2>
        {incidents.length === 0 ? <p className="muted">No incidents yet.</p> : (
          <label>Incident
            <select value={id ?? ""} onChange={(e) => (setW(null), setId(Number(e.target.value)))}>
              {incidents.map((i) => <option key={i.id} value={i.id}>#{i.id} {words(i.workflow_state)}: {i.location_text ?? i.source_type}</option>)}
            </select>
          </label>
        )}
        {w && <>
          <p className="small">{w.open ? "Open for" : "Report to end:"} <strong>{dur(w.total_s)}</strong>. Time spent in each workflow stage.</p>
          <WaterfallChart w={w} />
          <h3>Steps that passed their limit</h3>
          {w.late_steps.length === 0 ? <p className="muted small">None.</p> : (
            <ul className="small">{w.late_steps.map((l, i) => <li key={i}>{l.title} ({l.owner_role}): {l.status === "NOT_APPLICABLE" ? `never done, dropped ${dur(l.late_s)} after the limit` : l.status === "DONE" ? `done ${dur(l.late_s)} late` : `still open, ${dur(l.late_s)} late`}</li>)}</ul>
          )}
        </>}
      </section>

      <section className="card stack">
        <h2>SLA steps</h2>
        <p className="muted small">{sla.note} Steps still running inside their limit are not counted.</p>
        <div className="scroll"><table>
          <thead><tr><th>Step</th><th>Limit</th><th>Met</th><th>Pass rate</th><th>Source of the limit</th></tr></thead>
          <tbody>{sla.steps.map((s) => (
            <tr key={s.key}><td>{words(s.key)}</td><td>{dur(s.limit_s)}{s.key === "arrival" && " (more beyond 10 km)"}</td><td>{s.met} of {s.measured}</td><td>{s.pass_rate == null ? "no data" : `${Math.round(100 * s.pass_rate)}%`}</td><td className="small muted">{s.source_note}</td></tr>
          ))}</tbody>
        </table></div>
        <h3>ERSS 2.0 reporting stages (view only, not enforced)</h3>
        <table>
          <thead><tr><th>Stage</th><th>Cap</th><th>Within cap</th><th>Median</th></tr></thead>
          <tbody>{sla.erss_stages.map((s) => <tr key={s.stage}><td>{words(s.stage)}</td><td>{dur(s.cap_s)}</td><td>{s.within_cap} of {s.measured}</td><td>{dur(s.p50_s)}</td></tr>)}</tbody>
        </table>
      </section>

      <section className="card stack">
        <h2>Latency of this prototype</h2>
        <p className="muted small">Measured on this machine, newest 5000 samples per row.</p>
        {latency.length === 0 ? <p className="muted">No samples yet.</p> : (
          <table>
            <thead><tr><th>Measure</th><th>Samples</th><th>p50</th><th>p95</th><th>Max</th></tr></thead>
            <tbody>{latency.map((l) => <tr key={l.name}><td>{words(l.name)}</td><td>{l.samples}</td>{[l.p50_ms, l.p95_ms, l.max_ms].map((v, i) => <td key={i}>{v.toFixed(1)} ms</td>)}</tr>)}</tbody>
          </table>
        )}
      </section>
    </div>
  );
}
