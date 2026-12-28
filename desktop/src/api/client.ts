// Talks to the Python backend. The token comes from the Electron preload bridge; when the UI is
// opened in a plain browser for development it can be passed once as ?token=... instead.

interface StudioBridge {
  isElectron: boolean;
  token: string;
  version: string;
  openPath: (target: string) => Promise<string>;
  openExternal: (url: string) => Promise<void>;
  restart?: () => Promise<void>;
  pickPdf?: (suggestedName: string) => Promise<{ relative: string; copied: boolean } | null>;
}

declare global {
  interface Window { studio?: StudioBridge }
}

function resolveToken(): string {
  if (window.studio?.token) return window.studio.token;
  const params = new URLSearchParams(window.location.search);
  const fromUrl = params.get("token");
  if (fromUrl) {
    try { sessionStorage.setItem("studio-token", fromUrl); } catch { /* private mode */ }
    params.delete("token");
    const rest = params.toString();
    window.history.replaceState(null, "", window.location.pathname + (rest ? `?${rest}` : "") + window.location.hash);
    return fromUrl;
  }
  try { return sessionStorage.getItem("studio-token") || "dev"; } catch { return "dev"; }
}

const TOKEN = resolveToken();

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(path, {
      method,
      headers: { "X-Studio-Token": TOKEN, ...(body !== undefined ? { "Content-Type": "application/json" } : {}) },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("Cannot reach the app's data service.", 0);
  }
  if (res.ok) return res;
  const data = await res.json().catch(() => ({}));
  throw new ApiError((data && data.error) || `Request failed (${res.status})`, res.status);
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  return (await send(method, path, body)).json().catch(() => ({})) as Promise<T>;
}

/** Saves a file made by the backend. The desktop window asks where to put it; a browser uses its downloads folder. */
export async function download(path: string, filename: string): Promise<void> {
  const url = URL.createObjectURL(await (await send("GET", path)).blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body: unknown = {}) => request<T>("POST", path, body),
  put: <T>(path: string, body: unknown = {}) => request<T>("PUT", path, body),
  patch: <T>(path: string, body: unknown = {}) => request<T>("PATCH", path, body),
  del: <T>(path: string, body: unknown = {}) => request<T>("DELETE", path, body),
};

export function qs(params: Record<string, string | number | boolean | undefined | null>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "" && v !== false) p.set(k, String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}

export async function openPath(target: string): Promise<string | null> {
  if (window.studio?.openPath) return window.studio.openPath(target);
  return "Opening folders works in the desktop app only.";
}

export function openExternal(url: string): void {
  if (window.studio?.openExternal) void window.studio.openExternal(url);
  else window.open(url, "_blank", "noopener");
}
