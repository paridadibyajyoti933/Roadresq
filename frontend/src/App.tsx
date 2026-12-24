import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { api } from "./api/client";
import type { Escalation, Incident, User } from "./api/types";
import { Dashboard } from "./pages/Dashboard";
import { FacilityPage } from "./pages/FacilityPage";
import { Hospital } from "./pages/Hospital";
import { IncidentPage } from "./pages/IncidentPage";
import { Login } from "./pages/Login";
import { PublicSOS } from "./pages/PublicSOS";
import { Responder } from "./pages/Responder";
import { LANDING, logout, ROLE_LABEL, useSession } from "./state/auth";
import { reconnectLive, useLive, useLiveStatus } from "./state/live";
import { type Lang, reloadPrefs, setDark, setLang, t, usePrefs } from "./state/prefs";
import { go, useRoute } from "./state/router";

// Loaded on demand: analytics, admin and help are rarely the first screen.
const Analytics = lazy(() => import("./pages/Analytics").then((m) => ({ default: m.Analytics })));
const Admin = lazy(() => import("./pages/Admin").then((m) => ({ default: m.Admin })));
const Cameras = lazy(() => import("./pages/Cameras").then((m) => ({ default: m.Cameras })));
const Help = lazy(() => import("./pages/Help").then((m) => ({ default: m.Help })));
const HowHumansDecide = lazy(() => import("./pages/Help").then((m) => ({ default: m.HowHumansDecide })));

type Role = User["role"];
const OPS: Role[] = ["operator", "admin"];
// Frontend route guard; the API checks the same roles on every endpoint.
function allowed(route: string, role: Role): boolean {
  if (route.startsWith("/incidents/")) return route.endsWith("/facility") ? OPS.includes(role) : true;
  if (route.startsWith("/map") || route.startsWith("/cameras")) return OPS.includes(role);
  const need: Record<string, Role[]> = { "/": OPS, "/analytics": OPS, "/responder": ["responder", "admin"],
    "/hospital": ["hospital", "admin"], "/admin": ["admin"] };
  return (need[route] ?? OPS).includes(role);
}

const NAV: { label: string; icon: string; href: (r: Role) => string; roles: Role[] }[] = [
  { label: "Ops", icon: "◉", href: (r) => LANDING[r] === "/admin" ? "/" : LANDING[r], roles: ["operator", "responder", "hospital", "admin"] },
  { label: "Map", icon: "⌖", href: () => "/map", roles: OPS },
  { label: "Cams", icon: "▣", href: () => "/cameras", roles: OPS },
  { label: "Care", icon: "✚", href: () => "/hospital", roles: ["hospital", "admin"] },
  { label: "Data", icon: "▤", href: () => "/analytics", roles: OPS },
  { label: "Help", icon: "?", href: () => "/help", roles: ["operator", "responder", "hospital", "admin"] },
  { label: "Admin", icon: "⚙", href: () => "/admin", roles: ["admin"] },
];

function LiveBadge() {
  const s = useLiveStatus();
  return (
    <span className="live" aria-live="polite">
      Live: {s.connected ? <span className="on">connected</span> : <span className="off">disconnected</span>}
      {s.lastDelayMs != null && <span className="muted"> · {s.lastDelayMs} ms</span>}
    </span>
  );
}

/** Shown on every screen while simulated units move faster than real time. */
function FastForward() {
  const [speed, setSpeed] = useState(1);
  useEffect(() => void api<{ playback_speed: number }>("/health").then((h) => setSpeed(h.playback_speed), () => undefined), []);
  useLive((m) => void (m.topic === "playback.updated" && setSpeed(Number(m.data.speed))));
  return speed === 1 ? null
    : <span className="chip late" role="status" title={`Simulated units move ${speed} times faster than their ETA. Timers run in real time.`}>⏩ Fast-forward {speed}×</span>;
}

/** Open escalations for operators: the bell count. */
function Bell({ lang }: { lang: Lang }) {
  const [n, setN] = useState<number | null>(null);
  const load = () => api<Escalation[]>("/escalations").then((e) => setN(e.length), () => setN(null));
  useEffect(() => void load(), []);
  useLive((m) => void ((m.topic === "escalation.created" || m.topic === "task.updated") && load()));
  return <a className="bell" href="#/" title={`${t("Alerts", lang)}: open escalations`} aria-label={`${n ?? 0} open escalations`}>🔔{n ? <span className="badge">{n}</span> : null}</a>;
}

async function search(q: string) {
  const s = q.trim();
  if (!s) return;
  if (/^#?\d+$/.test(s)) return go(`/incidents/${s.replace("#", "")}`);
  go(`/map/${encodeURIComponent(s.toUpperCase())}`);
}

/** Shortcuts: "/" search, "j" next open case, Ctrl+Enter confirms the form that has focus (a person still presses it). */
function useShortcuts(searchRef: React.RefObject<HTMLInputElement | null>, enabled: boolean) {
  useEffect(() => {
    if (!enabled) return;
    const onKey = async (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLElement && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
      if (e.key === "Enter" && e.ctrlKey) {
        const f = (document.activeElement as HTMLElement | null)?.closest("form");
        if (f) (e.preventDefault(), f.requestSubmit());
      } else if (!typing && e.key === "/") {
        e.preventDefault();
        searchRef.current?.focus();
      } else if (!typing && e.key === "j") {
        const list = await api<Incident[]>("/incidents?active=true").catch(() => [] as Incident[]);
        const ids = list.map((i) => i.id).sort((a, b) => a - b);
        const cur = Number(window.location.hash.match(/incidents\/(\d+)/)?.[1] ?? 0);
        const next = ids.find((i) => i > cur) ?? ids[0];
        if (next) go(`/incidents/${next}`);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [enabled, searchRef]);
}

export function App() {
  const route = useRoute();
  const session = useSession();
  const prefs = usePrefs();
  const searchRef = useRef<HTMLInputElement>(null);
  useEffect(() => reconnectLive(), [session]);
  useEffect(() => reloadPrefs(), [session]);
  const role = session?.user.role;
  useShortcuts(searchRef, !!role && OPS.includes(role));

  const isPublic = route.startsWith("/sos") || route === "/login" || route.startsWith("/help");
  useEffect(() => {
    // Logged-out visitors to the start page see the static welcome page (frontend/public/welcome.html).
    if (!session && route === "/") window.location.replace("/welcome.html");
    else if (!session && !isPublic) go("/login");
  }, [session, isPublic, route]);

  let page;
  const m = route.match(/^\/incidents\/(\d+)(\/facility)?$/);
  if (route === "/sos") page = <PublicSOS />;
  else if (route.startsWith("/sos/")) page = <PublicSOS key={route} statusKey={decodeURIComponent(route.slice(5))} />;
  else if (route === "/help/decide") page = <HowHumansDecide />;
  else if (route.startsWith("/help")) page = <Help />;
  else if (route === "/login" || !session) page = <Login />;
  else if (route === "/" && !OPS.includes(session.user.role)) {
    go(LANDING[session.user.role]);
    page = null;
  } else if (!allowed(route, session.user.role))
    page = <div className="alert warn" role="alert">This page is not available for the {ROLE_LABEL[session.user.role]} role. <a href={`#${LANDING[session.user.role]}`}>Go to your start page</a>.</div>;
  else if (m?.[2]) page = <FacilityPage key={m[1]} id={Number(m[1])} />;
  else if (m) page = <IncidentPage key={m[1]} id={Number(m[1])} />;
  else if (route.startsWith("/cameras")) page = <Cameras key={route} cameraId={Number(route.split("/")[2]) || undefined} />;
  else if (route.startsWith("/map")) page = <Dashboard mapOnly focusUnit={decodeURIComponent(route.slice(5)) || undefined} />;
  else if (route === "/responder") page = <Responder />;
  else if (route === "/hospital") page = <Hospital />;
  else if (route === "/analytics") page = <Analytics />;
  else if (route === "/admin") page = <Admin />;
  else page = <Dashboard />;

  const L = (s: string) => t(s, prefs.lang);
  const active = (href: string) => (href === "/" ? route === "/" || route.startsWith("/incidents") : route.startsWith(href));
  return (
    <div className="shell">
      <div className="frame">
        {session && (
          <nav className="sidebar" aria-label="Main">
            {NAV.filter((n) => n.roles.includes(session.user.role)).map((n) => (
              <a key={n.label} href={`#${n.href(session.user.role)}`} className={active(n.href(session.user.role)) ? "on" : ""}>
                <span aria-hidden="true">{n.icon}</span>{L(n.label)}
              </a>
            ))}
          </nav>
        )}
        <div className="content">
          <header className="topbar">
            <a className="brand" href="#/">RoadResQ</a>
            {role && OPS.includes(role) && (
              <form role="search" onSubmit={(e) => (e.preventDefault(), search(searchRef.current?.value ?? ""))}>
                <input ref={searchRef} type="search" placeholder={`${L("Search")}: case # or unit (press /)`} aria-label="Search case number or unit code" />
              </form>
            )}
            {!session && <><a href="/welcome.html">Home</a><a href="#/sos">Public SOS</a><a href="#/help">Help</a></>}
            <span className="spacer" />
            <FastForward />
            {session && <LiveBadge />}
            {role && OPS.includes(role) && <Bell lang={prefs.lang} />}
            <select className="compact" value={prefs.lang} onChange={(e) => setLang(e.target.value as Lang)} aria-label="Label language">
              <option value="en">English</option><option value="or">ଓଡ଼ିଆ</option><option value="hi">हिन्दी</option>
            </select>
            <button type="button" className="secondary compact" aria-pressed={prefs.dark} onClick={() => setDark(!prefs.dark)} title="Dark mode">{prefs.dark ? "☀" : "☾"}</button>
            {session ? (
              <span className="row small">
                {session.user.display_name} <span className="chip state">{ROLE_LABEL[session.user.role]}</span>
                <button className="secondary compact" onClick={() => (logout(), go("/login"))}>{L("Log out")}</button>
              </span>
            ) : (
              route !== "/login" && <a href="#/login">Staff log in</a>
            )}
          </header>
          <main><Suspense fallback={<p className="muted">Loading…</p>}>{page}</Suspense></main>
        </div>
      </div>
      <footer><strong className="notice" role="note">Prototype. Data is simulated. In an emergency, dial 112.</strong> <span className="small">Map data © OpenStreetMap contributors.</span></footer>
    </div>
  );
}
