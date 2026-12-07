import { api } from "../api/client";
import { createReporter } from "../lib/errors";
import { useAuth } from "../stores/auth";

/** Errors from a user's screen go to the server's log (clp.client) with the user's id, the screen and this build. */
export const reportError = createReporter({
  send: (report) => api("/client-errors", { method: "POST", body: report }),
  signedIn: () => !!useAuth.getState().accessToken,
  pathname: () => window.location.pathname,
  version: __CLP_VERSION__,
});

/** Errors outside React's rendering: an event handler that threw, a promise nobody awaited. */
export function installErrorReporting(): void {
  window.addEventListener("error", (e) => { reportError(e.error ?? e.message); });
  window.addEventListener("unhandledrejection", (e) => { reportError(e.reason); });
}
