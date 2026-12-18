import { useEffect } from "react";
import { Admin } from "./pages/Admin";
import { Analytics } from "./pages/Analytics";
import { Dashboard } from "./pages/Dashboard";
import { FacilityPage } from "./pages/FacilityPage";
import { Help, HowHumansDecide } from "./pages/Help";
import { Hospital } from "./pages/Hospital";
import { IncidentPage } from "./pages/IncidentPage";
import { Login } from "./pages/Login";
import { PublicSOS } from "./pages/PublicSOS";
import { Responder } from "./pages/Responder";
import type { User } from "./api/types";
import { LANDING, logout, ROLE_LABEL, useSession } from "./state/auth";
import { reconnectLive, useLiveStatus } from "./state/live";
import { go, useRoute } from "./state/router";

type Role = User["role"];
const OPS: Role[] = ["operator", "admin"];
// Frontend route guard; the API checks the same roles on every endpoint.
function allowed(route: string, role: Role): boolean {
  if (route.startsWith("/incidents/")) return route.endsWith("/facility") ? OPS.includes(role) : true;
  const need: Record<string, Role[]> = { "/": OPS, "/analytics": OPS, "/responder": ["responder", "admin"],
    "/hospital": ["hospital", "admin"], "/admin": ["admin"] };
  return (need[route] ?? OPS).includes(role);
}

function LiveBadge() {
  const s = useLiveStatus();
  return (
    <span className="live" aria-live="polite">
      Live updates: {s.connected ? <span className="on">connected</span> : <span className="off">disconnected</span>}
      {s.lastDelayMs != null && <span className="muted"> · last event {s.lastDelayMs} ms</span>}
    </span>
  );
}

export function App() {
  const route = useRoute();
  const session = useSession();
  useEffect(() => reconnectLive(), [session]);

  const isPublic = route === "/sos" || route === "/login" || route.startsWith("/help");
  useEffect(() => {
    if (!session && !isPublic) go("/login");
  }, [session, isPublic]);

  let page;
  const m = route.match(/^\/incidents\/(\d+)(\/facility)?$/);
  if (route === "/sos") page = <PublicSOS />;
  else if (route === "/help/decide") page = <HowHumansDecide />;
  else if (route.startsWith("/help")) page = <Help />;
  else if (route === "/login" || !session) page = <Login />;
  else if (m?.[2]) page = <FacilityPage key={m[1]} id={Number(m[1])} />;
  else if (m) page = <IncidentPage key={m[1]} id={Number(m[1])} />;
  else if (route === "/" && session.user.role !== "operator" && session.user.role !== "admin") {
    go(LANDING[session.user.role]);
    page = null;
  } else if (!allowed(route, session.user.role))
    page = <div className="alert warn" role="alert">This page is not available for the {ROLE_LABEL[session.user.role]} role. <a href={`#${LANDING[session.user.role]}`}>Go to your start page</a>.</div>;
  else if (route === "/responder") page = <Responder />;
  else if (route === "/hospital") page = <Hospital />;
  else if (route === "/analytics") page = <Analytics />;
  else if (route === "/admin") page = <Admin />;
  else page = <Dashboard />;

  return (
    <div className="shell">
      <div className="banner" role="note">SIMULATED DEMO / SYNTHETIC DATA</div>
      <header className="topbar">
        <a className="brand" href="#/">RoadResQ 2.0</a>
        <nav>
          {session && ["operator", "admin"].includes(session.user.role) && <><a href="#/">Dashboard</a><a href="#/analytics">Analytics</a></>}
          {session && ["responder", "admin"].includes(session.user.role) && <a href="#/responder">My assignments</a>}
          {session && ["hospital", "admin"].includes(session.user.role) && <a href="#/hospital">Referrals</a>}
          {session?.user.role === "admin" && <a href="#/admin">Admin</a>}
          <a href="#/sos">Public SOS</a>
          <a href="#/help">Help</a>
        </nav>
        <span className="spacer" />
        {session && <LiveBadge />}
        {session ? (
          <span className="row small">
            {session.user.display_name} <span className="chip state">{ROLE_LABEL[session.user.role]}</span>
            <button className="secondary" onClick={() => (logout(), go("/login"))}>Log out</button>
          </span>
        ) : (
          route !== "/login" && <a href="#/login">Staff log in</a>
        )}
      </header>
      <main>{page}</main>
      <footer>Demo only. Dial 112 in a real emergency. No real services are contacted or dispatched. Map data © OpenStreetMap contributors.</footer>
    </div>
  );
}
