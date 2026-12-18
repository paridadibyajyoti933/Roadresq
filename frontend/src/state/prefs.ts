import { useSyncExternalStore } from "react";
import { getUser } from "./auth";

// Per-user display preferences in localStorage: theme and label language.
export type Lang = "en" | "or" | "hi";
const subs = new Set<() => void>();
const key = (k: string) => `rrq_${k}_${getUser()?.username ?? "public"}`;
const read = () => ({
  dark: localStorage.getItem(key("theme")) === "dark",
  lang: (localStorage.getItem(key("lang")) as Lang) || "en",
});
let prefs = read();

function apply() {
  prefs = read();
  document.documentElement.dataset.theme = prefs.dark ? "dark" : "light";
  subs.forEach((f) => f());
}
export const reloadPrefs = apply;
export const setDark = (on: boolean) => (localStorage.setItem(key("theme"), on ? "dark" : "light"), apply());
export const setLang = (l: Lang) => (localStorage.setItem(key("lang"), l), apply());
export const usePrefs = () => useSyncExternalStore((f) => (subs.add(f), () => subs.delete(f)), () => prefs);
apply();

// Key labels only; anything missing falls back to English. shortcut: machine-checked by nobody; have native speakers review.
const DICT: Record<Exclude<Lang, "en">, Record<string, string>> = {
  or: { Ops: "ପରିଚାଳନା", Map: "ମାନଚିତ୍ର", Care: "ଚିକିତ୍ସା", Data: "ତଥ୍ୟ", Help: "ସାହାଯ୍ୟ", Admin: "ପ୍ରଶାସକ", Search: "ଖୋଜନ୍ତୁ", "Log out": "ଲଗ୍ ଆଉଟ୍", Alerts: "ସତର୍କତା" },
  hi: { Ops: "संचालन", Map: "मानचित्र", Care: "देखभाल", Data: "डेटा", Help: "सहायता", Admin: "व्यवस्थापक", Search: "खोजें", "Log out": "लॉग आउट", Alerts: "अलर्ट" },
};
export const t = (s: string, lang: Lang) => (lang === "en" ? s : DICT[lang][s] ?? s);
