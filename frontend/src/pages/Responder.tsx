import { useCallback, useEffect, useMemo, useState } from "react";
import { api, errorText } from "../api/client";
import type { Incident, Reroute } from "../api/types";
import { EtaSource } from "../components/Candidates";
import { DispatchStatus, DueChip, PriorityChip, StateChip } from "../components/Chips";
import { PhoneGps } from "../components/PhoneGps";
import { ReasonForm } from "../components/ReasonForm";
import { MistForm } from "../components/Referral";
import { ASSIGNMENTS_KEY, useSession } from "../state/auth";
import { coalesce, useLive, useLiveStatus } from "../state/live";
import { dismiss, onDelivered, send, useOutbox, type Pending } from "../state/outbox";

// The one next step for each assignment status, and the status it leads to.
const NEXT: Record<string, [action: string, label: string, to: string]> = {
  DISPATCHED: ["acknowledge", "Accept assignment", "ACKNOWLEDGED"],
  ACKNOWLEDGED: ["depart", "Departing now", "EN_ROUTE"],
  EN_ROUTE: ["arrive", "Arrived on scene", "ON_SCENE"],
  ON_SCENE: ["transfer", "Patient on board, leaving scene", "TRANSPORTING"],
};
const AFTER: Record<string, string> = { reject: "REJECTED", ...Object.fromEntries(Object.values(NEXT).map(([a, , to]) => [a, to])) };
const REJECTABLE = ["ASSIGNED", "DISPATCHED", "ACKNOWLEDGED", "EN_ROUTE"];
const clockTime = (t: string | number) => new Date(t).toLocaleTimeString();

function RerouteCard({ assignment, s, onChanged }: { assignment: number; s: Reroute; onChanged: () => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  async function decide(decision: string) {
    setBusy(true);
    setErr(null);
    try {
      await api(`/assignments/${assignment}/reroute`, { body: { decision } });
      onChanged();
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="alert warn stack" role="alert">
      <div><strong>Off the planned route by {s.off_route_m} m.</strong> Suggested: a new route from your position, {Math.ceil(s.eta_s / 60)} min, {(s.distance_m / 1000).toFixed(1)} km. See "details and route".</div>
      <div className="small"><EtaSource r={s} /></div>
      <div className="row">
        <button disabled={busy} onClick={() => decide("ACCEPTED")}>Take the new route</button>
        <button className="secondary" disabled={busy} onClick={() => decide("DECLINED")}>Keep my own route</button>
      </div>
      {err && <div role="alert">{err}</div>}
    </div>
  );
}

function AssignmentCard({ inc, pending, fetchedAt, onChanged }: { inc: Incident; pending: Pending[]; fetchedAt: number; onChanged: () => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const a = inc.assignment!;
  // Steps waiting on this device count for the crew's next button only; the operator does not see them yet.
  const status = pending.reduce((s, p) => AFTER[p.action] ?? s, a.status);
  const next = NEXT[status];
  const mistWaiting = pending.some((p) => p.action === "mist");
  return (
    <article className="card stack">
      <div className="row">
        <h2 style={{ margin: 0 }}>{a.resource.code}</h2>
        <PriorityChip p={inc.priority} />
        <StateChip s={status} />
        {status !== a.status && <span className="chip flag">NOT SENT YET</span>}
        {inc.next_due?.owner_role === "responder" && <DueChip due={inc.next_due} fetchedAt={fetchedAt} />}
      </div>
      {a.reroute && status === a.status && <RerouteCard assignment={a.id} s={a.reroute} onChanged={onChanged} />}
      <dl className="kv">
        <dt>Incident</dt><dd><a href={`#/incidents/${inc.id}`}>#{inc.id} (details and route)</a></dd>
        <dt>Location</dt><dd>{inc.location_text ?? "-"} <span className="mono small">({inc.lat.toFixed(5)}, {inc.lon.toFixed(5)})</span></dd>
        <dt>Injured (reported)</dt><dd>{inc.reported_injured_count}</dd>
        <dt>Your patients</dt><dd>{inc.patients_count}</dd>
        <dt>Description</dt><dd>{inc.description ?? "-"}</dd>
        <dt>Dispatch message</dt><dd><DispatchStatus d={a.dispatch} /></dd>
      </dl>
      {err && <div className="alert error" role="alert">{err}</div>}
      {next ? (
        <button
          className="big"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            setErr(null);
            try {
              await send({ assignment: a.id, action: next[0], label: next[1], path: `/assignments/${a.id}/${next[0]}` });
            } catch (e) {
              setErr(`Not saved: ${errorText(e)}`);
            } finally {
              setBusy(false);
            }
          }}
        >
          {busy ? "Saving…" : next[1]}
        </button>
      ) : (
        <p className="muted">{status === "ASSIGNED" ? "Waiting for the dispatch message." : status === "REJECTED" ? "Handed back on this device. The operator does not know yet." : "Patient on board. The hospital confirms the handover; that releases your unit."}</p>
      )}
      <div>
        <h3>Receiving facility</h3>
        {!inc.referral ? <p className="muted small">{inc.workflow_state === "HOSPITAL_REJECTED" ? "The hospital rejected the patient. " : ""}No facility yet. The operator chooses and contacts one.</p> : (
          <p className="small"><strong>{inc.referral.facility.name}</strong>: {inc.referral.status === "PENDING" ? "contacted, no answer yet" : inc.referral.team_ready_at ? "accepted, team ready" : "accepted, team not ready yet"}</p>
        )}
      </div>
      {inc.referral && ["ON_SCENE", "TRANSPORTING"].includes(status) && (
        <details open={!inc.referral.mist_submitted_at && !mistWaiting}>
          <summary>MIST card {mistWaiting ? "(saved on this device, not sent yet)" : inc.referral.mist_submitted_at ? "(submitted: open to correct)" : "(required before handover)"}</summary>
          <MistForm key={inc.referral.id} r={inc.referral}
            onSubmit={(card) => send({ assignment: a.id, action: "mist", label: "MIST card", path: `/referrals/${inc.referral!.id}/mist`, body: card })} />
        </details>
      )}
      {REJECTABLE.includes(status) && (
        <details>
          <summary>{status === "DISPATCHED" || status === "ASSIGNED" ? "Reject assignment" : "Cannot continue"}</summary>
          <ReasonForm title="Hand back to the operator" submitLabel="Reject assignment" danger
            onSubmit={(reason) => send({ assignment: a.id, action: "reject", label: "Reject assignment", path: `/assignments/${a.id}/reject`, body: { reason } })} />
        </details>
      )}
    </article>
  );
}

type Loaded = { user: string; list: Incident[]; fetchedAt: number };

/** Crew view, mobile layout. Buttons record crew actions in the demo; nothing real is contacted. */
export function Responder() {
  const session = useSession();
  const username = session!.user.username;
  const { connected } = useLiveStatus();
  // The last list is kept on the device, so the page still works after a reload without a connection.
  const [data, setData] = useState<Loaded | null>(() => {
    const saved: Loaded | null = JSON.parse(localStorage.getItem(ASSIGNMENTS_KEY) ?? "null");
    return saved?.user === username ? saved : null;
  });
  const [err, setErr] = useState<string | null>(null);
  const mine = useOutbox().filter((p) => p.user === username);
  const waiting = mine.filter((p) => !p.error);

  const load = useCallback(async () => {
    try {
      const d = { user: username, list: await api<Incident[]>("/assignments"), fetchedAt: Date.now() };
      setData(d);
      localStorage.setItem(ASSIGNMENTS_KEY, JSON.stringify(d));
      setErr(null);
    } catch (e) {
      setErr(errorText(e));
    }
  }, [username]);
  useEffect(() => void load(), [load, connected]);
  useEffect(() => onDelivered(load), [load]);
  const loadSoon = useMemo(() => coalesce(load), [load]);
  useLive((m) => {
    if (m.topic === "incident.updated") loadSoon();
  });

  return (
    <div className="mobile stack">
      <h1>My assignments</h1>
      <p className="muted small">{session?.user.resource_id ? "Showing your unit only." : "This account can act for any unit."}</p>
      {session?.user.resource_id && <PhoneGps resourceId={session.user.resource_id} code={session.user.username.replace(/^resp-/, "").toUpperCase()} />}
      {err && <div className="alert error" role="alert">{err}{data && ` Showing the list from ${clockTime(data.fetchedAt)}.`}</div>}
      {waiting.length > 0 && (
        <div className="alert warn" role="status">
          <strong>Saved on this device, waiting to be sent:</strong>
          <ul>{waiting.map((p) => <li key={p.id}>{p.label}, {clockTime(p.occurred_at)}</li>)}</ul>
          The operator does not see these yet. They are sent by themselves when the connection is back.
        </div>
      )}
      {mine.filter((p) => p.error).map((p) => (
        <div key={p.id} className="alert error stack" role="alert">
          <div><strong>Not accepted: {p.label}, {clockTime(p.occurred_at)}.</strong> {p.error}</div>
          <div><button className="secondary" onClick={() => dismiss(p)}>Dismiss</button></div>
        </div>
      ))}
      {!data ? !err && <p className="muted">Loading assignments…</p> : data.list.length === 0 ? (
        <p className="card">No active assignment. A new one appears here by itself.</p>
      ) : data.list.map((i) => <AssignmentCard key={i.assignment!.id} inc={i} pending={waiting.filter((p) => p.assignment === i.assignment!.id)} fetchedAt={data.fetchedAt} onChanged={load} />)}
    </div>
  );
}
