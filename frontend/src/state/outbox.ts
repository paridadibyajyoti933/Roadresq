import { useSyncExternalStore } from "react";
import { api, ApiError, errorText } from "../api/client";
import { getUser } from "./auth";

/** A crew action kept in IndexedDB until the API has answered. The key makes a replay harmless. */
export interface Pending {
  id?: number;
  user: string;
  assignment: number;
  action: string;
  label: string;
  path: string;
  body: Record<string, unknown>;
  key: string;
  occurred_at: string;
  error?: string; // refused by the API: shown until the crew dismisses it, never sent again
  raw?: boolean; // public SOS: body already carries its own idempotency key
}

const db = new Promise<IDBDatabase>((ok, fail) => {
  const r = indexedDB.open("roadresq", 1);
  r.onupgradeneeded = () => void r.result.createObjectStore("outbox", { keyPath: "id", autoIncrement: true });
  r.onsuccess = () => ok(r.result);
  r.onerror = () => fail(r.error);
});

async function run<T>(mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const tx = (await db).transaction("outbox", mode);
  const q = fn(tx.objectStore("outbox"));
  return new Promise((ok, fail) => {
    tx.oncomplete = () => ok(q.result);
    tx.onabort = () => fail(tx.error);
  });
}

const PUBLIC = "public"; // SOS reports made without login share the same queue
let items: Pending[] = [];
const subs = new Set<() => void>();
const delivered = new Set<() => Promise<unknown>>();

async function refresh() {
  items = await run<Pending[]>("readonly", (s) => s.getAll());
  subs.forEach((f) => f());
}

async function drain() {
  for (;;) {
    await refresh();
    const user = getUser()?.username ?? PUBLIC;
    const p = items.find((i) => i.user === user && !i.error);
    if (!p) return;
    try {
      await api(p.path, { body: p.raw ? p.body : { ...p.body, key: p.key, occurred_at: p.occurred_at } });
      await run("readwrite", (s) => s.delete(p.id!));
      await Promise.all([...delivered].map((f) => f())); // reload first, so the card never shows the old step again
    } catch (e) {
      if (!(e instanceof ApiError) || e.status === 0 || e.status === 401 || e.status >= 500) return; // keep it, try later
      await run("readwrite", (s) => s.put({ ...p, error: errorText(e) }));
    }
  }
}

// One drain at a time, so actions arrive in the order of the taps.
let chain: Promise<void> = Promise.resolve();
const flush = () => (chain = chain.then(drain, drain));

/** Store first, then send. Resolves when the action is delivered, refused, or left waiting for a connection. */
export async function send(p: Pick<Pending, "assignment" | "action" | "label" | "path"> & { body?: Record<string, unknown>; raw?: boolean }) {
  const item: Pending = { body: {}, ...p, user: getUser()?.username ?? PUBLIC, key: crypto.randomUUID(), occurred_at: new Date().toISOString() };
  await run("readwrite", (s) => s.add(item));
  await flush();
}

export const dismiss = async (p: Pending) => (await run("readwrite", (s) => s.delete(p.id!)), refresh());
export const onDelivered = (f: () => Promise<unknown>) => (delivered.add(f), () => void delivered.delete(f));
export const useOutbox = () => useSyncExternalStore((f) => (subs.add(f), () => subs.delete(f)), () => items);

flush().catch(() => undefined); // left over from the last visit
window.addEventListener("online", () => void flush().catch(() => undefined));
setInterval(() => items.some((i) => !i.error) && flush().catch(() => undefined), 5000);
