import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { StrictMode } from "react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { RoleInfo, SsoSettings } from "../api/types";
import { SingleSignOnCard } from "../components/SingleSignOn";
import { browser, draftOf, parseDomains, ssoFailure, ssoInput, ssoTicket } from "../lib/sso";
import { useAuth } from "../stores/auth";
import { LoginPage } from "./LoginPage";
import { SsoPage } from "./SsoPage";

const TICKET = "Zq7f3kP9xY2mN8vB4cR6tW1aL5sD0hJgEeUiOo-_AB";
const PAIR = { access_token: "access-meera", refresh_token: null, token_type: "bearer", expires_in: 1800 };
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const SAVED: SsoSettings = {
  redirect_uri: "https://clp.sahyadri.example/api/v1/auth/sso/callback", enabled: true, provider_name: "Sahyadri directory",
  issuer: "https://idp.sahyadri.example", client_id: "civillabpro", client_secret_set: true, domains: ["sahyadri.example"],
  create_accounts: false, default_role: "viewer", updated_at: "2026-12-24T10:00:00Z",
};
const role = (r: string, label: string, assignable = true): RoleInfo => ({
  role: r, id: null, label, description: "", permissions: [], system: true, holders: 0, assignable, editable: false,
});

describe("single sign-on helpers", () => {
  it("reads the ticket and the reason from the fragment", () => {
    expect(ssoTicket(`#ticket=${TICKET}`)).toBe(TICKET);
    expect(ssoTicket("#ticket=")).toBeNull();
    expect(ssoFailure("#sso_error=no_account")).toBe("There is no account for you here. Ask your organisation's administrator to invite you.");
    expect(ssoFailure("#sso_error=something-new")).toMatch(/^Single sign-on did not complete/);
    expect(ssoFailure("")).toBeNull();
  });

  it("cleans the domains and sends the secret only when it changes", () => {
    expect(parseDomains(" Sahyadri.example,\n@design.sahyadri.example ; sahyadri.example. ")).toEqual(["sahyadri.example", "design.sahyadri.example"]);
    const draft = draftOf(SAVED);
    expect(draft.secret).toBe("");
    expect(ssoInput(draft)).not.toHaveProperty("client_secret");
    expect(ssoInput({ ...draft, secret: " new-secret " }).client_secret).toBe("new-secret");
    expect(ssoInput({ ...draft, secret: "typed", clearSecret: true }).client_secret).toBe("");
  });
});

function Where() {
  const location = useLocation();
  return <output data-testid="where">{location.pathname + location.hash}</output>;
}

function renderAt(entry: string, strict = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const tree = (
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[entry]}>
        <Routes>
          <Route path="/sso" element={<><SsoPage /><Where /></>} />
          <Route path="/login" element={<><LoginPage /><Where /></>} />
          <Route path="/" element={<p>Dashboard</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  );
  return render(strict ? <StrictMode>{tree}</StrictMode> : tree);
}

describe("signing in with single sign-on (IDN-013)", () => {
  let fetchMock: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    localStorage.clear();
    useAuth.setState({ accessToken: null, session: false, me: null });
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  const calls = () => fetchMock.mock.calls.map(([url, init]) => [url, JSON.parse(((init as RequestInit | undefined)?.body as string) ?? "null")]);

  it("offers it when an organisation here has it on, and sends the person to their provider", async () => {
    const assign = vi.spyOn(browser, "assign").mockImplementation(() => undefined);
    fetchMock.mockImplementation((url: string) => Promise.resolve(url.endsWith("/options")
      ? json({ self_registration: true, password_reset_by_mail: false, single_sign_on: true })
      : json({ url: "https://idp.sahyadri.example/authorize?client_id=civillabpro", provider_name: "Sahyadri directory" })));
    renderAt("/login");
    fireEvent.click(await screen.findByRole("button", { name: "Sign in with single sign-on" }));
    expect(screen.queryByLabelText("Password")).toBeNull();
    expect(screen.queryByRole("button", { name: /Create an organisation/ })).toBeNull();
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "meera@sahyadri.example" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByText("Taking you to Sahyadri directory")).toBeInTheDocument();
    expect(assign).toHaveBeenCalledWith("https://idp.sahyadri.example/authorize?client_id=civillabpro");
    expect(calls()[1]).toEqual(["/api/v1/auth/sso/start", { email: "meera@sahyadri.example" }]);
    fireEvent.click(screen.getByRole("button", { name: "Sign in with a password" }));
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
  });

  it("does not offer it when no organisation has it on", async () => {
    fetchMock.mockResolvedValue(json({ self_registration: true, password_reset_by_mail: false, single_sign_on: false }));
    renderAt("/login");
    expect(await screen.findByRole("button", { name: /Create an organisation/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sign in with single sign-on" })).toBeNull();
  });

  it("says why a sign-in came back, once, and takes the reason out of the address bar", async () => {
    fetchMock.mockResolvedValue(json({ self_registration: true, password_reset_by_mail: false, single_sign_on: true }));
    renderAt("/login#sso_error=unverified");
    expect(screen.getByText("The provider says your email address is not verified.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Single sign-on" })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("where")).toHaveTextContent(/^\/login$/));
  });

  it("exchanges the ticket once for the session, the ticket taken out of the address bar", async () => {
    fetchMock.mockResolvedValue(json(PAIR));
    renderAt(`/sso#ticket=${TICKET}`, true);
    expect(await screen.findByText("Dashboard")).toBeInTheDocument();
    expect(calls()).toEqual([["/api/v1/auth/sso/finish", { ticket: TICKET }]]);
    expect(useAuth.getState()).toMatchObject({ accessToken: "access-meera", session: true });
  });

  it("asks for the code when the account has two factors", async () => {
    fetchMock.mockResolvedValue(json({ two_factor_required: true, challenge: "c".repeat(40), expires_in: 300 }, 202));
    renderAt(`/sso#ticket=${TICKET}`);
    expect(await screen.findByText(/Your organisation's sign-in knows you\. Your account also asks for the code/)).toBeInTheDocument();
    expect(screen.getByLabelText("Code")).toBeInTheDocument();
  });

  it("says when the ticket is spent, and when there is none", async () => {
    fetchMock.mockResolvedValue(json({ error: { code: "unauthorized", message: "This sign-in has expired. Start again.", details: [] } }, 401));
    renderAt(`/sso#ticket=${TICKET}`);
    expect(await screen.findByText("This sign-in has expired. Start again.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to sign in" })).toHaveAttribute("href", "/login");
    fetchMock.mockClear();
    renderAt("/sso");
    expect(screen.getByText(/Start again from the sign-in page/)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe("the organisation's single sign-on settings", () => {
  let fetchMock: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith("/users/roles")) return Promise.resolve(json([role("owner", "Owner", false), role("engineer", "Design engineer"), role("viewer", "Viewer")]));
      if (url.endsWith("/organization/sso/test")) return Promise.resolve(json({ issuer: SAVED.issuer, authorization_endpoint: `${SAVED.issuer}/authorize`,
        token_endpoint: `${SAVED.issuer}/token`, jwks_uri: `${SAVED.issuer}/jwks`, signing_keys: 2, pkce: true }));
      if (init?.method === "PUT") return Promise.resolve(json({ ...SAVED, ...JSON.parse(init.body as string), client_secret_set: true, updated_at: "2026-12-24T11:00:00Z" }));
      return Promise.resolve(json(SAVED));
    });
    vi.stubGlobal("fetch", fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());

  const card = () => render(<QueryClientProvider client={new QueryClient()}><SingleSignOnCard /></QueryClientProvider>);
  const sent = () => {
    const put = fetchMock.mock.calls.find(([, init]) => (init as RequestInit | undefined)?.method === "PUT");
    return JSON.parse((put![1] as RequestInit).body as string);
  };

  it("shows what is saved but never the secret, tests the provider and saves", async () => {
    card();
    expect(await screen.findByText(SAVED.redirect_uri)).toBeInTheDocument();
    expect(screen.getByLabelText(/^Issuer/)).toHaveValue(SAVED.issuer);
    expect(screen.getByLabelText("Client secret")).toHaveValue("");
    expect(screen.getByText("Saved, and never shown again. Type a new one to replace it.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Test the provider" }));
    expect(await screen.findByText(/The provider answers: 2 signing keys/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("switch", { name: "Make accounts at sign-in" }));
    fireEvent.mouseDown(screen.getByRole("combobox", { name: "Their role" }));
    expect(screen.queryByRole("option", { name: "Owner" })).toBeNull();
    fireEvent.click(screen.getByRole("option", { name: "Design engineer" }));
    fireEvent.change(screen.getByLabelText(/Email domains/), { target: { value: "sahyadri.example, design.sahyadri.example" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(fetchMock.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === "PUT")).toBe(true));
    expect(sent()).toEqual({ enabled: true, provider_name: "Sahyadri directory", issuer: SAVED.issuer, client_id: "civillabpro",
      domains: ["sahyadri.example", "design.sahyadri.example"], create_accounts: true, default_role: "engineer" });
  });

  it("removes the saved secret only when asked", async () => {
    card();
    fireEvent.click(await screen.findByRole("checkbox", { name: "Remove the saved secret" }));
    expect(screen.getByLabelText("Client secret")).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(sent().client_secret).toBe(""));
  });
});
