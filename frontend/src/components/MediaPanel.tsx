import { useEffect, useState } from "react";
import { api, errorText } from "../api/client";
import { getToken, getUser } from "../state/auth";

type Media = { id: number; kind: "photo" | "voice"; mime: string; size: number; created_at: string; transcript: string | null; transcript_by: string | null };

// The media endpoint needs the bearer header, so files are fetched as blobs instead of plain <img src>.
function useBlob(id: number) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    let u: string | null = null;
    fetch(`/api/media/${id}`, { headers: { Authorization: `Bearer ${getToken()}` } })
      .then((r) => (r.ok ? r.blob() : null)).then((b) => b && setUrl((u = URL.createObjectURL(b))));
    return () => void (u && URL.revokeObjectURL(u));
  }, [id]);
  return url;
}

function Item({ m, onChanged }: { m: Media; onChanged: () => void }) {
  const url = useBlob(m.id);
  const [text, setText] = useState(m.transcript ?? "");
  const [err, setErr] = useState<string | null>(null);
  const admin = getUser()?.role === "admin";
  return (
    <div className="card stack small">
      {m.kind === "photo" ? (url ? <a href={url} target="_blank" rel="noreferrer"><img src={url} alt={`Citizen photo ${m.id}`} className="thumb" /></a> : "Loading photo…")
        : <>{url ? <audio controls src={url} /> : "Loading voice note…"}
          <form className="stack" onSubmit={(e) => (e.preventDefault(), api(`/media/${m.id}/transcript`, { body: { text } }).then(onChanged, (x) => setErr(errorText(x))))}>
            <label>Transcript, typed by you after listening<textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={4000} /></label>
            <button className="secondary">Save transcript</button>
            {m.transcript_by && <span className="muted">Typed by {m.transcript_by}</span>}
          </form></>}
      <span className="muted">{m.kind} · {Math.round(m.size / 1024)} KB · {new Date(m.created_at).toLocaleTimeString()}</span>
      {admin && <button className="danger" onClick={() => api(`/admin/media/${m.id}`, { method: "DELETE" }).then(onChanged, (x) => setErr(errorText(x)))}>Delete media</button>}
      {err && <span role="alert">{err}</span>}
    </div>
  );
}

/** Citizen photos and voice notes. A person looks and listens; nothing is analysed automatically. */
export function MediaPanel({ incidentId }: { incidentId: number }) {
  const [list, setList] = useState<Media[]>([]);
  const load = () => api<Media[]>(`/incidents/${incidentId}/media`).then(setList, () => setList([]));
  useEffect(() => void load(), [incidentId]);
  if (!list.length) return null;
  return (
    <section className="stack" aria-label="Citizen media">
      <h3>From the reporter ({list.length}) <span className="muted small">no automatic analysis</span></h3>
      <div className="row" style={{ alignItems: "flex-start" }}>{list.map((m) => <Item key={m.id} m={m} onChanged={load} />)}</div>
    </section>
  );
}
