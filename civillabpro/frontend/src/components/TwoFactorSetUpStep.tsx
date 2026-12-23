import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import TextField from "@mui/material/TextField";
import { useEffect, useState } from "react";
import { api, type ApiError } from "../api/client";
import type { SetUpSignIn, TokenPair, TwoFactorSetup, TwoFactorSetUpChallenge } from "../api/types";
import { codeProblem } from "../lib/twofactor";
import { CodesView, KeyView } from "./TwoFactorKey";

/** Setting up two-factor sign-in at sign-in, as the organisation requires (IDN-018): the key for the app, a code from it, then the
 *  recovery codes, shown once, before the person goes in. A challenge that has run out sends them back to the password. */
export function TwoFactorSetUpStep({ challenge, email, organisation, intro, onSignedIn, onRestart }: {
  challenge: TwoFactorSetUpChallenge; email: string; organisation?: string; intro?: string;
  onSignedIn: (t: TokenPair) => void; onRestart: (message?: string) => void;
}) {
  const [setup, setSetup] = useState<TwoFactorSetup | null>(null);
  const [done, setDone] = useState<SetUpSignIn | null>(null);
  const [code, setCode] = useState("");
  const [problem, setProblem] = useState("");
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const expired = (err: ApiError) => { if (err.code === "sign_in_expired") { onRestart(err.message); return true; } return false; };

  useEffect(() => {
    let live = true;
    api<TwoFactorSetup>("/auth/login/two-factor/setup", { method: "POST", body: { challenge: challenge.challenge }, auth: false })
      .then((s) => { if (live) setSetup(s); })
      .catch((e: ApiError) => { if (live && !expired(e)) setFailure(e.message); });
    return () => { live = false; };
    // the key is asked for once per challenge
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [challenge.challenge]);

  const submit = async (ev: React.FormEvent) => {
    ev.preventDefault();
    const p = codeProblem(code, false);
    setProblem(p ?? "");
    setFailure("");
    if (p) return;
    setBusy(true);
    try {
      setDone(await api<SetUpSignIn>("/auth/login/two-factor/enable", { method: "POST", body: { challenge: challenge.challenge, code }, auth: false }));
    } catch (e) {
      const err = e as ApiError;
      if (expired(err)) return;
      setProblem(err.details?.find((d) => d.field === "code")?.message ?? "");
      if (!err.details?.length) setFailure(err.message);
      setCode("");
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    const { codes, ...tokens } = done;
    return (
      <div className="flex flex-col gap-3.5">
        <h2 className="text-xl font-semibold m-0">Two-factor sign-in is on</h2>
        <p className="m-0 -mt-2 text-[var(--clp-ink-2)]">From now on, signing in asks for your password and a code from the app.</p>
        <CodesView codes={codes} email={email} organisation={organisation ?? ""} />
        <Button variant="contained" size="large" onClick={() => onSignedIn(tokens)}>I have kept them: continue</Button>
      </div>
    );
  }
  return (
    <form onSubmit={submit} className="flex flex-col gap-3.5" noValidate>
      <h2 className="text-xl font-semibold m-0">Set up two-factor sign-in</h2>
      <p className="m-0 -mt-2 text-[var(--clp-ink-2)]">
        {intro ?? "Your organisation asks everyone to sign in with a code from an authenticator app as well as the password. Set it up now to go in."}
      </p>
      {failure && <Alert severity="error">{failure}</Alert>}
      {setup ? <KeyView setup={setup} /> : !failure && <p className="m-0 text-[var(--clp-ink-3)]">Making your key</p>}
      <TextField label="Code from the app" autoComplete="one-time-code" value={code} onChange={(ev) => setCode(ev.target.value)} disabled={!setup}
        error={!!problem} helperText={problem || "Six digits. If it is refused, check that the phone sets its clock automatically."}
        slotProps={{ htmlInput: { inputMode: "numeric", maxLength: 7, className: "!font-mono !tracking-wider" } }} />
      <Button type="submit" variant="contained" size="large" disabled={busy || !setup}>Turn on and sign in</Button>
      <Button variant="text" onClick={() => onRestart()}>Start again with your email and password</Button>
    </form>
  );
}
