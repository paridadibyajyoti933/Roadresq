import { useState } from "react";
import { api } from "../api/client";
import type { Incident, Priority } from "../api/types";
import { go } from "../state/router";
import { PriorityChip, StateChip } from "./Chips";
import { ReasonForm } from "./ReasonForm";

/** Other patients of the same crash. Each case has its own unit, hospital and closure. */
export function SameCrash({ inc, canAdd }: { inc: Incident; canAdd: boolean }) {
  const [key] = useState(() => `patient-${crypto.randomUUID()}`); // kept across retries, so a double submit is one case
  const [prio, setPrio] = useState<Priority>("P2");
  const cases = inc.same_crash ?? [];
  if (!cases.length && !canAdd) return null;
  return (
    <section className="card stack">
      <h2>Patients of this crash</h2>
      <p className="small">
        This case covers {inc.patients_count} {inc.patients_count === 1 ? "patient" : "patients"} with one unit and one hospital.
        {inc.patients_count > 1 && " Add a case for each patient who needs a separate unit or hospital."}
      </p>
      {cases.map((c) => (
        <div key={c.id} className="row small">
          <a href={`#/incidents/${c.id}`}>Case #{c.id}</a><PriorityChip p={c.priority} /><StateChip s={c.workflow_state} />
          {c.patients_count} {c.patients_count === 1 ? "patient" : "patients"}
        </div>
      ))}
      {canAdd && (
        <details>
          <summary>Add a case for another patient</summary>
          <ReasonForm title="Another patient" submitLabel="Add case"
            onSubmit={async (reason) => go(`/incidents/${(await api<Incident>(`/incidents/${inc.id}/patients`, { body: { idempotency_key: key, priority: prio, reason } })).id}`)}>
            <label>
              Priority
              <select value={prio} onChange={(e) => setPrio(e.target.value as Priority)}>
                <option value="P1">P1: highest</option>
                <option value="P2">P2</option>
                <option value="P3">P3</option>
              </select>
            </label>
          </ReasonForm>
        </details>
      )}
    </section>
  );
}
