import { useEffect, useState } from "react";
import type { Incident, Priority } from "../api/types";

export function PriorityChip({ p }: { p: Priority | null }) {
  return <span className={`chip ${p ? p.toLowerCase() : "pnone"}`}>{p ?? "Not set"}</span>;
}

export function StateChip({ s }: { s: string }) {
  return <span className="chip state">{s.replace(/_/g, " ")}</span>;
}

function useNow(ms = 1000) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), ms);
    return () => clearInterval(t);
  }, [ms]);
  return now;
}

const fmt = (s: number) => `${s < 0 ? "-" : ""}${Math.floor(Math.abs(s) / 60)}:${String(Math.abs(s) % 60).padStart(2, "0")}`;

/** SLA countdown for the next due task. Uses the server's seconds_left (server clock may be simulated). */
export function DueChip({ due, fetchedAt }: { due: Incident["next_due"]; fetchedAt: number }) {
  const now = useNow();
  if (!due) return null;
  const left = Math.round(due.seconds_left - (now - fetchedAt) / 1000);
  return (
    <span className={`chip ${left < 0 ? "late" : "state"}`} title={`${due.task} (owner: ${due.owner_role})`}>
      {left < 0 ? "OVERDUE " : "Due "}
      {fmt(left)} · {due.task}
    </span>
  );
}
