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
  const [ticked, setTicked] = useState<string[]>([]);
  const gate = data.gate;
  const CHECK_LABEL: Record<string, string> = { location: "Location confirmed", injured_count: "Injured count confirmed", callback: "Callback number confirmed" };
  async function passGate(body: object) {
    setErr(null);
    try {
      await api(`/incidents/${incidentId}/decision-checks`, { body });
      onAssigned(); // reload: options unlock
    } catch (x) {
      setErr(errorText(x));
    }
  }
  // Cognitive forcing: options stay hidden until the checks are confirmed; P1 may skip with one tap.
  if (!gate.passed && !replacing)
    return (
      <section className="card stack" aria-label="Checks before choosing">
        <h2>Before choosing a unit</h2>
        <p className="small">Confirm what you know first. {gate.required ? "Required for non-urgent cases." : "P1: you may skip with a reason; this never blocks."}</p>
        <div className="row">
          {gate.checks.map((c) => (
            <button key={c} type="button" className={ticked.includes(c) ? "" : "secondary"} aria-pressed={ticked.includes(c)}
              onClick={() => setTicked((t) => (t.includes(c) ? t.filter((x) => x !== c) : [...t, c]))}>
              {ticked.includes(c) ? "✓ " : ""}{CHECK_LABEL[c] ?? c}
            </button>
          ))}
          <button type="button" disabled={ticked.length < gate.checks.length} onClick={() => passGate({ checks: ticked })}>Show unit options</button>
        </div>
        {!gate.required && (
          <div className="row">
            <strong>Skip, urgent:</strong>
            {Object.entries(gate.skip_reasons).map(([code, label]) => (
              <button key={code} type="button" className="danger" onClick={() => passGate({ skip_reason: code })}>{label}</button>
            ))}
          </div>
        )}
        {err && <div className="alert error" role="alert">{err}</div>}
      </section>
    );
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
      <p className="small muted">Ranked by score as advice only. No row is selected for you; you decide.</p>
      {data.close_call.flag && <div className="alert warn"><strong>Close call:</strong> the top two options differ by {data.close_call.gap} (below {data.close_call.threshold}). Their order is not a verdict; compare them.</div>}
      {data.candidates.length === 0 ? (
        <div className="alert warn">No unit passes every check. You may override an exclusion below with a reason.</div>
      ) : (
        <div className="scroll">
          <table className="wide">
            <thead>
              <tr><th>Rank</th><th>Unit</th><th>Road ETA</th><th>Capability</th><th>Data quality</th><th>Score parts (lower is better)</th><th>Why</th></tr>
            </thead>
            <tbody>
              {data.candidates.map((c) => (
                <tr key={c.resource.id} className={picked === c.resource.id ? "sel" : ""}>
                  <td><strong>{c.rank}</strong></td>
                  <td>{radio(c.resource.id, c.resource.code)}<div className="muted small">{c.resource.agency}</div></td>
                  <td className="nowrap">{mins(c.eta_s)}<div className="muted small">{(c.distance_m / 1000).toFixed(1)} km</div></td>
                  <td className="small">{c.resource.capability_tags.join(", ")}</td>
                  <td className="small"><FreshnessChip r={c.resource} fetchedAt={fetchedAt} />
                    <div>road {c.quality.snap_m ?? "?"} m away</div>
                    <div>ETA: {c.quality.eta_source === "haversine" ? "rough estimate (straight line)" : "road graph"}</div></td>
                  <td className="small nowrap"><strong>{Math.round(c.score)}</strong>
                    {Object.entries(c.score_parts).filter(([, v]) => v).map(([k, v]) => <div key={k} className="muted">{k} {Math.round(v)}</div>)}</td>
                  <td className="small">{c.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <details>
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
          <select value="" onChange={(e) => e.target.value && setReason(e.target.value)} aria-label="Pick a common reason">
            <option value="">Pick a common reason, or type below</option>
            {data.override_reasons.map((r) => <option key={r}>{r}</option>)}
          </select>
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
