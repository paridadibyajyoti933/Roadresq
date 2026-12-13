import type { TimelineEvent } from "../api/types";

const t = (iso: string) => new Date(iso).toLocaleTimeString();

export function Timeline({ events }: { events: TimelineEvent[] }) {
  return (
    <table>
      <thead>
        <tr><th>Time</th><th>Event</th><th>Change</th><th>By</th><th>Note</th></tr>
      </thead>
      <tbody>
        {events.map((e) => (
          <tr key={e.id}>
            <td className="mono small">{t(e.at)}</td>
            <td>{e.event_type.replace(/_/g, " ")}</td>
            <td className="small">{e.field ? `${e.field}: ${e.prev_value ?? "-"} → ${e.new_value ?? "-"}` : ""}</td>
            <td className="small">{e.actor} <span className="muted">({e.role})</span></td>
            <td className="small">{e.note}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
