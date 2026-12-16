import { useCallback, useEffect, useState } from "react";
import { api, errorText } from "../api/client";
import type { FacilityOptions, Incident } from "../api/types";
import { EtaSource, mins } from "../components/Candidates";
import { DueChip, PriorityChip, StateChip } from "../components/Chips";
import { ReasonForm } from "../components/ReasonForm";
import { MistView, ReferralStatus } from "../components/Referral";
import { useSession } from "../state/auth";
import { useLive } from "../state/live";

// Same states as REFERRABLE in services/referral.py.
const REFERRABLE = ["ACKNOWLEDGED", "EN_ROUTE", "TRACKING_STALE", "ON_SCENE", "PATIENT_TRANSFER", "HOSPITAL_REJECTED"];

function Options({ inc, onChanged }: { inc: Incident; onChanged: () => void }) {
  const [data, setData] = useState<FacilityOptions | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [picked, setPicked] = useState<number | null>(null);
  useEffect(() => {
    api<FacilityOptions>(`/incidents/${inc.id}/facility-options`).then((d) => (setData(d), setErr(null))).catch((e) => setErr(errorText(e)));
  }, [inc.id, inc.priority, inc.lat, inc.lon, inc.referrals?.length, inc.referral?.id]);

  if (err) return <div className="alert error" role="alert">{err}</div>;
  if (!data) return <p className="muted">Comparing facilities…</p>;
  const current = inc.referral?.facility_id;
  const choice = data.options.find((o) => o.facility.id === picked && o.facility.id !== current)?.facility;
  return (
    <section className="card stack">
      <h2>{inc.referral ? "Change the facility" : "Choose a facility"}</h2>
      <EtaSource r={data} />
      <p className="small muted">
        ETAs run from the {data.origin}, not from the ambulance's current position. {data.compared_capabilities.length > 0 && `Compared for ${inc.priority}: ${data.compared_capabilities.join(", ").replace(/_/g, " ")}. `}
        Facility data is a simulated sample: no live bed or capacity data. Nothing is preselected.
      </p>
      <div className="scroll">
        <table className="wide">
          <thead><tr><th>Facility</th><th>Road ETA</th><th>Capability (sample)</th><th>Cashless scheme (sample)</th><th>Trade-off</th><th>Source</th></tr></thead>
          <tbody>
            {data.options.map((o) => (
              <tr key={o.facility.id} className={picked === o.facility.id ? "sel" : ""}>
                <td>
                  <label className="pick wrap">
                    <input type="radio" name="facility" disabled={o.facility.id === current} checked={picked === o.facility.id} onChange={() => setPicked(o.facility.id)} />
                    {o.facility.name}
                  </label>
                  {o.facility.id === current && <span className="chip state">Current referral</span>}
                  {o.rejected && <span className="chip late">Rejected</span>}
                </td>
                <td className="nowrap">{o.eta_s == null ? "-" : <>{mins(o.eta_s)}<div className="muted small">{((o.distance_m ?? 0) / 1000).toFixed(1)} km</div></>}</td>
                <td className="small">{o.facility.capability_tags.join(", ").replace(/_/g, " ") || "none listed"}</td>
                <td>{o.facility.scheme_designated ? "Yes" : "No"}</td>
                <td className="small">{o.trade_off}</td>
                <td className="small muted">{o.facility.source}. Last verified: {o.facility.last_verified_at ? new Date(o.facility.last_verified_at).toLocaleString() : "never"} (simulated sample)</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {choice ? (
        <ReasonForm
          title={`Contact ${choice.name}`}
          submitLabel="Contact facility (simulated)"
          onSubmit={async (reason) => {
            await api(`/incidents/${inc.id}/referrals`, { body: { facility_id: choice.id, reason } });
            setPicked(null);
            onChanged();
          }}
        >
          {inc.referral && <div className="alert warn">This ends the current referral to {inc.referral.facility.name}.</div>}
        </ReasonForm>
      ) : <p className="muted small">Select a facility to contact it.</p>}
    </section>
  );
}

function Closure({ inc, onChanged }: { inc: Incident; onChanged: () => void }) {
  const [disposition, setDisposition] = useState("");
  const [exception, setException] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const missing = inc.closure_missing ?? [];
  const handedOver = inc.workflow_state === "HANDOVER";
  return (
    <form
      className="card stack"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setErr(null);
        try {
          await api(`/incidents/${inc.id}/close`, { body: { disposition: disposition.trim(), confirm, exception_reason: (!handedOver && exception.trim()) || null } });
          onChanged();
        } catch (x) {
          setErr(errorText(x));
        } finally {
          setBusy(false);
        }
      }}
    >
      <h2>Close the case</h2>
      {missing.length > 0 && <div><h3>Missing before closure</h3><ul className="small">{missing.map((m) => <li key={m}>{m}</li>)}</ul></div>}
      <p className="small">Finish operator tasks on the <a href={`#/incidents/${inc.id}`}>incident page</a>.</p>
      <label>Disposition: how the case ended (required)
        <textarea value={disposition} onChange={(e) => setDisposition(e.target.value)} required minLength={3} maxLength={1000} />
      </label>
      {!handedOver && (
        <label>Justified exception, only if there will be no hospital handover (at least 10 characters)
          <textarea value={exception} onChange={(e) => setException(e.target.value)} minLength={10} maxLength={1000} />
          <span className="small muted">It ends the referral and releases the unit. Other open tasks still block closure. It is recorded in the timeline.</span>
        </label>
      )}
      <label className="pick wrap"><input type="checkbox" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} /> I confirm that this case can be closed</label>
      {err && <div className="alert error" role="alert">{err}</div>}
      <button disabled={busy || !confirm || disposition.trim().length < 3}>{busy ? "Closing…" : "Close case"}</button>
    </form>
  );
}

/** Destination, referral status, MIST, handover and closure for one incident. */
export function FacilityPage({ id }: { id: number }) {
  const session = useSession();
  const [inc, setInc] = useState<(Incident & { fetchedAt: number }) | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(async () => {
    try {
      setInc({ ...(await api<Incident>(`/incidents/${id}`)), fetchedAt: Date.now() });
      setErr(null);
    } catch (e) {
      setErr(errorText(e));
    }
  }, [id]);
  useEffect(() => void load(), [load]);
  useLive((m) => {
    if ((m.topic === "incident.updated" && Number(m.data.id) === id) || (m.topic === "task.updated" && Number(m.data.incident_id) === id)) load();
  });

  if (!inc) return err ? <div className="alert error" role="alert">{err}</div> : <p className="muted">Loading incident…</p>;
  const canAct = session?.user.role === "operator" || session?.user.role === "admin";
  const past = (inc.referrals ?? []).filter((r) => r.id !== inc.referral?.id);
  return (
    <div className="stack">
      <div className="row">
        <a href={`#/incidents/${id}`}>← Incident #{id}</a>
        <h1 style={{ margin: 0 }}>Hospital and closure</h1>
        <PriorityChip p={inc.priority} />
        <StateChip s={inc.workflow_state} />
        <DueChip due={inc.next_due} fetchedAt={inc.fetchedAt} />
      </div>
      {err && <div className="alert error" role="alert">{err}</div>}
      {inc.workflow_state === "HOSPITAL_REJECTED" && <div className="alert error">The hospital rejected the referral. {canAct ? "Choose the next facility below." : "The operator must choose the next facility."}</div>}
      {inc.workflow_state === "CLOSED" && <div className="alert ok">Closed. Disposition: {inc.disposition}{inc.closure_exception && `. Exception: ${inc.closure_exception}`}</div>}
      {inc.referral && (
        <div className="grid2">
          <section className="card stack"><h2>{inc.referral.facility.name}</h2><ReferralStatus r={inc.referral} /></section>
          <section className="card stack"><MistView r={inc.referral} /></section>
        </div>
      )}
      {!inc.referral && !REFERRABLE.includes(inc.workflow_state) && inc.workflow_state !== "CLOSED" && <p className="card">A facility can be contacted after the crew acknowledges the dispatch.</p>}
      {canAct && REFERRABLE.includes(inc.workflow_state) && <Options inc={inc} onChanged={load} />}
      {past.length > 0 && (
        <section className="card stack">
          <h2>Earlier referrals</h2>
          <ul className="small">
            {past.map((r) => <li key={r.id}>{r.facility.name}: {r.status === "REJECTED" ? `rejected: ${r.reason}` : `ended by the operator (last answer: ${r.status.toLowerCase()})`}</li>)}
          </ul>
        </section>
      )}
      {canAct && inc.allowed_transitions.includes("CLOSED") && <Closure inc={inc} onChanged={load} />}
    </div>
  );
}
