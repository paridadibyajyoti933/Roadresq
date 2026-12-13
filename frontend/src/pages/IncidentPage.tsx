import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, errorText } from "../api/client";
import type { Incident, Priority, TimelineEvent } from "../api/types";
import { DueChip, PriorityChip, StateChip } from "../components/Chips";
import { MapView } from "../components/MapView";
import { Timeline } from "../components/Timeline";
import { useSession } from "../state/auth";
import { useLive } from "../state/live";

/** A form whose submit needs a reason (min 3 chars, also enforced by the API). */
function ReasonForm({ title, submitLabel, danger, children, onSubmit }: {
  title: string;
  submitLabel: string;
  danger?: boolean;
  children?: ReactNode;
  onSubmit: (reason: string) => Promise<unknown>;
}) {
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  return (
    <form
      className="card stack"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setErr(null);
        try {
          await onSubmit(reason.trim());
          setReason("");
        } catch (x) {
          setErr(errorText(x));
        } finally {
          setBusy(false);
        }
      }}
    >
      <h3>{title}</h3>
      {children}
      <label>
        Reason (required)
        <textarea value={reason} onChange={(e) => setReason(e.target.value)} required minLength={3} maxLength={1000} />
      </label>
      {err && <div className="alert error" role="alert">{err}</div>}
      <button className={danger ? "danger" : ""} disabled={busy || reason.trim().length < 3}>{busy ? "Saving…" : submitLabel}</button>
    </form>
  );
}

export function IncidentPage({ id }: { id: number }) {
  const session = useSession();
  const [inc, setInc] = useState<(Incident & { fetchedAt: number }) | null>(null);
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [decision, setDecision] = useState("VERIFIED");
  const [prio, setPrio] = useState<Priority | "">("");

  const load = useCallback(async () => {
    try {
      const [i, ev] = await Promise.all([api<Incident>(`/incidents/${id}`), api<TimelineEvent[]>(`/incidents/${id}/timeline`)]);
      setInc({ ...i, fetchedAt: Date.now() });
      setEvents(ev);
      setErr(null);
    } catch (e) {
      setErr(errorText(e));
    }
  }, [id]);
  useEffect(() => void load(), [load]);
  useLive((m) => {
    if ((m.topic === "incident.updated" && Number(m.data.id) === id) || (m.topic === "task.updated" && Number(m.data.incident_id) === id)) load();
  });

  if (err && !inc) return <div className="alert error" role="alert">{err}</div>;
  if (!inc) return <p className="muted">Loading incident…</p>;

  const canAct = session?.user.role === "operator" || session?.user.role === "admin";
  const can = (s: string) => inc.allowed_transitions.includes(s);
  const verifyOptions = [
    can("VERIFYING") && ["START", "Start verification"],
    (can("VERIFYING") || can("VERIFIED")) && ["VERIFIED", "Verified: genuine crash"],
    can("REJECTED") && ["REJECTED", "Reject: not genuine"],
  ].filter(Boolean) as [string, string][];
  const chosen = verifyOptions.some(([v]) => v === decision) ? decision : verifyOptions[0]?.[0];
  const open = !["CLOSED", "CANCELLED", "REJECTED"].includes(inc.workflow_state);

  return (
    <div className="stack">
      <div className="row">
        <a href="#/">← Dashboard</a>
        <h1 style={{ margin: 0 }}>Incident #{inc.id}</h1>
        <PriorityChip p={inc.priority} />
        <StateChip s={inc.workflow_state} />
        <span className="chip state">{inc.verification_status}</span>
        <DueChip due={inc.next_due} fetchedAt={inc.fetchedAt} />
        {inc.is_synthetic && <span className="chip flag">SYNTHETIC</span>}
      </div>
      {err && <div className="alert error" role="alert">{err}</div>}
      {inc.dup_status === "FLAGGED" && (
        <div className="alert warn">Possible duplicate of <a href={`#/incidents/${inc.dup_of_id}`}>#{inc.dup_of_id}</a>. Both reports are kept; an operator decides (never auto-merged).</div>
      )}
      <div className="grid2">
        <section className="card stack">
          <h2>Details</h2>
          <dl className="kv">
            <dt>Received</dt><dd>{new Date(inc.received_at).toLocaleString()}</dd>
            <dt>Source</dt><dd>{inc.source_type.replace(/_/g, " ")}</dd>
            <dt>Location</dt><dd>{inc.location_text ?? "-"} <span className="muted small mono">({inc.lat.toFixed(5)}, {inc.lon.toFixed(5)})</span></dd>
            <dt>Highway ref</dt><dd>{inc.highway_ref ?? "-"}</dd>
            <dt>Location confidence</dt><dd>{inc.location_confidence}</dd>
            <dt>Reported injured</dt><dd>{inc.reported_injured_count}</dd>
            <dt>Patients</dt><dd>{inc.patients_count}</dd>
            <dt>Description</dt><dd>{inc.description ?? "-"}</dd>
            <dt>Priority</dt><dd>{inc.priority ? `${inc.priority}: ${inc.priority_reason}` : "Not set"}</dd>
            <dt>Rule-based suggestion</dt><dd>{inc.suggested_priority}: {inc.suggested_priority_reason} <span className="muted small">(aid only; a human decides)</span></dd>
          </dl>
          {inc.closure_missing && inc.closure_missing.length > 0 && (
            <div>
              <h3>Missing before closure</h3>
              <ul className="small">{inc.closure_missing.map((m) => <li key={m}>{m}</li>)}</ul>
            </div>
          )}
        </section>
        <MapView points={[{ id: inc.id, lat: inc.lat, lon: inc.lon, color: "#d55e00", label: `#${inc.id}` }]} small zoom={13} />
      </div>

      {canAct && open && (
        <div className="grid2">
          {inc.verification_status !== "VERIFIED" && verifyOptions.length > 0 && (
            <ReasonForm
              title="Verify report"
              submitLabel="Record decision"
              danger={chosen === "REJECTED"}
              onSubmit={async (reason) => (await api(`/incidents/${id}/verify`, { body: { decision: chosen, reason } }), load())}
            >
              <label>
                Decision
                <select value={chosen} onChange={(e) => setDecision(e.target.value)}>
                  {verifyOptions.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </label>
            </ReasonForm>
          )}
          {inc.verification_status === "VERIFIED" && (
            <ReasonForm
              title={inc.priority ? "Change priority" : "Set priority"}
              submitLabel="Save priority"
              onSubmit={async (reason) => (await api(`/incidents/${id}/prioritise`, { body: { priority: prio || inc.suggested_priority, reason } }), load())}
            >
              <label>
                Priority (suggested {inc.suggested_priority}: {inc.suggested_priority_reason})
                <select value={prio || inc.suggested_priority} onChange={(e) => setPrio(e.target.value as Priority)}>
                  <option value="P1">P1: highest</option>
                  <option value="P2">P2</option>
                  <option value="P3">P3</option>
                </select>
              </label>
            </ReasonForm>
          )}
          {can("CANCELLED") && (
            <ReasonForm title="Cancel incident" submitLabel="Cancel incident" danger
              onSubmit={async (reason) => (await api(`/incidents/${id}/cancel`, { body: { reason } }), load())} />
          )}
        </div>
      )}
      {!canAct && <p className="muted small">Signed in as {session?.user.role}: read-only view. Operators verify and prioritise.</p>}

      <section className="card stack">
        <h2>Timeline ({events.length} events, append-only)</h2>
        <Timeline events={events} />
      </section>
    </div>
  );
}
