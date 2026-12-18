import { useEffect, useState } from "react";
import { api, errorText } from "../api/client";
import type { User } from "../api/types";
import { ROLE_LABEL } from "../state/auth";

/** Admin panel (read-only): users and roles. */
export function Admin() {
  const [users, setUsers] = useState<User[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => void api<User[]>("/admin/users").then(setUsers, (e) => setErr(errorText(e))), []);
  return (
    <div className="stack">
      <h1>Admin</h1>
      {err && <div className="alert error" role="alert">{err}</div>}
      <section className="card">
        <h2>Users and roles</h2>
        <table>
          <thead><tr><th>Username</th><th>Name</th><th>Role</th><th>Tied to</th></tr></thead>
          <tbody>
            {users?.map((u) => (
              <tr key={u.id}><td className="mono">{u.username}</td><td>{u.display_name}</td><td>{ROLE_LABEL[u.role]}</td>
                <td>{u.resource_id ? `unit #${u.resource_id}` : u.facility_id ? `facility #${u.facility_id}` : "any"}</td></tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
