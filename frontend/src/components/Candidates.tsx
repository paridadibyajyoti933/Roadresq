import { useState } from "react";
import { api, errorText } from "../api/client";
import type { CandidateSet, Excluded } from "../api/types";
import { FreshnessChip } from "./Chips";

export const mins = (s: number) => `${Math.floor(s / 60)} min ${String(Math.floor(s % 60)).padStart(2, "0")} s`;

/** Every ETA is shown with its provider, time and the no-traffic note. */
export function EtaSource({ r }: { r: { provider: string; computed_at: string; traffic_note: string } }) {
  return <span className="muted small">ETA source: {r.provider}; {r.traffic_note}; computed {new Date(r.computed_at).toLocaleTimeString()}</span>;
}

/** Ranked and excluded units. The operator picks; nothing is preselected or dispatched. */
export function Candidates({ incidentId, data, fetchedAt, replacing, picked, onPick, onAssigned }: {
  incidentId: number;
  data: CandidateSet;
  fetchedAt: number;
  replacing: boolean;
  picked: number | null;
  onPick: (resourceId: number) => void;
  onAssigned: () => void;
}) {
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const ranked = data.candidates.find((c) => c.resource.id === picked);
  const unit = ranked ?? data.excluded.find((x) => x.resource.id === picked && x.overridable);
  const needsReason = !!unit && (replacing || ranked?.rank !== 1);
  const radio = (id: number, code: string) => (
    <label className="pick">
      <input type="radio" name="unit" checked={picked === id} onChange={() => onPick(id)} /> {code}
    </label>
  );
  const blocked = (x: Excluded) => x.overridable ? radio(x.resource.id, x.resource.code) : <strong>{x.resource.code}</strong>;

  return (
    <form
      className="card stack"
      onSubmit={async (e) => {
        e.preventDefault();
        if (!unit) return;
        setBusy(true);
        setErr(null);
        try {
          await api(`/incidents/${incidentId}/assign`, { body: { resource_id: unit.resource.id, override_reason: reason.trim() || null } });
          setReason("");
          onAssigned();
        } catch (x) {
          setErr(errorText(x));
        } finally {
          setBusy(false);
        }
      }}
    >
      <h2>{replacing ? "Replace assigned unit" : "Choose a unit"}</h2>
      <EtaSource r={data} />
      {data.origin_snap_m > 200 && <div className="alert warn">The incident is {Math.round(data.origin_snap_m)} m from the nearest mapped road. ETAs start from that road.</div>}
      {data.candidates.length === 0 ? (
        <div className="alert warn">No unit passes every check. You may override an exclusion below with a reason.</div>
      ) : (
        <div className="scroll">
          <table className="wide">
            <thead>
              <tr><th>Rank</th><th>Unit</th><th>Road ETA</th><th>Capability</th><th>GPS</th><th>Score (lower is better)</th><th>Why</th></tr>
            </thead>
            <tbody>
              {data.candidates.map((c) => (
                <tr key={c.resource.id} className={picked === c.resource.id ? "sel" : ""}>
                  <td><strong>{c.rank}</strong></td>
                  <td>{radio(c.resource.id, c.resource.code)}<div className="muted small">{c.resource.agency}</div></td>
                  <td className="nowrap">{mins(c.eta_s)}<div className="muted small">{(c.distance_m / 1000).toFixed(1)} km</div></td>
                  <td className="small">{c.resource.capability_tags.join(", ")}</td>
                  <td><FreshnessChip r={c.resource} fetchedAt={fetchedAt} /></td>
                  <td title={Object.entries(c.score_parts).map(([k, v]) => `${k} ${v}`).join(" + ")}>{Math.round(c.score)}</td>
                  <td className="small">{c.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <details open>
        <summary>Excluded units ({data.excluded.length})</summary>
        <div className="scroll">
          <table className="wide">
            <thead><tr><th>Unit</th><th>GPS</th><th>Why not</th></tr></thead>
            <tbody>
              {data.excluded.map((x) => (
                <tr key={x.resource.id} className={picked === x.resource.id ? "sel" : ""}>
                  <td>{blocked(x)}</td>
                  <td><FreshnessChip r={x.resource} fetchedAt={fetchedAt} /></td>
                  <td className="small">{x.why_not.join("; ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      {needsReason && (
        <label>
          {replacing ? "Reason for replacing the unit (required)" : "Reason for not using the first-ranked unit (required)"}
          <textarea value={reason} onChange={(e) => setReason(e.target.value)} required minLength={3} maxLength={1000} />
        </label>
      )}
      {err && <div className="alert error" role="alert">{err}</div>}
      <button disabled={!unit || busy || (needsReason && reason.trim().length < 3)}>
        {busy ? "Saving…" : unit ? `Assign ${unit.resource.code} (simulated)` : "Select a unit"}
      </button>
    </form>
  );
}
