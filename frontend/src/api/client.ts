import { getToken, logout } from "../state/auth";

/** Error shape returned by the API: {"error": {code, message, details}}. */
export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public details?: unknown) {
    super(message);
  }
}

const unreachable = () => new ApiError(0, "network", "Cannot reach the RoadResQ API. Is the backend running?");

export async function api<T>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method: opts.method ?? (opts.body === undefined ? "GET" : "POST"),
      headers,
      body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
    });
  } catch {
    throw unreachable();
  }
  const data = await res.json().catch(() => null);
  if (res.status >= 500 && !data?.error) throw unreachable(); // a proxy answered, not the API
  if (!res.ok) {
    const e = data?.error ?? {};
    if (res.status === 401 && token) logout(true);
    throw new ApiError(res.status, e.code ?? "http_error", e.message ?? res.statusText, e.details);
  }
  return data as T;
}

/** Save a file from the API; a plain link cannot send the login token. */
export async function download(path: string): Promise<void> {
  const res = await fetch(`/api${path}`, { headers: { Authorization: `Bearer ${getToken()}` } }).catch(() => { throw unreachable(); });
  if (!res.ok) {
    const e = (await res.json().catch(() => null))?.error;
    if (res.status === 401) logout(true);
    throw new ApiError(res.status, e?.code ?? "http_error", e?.message ?? res.statusText, e?.details);
  }
  const url = URL.createObjectURL(await res.blob());
  const name = res.headers.get("Content-Disposition")?.match(/filename="([^"]+)"/)?.[1] ?? "download";
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  URL.revokeObjectURL(url);
}

/** Readable one-line message, including field-level validation details. */
export function errorText(e: unknown): string {
  if (!(e instanceof ApiError)) return String(e);
  if (Array.isArray(e.details)) {
    const parts = e.details.map((d: { loc?: string[]; msg?: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`);
    return `${e.message}: ${parts.join("; ")}`;
  }
  const missing = (e.details as { missing?: string[] } | null)?.missing;
  if (missing) return `${e.message}: ${missing.join("; ")}`;
  if (e.details && typeof e.details === "object") return `${e.message} (${JSON.stringify(e.details)})`;
  return e.message;
}
