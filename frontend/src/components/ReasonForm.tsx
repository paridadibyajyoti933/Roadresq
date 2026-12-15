import { useState, type ReactNode } from "react";
import { errorText } from "../api/client";

/** A form whose submit needs a reason (min 3 chars, also enforced by the API). */
export function ReasonForm({ title, submitLabel, danger, children, onSubmit }: {
  title: string;
  submitLabel: string;
  danger?: boolean;
  children?: ReactNode;
  onSubmit: (reason: string) => Promise<unknown>;
}) {
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  return (
    <form
      className="card stack"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setErr(null);
        try {
          await onSubmit(reason.trim());
          setReason("");
        } catch (x) {
          setErr(errorText(x));
        } finally {
          setBusy(false);
        }
      }}
    >
      <h3>{title}</h3>
      {children}
      <label>
        Reason (required)
        <textarea value={reason} onChange={(e) => setReason(e.target.value)} required minLength={3} maxLength={1000} />
      </label>
      {err && <div className="alert error" role="alert">{err}</div>}
      <button className={danger ? "danger" : ""} disabled={busy || reason.trim().length < 3}>{busy ? "Saving…" : submitLabel}</button>
    </form>
  );
}
