import { legacyRefreshToken, useAuth } from "../stores/auth";
import type { TokenPair } from "./types";

const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "";
export const API = `${BASE}/api/v1`;

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public details: { field: string; message: string }[] = []) {
    super(message);
  }
}

async function toError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    if (body?.error) return new ApiError(res.status, body.error.code, body.error.message, body.error.details ?? []);
  } catch { /* not JSON */ }
  return new ApiError(res.status, "http_error", res.status >= 500 ? "The server could not complete the request." : `Request failed (${res.status}).`);
}

/** Asks the auth endpoints to keep the refresh token in an httpOnly cookie, out of reach of script (IDN-012). */
const COOKIE_MODE = { "X-CLP-Session": "cookie" };

let refreshing: Promise<boolean> | null = null;

/** Exchange the session cookie for a new access token (and a new cookie). Concurrent callers share one request. A token an earlier
 * version kept in local storage is sent instead, once, and comes back as the cookie. */
export function refreshSession(): Promise<boolean> {
  refreshing ??= (async () => {
    const { session, setTokens, clear } = useAuth.getState();
    if (!session) return false;
    const legacy = legacyRefreshToken();
    try {
      const res = await fetch(`${API}/auth/refresh`, legacy
        ? { method: "POST", headers: { ...COOKIE_MODE, "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: legacy }) }
        : { method: "POST", headers: COOKIE_MODE });
      if (!res.ok) { clear(); return false; }
      setTokens((await res.json()) as TokenPair);
      return true;
    } catch {
      return false; // offline: keep the session so it resumes when the network returns
    }
  })().finally(() => { refreshing = null; });
  return refreshing;
}

interface Options { method?: string; body?: unknown; form?: Record<string, string>; file?: Blob; signal?: AbortSignal; auth?: boolean }

async function send(path: string, o: Options): Promise<Response> {
  const headers: Record<string, string> = path.startsWith("/auth/") ? { ...COOKIE_MODE } : {};
  const token = useAuth.getState().accessToken;
  if (token && o.auth !== false) headers.Authorization = `Bearer ${token}`;
  let body: BodyInit | undefined;
  if (o.form) { body = new URLSearchParams(o.form); }
  else if (o.file) { headers["Content-Type"] = o.file.type || "application/octet-stream"; body = o.file; }
  else if (o.body !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(o.body); }
  return fetch(`${API}${path}`, { method: o.method ?? "GET", headers, body, signal: o.signal });
}

async function request(path: string, o: Options = {}): Promise<Response> {
  let res: Response;
  try {
    res = await send(path, o);
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError(0, "network", "Cannot reach the server. Check the connection and try again.");
  }
  if (res.status === 401 && o.auth !== false && useAuth.getState().session && (await refreshSession())) res = await send(path, o);
  if (!res.ok) throw await toError(res);
  return res;
}

export async function api<T>(path: string, o: Options = {}): Promise<T> {
  const res = await request(path, o);
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

/** Fetch a protected file as a data URL, for an image the page shows or prints. */
export async function dataUrl(path: string): Promise<string> {
  const blob = await (await request(path)).blob();
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new ApiError(0, "read", "The image could not be read."));
    reader.readAsDataURL(blob);
  });
}

/** The name a Content-Disposition header gives: the UTF-8 one (filename*) where there is one, else the plain one. */
export function dispositionName(header: string | null): string | undefined {
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(header ?? "")?.[1];
  if (utf8) {
    try { return decodeURIComponent(utf8); } catch { /* malformed: fall back to the plain name */ }
  }
  return /filename="([^"]+)"/.exec(header ?? "")?.[1];
}

/** Fetch a protected file and hand it to the browser as a download. */
export async function download(path: string, fallbackName: string): Promise<void> {
  const res = await request(path);
  const name = dispositionName(res.headers.get("Content-Disposition")) ?? fallbackName;
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
