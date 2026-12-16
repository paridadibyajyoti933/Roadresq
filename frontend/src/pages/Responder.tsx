import { useCallback, useEffect, useState } from "react";
import { api, errorText } from "../api/client";
import type { Incident } from "../api/types";
import { DispatchStatus, DueChip, PriorityChip, StateChip } from "../components/Chips";
import { ReasonForm } from "../components/ReasonForm";
import { MistForm } from "../components/Referral";
import { useSession } from "../state/auth";
import { useLive, useLiveStatus } from "../state/live";

// The one next step for each assignment status.
const NEXT: Record<string, [action: string, label: string]> = {
  DISPATCHED: ["acknowledge", "Accept assignment"],
  ACKNOWLEDGED: ["depart", "Departing now"],
  EN_ROUTE: ["arrive", "Arrived on scene"],
  ON_SCENE: ["transfer", "Patient on board, leaving scene"],
};
const REJECTABLE = ["ASSIGNED", "DISPATCHED", "ACKNOWLEDGED", "EN_ROUTE"];

function AssignmentCard({ inc, fetchedAt, onChanged }: { inc: Incident; fetchedAt: number; onChanged: () => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const a = inc.assignment!;
  const next = NEXT[a.status];
  return (
    <article className="card stack">
      <div className="row">
        <h2 style={{ margin: 0 }}>{a.resource.code}</h2>
        <PriorityChip p={inc.priority} />
        <StateChip s={a.status} />
        {inc.next_due?.owner_role === "responder" && <DueChip due={inc.next_due} fetchedAt={fetchedAt} />}
      </div>
      <dl className="kv">
        <dt>Incident</dt><dd><a href={`#/incidents/${inc.id}`}>#{inc.id} (details and route)</a></dd>
        <dt>Location</dt><dd>{inc.location_text ?? "-"} <span className="mono small">({inc.lat.toFixed(5)}, {inc.lon.toFixed(5)})</span></dd>
        <dt>Injured (reported)</dt><dd>{inc.reported_injured_count}</dd>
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
              await api(`/assignments/${a.id}/${next[0]}`, { method: "POST" });
            } catch (e) {
              setErr(errorText(e));
            } finally {
              onChanged();
              setBusy(false);
            }
          }}
        >
          {busy ? "Saving…" : next[1]}
        </button>
      ) : (
        <p className="muted">{a.status === "ASSIGNED" ? "Waiting for the dispatch message." : "Patient on board. The hospital confirms the handover; that releases your unit."}</p>
      )}
      <div>
        <h3>Receiving facility</h3>
        {!inc.referral ? <p className="muted small">{inc.workflow_state === "HOSPITAL_REJECTED" ? "The hospital rejected the patient. " : ""}No facility yet. The operator chooses and contacts one.</p> : (
          <p className="small"><strong>{inc.referral.facility.name}</strong>: {inc.referral.status === "PENDING" ? "contacted, no answer yet" : inc.referral.team_ready_at ? "accepted, team ready" : "accepted, team not ready yet"}</p>
        )}
      </div>
      {inc.referral && ["ON_SCENE", "TRANSPORTING"].includes(a.status) && (
        <details open={!inc.referral.mist_submitted_at}>
          <summary>MIST card {inc.referral.mist_submitted_at ? "(submitted: open to correct)" : "(required before handover)"}</summary>
          <MistForm key={inc.referral.id} r={inc.referral} onSaved={onChanged} />
        </details>
      )}
      {REJECTABLE.includes(a.status) && (
        <details>
          <summary>{a.status === "DISPATCHED" || a.status === "ASSIGNED" ? "Reject assignment" : "Cannot continue"}</summary>
          <ReasonForm title="Hand back to the operator" submitLabel="Reject assignment" danger
            onSubmit={async (reason) => (await api(`/assignments/${a.id}/reject`, { body: { reason } }), onChanged())} />
        </details>
      )}
    </article>
  );
}

/** Crew view, mobile layout. Buttons record crew actions in the demo; nothing real is contacted. */
export function Responder() {
  const session = useSession();
  const { connected } = useLiveStatus();
  const [data, setData] = useState<{ list: Incident[]; fetchedAt: number } | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setData({ list: await api<Incident[]>("/assignments"), fetchedAt: Date.now() });
      setErr(null);
    } catch (e) {
      setErr(errorText(e));
    }
  }, []);
  useEffect(() => void load(), [load, connected]);
  useLive((m) => {
    if (m.topic === "incident.updated") load();
  });

  return (
    <div className="mobile stack">
      <h1>My assignments</h1>
      <p className="muted small">{session?.user.resource_id ? "Showing your unit only." : "This account can act for any unit."} Simulated demo.</p>
      {err && <div className="alert error" role="alert">{err}</div>}
      {!data ? !err && <p className="muted">Loading assignments…</p> : data.list.length === 0 ? (
        <p className="card">No active assignment. A new one appears here by itself.</p>
      ) : data.list.map((i) => <AssignmentCard key={i.assignment!.id} inc={i} fetchedAt={data.fetchedAt} onChanged={load} />)}
    </div>
  );
}
