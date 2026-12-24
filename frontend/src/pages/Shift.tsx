import { type FormEvent, useEffect, useState } from "react";
import { api, download, errorText } from "../api/client";

interface Report {
  from: string;
  to: string;
  note: string;
  steps: { key: string; label: string; count: number; median_s: number | null }[];
  counts: { key: string; label: string; count: number }[];
}

const dur = (s: number | null) => s == null ? "no data" : s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`;
/** Value of a datetime-local field in the browser's own time zone. */
const local = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);

/** Shift report for operators and admins. Every figure is calculated by the server from the append-only record. */
export function Shift() {
  const [from, setFrom] = useState(() => local(new Date(Date.now() - 8 * 3600_000)));
  const [to, setTo] = useState(() => local(new Date(Date.now() + 60_000))); // the field has no seconds: include this minute
  const [r, setR] = useState<Report | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const query = () => new URLSearchParams({ from: new Date(from).toISOString(), to: new Date(to).toISOString() });
  const run = (f: () => Promise<unknown>) => f().then(() => setErr(null), (e) => setErr(errorText(e)));
  const load = () => run(() => api<Report>(`/analytics/shift?${query()}`).then(setR));
  useEffect(() => void load(), []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="stack">
      <h1>Shift report</h1>
      <form className="row" onSubmit={(e: FormEvent) => (e.preventDefault(), load())}>
        <label>From<input type="datetime-local" value={from} onChange={(e) => setFrom(e.target.value)} required /></label>
        <label>To<input type="datetime-local" value={to} onChange={(e) => setTo(e.target.value)} required /></label>
        <button>Show</button>
        <button type="button" className="secondary" onClick={() => run(() => download(`/analytics/shift/export?format=csv&${query()}`))}>Download CSV</button>
        <button type="button" className="secondary" onClick={() => run(() => download(`/analytics/shift/export?format=pdf&${query()}`))}>Download PDF</button>
      </form>
      {err && <div className="alert error" role="alert">{err}</div>}
      {!r ? !err && <p className="muted">Loading report…</p> : <>
        <p className="muted small">Cases reported from {new Date(r.from).toLocaleString()} to {new Date(r.to).toLocaleString()}. Calculated from the append-only case record. {r.note}</p>
        <section className="card stack">
          <h2>Time from the report to each step</h2>
          <div className="scroll"><table>
            <thead><tr><th>Step</th><th>Cases that reached it</th><th>Median time</th></tr></thead>
            <tbody>{r.steps.map((s) => <tr key={s.key}><td>{s.label}</td><td>{s.count}</td><td>{dur(s.median_s)}</td></tr>)}</tbody>
          </table></div>
        </section>
        <section className="card stack">
          <h2>Counts</h2>
          <div className="scroll"><table>
            <thead><tr><th>Measure</th><th>Number</th></tr></thead>
            <tbody>{r.counts.map((c) => <tr key={c.key}><td>{c.label}</td><td>{c.count}</td></tr>)}</tbody>
          </table></div>
        </section>
      </>}
    </div>
  );
}
