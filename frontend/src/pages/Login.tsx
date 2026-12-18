import { useEffect, useState } from "react";
import { api, errorText } from "../api/client";
import type { User } from "../api/types";
import { LANDING, login, ROLE_LABEL, sessionEnded } from "../state/auth";
import { go } from "../state/router";

type DemoUsers = { demo_mode: boolean; users: User[] };

/** Login page. Quick-login buttons for synthetic demo accounts appear only when the API runs with DEMO_MODE=true. */
export function Login() {
  const [demo, setDemo] = useState<DemoUsers>({ demo_mode: false, users: [] });
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<DemoUsers>("/auth/demo-users").then(setDemo).catch((e) => setErr(errorText(e)));
  }, []);

  async function submit(name = username, pw = password) {
    setBusy(true);
    setErr(null);
    try {
      const r = await api<{ token: string; user: User }>("/auth/login", { body: { username: name, password: pw } });
      login(r.token, r.user);
      go(LANDING[r.user.role]);
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const byRole = (role: User["role"]) => demo.users.filter((u) => u.role === role);
  return (
    <div className="stack" style={{ maxWidth: 760, margin: "0 auto" }}>
      {sessionEnded() && <div className="alert warn" role="alert">Session ended. Please log in again.</div>}
      <div className="card stack">
        <h1>Staff log in</h1>
        <form className="row" onSubmit={(e) => (e.preventDefault(), submit())}>
          <label>Username<input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required /></label>
          <label>Password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required /></label>
          <button disabled={busy} style={{ alignSelf: "flex-end" }}>{busy ? "Logging in…" : "Log in"}</button>
        </form>
        {err && <div className="alert error" role="alert">{err}</div>}
      </div>
      {demo.demo_mode && (
        <div className="card stack">
          <h2>Demo accounts (DEMO_MODE)</h2>
          <p className="muted small">Synthetic accounts sharing the demo password (DEMO_PASSWORD, default <span className="mono">demo1234</span>). Hidden when DEMO_MODE=false.</p>
          {(["operator", "responder", "hospital", "admin"] as const).map((role) =>
            byRole(role).length ? (
              <div key={role}>
                <h3>{ROLE_LABEL[role]}</h3>
                <div className="row">
                  {byRole(role).map((u) => (
                    <button key={u.id} className="secondary" disabled={busy} onClick={() => submit(u.username, "demo1234")}>
                      {u.display_name}
                    </button>
                  ))}
                </div>
              </div>
            ) : null,
          )}
        </div>
      )}
      <p className="small">Member of the public? <a href="#/sos">Report a crash (demo SOS form)</a></p>
    </div>
  );
}
