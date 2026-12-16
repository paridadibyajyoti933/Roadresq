import { useSyncExternalStore } from "react";
import type { User } from "../api/types";

// Token kept in localStorage: acceptable for a synthetic-data demo, not for production.
const KEY = "rrq_session";
export const ASSIGNMENTS_KEY = "rrq_assignments"; // last crew list, see Responder
type Session = { token: string; user: User } | null;

let session: Session = JSON.parse(localStorage.getItem(KEY) ?? "null");
const subs = new Set<() => void>();

function set(s: Session) {
  session = s;
  if (s) localStorage.setItem(KEY, JSON.stringify(s));
  else [KEY, ASSIGNMENTS_KEY].forEach((k) => localStorage.removeItem(k));
  subs.forEach((f) => f());
}

export const login = (token: string, user: User) => set({ token, user });
export const logout = () => set(null);
export const getToken = () => session?.token ?? null;
export const getUser = () => session?.user ?? null;

export function useSession(): Session {
  return useSyncExternalStore((f) => (subs.add(f), () => subs.delete(f)), () => session);
}
