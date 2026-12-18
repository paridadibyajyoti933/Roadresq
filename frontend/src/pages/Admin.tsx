import { useEffect, useState } from "react";
import { api, errorText } from "../api/client";
import type { User } from "../api/types";
import { ROLE_LABEL } from "../state/auth";

type Decisions = {
  assignments: number; overrides: number; override_rate: number | null; override_reasons: [string, number][];
  close_calls: number; close_call_rate: number | null; decisions_timed: number; median_time_to_decision_s: number | null;
  urgent_skips: [string, number][]; checks_confirmed: number; useful_yes: number; useful_no: number;
};

/** Admin panel (read-only): users and roles. */
export function Admin() {
  const [users, setUsers] = useState<User[] | null>(null);
  const [dec, setDec] = useState<Decisions | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api<User[]>("/admin/users").then(setUsers, (e) => setErr(errorText(e)));
    api<Decisions>("/admin/decisions").then(setDec, (e) => setErr(errorText(e)));
  }, []);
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
