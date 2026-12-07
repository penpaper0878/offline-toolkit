import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { LinkInfo, LinkOut } from "../api/types";
import { linkOutcome, linkToken, linkWording, passwordProblem } from "../lib/links";
import { forgetOnSignOut, useAuth } from "../stores/auth";
import { ForgotPasswordPage } from "./ForgotPasswordPage";
import { SetPasswordPage } from "./SetPasswordPage";

const TOKEN = "Zq7f3kP9xY2mN8vB4cR6tW1aL5sD0hJgEeUiOo-_AB";
const PAIR = { access_token: "access-meera", refresh_token: null, token_type: "bearer", expires_in: 1800 };
const INVITATION: LinkInfo = { purpose: "invitation", email: "meera@sahyadri.example", full_name: "Meera Engineer", organization: "Sahyadri Consultants", expires_at: "2026-12-14T10:00:00Z" };
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const gone = () => json({ error: { code: "not_found", message: "This link has expired or has already been used. Ask for a new one.", details: [] } }, 404);

describe("password link helpers", () => {
  it("reads the token from the fragment only", () => {
    expect(linkToken(`#token=${TOKEN}`)).toBe(TOKEN);
    expect(linkToken(`token=${TOKEN}`)).toBe(TOKEN);
    expect(linkToken("")).toBeNull();
    expect(linkToken("#token=")).toBeNull();
    expect(linkToken("#other=1")).toBeNull();
  });

  it("tells the administrator whether the link was mailed or is theirs to hand over", () => {
    const sent: LinkOut = { sent: true, link: null, expires_at: "2026-12-14T10:00:00Z", reason: null };
    expect(linkOutcome(sent, "Meera Engineer")).toEqual({ severity: "success", text: expect.stringMatching(/^An email with the link is on its way to Meera Engineer\. It works once, until /) });
    const handed: LinkOut = { sent: false, link: `http://clp.local/set-password#token=${TOKEN}`, expires_at: "2026-12-14T10:00:00Z", reason: "No mail server is set up." };
    expect(linkOutcome(handed, "Meera Engineer").text).toMatch(/^No mail server is set up\. Give Meera Engineer this link yourself, by a channel you trust\. It works once, until /);
    expect(linkOutcome(handed, "x").severity).toBe("warning");
  });

  it("words the page for an invitation and for a reset", () => {
    expect(linkWording(INVITATION)).toEqual({
      title: "Join Sahyadri Consultants", action: "Join and sign in",
      intro: "Welcome, Meera Engineer. Choose a password for meera@sahyadri.example to accept the invitation.",
    });
    expect(linkWording({ ...INVITATION, purpose: "reset" }).title).toBe("Set a new password");
  });

  it("checks the server's password rule and the repeat before sending", () => {
    expect(passwordProblem("short1", "short1")?.field).toBe("password");
    expect(passwordProblem("onlyletters", "onlyletters")?.field).toBe("password");
    expect(passwordProblem("1234567890", "1234567890")?.field).toBe("password");
    expect(passwordProblem("new-password-2", "new-password-3")).toEqual({ field: "repeat", message: "The two passwords differ." });
    expect(passwordProblem("new-password-2", "new-password-2")).toBeNull();
  });
});

function Where() {
  const location = useLocation();
  return <output data-testid="where">{location.pathname + location.hash}</output>;
}

function renderAt(entry: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[entry]}>
        <Routes>
          <Route path="/set-password" element={<><SetPasswordPage /><Where /></>} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/login" element={<p>Sign-in page</p>} />
          <Route path="/" element={<p>Dashboard</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("the set-password and forgotten-password pages (IDN-014)", () => {
  let fetchMock: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    localStorage.clear();
    useAuth.setState({ accessToken: null, session: false, me: null });
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());

  const calls = () => fetchMock.mock.calls.map(([url, init]) => [url, JSON.parse(((init as RequestInit).body as string) ?? "null")]);

  it("accepts an invitation: says what the link is for, takes the token out of the address bar, sets the password and signs in", async () => {
    fetchMock.mockImplementation((url: string) => Promise.resolve(url.endsWith("/check") ? json(INVITATION) : json(PAIR)));
    renderAt(`/set-password#token=${TOKEN}`);
    expect(await screen.findByText("Join Sahyadri Consultants")).toBeInTheDocument();
    expect(screen.getByTestId("where")).toHaveTextContent(/^\/set-password$/);

    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "new-password-2" } });
    fireEvent.change(screen.getByLabelText("Repeat the password"), { target: { value: "new-password-3" } });
    fireEvent.click(screen.getByRole("button", { name: "Join and sign in" }));
    expect(await screen.findByText("The two passwords differ.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);

    fireEvent.change(screen.getByLabelText("Repeat the password"), { target: { value: "new-password-2" } });
    fireEvent.click(screen.getByRole("button", { name: "Join and sign in" }));
    expect(await screen.findByText("Dashboard")).toBeInTheDocument();
    expect(calls()).toEqual([
      ["/api/v1/auth/password-reset/check", { token: TOKEN }],
      ["/api/v1/auth/password-reset/confirm", { token: TOKEN, password: "new-password-2" }],
    ]);
    // The session arrives as the cookie, as at sign-in (IDN-012), and no token is sent with these anonymous requests.
    const init = fetchMock.mock.calls[1][1] as RequestInit;
    expect(init.headers).toEqual({ "X-CLP-Session": "cookie", "Content-Type": "application/json" });
    expect(useAuth.getState()).toMatchObject({ accessToken: "access-meera", session: true });
  });

  it("says when a link has expired or was used, and where to get a new one", async () => {
    fetchMock.mockResolvedValue(gone());
    renderAt(`/set-password#token=${TOKEN}`);
    expect(await screen.findByText("This link has expired or has already been used. Ask for a new one.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ask for a new reset link" })).toHaveAttribute("href", "/forgot-password");
    expect(screen.queryByLabelText("New password")).toBeNull();
  });

  it("asks for the link when the page is opened without one", () => {
    renderAt("/set-password");
    expect(screen.getByText(/This page needs the link from your invitation or password reset email/)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("with no mail server, says who can make a link instead of offering to mail one", async () => {
    fetchMock.mockResolvedValue(json({ self_registration: true, password_reset_by_mail: false }));
    renderAt("/forgot-password");
    expect(await screen.findByText(/This server does not send email/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Email")).toBeNull();
  });

  it("asks for a reset link by mail and shows the server's answer", async () => {
    const answer = "If meera@sahyadri.example has an account, a link to reset its password is on its way. It works for 60 minutes.";
    fetchMock.mockImplementation((url: string) => Promise.resolve(url.endsWith("/options")
      ? json({ self_registration: true, password_reset_by_mail: true }) : json({ message: answer }, 202)));
    renderAt("/forgot-password");
    fireEvent.change(await screen.findByLabelText("Email"), { target: { value: "meera@sahyadri.example" } });
    fireEvent.click(screen.getByRole("button", { name: "Email me a link" }));
    expect(await screen.findByText(answer)).toBeInTheDocument();
    expect(calls()[1]).toEqual(["/api/v1/auth/password-reset", { email: "meera@sahyadri.example" }]);
  });
});

describe("what one account loaded is dropped when its session ends", () => {
  beforeEach(() => { localStorage.clear(); useAuth.setState({ accessToken: null, session: false, me: null }); });

  it("forgets on sign-out and when another account signs in from a link, not on a refresh", () => {
    const forget = vi.fn();
    const stop = forgetOnSignOut(forget);
    const { setTokens, clear } = useAuth.getState();
    setTokens(PAIR as never);
    setTokens({ ...PAIR, access_token: "refreshed" } as never);
    expect(forget).not.toHaveBeenCalled();
    clear();
    expect(forget).toHaveBeenCalledTimes(1);
    setTokens(PAIR as never);
    clear(); setTokens(PAIR as never); // the set-password page, with someone else signed in
    expect(forget).toHaveBeenCalledTimes(2);
    stop();
    clear();
    expect(forget).toHaveBeenCalledTimes(2);
  });
});
