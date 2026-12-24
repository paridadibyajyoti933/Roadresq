import { useCallback, useEffect, useMemo, useState } from "react";
import { api, errorText } from "../api/client";
import type { Incident } from "../api/types";
import { EtaSource } from "../components/Candidates";
import { DueChip, PriorityChip, StateChip } from "../components/Chips";
import { ReasonForm } from "../components/ReasonForm";
import { MistView, ReferralStatus } from "../components/Referral";
import { useSession } from "../state/auth";
import { coalesce, useLive, useLiveStatus } from "../state/live";

function ReferralCard({ inc, fetchedAt, onChanged }: { inc: Incident; fetchedAt: number; onChanged: () => void }) {
  const [decision, setDecision] = useState("ACCEPTED");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const r = inc.referral!;

  async function send(path: string, body?: unknown) {
    setBusy(true);
    setErr(null);
    try {
      await api(path, { method: "POST", body });
    } catch (e) {
      setErr(errorText(e));
    } finally {
      onChanged();
      setBusy(false);
    }
  }
  const respond = async (value: string, reason: string) => {
    await api(`/referrals/${r.id}/response`, { body: { decision: value, reason } });
    onChanged();
  };
  const waiting = [
    !r.team_ready_at && "team ready",
    !r.mist_submitted_at && "the MIST card from the crew",
    inc.workflow_state !== "PATIENT_TRANSFER" && "the crew to report the patient on board",
  ].filter(Boolean);

  return (
    <article className="card stack">
      <div className="row">
        <h2 style={{ margin: 0 }}>Incident #{inc.id}</h2>
        <PriorityChip p={inc.priority} />
        <StateChip s={inc.workflow_state} />
        {inc.next_due?.owner_role === "hospital" && <DueChip due={inc.next_due} fetchedAt={fetchedAt} />}
      </div>
      <dl className="kv">
        <dt>Facility</dt><dd>{r.facility.name}</dd>
        <dt>Crash site</dt><dd>{inc.location_text ?? `${inc.lat.toFixed(4)}, ${inc.lon.toFixed(4)}`}</dd>
        <dt>Patients</dt><dd>{inc.patients_count}</dd>
        <dt>Description</dt><dd>{inc.description ?? "-"}</dd>
        <dt>Ambulance</dt><dd>{inc.assignment ? `${inc.assignment.resource.code}: ${inc.assignment.status.replace(/_/g, " ").toLowerCase()}` : "released"}</dd>
        <dt>Road time, crash site to here</dt><dd>{r.eta_s == null ? "unknown" : `${Math.round(r.eta_s / 60)} min`} <span className="muted small">(not a live arrival time)</span> {r.eta_source && <EtaSource r={r.eta_source} />}</dd>
      </dl>
      <ReferralStatus r={r} />
      <MistView r={r} />
      {err && <div className="alert error" role="alert">{err}</div>}
      {r.status === "PENDING" && (
        <ReasonForm title="Answer the referral" submitLabel={decision === "ACCEPTED" ? "Accept patient" : "Reject patient"} danger={decision === "REJECTED"}
          onSubmit={(reason) => respond(decision, reason)}>
          <label>
            Answer
            <select value={decision} onChange={(e) => setDecision(e.target.value)}>
              <option value="ACCEPTED">Accept</option>
              <option value="REJECTED">Reject</option>
            </select>
          </label>
        </ReasonForm>
      )}
      {r.status === "ACCEPTED" && !r.team_ready_at && (
        <button className="big" disabled={busy} onClick={() => send(`/referrals/${r.id}/team-ready`)}>Acknowledge, team ready</button>
      )}
      {r.status === "ACCEPTED" && !r.handover_at && (
        <>
          <button className="big" disabled={busy || waiting.length > 0} onClick={() => send(`/incidents/${inc.id}/handover`, { referral_id: r.id })}>Confirm patient handover</button>
          {waiting.length > 0 && <p className="muted small">Handover waits for: {waiting.join(", ")}.</p>}
          <details>
            <summary>Can no longer receive the patient</summary>
            <ReasonForm title="Hand back to the operator" submitLabel="Reject patient" danger onSubmit={(reason) => respond("REJECTED", reason)} />
          </details>
        </>
      )}
      {r.handover_at && <div className="alert ok">Handover confirmed. The operator closes the case.</div>}
    </article>
  );
}

/** Hospital desk. Answers are demo records; no real hospital is contacted. */
export function Hospital() {
  const session = useSession();
  const { connected } = useLiveStatus();
  const [data, setData] = useState<{ list: Incident[]; fetchedAt: number } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(async () => {
    try {
      setData({ list: await api<Incident[]>("/referrals"), fetchedAt: Date.now() });
      setErr(null);
    } catch (e) {
      setErr(errorText(e));
    }
  }, []);
  useEffect(() => void load(), [load, connected]);
  const loadSoon = useMemo(() => coalesce(load), [load]);
  useLive((m) => {
    if (m.topic === "incident.updated") loadSoon();
  });
  return (
    <div className="mobile stack">
      <h1>Incoming referrals</h1>
      <p className="muted small">{session?.user.facility_id ? "Showing your facility only." : "This account can answer for any facility."}</p>
      {err && <div className="alert error" role="alert">{err}</div>}
      {!data ? !err && <p className="muted">Loading referrals…</p> : data.list.length === 0 ? (
        <p className="card">No open referral. A new one appears here by itself.</p>
      ) : data.list.map((i) => <ReferralCard key={i.referral!.id} inc={i} fetchedAt={data.fetchedAt} onChanged={load} />)}
    </div>
  );
}
