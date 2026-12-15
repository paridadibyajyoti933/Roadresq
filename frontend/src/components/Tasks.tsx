import { useState } from "react";
import { api } from "../api/client";
import type { Escalation, Task, User } from "../api/types";
import { DueChip } from "./Chips";
import { ReasonForm } from "./ReasonForm";

const isOpen = (t: Task) => !["DONE", "NOT_APPLICABLE"].includes(t.status);

/** Checklist with the user's own role first. Steps tied to an action cannot be ticked off here. */
export function Checklist({ tasks, fetchedAt, user, onChanged }: {
  tasks: Task[];
  fetchedAt: number;
  user: User;
  onChanged: () => void;
}) {
  const [taskId, setTaskId] = useState<number | null>(null);
  const [action, setAction] = useState("");
  const staff = user.role === "operator" || user.role === "admin";
  const sorted = [...tasks].sort((a, b) =>
    Number(isOpen(b)) - Number(isOpen(a)) || Number(b.owner_role === user.role) - Number(a.owner_role === user.role) || a.id - b.id);
  const mine = sorted.filter((t) => isOpen(t) && (staff || t.owner_role === user.role));
  const task = mine.find((t) => t.id === taskId) ?? mine[0];
  const actions = !task ? [] : [
    ...(task.by_action ? [] : [["DONE", "Mark done"], ["NOT_APPLICABLE", "Mark not applicable"]]),
    ["ESCALATE", "Escalate (task stays open)"],
  ];
  const chosen = actions.some(([v]) => v === action) ? action : actions[0]?.[0];

  return (
    <div className="grid2">
      <section className="card stack">
        <h2>Checklist ({tasks.filter(isOpen).length} open)</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Task</th><th>Owner</th><th>Status</th><th>Due</th></tr></thead>
            <tbody>
              {sorted.map((t) => (
                <tr key={t.id} className={isOpen(t) && t.owner_role === user.role ? "sel" : ""}>
                  <td>{t.title}{t.completion_evidence && <div className="muted small">{t.completion_evidence}</div>}</td>
                  <td>{t.owner_role}</td>
                  <td className="small">{t.status.replace(/_/g, " ")}{t.escalation_level > 0 && <div>Escalated to level {t.escalation_level}</div>}</td>
                  <td>{isOpen(t) && t.seconds_left != null ? <DueChip due={{ task: "", owner_role: t.owner_role, seconds_left: t.seconds_left }} fetchedAt={fetchedAt} /> : "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      {task && (
        <ReasonForm
          title="Update a task"
          submitLabel="Save"
          onSubmit={async (reason) => {
            if (chosen === "ESCALATE") await api(`/tasks/${task.id}/escalate`, { body: { reason } });
            else await api(`/tasks/${task.id}/complete`, { body: { evidence: reason, status: chosen } });
            onChanged();
          }}
        >
          <label>
            Task
            <select value={task.id} onChange={(e) => setTaskId(Number(e.target.value))}>
              {mine.map((t) => <option key={t.id} value={t.id}>{t.title} ({t.owner_role})</option>)}
            </select>
          </label>
          <label>
            Action
            <select value={chosen} onChange={(e) => setAction(e.target.value)}>
              {actions.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          {task.by_action && <p className="muted small">This step completes only when the {task.owner_role} performs the action.</p>}
        </ReasonForm>
      )}
    </div>
  );
}

/** Escalations, newest first. An escalation never completes the task behind it. */
export function Escalations({ rows, showIncident }: { rows: Escalation[]; showIncident?: boolean }) {
  return (
    <ul className="esc-list">
      {rows.map((e) => (
        <li key={e.id}>
          <span className={`chip ${e.resolved_at ? "state" : "late"}`}>Level {e.level} to {e.target_role}</span>{" "}
          {showIncident && <><a href={`#/incidents/${e.incident_id}`}>Incident #{e.incident_id}</a> {e.location_text} </>}
          <div>{e.reason}</div>
          <div className="muted small">
            {new Date(e.created_at).toLocaleTimeString()} · owner: {e.owner_role} · {e.resolved_at ? `resolved: ${e.resolution}` : `task still ${e.task_status.toLowerCase()}`}
          </div>
        </li>
      ))}
    </ul>
  );
}
