import { useEffect, useState } from "react";
import { api, download, errorText } from "../api/client";
import type { Facility, Resource, User } from "../api/types";
import { ROLE_LABEL } from "../state/auth";

type Decisions = {
  assignments: number; overrides: number; override_rate: number | null; override_reasons: [string, number][];
  close_calls: number; close_call_rate: number | null; decisions_timed: number; median_time_to_decision_s: number | null;
  urgent_skips: [string, number][]; checks_confirmed: number; useful_yes: number; useful_no: number;
};

type Alerts = {
  channel: string; kill_switch: boolean; cap_per_hour: number; allowlist_size: number; sms_enabled: boolean; counts: Record<string, number>;
  rows: { id: number; created_at: string; trigger: string; channel: string; recipient: string; status: string; text: string; note: string | null }[];
};

type CamLog = {
  note: string; counts: { leads: number; opened: number; dismissed: number; confirmed: number; false_alarms: number };
  cameras: { id: number; code: string; road: string; status: string; frame_freshness: string; frame_age_s: number | null; detections_enabled: boolean }[];
  leads: { incident_id: number; camera_code: string; start_s: number; end_s: number; loop: number; confidence: number; action: string | null; verification_status: string }[];
};
const CAPS = ["TRAUMA_CENTRE", "NEURO", "BLOOD_BANK", "ICU"];
type Overview = {
  units: Resource[]; facilities: Facility[];
  config: { path: string; value: number; min: number; max: number }[];
  audit: { id: number; at: string; actor: string; target: string; old_value: string | null; new_value: string | null }[];
  latency: { name: string; samples: number; p50_ms: number; p95_ms: number; max_ms: number }[];
};

/** Admin panel (read-only): users and roles. */
export function Admin() {
  const [users, setUsers] = useState<User[] | null>(null);
  const [dec, setDec] = useState<Decisions | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api<User[]>("/admin/users").then(setUsers, (e) => setErr(errorText(e)));
    api<Decisions>("/admin/decisions").then(setDec, (e) => setErr(errorText(e)));
    loadAlerts();
  }, []);
  const [al, setAl] = useState<Alerts | null>(null);
  const loadAlerts = () => api<Alerts>("/admin/alerts").then(setAl, (e) => setErr(errorText(e)));
  const kill = (on: boolean) => api("/admin/alerts/kill-switch", { body: { on } }).then(loadAlerts, (e) => setErr(errorText(e)));
  const [ov, setOv] = useState<Overview | null>(null);
  const [cams, setCams] = useState<CamLog | null>(null);
  useEffect(() => void api<CamLog>("/admin/cameras").then(setCams, (e) => setErr(errorText(e))), []);
  const loadOv = () => api<Overview>("/admin/overview").then(setOv, (e) => setErr(errorText(e)));
  useEffect(() => void loadOv(), []);
  const edit = (path: string, body: object, method = "PATCH") => api(path, { method, body }).then(() => (setErr(null), loadOv()), (e) => setErr(errorText(e)));
  const pct = (x: number | null) => (x == null ? "no data" : `${Math.round(x * 100)}%`);
  return (
    <div className="stack">
      <h1>Admin</h1>
      {err && <div className="alert error" role="alert">{err}</div>}
      {dec && (
        <section className="card stack" aria-label="Decision analytics">
          <h2>Human decisions (from the event log)</h2>
          <div className="tiles">
            <div className="card">Override rate<strong>{pct(dec.override_rate)}</strong><span className="muted small">{dec.overrides} of {dec.assignments} unit choices</span></div>
            <div className="card">Median time to decision<strong>{dec.median_time_to_decision_s == null ? "no data" : `${dec.median_time_to_decision_s} s`}</strong><span className="muted small">options unlocked to first assignment, {dec.decisions_timed} cases</span></div>
            <div className="card">Close-call rate<strong>{pct(dec.close_call_rate)}</strong><span className="muted small">{dec.close_calls} choices</span></div>
            <div className="card">Suggestion useful<strong>{dec.useful_yes} yes / {dec.useful_no} no</strong><span className="muted small">asked after closure</span></div>
          </div>
          <h3>Override reasons</h3>
          {dec.override_reasons.length ? <ul className="small">{dec.override_reasons.map(([r, n]) => <li key={r}>{r}: {n}</li>)}</ul> : <p className="muted small">None yet.</p>}
          <h3>Checks before choosing</h3>
          <p className="small">Confirmed: {dec.checks_confirmed}. Skipped as urgent: {dec.urgent_skips.length ? dec.urgent_skips.map(([c, n]) => `${c} ${n}`).join(", ") : "none"}.</p>
        </section>
      )}
      {cams && (
        <section className="card stack" aria-label="Camera leads">
          <h2>Camera feeds and leads</h2>
          <p className="small">{cams.note} Leads {cams.counts.leads} · opened {cams.counts.opened} · dismissed {cams.counts.dismissed} · confirmed {cams.counts.confirmed} · false alarms {cams.counts.false_alarms}</p>
          <div className="scroll"><table className="wide">
            <thead><tr><th>Camera</th><th>Road</th><th>Status</th><th>Last frame</th><th>Detections</th></tr></thead>
            <tbody>{cams.cameras.map((c) => <tr key={c.id}><td>{c.code}</td><td>{c.road}</td><td>{c.status.toLowerCase()}</td><td>{c.frame_freshness.toLowerCase()}{c.frame_age_s != null && `, ${c.frame_age_s} s`}</td><td>{c.detections_enabled ? "pre-computed (demo)" : "none"}</td></tr>)}</tbody>
          </table></div>
          <details><summary>Detection log ({cams.leads.length})</summary>
            <table><thead><tr><th>Case</th><th>Camera</th><th>Clip time</th><th>Confidence</th><th>Person did</th><th>Outcome</th></tr></thead>
              <tbody>{cams.leads.map((l) => <tr key={l.incident_id}><td><a href={`#/incidents/${l.incident_id}`}>#{l.incident_id}</a></td><td>{l.camera_code}</td><td>{l.start_s}–{l.end_s} s, loop {l.loop + 1}</td><td>{l.confidence}</td><td>{l.action?.toLowerCase() ?? "nothing yet"}</td><td>{l.verification_status.toLowerCase()}</td></tr>)}</tbody></table>
          </details>
        </section>
      )}
      {al && (
        <section className="card stack" aria-label="Alerts log">
          <h2>Team alerts (demo notifications, not dispatch)</h2>
          <p className="small">Channel <b>{al.channel}</b> · allowlisted numbers {al.allowlist_size} · cap {al.cap_per_hour} per hour · SMS {al.sms_enabled ? "enabled" : "disabled (DLT)"} ·{" "}
            {Object.entries(al.counts).map(([k, n]) => `${k.toLowerCase()} ${n}`).join(", ") || "none yet"}</p>
          <div className="row">
            <span className={`chip ${al.kill_switch ? "late" : "state"}`}>Kill switch {al.kill_switch ? "ON: nothing is sent" : "off"}</span>
            <button className={al.kill_switch ? "secondary" : "danger"} onClick={() => kill(!al.kill_switch)}>{al.kill_switch ? "Turn kill switch off" : "Stop all alerts"}</button>
            <button className="secondary" onClick={loadAlerts}>Refresh</button>
          </div>
          <details>
            <summary>Last {al.rows.length} alerts</summary>
            <div className="scroll"><table className="wide">
              <thead><tr><th>Time</th><th>Trigger</th><th>Channel</th><th>To</th><th>Status</th><th>Text</th><th>Note</th></tr></thead>
              <tbody>{al.rows.map((a) => <tr key={a.id}><td className="nowrap">{new Date(a.created_at).toLocaleTimeString()}</td><td>{a.trigger.replace(/_/g, " ")}</td><td>{a.channel}</td><td className="mono">{a.recipient}</td><td>{a.status}</td><td className="small mono">{a.text}</td><td className="small">{a.note}</td></tr>)}</tbody>
            </table></div>
          </details>
        </section>
      )}
      {ov && (
        <>
          <section className="card stack" aria-label="Units">
            <h2>Units</h2>
            <div className="scroll"><table className="wide">
              <thead><tr><th>Unit</th><th>Status</th><th>GPS</th><th>Change status (reason required, audited)</th></tr></thead>
              <tbody>{ov.units.map((u) => (
                <tr key={u.id}><td>{u.code}</td><td>{u.availability.replace(/_/g, " ").toLowerCase()}</td><td>{u.freshness}</td>
                  <td><form className="row" onSubmit={(e) => { e.preventDefault(); const f = new FormData(e.currentTarget); edit(`/admin/resources/${u.id}`, { availability: f.get("a"), reason: f.get("r") }); }}>
                    <select name="a" defaultValue="" required aria-label={`New status for ${u.code}`}><option value="" disabled>Choose…</option><option>AVAILABLE</option><option>RETURNING</option><option>OFF_DUTY</option></select>
                    <input name="r" placeholder="reason" minLength={3} required aria-label="Reason" /><button className="secondary">Save</button></form></td></tr>))}</tbody>
            </table></div>
          </section>
          <section className="card stack" aria-label="Facilities">
            <h2>Facilities (sample data)</h2>
            <div className="scroll"><table className="wide">
              <thead><tr><th>Facility</th><th>Capabilities</th><th>Scheme</th><th>Last verified</th><th></th></tr></thead>
              <tbody>{ov.facilities.map((f) => (
                <tr key={f.id}><td>{f.name}</td>
                  <td>{CAPS.map((c) => <label key={c} className="pick small"><input type="checkbox" checked={f.capability_tags.includes(c)}
                    onChange={(e) => edit(`/admin/facilities/${f.id}`, { capability_tags: e.target.checked ? [...f.capability_tags, c] : f.capability_tags.filter((x) => x !== c) })} /> {c}</label>)}</td>
                  <td><input type="checkbox" checked={f.scheme_designated} aria-label="Scheme designated" onChange={(e) => edit(`/admin/facilities/${f.id}`, { scheme_designated: e.target.checked })} /></td>
                  <td>{f.last_verified_at ? new Date(f.last_verified_at).toLocaleString() : "never"}</td>
                  <td><button className="secondary" onClick={() => edit(`/admin/facilities/${f.id}`, { verified_now: true })}>Mark verified now</button></td></tr>))}</tbody>
            </table></div>
          </section>
          <section className="card stack" aria-label="Configuration">
            <h2>SLA, freshness and scoring (reference defaults; edits audited, safe ranges only)</h2>
            <p className="small muted">Every SLA step keeps a time limit and at least one escalation level: escalation cannot be switched off here.</p>
            <div className="scroll"><table className="wide">
              <thead><tr><th>Setting</th><th>Value</th><th>Allowed</th><th></th></tr></thead>
              <tbody>{ov.config.map((c) => (
                <tr key={c.path}><td className="mono">{c.path}</td><td>{c.value}</td><td>{c.min} to {c.max}</td>
                  <td><form className="row" onSubmit={(e) => { e.preventDefault(); edit("/admin/config", { path: c.path, value: Number(new FormData(e.currentTarget).get("v")) }); }}>
                    <input name="v" type="number" step="any" min={c.min} max={c.max} required aria-label={`New value for ${c.path}`} style={{ width: 110 }} /><button className="secondary">Set</button></form></td></tr>))}</tbody>
            </table></div>
          </section>
          <section className="card stack" aria-label="System health">
            <h2>System health: latency</h2>
            <div className="scroll"><table><thead><tr><th>Metric</th><th>Samples</th><th>p50 ms</th><th>p95 ms</th><th>max ms</th></tr></thead>
              <tbody>{ov.latency.map((l, i) => <tr key={i}><td>{l.name}</td><td>{l.samples}</td><td>{l.p50_ms}</td><td>{l.p95_ms}</td><td>{l.max_ms}</td></tr>)}</tbody></table></div>
          </section>
          <details className="card stack" aria-label="Audit log">
            <summary><h2 style={{ display: "inline" }}>Audit log ({ov.audit.length})</h2></summary>
            <form className="row" onSubmit={(e) => { e.preventDefault(); const f = new FormData(e.currentTarget); download(`/admin/record.csv?incident_id=${f.get("id")}`).catch((x) => setErr(errorText(x))); }}>
              <label>Case number<input name="id" type="number" min={1} required /></label><button className="secondary">Export case record (CSV)</button></form>
            <form className="row" onSubmit={(e) => { e.preventDefault(); const f = new FormData(e.currentTarget); const at = (k: string) => new Date(String(f.get(k))).toISOString(); download(`/admin/record.csv?${new URLSearchParams({ from: at("from"), to: at("to") })}`).catch((x) => setErr(errorText(x))); }}>
              <label>From<input name="from" type="datetime-local" required /></label><label>To<input name="to" type="datetime-local" required /></label><button className="secondary">Export period record (CSV)</button></form>
            <table><thead><tr><th>When</th><th>Who</th><th>What</th><th>Old</th><th>New</th></tr></thead>
              <tbody>{ov.audit.map((a) => <tr key={a.id}><td className="nowrap">{new Date(a.at).toLocaleString()}</td><td>{a.actor}</td><td className="mono small">{a.target}</td><td className="small">{a.old_value}</td><td className="small">{a.new_value}</td></tr>)}</tbody></table>
          </details>
        </>
      )}
      <section className="card">
        <h2>Users and roles</h2>
        <table>
          <thead><tr><th>Username</th><th>Name</th><th>Role</th><th>Tied to</th></tr></thead>
          <tbody>
            {users?.map((u) => (
              <tr key={u.id}><td className="mono">{u.username}</td><td>{u.display_name}</td><td>{ROLE_LABEL[u.role]}</td>
                <td>{u.resource_id ? `unit #${u.resource_id}` : u.facility_id ? `facility #${u.facility_id}` : "any"}</td></tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
