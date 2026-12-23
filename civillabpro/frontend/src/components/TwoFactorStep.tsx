import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import TextField from "@mui/material/TextField";
import { useState } from "react";
import { api, type ApiError } from "../api/client";
import type { TokenPair, TwoFactorChallenge } from "../api/types";
import { codeProblem } from "../lib/twofactor";

/** The second step of signing in (IDN-015): a code from the authenticator app, or a recovery code. A challenge that has run out
 *  sends the person back to the password with the server's message. */
export function TwoFactorStep({ challenge, intro, onSignedIn, onRestart }: {
  challenge: TwoFactorChallenge; intro?: string; onSignedIn: (t: TokenPair) => void; onRestart: (message?: string) => void;
}) {
  const [code, setCode] = useState("");
  const [problem, setProblem] = useState("");
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (ev: React.FormEvent) => {
    ev.preventDefault();
    const p = codeProblem(code);
    setProblem(p ?? "");
    setFailure("");
    if (p) return;
    setBusy(true);
    try {
      onSignedIn(await api<TokenPair>("/auth/login/two-factor", { method: "POST", body: { challenge: challenge.challenge, code }, auth: false }));
    } catch (e) {
      const err = e as ApiError;
      if (err.code === "sign_in_expired") { onRestart(err.message); return; }
      setFailure(err.message);
      setCode("");
    } finally {
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit} className="flex flex-col gap-3.5" noValidate>
      <h2 className="text-xl font-semibold m-0">Two-factor sign-in</h2>
      <p className="m-0 -mt-2 text-[var(--clp-ink-2)]">{intro ?? "Enter the code your authenticator app shows for CivilLabPro."}</p>
      {failure && <Alert severity="error">{failure}</Alert>}
      <TextField label="Code" autoFocus autoComplete="one-time-code" value={code} onChange={(ev) => setCode(ev.target.value)}
        error={!!problem} helperText={problem || "Six digits from the app, or one of your recovery codes if you do not have the phone."}
        slotProps={{ htmlInput: { spellCheck: false, maxLength: 40, className: "!font-mono !tracking-wider" } }} />
      <Button type="submit" variant="contained" size="large" disabled={busy}>Sign in</Button>
      <Button variant="text" onClick={() => onRestart()}>Start again with your email and password</Button>
    </form>
  );
}
