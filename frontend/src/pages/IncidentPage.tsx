import { useCallback, useEffect, useState } from "react";
import { WeatherChip } from "../components/WeatherChip";
import { api, errorText } from "../api/client";
import type { CandidateSet, Escalation, Incident, Priority, Route, Task, TimelineEvent } from "../api/types";
import { Candidates, EtaSource } from "../components/Candidates";
import { DispatchStatus, DueChip, FCOLOR, FreshnessChip, freshnessNow, PriorityChip, StateChip, useNow } from "../components/Chips";
import { DuplicateReview } from "../components/DuplicateReview";
import { LazyMap as MapView } from "../components/LazyMap";
import { MediaPanel } from "../components/MediaPanel";
import { ReasonForm } from "../components/ReasonForm";
import { SameCrash } from "../components/SameCrash";
import { Checklist, Escalations } from "../components/Tasks";
import { Timeline } from "../components/Timeline";
import { useSession } from "../state/auth";
import { useLive } from "../state/live";

export function IncidentPage({ id }: { id: number }) {
  const session = useSession();
  const [inc, setInc] = useState<(Incident & { fetchedAt: number }) | null>(null);
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [escs, setEscs] = useState<Escalation[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [decision, setDecision] = useState("");
  const [prio, setPrio] = useState<Priority | "">("");
  const [tab, setTab] = useState<"case" | "units" | "care">("case");
  const [wf, setWf] = useState<{ stages: { state: string; started_at: string; seconds: number }[]; late_steps: { title: string; late_s: number }[] } | null>(null);
  const [cands, setCands] = useState<(CandidateSet & { fetchedAt: number }) | null>(null);
  const [candErr, setCandErr] = useState<string | null>(null);
  const [picked, setPicked] = useState<number | null>(null);
  const [route, setRoute] = useState<(Route & { leg: string }) | null>(null);
  const [routeErr, setRouteErr] = useState<string | null>(null);
  const now = useNow(5000);

  const canAct = session?.user.role === "operator" || session?.user.role === "admin";
  const canAssign = canAct && !!inc?.priority
    && ["RESOURCE_ASSIGNED", "REASSIGNMENT_REQUIRED"].some((s) => inc.allowed_transitions.includes(s));

  const load = useCallback(async () => {
    try {
      const [i, ev, t, es] = await Promise.all([
        api<Incident>(`/incidents/${id}`), api<TimelineEvent[]>(`/incidents/${id}/timeline`),
        api<Task[]>(`/incidents/${id}/tasks`), api<Escalation[]>(`/escalations?open=false&incident_id=${id}`),
      ]);
      setInc({ ...i, fetchedAt: Date.now() });
      setEvents(ev);
      setTasks(t);
      setEscs(es);
      setErr(null);
      if (canAct) api<NonNullable<typeof wf>>(`/analytics/waterfall/${id}`).then(setWf, () => setWf(null));
    } catch (e) {
      setErr(errorText(e));
    }
  }, [id, canAct]);
  useEffect(() => void load(), [load]);
  const loadCands = useCallback(async () => {
    if (!canAssign) return setCands(null);
    try {
      const c = await api<CandidateSet>(`/incidents/${id}/candidates`);
      setCands({ ...c, fetchedAt: Date.now() });
      setCandErr(null);
    } catch (e) {
      setCandErr(errorText(e));
    }
  }, [id, canAssign]);
  // Priority, place and the assigned unit all change the ranking.
  useEffect(() => void loadCands(), [loadCands, inc?.priority, inc?.lat, inc?.lon, inc?.assignment?.id]);

  // Route line: the unit being compared, else the assigned unit. No usable position, no line.
  const unit = [...(cands?.candidates ?? []), ...(cands?.excluded ?? [])].find((c) => c.resource.id === picked)?.resource ?? inc?.assignment?.resource;
  const unitAt = cands && unit !== inc?.assignment?.resource ? cands.fetchedAt : inc?.fetchedAt ?? 0;
  const fresh = unit && freshnessNow(unit, unitAt, Math.max(now, unitAt));
  const located = !!fresh && fresh.state !== "UNAVAILABLE" && unit.last_lat != null;
  // With the patient on board the unit drives to the facility, not to the crash.
  const transporting = unit?.id === inc?.assignment?.resource.id && inc?.assignment?.status === "TRANSPORTING";
  const target = transporting ? inc?.referral?.facility : inc;
  const ends = located && target ? JSON.stringify({ from_lat: unit.last_lat, from_lon: unit.last_lon, to_lat: target.lat, to_lon: target.lon }) : null;
  const leg = `${unit?.id}:${transporting ? `facility ${inc?.referral?.facility_id}` : "crash"}`;
  useEffect(() => {
    setRoute((r) => (ends && r?.leg === leg ? r : null)); // a moving unit keeps its line until the next one is ready
    setRouteErr(null);
    if (!ends) return;
    let live = true;
    api<Route>("/routes/compute", { body: JSON.parse(ends) })
      .then((r) => live && setRoute({ ...r, leg }))
      .catch((e) => live && setRouteErr(errorText(e)));
    return () => void (live = false);
  }, [ends, leg]);

  useLive((m) => {
    if (m.topic === "resource.updated") {
      loadCands();
      if (inc?.assignment) load();
    }
    if ((m.topic === "incident.updated" && Number(m.data.id) === id) || (m.topic === "task.updated" && Number(m.data.incident_id) === id)) load();
  });

  if (err && !inc) return <div className="alert error" role="alert">{err}</div>;
  if (!inc) return <p className="muted">Loading incident…</p>;

  const can = (s: string) => inc.allowed_transitions.includes(s);
  const verifyOptions = [
    can("VERIFYING") && ["START", "Start verification"],
    (can("VERIFYING") || can("VERIFIED")) && ["VERIFIED", "Verified: genuine crash"],
    can("REJECTED") && ["REJECTED", "Reject: not genuine"],
  ].filter(Boolean) as [string, string][];
  const chosen = verifyOptions.some(([v]) => v === decision) ? decision : "";
  const open = !["CLOSED", "CANCELLED", "REJECTED"].includes(inc.workflow_state);

  return (
    <div className="stack">
      <div className="row">
        <a href="#/">← Dashboard</a>
        <h1 style={{ margin: 0 }}>Case #{inc.id}</h1>
        <PriorityChip p={inc.priority} />
        <StateChip s={inc.workflow_state} />
        <span className="chip state">{inc.verification_status}</span>
        <span className="chip state">{inc.patients_count} patient{inc.patients_count === 1 ? "" : "s"}</span>
        <DueChip due={inc.next_due} fetchedAt={inc.fetchedAt} />
        {inc.is_synthetic && <span className="chip flag">SYNTHETIC</span>}
      </div>
      {canAct && <WeatherChip lat={inc.lat} lon={inc.lon} />}
      {err && <div className="alert error" role="alert">{err}</div>}
      {inc.workflow_state === "ESCALATED" && <div className="alert error">The crew has not acknowledged in time. The acknowledgement task stays open. {canAct && "You can replace the unit below."}</div>}
      {inc.workflow_state === "TRACKING_STALE" && <div className="alert warn">Tracking is stale: the position of the assigned unit is not current.</div>}
      {inc.assignment?.reroute && (
        <div className="alert warn">
          {inc.assignment.resource.code} is {inc.assignment.reroute.off_route_m} m off its planned route and about {Math.ceil(inc.assignment.reroute.later_s / 60)} min later than before.
          A new route from its position is suggested to the crew, who decides. <EtaSource r={inc.assignment.reroute} />
          {canAssign && " You can compare other units below."}
        </div>
      )}
      {inc.workflow_state === "REASSIGNMENT_REQUIRED" && <div className="alert warn">No unit is assigned. A new unit is needed.</div>}
      {inc.workflow_state === "HOSPITAL_REJECTED" && <div className="alert error">The hospital rejected the referral. A new facility is needed.</div>}
      {inc.dup_status === "FLAGGED" && <DuplicateReview inc={inc} canAct={canAct} onChanged={load} />}
      <div className="grid2">
        <section className="stack" aria-label="Case panel">
          <div className="tabs" role="tablist">
            {(["case", "units", "care"] as const).map((k) => (
              <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "" : "secondary"} onClick={() => setTab(k)}>{k[0].toUpperCase() + k.slice(1)}</button>
            ))}
          </div>
          {tab === "case" && (
            <>
              {wf && wf.stages.length > 0 && (
                <div className="strip" aria-label="Time per step">
                  {wf.stages.map((st, i) => <span key={i} title={st.started_at}>{st.state.replace(/_/g, " ").toLowerCase()} {Math.round(st.seconds)} s</span>)}
                  {wf.late_steps.map((l, i) => <span key={`l${i}`} className="late">late: {l.title} +{l.late_s} s</span>)}
                </div>
              )}
                <details className="card stack" open={inc.verification_status !== "VERIFIED" || !inc.priority}>
                  <summary><h2 style={{ display: "inline" }}>Details</h2></summary>
                  <dl className="kv">
                    <dt>Received</dt><dd>{new Date(inc.received_at).toLocaleString()}</dd>
                    <dt>Source</dt><dd>{inc.source_type.replace(/_/g, " ")}</dd>
                    <dt>Location</dt><dd>{inc.location_text ?? "-"} <span className="muted small mono">({inc.lat.toFixed(5)}, {inc.lon.toFixed(5)})</span></dd>
                    <dt>Highway ref</dt><dd>{inc.highway_ref ?? "-"}</dd>
                    <dt>Location confidence</dt><dd>{inc.location_confidence}</dd>
                    <dt>Reported injured</dt><dd>{inc.reported_injured_count}</dd>
                    <dt>Patients</dt><dd>{inc.patients_count}</dd>
                    <dt>Description</dt><dd>{inc.description ?? "-"}</dd>
                    {inc.source_payload && <><dt>Source data (simulated)</dt><dd className="mono small">{Object.entries(inc.source_payload).map(([k, v]) => `${k}: ${v}`).join("; ")}</dd></>}
                    <dt>Priority</dt><dd>{inc.priority ? `${inc.priority}: ${inc.priority_reason}` : "Not set"}</dd>
                    <dt>Rule-based suggestion</dt><dd>{inc.suggested_priority}: {inc.suggested_priority_reason} <span className="muted small">(aid only; a human decides)</span></dd>
                  </dl>
                  {inc.closure_missing && inc.closure_missing.length > 0 && (
                    <div>
                      <h3>Missing before closure</h3>
                      <ul className="small">{inc.closure_missing.map((m) => <li key={m}>{m}</li>)}</ul>
                    </div>
                  )}
                </details>

              {canAct && <MediaPanel incidentId={inc.id} />}
              <ul className="events" aria-label="Recent events">
                {events.slice(-8).map((e) => <li key={e.id} className={/ESCALAT|OVERDUE|LATE/.test(e.event_type) ? "late" : e.role === "operator" || e.role === "admin" ? "decision" : "system"}><span className="muted mono">{new Date(e.at).toLocaleTimeString()}</span> {e.event_type.replace(/_/g, " ").toLowerCase()}{e.note ? `: ${e.note}` : ""}</li>)}
              </ul>
              <details className="card stack">
                <summary><h2 style={{ display: "inline" }}>Timeline ({events.length} events, append-only)</h2></summary>
                <Timeline events={events} />
              </details>
              {escs.length > 0 && (
                <details className="card stack" open={escs.some((e) => !e.resolved_at)}>
                  <summary><h2 style={{ display: "inline" }}>Escalations ({escs.filter((e) => !e.resolved_at).length} open)</h2></summary>
                  <Escalations rows={escs} />
                </details>
              )}
            </>
          )}
          {tab === "units" && (inc.assignment ? (
<section className="card row" aria-label="Assigned unit">
          <h2 style={{ margin: 0 }}>Assigned: {inc.assignment.resource.code}</h2>
          <StateChip s={inc.assignment.status} />
          <FreshnessChip r={inc.assignment.resource} fetchedAt={inc.fetchedAt} />
          <span className="small">By {inc.assignment.assigned_by} at {new Date(inc.assignment.assigned_at).toLocaleTimeString()}.</span>
          <span className="small">Dispatch message: <DispatchStatus d={inc.assignment.dispatch} /></span>
        </section>
          ) : <p className="muted">No unit assigned yet.</p>)}
          {tab === "care" && (
            <>
              {inc.assignment || inc.referral || ["HANDOVER", "CLOSED"].includes(inc.workflow_state) ? (
                <section className="card row">
                  <h2 style={{ margin: 0 }}>Hospital</h2>
                  <span className="small">{inc.referral ? `${inc.referral.facility.name}: ${inc.referral.handover_at ? "handover confirmed" : inc.referral.status.toLowerCase()}` : "No facility contacted."}</span>
                  <a href={`#/incidents/${id}/facility`}>Facility options, handover and closure</a>
                </section>
              ) : null}
              <SameCrash inc={inc} canAdd={canAct && open && inc.verification_status === "VERIFIED"} />
              {inc.workflow_state === "CLOSED" && canAct && <Feedback id={id} />}
            </>
          )}
          {/* Decision card: whatever the current step needs, always at the bottom */}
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
                    <select value={chosen} onChange={(e) => setDecision(e.target.value)} required>
                      <option value="" disabled>Choose…</option>
                      {verifyOptions.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                    </select>
                  </label>
                </ReasonForm>
              )}
              {inc.verification_status === "VERIFIED" && (
                <ReasonForm
                  title={inc.priority ? "Change priority" : "Set priority"}
                  submitLabel="Save priority"
                  onSubmit={async (reason) => {
                    if (!prio) throw new Error("Choose a priority");
                    await api(`/incidents/${id}/prioritise`, { body: { priority: prio, reason } });
                    load();
                  }}
                >
                  <label>
                    Priority (suggested {inc.suggested_priority}: {inc.suggested_priority_reason})
                    <select value={prio} onChange={(e) => setPrio(e.target.value as Priority)} required>
                      <option value="" disabled>Choose…</option>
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
          {candErr && <div className="alert error" role="alert">Candidates: {candErr}</div>}
          {canAssign && !cands && !candErr && <p className="muted">Ranking units…</p>}
          {canAssign && cands && (
            <Candidates
              incidentId={id}
              data={cands}
              fetchedAt={cands.fetchedAt}
              replacing={!!inc.assignment}
              picked={picked}
              onPick={setPicked}
              onAssigned={() => (setPicked(null), load(), loadCands())}
            />
          )}
          {session && tasks.length > 0 && <Checklist tasks={tasks} fetchedAt={inc.fetchedAt} user={session.user} onChanged={load} />}
          {!canAct && <p className="muted small">Signed in as {session?.user.role}: read-only view. Operators verify, prioritise and assign.</p>}
        </section>
        <section className="stack" aria-label="Map and route">
          <MapView
            points={[{ id: inc.id, lat: inc.lat, lon: inc.lon, color: "#d55e00", label: `#${inc.id}` }]}
            resources={located ? [{ id: unit.id, lat: unit.last_lat!, lon: unit.last_lon!, color: FCOLOR[fresh.state], label: `${unit.code} (simulated), GPS ${fresh.state}, ${fresh.text}` }] : []}
            route={route?.geometry}
            small
            zoom={13}
            etaChip={route ? `ETA ${Math.floor(route.eta_s / 60)} min ${Math.floor(route.eta_s % 60)} s · no traffic` : null}
            follow={located ? { lat: unit.last_lat!, lon: unit.last_lon!, label: unit.code } : null}
          />
          {unit && (
            <div className="small">
              <strong>{unit.code}</strong>{unit.id === inc.assignment?.resource.id ? " (assigned)" : " (comparing)"}:{" "}
              {!located ? "no usable GPS position, so no route is shown." : !ends ? "patient on board, no facility contacted yet." : routeErr ? routeErr : !route ? "computing route…" : (
                <>
                  {Math.floor(route.eta_s / 60)} min {Math.floor(route.eta_s % 60)} s, {(route.distance_m / 1000).toFixed(1)} km from its last fix to {transporting ? inc.referral?.facility.name : "the crash"}. <EtaSource r={route} />
                </>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

/** One tap after closure: was the ranked suggestion useful? Stored as an event. */
function Feedback({ id }: { id: number }) {
  const [sent, setSent] = useState<string | null>(null);
  const send = (useful: boolean) => api(`/incidents/${id}/feedback`, { body: { useful } }).then(() => setSent("Thanks, recorded."), (e) => setSent(errorText(e)));
  return (
    <section className="card row" aria-label="Suggestion feedback">
      <span>Was the ranked suggestion useful?</span>
      {sent ? <span className="small">{sent}</span> : <><button className="secondary" onClick={() => send(true)}>Yes</button><button className="secondary" onClick={() => send(false)}>No</button></>}
    </section>
  );
}
