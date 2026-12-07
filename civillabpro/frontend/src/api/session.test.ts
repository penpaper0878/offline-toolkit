import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAuth } from "../stores/auth";
import { api, refreshSession } from "./client";

const PAIR = { access_token: "access-2", refresh_token: null, token_type: "bearer", expires_in: 1800 };
const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
const refused = () => new Response(JSON.stringify({ error: { code: "unauthorized", message: "Your session has ended. Sign in again.", details: [] } }), { status: 401 });

describe("the session cookie (IDN-012)", () => {
  let fetchMock: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    localStorage.clear();
    useAuth.setState({ accessToken: null, session: false, me: null });
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());

  it("does not try to resume a session this browser was never given", async () => {
    expect(await refreshSession()).toBe(false);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("resumes from the cookie: no token in the request or in storage", async () => {
    localStorage.setItem("clp.session", "1");
    useAuth.setState({ session: true });
    fetchMock.mockResolvedValue(ok(PAIR));
    expect(await refreshSession()).toBe(true);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/v1/auth/refresh");
    expect(init).toEqual({ method: "POST", headers: { "X-CLP-Session": "cookie" } });
    expect(useAuth.getState().accessToken).toBe("access-2");
    expect(Object.keys(localStorage)).toEqual(["clp.session"]);
  });

  it("moves a token an earlier version kept in storage into the cookie, once", async () => {
    localStorage.setItem("clp.refresh", "a-refresh-token-from-0.8.0");
    useAuth.setState({ session: true });
    fetchMock.mockResolvedValue(ok(PAIR));
    expect(await refreshSession()).toBe(true);
    const init = (fetchMock.mock.calls[0] as [string, RequestInit])[1];
    expect(init.headers).toEqual({ "X-CLP-Session": "cookie", "Content-Type": "application/json" });
    expect(JSON.parse(init.body as string)).toEqual({ refresh_token: "a-refresh-token-from-0.8.0" });
    expect(localStorage.getItem("clp.refresh")).toBeNull();
    expect(localStorage.getItem("clp.session")).toBe("1");
  });

  it("forgets an ended session, and keeps one the network interrupted", async () => {
    localStorage.setItem("clp.session", "1");
    useAuth.setState({ session: true });
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    expect(await refreshSession()).toBe(false);
    expect(useAuth.getState().session).toBe(true);
    fetchMock.mockResolvedValueOnce(refused());
    expect(await refreshSession()).toBe(false);
    expect(useAuth.getState().session).toBe(false);
    expect(localStorage.getItem("clp.session")).toBeNull();
  });

  it("asks the auth endpoints for the cookie, and only them", async () => {
    fetchMock.mockImplementation(() => Promise.resolve(ok(PAIR)));
    await api("/auth/login", { method: "POST", form: { username: "a@b.example", password: "x" }, auth: false });
    await api("/projects");
    const headers = fetchMock.mock.calls.map((c) => (c[1] as RequestInit).headers);
    expect(headers[0]).toEqual({ "X-CLP-Session": "cookie" });
    expect(headers[1]).toEqual({});
  });
});
