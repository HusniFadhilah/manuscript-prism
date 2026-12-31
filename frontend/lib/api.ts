const BASE = process.env.NEXT_PUBLIC_API ?? "";

/** Random secret that isolates this browser's workspace. Losing it means losing access. */
function key(): string {
  let k = "";
  try { k = localStorage.getItem("prism.key") ?? ""; } catch {}
  if (!k) {
    const bytes = crypto.getRandomValues(new Uint8Array(24));
    k = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    try { localStorage.setItem("prism.key", k); } catch {}
    memory = memory || k;
    return memory;
  }
  return k;
}
let memory = "";

export class ApiError extends Error {
  constructor(public status: number, public detail: unknown) {
    super(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
}

export async function raw(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("X-Workspace-Key", key());
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  const res = await fetch(BASE + path, { ...init, headers });
  if (!res.ok) {
    let detail: unknown = res.statusText;
    try { detail = (await res.json()).detail; } catch {}
    throw new ApiError(res.status, detail);
  }
  return res;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await raw(path, init);
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export async function download(path: string, filename: string, init: RequestInit = {}) {
  const blob = await (await raw(path, init)).blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30_000);
}
