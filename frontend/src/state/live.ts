import { useEffect, useRef, useSyncExternalStore } from "react";
import { api } from "../api/client";
import { getToken } from "./auth";

export interface LiveMsg {
  topic: string;
  data: Record<string, unknown>;
  published_at: string;
}
type Status = { connected: boolean; lastDelayMs: number | null };

// One shared EventSource for the whole app; EventSource reconnects by itself.
const handlers = new Set<(m: LiveMsg) => void>();
const statusSubs = new Set<() => void>();
let status: Status = { connected: false, lastDelayMs: null };
let es: EventSource | null = null;
let esToken: string | null = null;
let reportedAt = 0;

function setStatus(s: Partial<Status>) {
  status = { ...status, ...s };
  statusSubs.forEach((f) => f());
}

function ensure() {
  const token = getToken();
  if (es && esToken === token) return;
  es?.close();
  es = null;
  esToken = token;
  if (!token) return setStatus({ connected: false });
  const retry = () => {
    setStatus({ connected: false });
    es?.close(); // a ticket works once, so never let EventSource retry with the same URL
    es = null;
    setTimeout(ensure, 3000);
  };
  // Placeholder blocks a second ensure() while the ticket is fetched; the token never goes into a URL.
  es = { close() {} } as EventSource;
  api<{ ticket: string }>("/stream/ticket", { method: "POST" }).then(({ ticket }) => {
    if (esToken !== token) return;
    es = new EventSource(`/api/stream?ticket=${encodeURIComponent(ticket)}`);
    es.onopen = () => setStatus({ connected: true });
    es.onerror = retry;
    es.onmessage = onMessage;
  }, () => esToken === token && retry());
}

function onMessage(ev: MessageEvent) {
  const msg: LiveMsg = JSON.parse(ev.data);
  // Event-to-dashboard delay; assumes server and browser clocks agree (same machine in the demo).
  const ms = Math.max(0, Date.now() - Date.parse(msg.published_at));
  setStatus({ lastDelayMs: ms });
  if (Date.now() - reportedAt > 10_000) { // a sample for the latency table, not every event
    reportedAt = Date.now();
    api("/metrics/event-delay", { body: { ms } }).catch(() => undefined);
  }
  handlers.forEach((h) => h(msg));
}

/** Subscribe to server events. The latest handler is always used, so callers need not memoise it. */
export function useLive(handler: (m: LiveMsg) => void) {
  const ref = useRef(handler);
  ref.current = handler;
  useEffect(() => {
    ensure();
    const h = (m: LiveMsg) => ref.current(m);
    handlers.add(h);
    return () => void handlers.delete(h);
  }, []);
}

export function useLiveStatus(): Status {
  return useSyncExternalStore((f) => (statusSubs.add(f), () => statusSubs.delete(f)), () => status);
}

export const reconnectLive = ensure;

/** Merge reloads: one live change sends several messages, and under load they arrive faster than the answers.
 *  At most one reload runs; messages that arrive meanwhile cause exactly one more. */
export function coalesce(load: () => Promise<unknown>): () => Promise<void> {
  let busy = false, again = false;
  return async () => {
    if (busy) return void (again = true);
    busy = true;
    try {
      do {
        await new Promise((r) => setTimeout(r, 200));
        again = false;
        await load();
      } while (again);
    } finally {
      busy = false;
    }
  };
}
