import { create } from "zustand";
import type { Me, TokenPair } from "../api/types";

/** A hint, not a secret: this browser was given a session cookie, so a reload tries to resume it. The refresh token itself is an
 * httpOnly cookie that script cannot read (IDN-012). */
const SESSION = "clp.session";
/** Where the client kept the refresh token before IDN-012. Sent once to the server, which moves it into the cookie, then removed. */
const LEGACY = "clp.refresh";

function read(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}
function write(key: string, value: string | null) {
  try { if (value) localStorage.setItem(key, value); else localStorage.removeItem(key); } catch { /* storage unavailable: the session lasts for this tab only */ }
}

/** The refresh token an earlier version left in local storage, if any. */
export const legacyRefreshToken = () => read(LEGACY);

interface AuthState {
  accessToken: string | null; // memory only
  /** This browser holds a session cookie that may still be valid. */
  session: boolean;
  me: Me | null;
  setTokens: (t: TokenPair) => void;
  setMe: (me: Me | null) => void;
  clear: () => void;
  can: (permission: string) => boolean;
}

export const useAuth = create<AuthState>((set, get) => ({
  accessToken: null,
  session: read(SESSION) === "1" || !!read(LEGACY),
  me: null,
  setTokens: (t) => { write(SESSION, "1"); write(LEGACY, null); set({ accessToken: t.access_token, session: true }); },
  setMe: (me) => set({ me }),
  clear: () => { write(SESSION, null); write(LEGACY, null); set({ accessToken: null, session: false, me: null }); },
  can: (permission) => get().me?.permissions.includes(permission) ?? false,
}));

/** Calls `forget` whenever a session ends (sign-out, a refresh the server refused, another account signing in from a link), so what
 * one account loaded is never shown to the next one to sign in on this tab. Returns the unsubscribe function. */
export function forgetOnSignOut(forget: () => void): () => void {
  return useAuth.subscribe((state, previous) => { if (previous.session && !state.session) forget(); });
}
