import { useEffect, useState } from "react";
import type { Dispatch, Freshness, Incident, Priority, Resource } from "../api/types";

export function PriorityChip({ p }: { p: Priority | null }) {
  return <span className={`chip ${p ? p.toLowerCase() : "pnone"}`}>{p ?? "Not set"}</span>;
}

export function StateChip({ s }: { s: string }) {
  const t = s.replace(/_/g, " ").toLowerCase(); // sentence case: no all-caps for data
  return <span className="chip state" title={s}>{t.charAt(0).toUpperCase() + t.slice(1)}</span>;
}

export function useNow(ms = 1000) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), ms);
    return () => clearInterval(t);
  }, [ms]);
  return now;
}

export const FCOLOR: Record<Freshness, string> = { FRESH: "#009e73", DELAYED: "#56b4e9", STALE: "#cc79a7", UNAVAILABLE: "#555555" };

/** Freshness now, not when fetched: if updates stop arriving, a fix must still age to STALE on screen. */
export function freshnessNow(r: Resource, fetchedAt: number, now: number): { state: Freshness; text: string } {
  if (r.fix_age_s == null) return { state: "UNAVAILABLE", text: "no fix received" };
  const age = r.fix_age_s + Math.max(0, now - fetchedAt) / 1000;
  const p = r.freshness_policy;
  const state = age < p.fresh_max_s ? "FRESH" : age <= p.delayed_max_s ? "DELAYED" : age <= p.stale_max_s ? "STALE" : "UNAVAILABLE";
  return { state, text: `last fix ${Math.round(age)} s ago` };
}

export function FreshnessChip({ r, fetchedAt }: { r: Resource; fetchedAt: number }) {
  const f = freshnessNow(r, fetchedAt, useNow());
  return (
    <span className="small nowrap">
      <span className="dot" style={{ background: FCOLOR[f.state] }} /> <strong>{f.state}</strong>
      <div className="muted">{f.text}</div>
    </span>
  );
}

/** Sent, delivered and acknowledged are separate facts. */
const DISPATCH_TEXT: Record<Dispatch["delivery_status"], (who: string) => string> = {
  QUEUED: () => "waiting to be sent",
  SENT: () => "sent, delivery not confirmed",
  DELIVERED: (who) => `delivered, not acknowledged by the ${who}`,
  ACKED: (who) => `acknowledged by the ${who}`,
  FAILED: () => "FAILED: never delivered",
  CANCELLED: () => "cancelled",
};
export function DispatchStatus({ d, who = "crew" }: { d: Dispatch | null; who?: string }) {
  if (!d) return <>none</>;
  return <>{DISPATCH_TEXT[d.delivery_status](who)}{d.retry_count > 0 && ` (${d.retry_count} ${d.retry_count === 1 ? "retry" : "retries"})`} <span className="muted">(simulated)</span></>;
}

const fmt = (s: number) => `${s < 0 ? "-" : ""}${Math.floor(Math.abs(s) / 60)}:${String(Math.abs(s) % 60).padStart(2, "0")}`;

/** SLA countdown for the next due task. Uses the server's seconds_left (server clock may be simulated). */
export function DueChip({ due, fetchedAt }: { due: Pick<NonNullable<Incident["next_due"]>, "task" | "owner_role" | "seconds_left"> | null; fetchedAt: number }) {
  const now = useNow();
  if (!due) return null;
  const left = Math.round(due.seconds_left - (now - fetchedAt) / 1000);
  return (
    <span className={`chip ${left < 0 ? "late" : "state"}`} title={`${due.task} (owner: ${due.owner_role})`}>
      {left < 0 ? "OVERDUE " : "Due "}
      {fmt(left)}{due.task && ` · ${due.task}`}
    </span>
  );
}
