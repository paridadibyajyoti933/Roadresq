import { useEffect, useState } from "react";
import { api, errorText } from "../api/client";
import type { User } from "../api/types";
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
