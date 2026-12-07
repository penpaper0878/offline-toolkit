import { ApiError } from "../api/client";

/** The server's bounds for a report (POST /api/v1/client-errors): longer text is cut, never refused. */
export const REPORT_LIMITS = { message: 500, stack: 4000, component: 2000, screen: 300 } as const;
/** A screen failing in a loop must not flood the log: at most this many reports per page load. */
export const MAX_REPORTS = 10;

export interface ClientErrorReport { message: string; stack: string; component: string; screen: string; version: string }

const cut = (s: string, n: number) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);

/** What is sent about an error: its message and stack, where in the screen it failed, the screen's path (no query, no hash) and the build. */
export function errorReport(error: unknown, component: string, pathname: string, version: string): ClientErrorReport {
  const e = error instanceof Error ? error : new Error(typeof error === "string" ? error : "A value that is not an error was thrown.");
  return {
    message: cut(e.message || e.name || "Error", REPORT_LIMITS.message),
    stack: cut(e.stack ?? "", REPORT_LIMITS.stack),
    component: cut(component.trim(), REPORT_LIMITS.component),
    screen: cut(pathname, REPORT_LIMITS.screen),
    version,
  };
}

/**
 * Errors not worth a report: the server's own answers (it has its record of them, and a 4xx is the user's input),
 * a request the screen cancelled, and the browser's harmless ResizeObserver notice.
 */
export function ignored(error: unknown): boolean {
  if (error instanceof ApiError) return true;
  if (error instanceof Error && error.name === "AbortError") return true;
  const message = error instanceof Error ? error.message : typeof error === "string" ? error : "";
  return message.startsWith("ResizeObserver loop");
}

interface ReporterOptions {
  send: (report: ClientErrorReport) => Promise<unknown>;
  signedIn: () => boolean;
  pathname: () => string;
  version: string;
  max?: number;
}

/**
 * A reporter that sends each distinct error once (the same error can reach a boundary and the window's error event),
 * at most ``max`` per page load, only for a signed-in user, and never throws. Returns whether it sent the report.
 */
export function createReporter({ send, signedIn, pathname, version, max = MAX_REPORTS }: ReporterOptions) {
  const seen = new Set<string>();
  return (error: unknown, component = ""): boolean => {
    if (ignored(error) || !signedIn()) return false;
    const report = errorReport(error, component, pathname(), version);
    const key = `${report.message}\n${report.stack.split("\n").slice(0, 2).join("\n")}`;
    if (seen.has(key) || seen.size >= max) return false;
    seen.add(key);
    try {
      void send(report).catch(() => undefined);
    } catch { /* reporting must never break the screen further */ }
    return true;
  };
}
