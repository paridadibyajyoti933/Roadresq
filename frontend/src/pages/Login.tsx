import { useEffect, useState } from "react";
import { api, errorText } from "../api/client";
import type { User } from "../api/types";
import { login } from "../state/auth";
import { go } from "../state/router";

const ROLE_LABEL: Record<string, string> = { operator: "Operator", admin: "Admin", responder: "Responder", hospital: "Hospital desk" };

/** Login with a role switcher: pick a synthetic demo account, or type a username. */
export function Login() {
  const [users, setUsers] = useState<User[]>([]);
  const [username, setUsername] = useState("operator1");
  const [password, setPassword] = useState("demo1234");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<{ users: User[] }>("/auth/demo-users").then((r) => setUsers(r.users)).catch((e) => setErr(errorText(e)));
  }, []);

  async function submit(name = username) {
    setBusy(true);
    setErr(null);
    try {
      const r = await api<{ token: string; user: User }>("/auth/login", { body: { username: name, password } });
      login(r.token, r.user);
      go("/");
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const byRole = (role: string) => users.filter((u) => u.role === role);
  return (
    <div className="stack" style={{ maxWidth: 760, margin: "0 auto" }}>
      <div className="card stack">
        <h1>Sign in (demo accounts)</h1>
        <p className="muted small">All accounts are synthetic. They share the demo password (default <span className="mono">demo1234</span>, set by DEMO_PASSWORD).</p>
        <form className="row" onSubmit={(e) => (e.preventDefault(), submit())}>
          <label>Username<input value={username} onChange={(e) => setUsername(e.target.value)} required /></label>
          <label>Password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
          <button disabled={busy} style={{ alignSelf: "flex-end" }}>{busy ? "Signing in…" : "Sign in"}</button>
        </form>
        {err && <div className="alert error" role="alert">{err}</div>}
      </div>
      <div className="card stack">
        <h2>Role switcher</h2>
        {users.length === 0 && !err && <p className="muted">Loading accounts…</p>}
        {["operator", "admin", "responder", "hospital"].map((role) =>
          byRole(role).length ? (
            <div key={role}>
              <h3>{ROLE_LABEL[role]}</h3>
              <div className="row">
                {byRole(role).map((u) => (
                  <button key={u.id} className="secondary" disabled={busy} onClick={() => submit(u.username)}>
                    {u.display_name}
                  </button>
                ))}
              </div>
            </div>
          ) : null,
        )}
      </div>
      <p className="small">Member of the public? <a href="#/sos">Report a crash (demo SOS form)</a></p>
    </div>
  );
}
