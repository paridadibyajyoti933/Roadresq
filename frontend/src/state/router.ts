import { useSyncExternalStore } from "react";

// Minimal hash router: #/path. Enough for a handful of pages; no dependency.
const sub = (f: () => void) => (window.addEventListener("hashchange", f), () => window.removeEventListener("hashchange", f));
export const useRoute = () => useSyncExternalStore(sub, () => window.location.hash.slice(1) || "/");
export const go = (path: string) => void (window.location.hash = path);
