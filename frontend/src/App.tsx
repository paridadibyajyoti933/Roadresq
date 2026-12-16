import { useEffect } from "react";
import { Analytics } from "./pages/Analytics";
import { Dashboard } from "./pages/Dashboard";
import { FacilityPage } from "./pages/FacilityPage";
import { Hospital } from "./pages/Hospital";
import { IncidentPage } from "./pages/IncidentPage";
import { Login } from "./pages/Login";
import { PublicSOS } from "./pages/PublicSOS";
import { Responder } from "./pages/Responder";
import { logout, useSession } from "./state/auth";
import { reconnectLive, useLiveStatus } from "./state/live";
import { go, useRoute } from "./state/router";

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

  const isPublic = route === "/sos" || route === "/login";
  useEffect(() => {
    if (!session && !isPublic) go("/login");
  }, [session, isPublic]);

  let page;
  const m = route.match(/^\/incidents\/(\d+)(\/facility)?$/);
  if (route === "/sos") page = <PublicSOS />;
  else if (route === "/login" || !session) page = <Login />;
  else if (m?.[2]) page = <FacilityPage key={m[1]} id={Number(m[1])} />;
  else if (m) page = <IncidentPage key={m[1]} id={Number(m[1])} />;
  else if (route === "/responder" || (route === "/" && session.user.role === "responder")) page = <Responder />;
  else if (route === "/hospital" || (route === "/" && session.user.role === "hospital")) page = <Hospital />;
  else if (route === "/analytics") page = <Analytics />;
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
          <a href="#/sos">Public SOS</a>
        </nav>
        <span className="spacer" />
        {session && <LiveBadge />}
        {session ? (
          <span className="row small">
            {session.user.display_name} <span className="chip state">{session.user.role}</span>
            <button className="secondary" onClick={() => (logout(), go("/login"))}>Switch role</button>
          </span>
        ) : (
          route !== "/login" && <a href="#/login">Staff sign in</a>
        )}
      </header>
      <main>{page}</main>
      <footer>Demo only. Dial 112 in a real emergency. No real services are contacted or dispatched. Map data © OpenStreetMap contributors.</footer>
    </div>
  );
}
