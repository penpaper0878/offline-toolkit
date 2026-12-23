import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { codeProblem, groupSecret, isChallenge, isSetUpChallenge, recoveryText } from "../lib/twofactor";
import { useAuth } from "../stores/auth";
import { LoginPage } from "./LoginPage";
import { SetPasswordPage } from "./SetPasswordPage";

const PAIR = { access_token: "access-asha", refresh_token: null, token_type: "bearer" as const, expires_in: 1800 };
const CHALLENGE = { two_factor_required: true as const, challenge: "challenge-token-0123456789abcdef", expires_in: 300 };
const SET_UP = { two_factor_setup_required: true as const, challenge: "set-up-token-0123456789abcdef", expires_in: 900 };
const KEY = { secret: "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP", uri: "otpauth://totp/CivilLabPro:asha@sahyadri.example?secret=JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP", qr_svg: "<svg/>" };
const CODES = ["aaaaa-bbbbb", "ccccc-ddddd", "eeeee-fffff", "ggggg-hhhhh", "jjjjj-kkkkk", "mmmmm-nnnnn", "ppppp-qqqqq", "rrrrr-sssss", "ttttt-uuuuu", "vvvvv-wwwww"];
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const refused = (code: string, message: string) => json({ error: { code, message, details: [] } }, 401);

describe("two-factor helpers (IDN-015)", () => {
  it("tells a challenge from tokens", () => {
    expect(isChallenge(CHALLENGE)).toBe(true);
    expect(isChallenge(PAIR)).toBe(false);
    expect(isChallenge(SET_UP)).toBe(false);
    expect(isSetUpChallenge(SET_UP)).toBe(true); // the organisation requires two factors (IDN-018)
    expect(isSetUpChallenge(CHALLENGE)).toBe(false);
  });
  it("checks a code before sending: six digits, or a recovery code where one is taken", () => {
    expect(codeProblem("")).toBe("Enter the code.");
    expect(codeProblem("123 456")).toBeNull();
    expect(codeProblem("12345")).toMatch(/6 digits/);
    expect(codeProblem("h9jdb-kch3h")).toBeNull();
    expect(codeProblem("H9JDB KCH3H")).toBeNull();
    expect(codeProblem("h9jdb-kch3h", false)).toBe("Enter the 6 digits your app shows."); // turning it on takes the app's code only
    expect(codeProblem("abcde-fghi0")).not.toBeNull(); // 0 and i are not in the recovery codes' alphabet
  });
  it("groups the key and writes the recovery codes' file", () => {
    expect(groupSecret("JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP")).toBe("JBSW Y3DP EHPK 3PXP JBSW Y3DP EHPK 3PXP");
    const text = recoveryText(["aaaaa-bbbbb", "ccccc-ddddd"], "asha@sahyadri.example", "Sahyadri Consultants", new Date("2026-12-23T10:00:00Z"));
    expect(text.split("\n").slice(0, 2)).toEqual(["CivilLabPro recovery codes for asha@sahyadri.example (Sahyadri Consultants)",
      "Made 2026-12-23. Each signs in once in place of a code from the authenticator app."]);
    expect(text).toContain("\naaaaa-bbbbb\nccccc-ddddd\n");
    expect(recoveryText(["aaaaa-bbbbb"], "asha@sahyadri.example", "", new Date("2026-12-23T10:00:00Z")).split("\n")[0])
      .toBe("CivilLabPro recovery codes for asha@sahyadri.example"); // at sign-in, the organisation's name is not known
  });
});

function renderAt(entry: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[entry]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/set-password" element={<SetPasswordPage />} />
          <Route path="/" element={<p>Dashboard</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("signing in with a second factor (IDN-015)", () => {
  let fetchMock: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    localStorage.clear();
    useAuth.setState({ accessToken: null, session: false, me: null });
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());
  const sent = () => fetchMock.mock.calls.map(([url, init]) => [url, (init as RequestInit).body instanceof URLSearchParams ? "form" : JSON.parse(((init as RequestInit).body as string) ?? "null")]);

  async function password() {
    fireEvent.change(await screen.findByLabelText("Email"), { target: { value: "asha@sahyadri.example" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Structure2026" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Two-factor sign-in")).toBeInTheDocument();
  }

  it("asks for the code after the password, refuses a wrong one and signs in with the right one", async () => {
    const answers = [json({ self_registration: true, password_reset_by_mail: false }), json(CHALLENGE, 202),
      refused("unauthorized", "That code is not right. Enter the code your app shows now, or a recovery code."), json(PAIR)];
    fetchMock.mockImplementation(() => Promise.resolve(answers.shift()));
    renderAt("/login");
    await password();
    expect(useAuth.getState().accessToken).toBeNull(); // the password alone signs nobody in
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Enter the code.")).toBeInTheDocument(); // checked here, not sent
    fireEvent.change(screen.getByLabelText("Code"), { target: { value: "111111" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText(/That code is not right/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Code"), { target: { value: "287 082" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Dashboard")).toBeInTheDocument();
    expect(useAuth.getState()).toMatchObject({ accessToken: "access-asha", session: true });
    expect(sent().slice(1)).toEqual([
      ["/api/v1/auth/login", "form"],
      ["/api/v1/auth/login/two-factor", { challenge: CHALLENGE.challenge, code: "111111" }],
      ["/api/v1/auth/login/two-factor", { challenge: CHALLENGE.challenge, code: "287 082" }],
    ]);
  });

  it("goes back to the password when the challenge has run out", async () => {
    const answers = [json({ self_registration: true, password_reset_by_mail: false }), json(CHALLENGE, 202),
      refused("sign_in_expired", "This sign-in has expired. Enter your email and password again.")];
    fetchMock.mockImplementation(() => Promise.resolve(answers.shift()));
    renderAt("/login");
    await password();
    fireEvent.change(screen.getByLabelText("Code"), { target: { value: "287082" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("This sign-in has expired. Enter your email and password again.")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
  });

  it("asks a reset link's user for the code after the new password is set", async () => {
    const info = { purpose: "reset", email: "asha@sahyadri.example", full_name: "Asha", organization: "Sahyadri Consultants", expires_at: "2026-12-24T10:00:00Z" };
    const answers = [json(info), json(CHALLENGE, 202), json(PAIR)];
    fetchMock.mockImplementation(() => Promise.resolve(answers.shift()));
    renderAt("/set-password#token=Zq7f3kP9xY2mN8vB4cR6tW1aL5sD0hJgEeUiOo-_AB");
    fireEvent.change(await screen.findByLabelText("New password"), { target: { value: "Foundation2027" } });
    fireEvent.change(screen.getByLabelText("Repeat the password"), { target: { value: "Foundation2027" } });
    fireEvent.click(screen.getByRole("button", { name: /new password|Set/i }));
    expect(await screen.findByText(/Your new password is set/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Code"), { target: { value: "h9jdb-kch3h" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Dashboard")).toBeInTheDocument();
    expect(sent()[2]).toEqual(["/api/v1/auth/login/two-factor", { challenge: CHALLENGE.challenge, code: "h9jdb-kch3h" }]);
  });
});

describe("setting up two factors at sign-in, as the organisation requires (IDN-018)", () => {
  let fetchMock: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    localStorage.clear();
    useAuth.setState({ accessToken: null, session: false, me: null });
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());
  const sent = () => fetchMock.mock.calls.map(([url, init]) => [url, (init as RequestInit).body instanceof URLSearchParams ? "form" : JSON.parse(((init as RequestInit).body as string) ?? "null")]);
  const wrongCode = json({ error: { code: "invalid", message: "Check the fields.", details: [{ field: "code", message: "That code is not right. Check that the phone's clock is set automatically, and enter the code shown now." }] } }, 422);

  it("shows the key, refuses a wrong code, then shows the recovery codes before going in", async () => {
    const answers = [json({ self_registration: true, password_reset_by_mail: false }), json(SET_UP, 202), json(KEY), wrongCode, json({ ...PAIR, codes: CODES })];
    fetchMock.mockImplementation(() => Promise.resolve(answers.shift()));
    renderAt("/login");
    fireEvent.change(await screen.findByLabelText("Email"), { target: { value: "Asha@Sahyadri.example" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Structure2026" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Set up two-factor sign-in")).toBeInTheDocument();
    expect(await screen.findByLabelText("Key")).toHaveTextContent("JBSW Y3DP EHPK 3PXP JBSW Y3DP EHPK 3PXP");
    fireEvent.click(screen.getByRole("button", { name: "Turn on and sign in" }));
    expect(await screen.findByText("Enter the code.")).toBeInTheDocument(); // checked here, not sent
    fireEvent.change(screen.getByLabelText("Code from the app"), { target: { value: "h9jdb-kch3h" } });
    fireEvent.click(screen.getByRole("button", { name: "Turn on and sign in" }));
    expect(await screen.findByText("Enter the 6 digits your app shows.")).toBeInTheDocument(); // a recovery code does not turn it on
    fireEvent.change(screen.getByLabelText("Code from the app"), { target: { value: "111111" } });
    fireEvent.click(screen.getByRole("button", { name: "Turn on and sign in" }));
    expect(await screen.findByText(/That code is not right/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Code from the app"), { target: { value: "287082" } });
    fireEvent.click(screen.getByRole("button", { name: "Turn on and sign in" }));
    expect(await screen.findByText("Two-factor sign-in is on")).toBeInTheDocument();
    expect(screen.getByLabelText("Recovery codes").querySelectorAll("li")).toHaveLength(10);
    expect(useAuth.getState().accessToken).toBeNull(); // not in until the codes have been seen
    fireEvent.click(screen.getByRole("button", { name: "I have kept them: continue" }));
    expect(await screen.findByText("Dashboard")).toBeInTheDocument();
    expect(useAuth.getState()).toMatchObject({ accessToken: "access-asha", session: true });
    expect(sent().slice(1)).toEqual([
      ["/api/v1/auth/login", "form"],
      ["/api/v1/auth/login/two-factor/setup", { challenge: SET_UP.challenge }],
      ["/api/v1/auth/login/two-factor/enable", { challenge: SET_UP.challenge, code: "111111" }],
      ["/api/v1/auth/login/two-factor/enable", { challenge: SET_UP.challenge, code: "287082" }],
    ]);
  });

  it("goes back to the password when the set-up has run out", async () => {
    const answers = [json({ self_registration: true, password_reset_by_mail: false }), json(SET_UP, 202),
      refused("sign_in_expired", "This sign-in has expired. Enter your email and password again.")];
    fetchMock.mockImplementation(() => Promise.resolve(answers.shift()));
    renderAt("/login");
    fireEvent.change(await screen.findByLabelText("Email"), { target: { value: "asha@sahyadri.example" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Structure2026" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("This sign-in has expired. Enter your email and password again.")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
  });

  it("asks an invited person to set them up after choosing a password", async () => {
    const info = { purpose: "invitation", email: "new@sahyadri.example", full_name: "New", organization: "Sahyadri Consultants", expires_at: "2026-12-30T10:00:00Z" };
    const answers = [json(info), json(SET_UP, 202), json(KEY), json({ ...PAIR, codes: CODES })];
    fetchMock.mockImplementation(() => Promise.resolve(answers.shift()));
    renderAt("/set-password#token=Zq7f3kP9xY2mN8vB4cR6tW1aL5sD0hJgEeUiOo-_AB");
    fireEvent.change(await screen.findByLabelText("New password"), { target: { value: "Foundation2027" } });
    fireEvent.change(screen.getByLabelText("Repeat the password"), { target: { value: "Foundation2027" } });
    fireEvent.click(screen.getByRole("button", { name: /password|Set|Join/i }));
    expect(await screen.findByText(/Your password is set. Sahyadri Consultants asks everyone/)).toBeInTheDocument();
    fireEvent.change(await screen.findByLabelText("Code from the app"), { target: { value: "287082" } });
    fireEvent.click(screen.getByRole("button", { name: "Turn on and sign in" }));
    fireEvent.click(await screen.findByRole("button", { name: "I have kept them: continue" }));
    expect(await screen.findByText("Dashboard")).toBeInTheDocument();
  });
});
