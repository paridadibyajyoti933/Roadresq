import { useState } from "react";
import { api, errorText } from "../api/client";
import type { Referral } from "../api/types";
import { DispatchStatus } from "./Chips";

const at = (iso: string | null) => (iso ? new Date(iso).toLocaleTimeString() : null);

/** Contacted, accepted, team ready and handover are separate facts and are shown as such. */
export function ReferralStatus({ r }: { r: Referral }) {
  const steps: [string, string | null][] = [
    ["Contacted (simulated)", at(r.contacted_at)],
    [r.status === "REJECTED" ? "Rejected" : "Accepted", r.status === "PENDING" ? null : `${at(r.response_at)}: ${r.reason}`],
    ["MIST card from the crew", at(r.mist_submitted_at)],
    ["Team ready", at(r.team_ready_at)],
    ["Handover confirmed", r.handover_at && `${at(r.handover_at)} by ${r.handover_confirmed_by}`],
  ];
  return (
    <div className="stack">
      <dl className="kv">
        {steps.map(([k, v]) => [<dt key={k}>{k}</dt>, <dd key={`${k}v`}>{v ? `✓ ${v}` : "not yet"}</dd>])}
      </dl>
      {r.message && <div className="small">Referral message: <DispatchStatus d={r.message} who="hospital" /></div>}
    </div>
  );
}

export function MistView({ r }: { r: Referral }) {
  if (!r.mist_submitted_at) return <p className="muted small">No MIST card yet. The crew submits it with the patient.</p>;
  return (
    <div>
      <h3>MIST card</h3>
      <dl className="kv">
        <dt>Mechanism</dt><dd>{r.mist_mechanism}</dd>
        <dt>Injuries</dt><dd>{r.mist_injuries}</dd>
        <dt>Signs</dt><dd>{r.mist_signs}</dd>
        <dt>Treatment</dt><dd>{r.mist_treatment}</dd>
      </dl>
      <p className="muted small">Free text from the crew at {at(r.mist_submitted_at)}. The app does not check or interpret it.</p>
    </div>
  );
}

const FIELDS = [
  ["mechanism", "Mechanism: what happened"],
  ["injuries", "Injuries seen"],
  ["signs", "Signs"],
  ["treatment", "Treatment given"],
] as const;

export function MistForm({ r, onSaved }: { r: Referral; onSaved: () => void }) {
  const [card, setCard] = useState({ mechanism: r.mist_mechanism ?? "", injuries: r.mist_injuries ?? "", signs: r.mist_signs ?? "", treatment: r.mist_treatment ?? "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  return (
    <form
      className="stack"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setErr(null);
        try {
          await api(`/referrals/${r.id}/mist`, { body: card });
          onSaved();
        } catch (x) {
          setErr(errorText(x));
        } finally {
          setBusy(false);
        }
      }}
    >
      <p className="small muted">Synthetic data only: do not enter real patient details.</p>
      {FIELDS.map(([k, label]) => (
        <label key={k}>
          {label}
          <textarea value={card[k]} onChange={(e) => setCard({ ...card, [k]: e.target.value })} required minLength={2} maxLength={1000} />
        </label>
      ))}
      {err && <div className="alert error" role="alert">{err}</div>}
      <button disabled={busy}>{busy ? "Saving…" : r.mist_submitted_at ? "Update MIST card" : "Submit MIST card"}</button>
    </form>
  );
}
