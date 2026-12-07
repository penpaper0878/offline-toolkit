import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { createReporter, errorReport, ignored, MAX_REPORTS, REPORT_LIMITS } from "./errors";

const reporter = (over: Partial<Parameters<typeof createReporter>[0]> = {}) => {
  const send = vi.fn(() => Promise.resolve());
  return { send, report: createReporter({ send, signedIn: () => true, pathname: () => "/designs/abc", version: "0.8.0", ...over }) };
};

describe("error reports", () => {
  it("are bounded as the server requires and carry the screen and build", () => {
    const e = new Error("m".repeat(900));
    e.stack = "s".repeat(9000);
    const r = errorReport(e, `  ${"c".repeat(3000)}  `, `/${"p".repeat(400)}`, "0.8.0");
    expect(r.message).toHaveLength(REPORT_LIMITS.message);
    expect(r.stack).toHaveLength(REPORT_LIMITS.stack);
    expect(r.component).toHaveLength(REPORT_LIMITS.component);
    expect(r.screen).toHaveLength(REPORT_LIMITS.screen);
    expect(r.message.endsWith("…")).toBe(true);
    expect(r.version).toBe("0.8.0");
  });

  it("describe a thrown value that is not an error", () => {
    expect(errorReport("plain text", "", "/", "v").message).toBe("plain text");
    expect(errorReport({ odd: true }, "", "/", "v").message).toBe("A value that is not an error was thrown.");
    expect(errorReport(new TypeError(""), "", "/", "v").message).toBe("TypeError");
  });

  it("leave out the server's own errors, cancelled requests and the ResizeObserver notice", () => {
    expect(ignored(new ApiError(500, "internal_error", "Quote reference abc"))).toBe(true);
    expect(ignored(Object.assign(new Error("aborted"), { name: "AbortError" }))).toBe(true);
    expect(ignored("ResizeObserver loop completed with undelivered notifications.")).toBe(true);
    expect(ignored(new TypeError("x is undefined"))).toBe(false);
  });
});

describe("the reporter", () => {
  it("sends each distinct error once", () => {
    const { send, report } = reporter();
    const e = new TypeError("Cannot read properties of undefined (reading 'spans')");
    expect(report(e, "at Beam")).toBe(true);
    expect(report(e)).toBe(false); // the same error reaching the window's error event too
    expect(report(new RangeError("other"))).toBe(true);
    expect(send).toHaveBeenCalledTimes(2);
    expect(send.mock.calls[0]).toEqual([expect.objectContaining({ screen: "/designs/abc", component: "at Beam", version: "0.8.0" })]);
  });

  it("stops after the limit for a page load", () => {
    const { send, report } = reporter();
    for (let i = 0; i < MAX_REPORTS + 5; i++) report(new Error(`failure ${i}`));
    expect(send).toHaveBeenCalledTimes(MAX_REPORTS);
  });

  it("sends nothing for a signed-out user and never throws", async () => {
    const quiet = reporter({ signedIn: () => false });
    expect(quiet.report(new Error("x"))).toBe(false);
    expect(quiet.send).not.toHaveBeenCalled();
    const failing = reporter({ send: () => Promise.reject(new Error("offline")) });
    expect(failing.report(new Error("y"))).toBe(true);
    const throwing = reporter({ send: () => { throw new Error("broken"); } });
    expect(() => throwing.report(new Error("z"))).not.toThrow();
    await Promise.resolve();
  });
});
