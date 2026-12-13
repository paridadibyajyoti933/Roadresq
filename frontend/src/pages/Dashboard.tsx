import { useCallback, useEffect, useState } from "react";
import { api, errorText } from "../api/client";
import type { Incident } from "../api/types";
import { DueChip, PriorityChip, StateChip } from "../components/Chips";
import { MapView, type MapPoint } from "../components/MapView";
import { useLive } from "../state/live";
import { go } from "../state/router";

const PCOLOR: Record<string, string> = { P1: "#d55e00", P2: "#e69f00", P3: "#0072b2" };
type Row = Incident & { fetchedAt: number };

export function Dashboard() {
  const [rows, setRows] = useState<Map<number, Row>>(new Map());
  const [activeOnly, setActiveOnly] = useState(true);
  const [sel, setSel] = useState<number | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const list = await api<Incident[]>(`/incidents${activeOnly ? "?active=true" : ""}`);
      const now = Date.now();
      setRows(new Map(list.map((i) => [i.id, { ...i, fetchedAt: now }])));
      setErr(null);
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setLoading(false);
    }
  }, [activeOnly]);
  useEffect(() => void load(), [load]);

  // Live: fetch only the incident that changed and upsert it.
  useLive(async (m) => {
    if (m.topic !== "incident.updated") return;
    const id = Number(m.data.id);
    try {
      const inc = await api<Incident>(`/incidents/${id}`);
      const terminal = ["CLOSED", "CANCELLED", "REJECTED"].includes(inc.workflow_state);
      setRows((prev) => {
        const next = new Map(prev);
        if (activeOnly && terminal) next.delete(id);
        else next.set(id, { ...inc, fetchedAt: Date.now() });
        return next;
      });
    } catch {
      /* a later event or reload will catch up */
    }
  });

  const list = [...rows.values()].sort((a, b) => b.id - a.id);
  const points: MapPoint[] = list.map((i) => ({
    id: i.id,
    lat: i.lat,
    lon: i.lon,
    color: PCOLOR[i.priority ?? ""] ?? "#9ca3af",
    label: `#${i.id} ${i.workflow_state} ${i.priority ?? "priority not set"}: ${i.location_text ?? ""}`,
  }));

  return (
    <div className="grid2">
      <section className="card stack" aria-label="Incident list">
        <div className="row">
          <h1 style={{ margin: 0 }}>Incidents ({list.length})</h1>
          <span className="spacer" style={{ flex: 1 }} />
          <label className="row small" style={{ flexDirection: "row", fontWeight: 400 }}>
            <input type="checkbox" checked={activeOnly} onChange={(e) => setActiveOnly(e.target.checked)} style={{ minHeight: 0 }} />
            Active only
          </label>
        </div>
        {err && <div className="alert error" role="alert">{err}</div>}
        {loading ? <p className="muted">Loading incidents…</p> : list.length === 0 ? <p className="muted">No incidents. New reports appear here live.</p> : (
          <ul className="inc-list">
            {list.map((i) => (
              <li key={i.id} className={sel === i.id ? "sel" : ""}>
                <button onClick={() => setSel(i.id)} onDoubleClick={() => go(`/incidents/${i.id}`)}>
                  <div className="row" style={{ gap: 6 }}>
                    <strong>#{i.id}</strong>
                    <PriorityChip p={i.priority} />
                    <StateChip s={i.workflow_state} />
                    {i.verification_status === "UNVERIFIED" && <span className="chip flag">UNVERIFIED</span>}
                    {i.dup_status === "FLAGGED" && <span className="chip flag">Possible duplicate of #{i.dup_of_id}</span>}
                    {i.open_escalations > 0 && <span className="chip late">{i.open_escalations} escalation(s)</span>}
                  </div>
                  <div className="small">{i.location_text ?? `${i.lat.toFixed(4)}, ${i.lon.toFixed(4)}`} · {i.source_type.replace(/_/g, " ")} · {new Date(i.received_at).toLocaleTimeString()}</div>
                  <div className="row small" style={{ gap: 6, marginTop: 4 }}>
                    <DueChip due={i.next_due} fetchedAt={i.fetchedAt} />
                    <a href={`#/incidents/${i.id}`} onClick={(e) => e.stopPropagation()}>Open</a>
                  </div>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="stack" aria-label="Map">
        <MapView points={points} selected={sel} onPick={(id) => (sel === id ? go(`/incidents/${id}`) : setSel(id))} />
        <div className="legend">
          <span><span className="dot" style={{ background: PCOLOR.P1 }} /> P1</span>
          <span><span className="dot" style={{ background: PCOLOR.P2 }} /> P2</span>
          <span><span className="dot" style={{ background: PCOLOR.P3 }} /> P3</span>
          <span><span className="dot" style={{ background: "#9ca3af" }} /> Priority not set</span>
          <span className="muted">Click a marker to select, click again to open. Resource markers arrive with routing (M3).</span>
        </div>
      </section>
    </div>
  );
}
