import { useEffect, useState } from "react";
import { api, errorText } from "../api/client";
import type { Incident } from "../api/types";
import { ReasonForm } from "./ReasonForm";

const ROWS: [string, (i: Incident) => string][] = [
  ["State", (i) => i.workflow_state.replace(/_/g, " ")],
  ["Source", (i) => i.source_type.replace(/_/g, " ")],
  ["Received", (i) => new Date(i.received_at).toLocaleString()],
  ["Location", (i) => `${i.location_text ?? "-"} (${i.lat.toFixed(5)}, ${i.lon.toFixed(5)})`],
  ["Injured / patients", (i) => `${i.reported_injured_count} / ${i.patients_count}`],
  ["Description", (i) => i.description ?? "-"],
];

/** Both reports side by side. The operator decides; nothing is merged. */
export function DuplicateReview({ inc, canAct, onChanged }: { inc: Incident; canAct: boolean; onChanged: () => void }) {
  const [other, setOther] = useState<Incident | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [decision, setDecision] = useState("DISMISSED");
  useEffect(() => {
    api<Incident>(`/incidents/${inc.dup_of_id}`).then(setOther).catch((e) => setErr(errorText(e)));
  }, [inc.dup_of_id]);
  return (
    <section className="card stack">
      <div className="alert warn">Possible duplicate of <a href={`#/incidents/${inc.dup_of_id}`}>#{inc.dup_of_id}</a>. Both reports are kept; an operator decides (never auto-merged).</div>
      {err && <div className="alert error" role="alert">{err}</div>}
      {other && (
        <div className="scroll">
          <table>
            <thead><tr><th /><th>This report (#{inc.id})</th><th>Earlier report (#{other.id})</th></tr></thead>
            <tbody>{ROWS.map(([k, f]) => <tr key={k}><th>{k}</th><td>{f(inc)}</td><td>{f(other)}</td></tr>)}</tbody>
          </table>
        </div>
      )}
      {canAct && (
        <ReasonForm title="Duplicate review" submitLabel="Record decision" danger={decision === "CONFIRMED"}
          onSubmit={async (reason) => (await api(`/incidents/${inc.id}/dedup`, { body: { decision, reason } }), onChanged())}>
          <label>
            Decision
            <select value={decision} onChange={(e) => setDecision(e.target.value)}>
              <option value="DISMISSED">Not a duplicate: continue both</option>
              <option value="CONFIRMED">Duplicate: cancel this report, keep it on record</option>
            </select>
          </label>
        </ReasonForm>
      )}
    </section>
  );
}
