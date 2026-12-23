import ContentCopyOutlined from "@mui/icons-material/ContentCopyOutlined";
import DownloadOutlined from "@mui/icons-material/DownloadOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import TextField from "@mui/material/TextField";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type ApiError } from "../api/client";
import type { Me, RecoveryCodes, TwoFactorSetup } from "../api/types";
import { Card, PageHeader } from "../components/Card";
import { fmtDate } from "../lib/format";
import { PASSWORD_RULE, passwordProblem } from "../lib/links";
import { codeProblem, groupSecret, recoveryText } from "../lib/twofactor";
import { useTab } from "../shell/hooks";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";

type Step = "" | "password" | "scan" | "codes" | "renew" | "off";
type Errors = Partial<Record<"password" | "code" | "repeat" | "current", string>>;

function fieldErrors(err: ApiError): Errors {
  const out: Errors = {};
  for (const d of err.details ?? []) if (d.field) out[d.field as keyof Errors] = d.message;
  return out;
}

/** Ten recovery codes, shown once, to download or copy. */
function CodesView({ codes, me }: { codes: string[]; me: Me }) {
  const notify = useUi((s) => s.notify);
  const text = recoveryText(codes, me.email, me.organization.name, new Date());
  const save = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "civillabpro-recovery-codes.txt" });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); notify("Recovery codes copied", "success"); }
    catch { notify("They could not be copied here: select them and press Ctrl C.", "info"); }
  };
  return (
    <div className="flex flex-col gap-3">
      <Alert severity="warning">Keep these codes somewhere safe, away from the phone. Each signs in once if the phone is lost; they are not shown again.</Alert>
      <ol className="m-0 grid grid-cols-2 gap-x-6 gap-y-1 pl-6 font-mono text-[14px]" aria-label="Recovery codes">
        {codes.map((c) => <li key={c}>{c}</li>)}
      </ol>
      <div className="flex gap-2">
        <Button variant="outlined" startIcon={<DownloadOutlined />} onClick={save}>Download</Button>
        <Button variant="outlined" startIcon={<ContentCopyOutlined />} onClick={copy}>Copy</Button>
      </div>
    </div>
  );
}

/** Two-factor sign-in (IDN-015): turned on with the password and a code from the app, its recovery codes renewed, turned off. */
function TwoFactorCard({ me }: { me: Me }) {
  const qc = useQueryClient();
  const notify = useUi((s) => s.notify);
  const [step, setStep] = useState<Step>("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const [setup, setSetup] = useState<TwoFactorSetup | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);
  const on = !!me.two_factor;
  const left = me.recovery_codes_left ?? 0;

  const open = (s: Step) => { setStep(s); setPassword(""); setCode(""); setErrors({}); setFailure(""); setSetup(null); setCodes(null); };
  const close = () => { setStep(""); setPassword(""); setCode(""); setSetup(null); setCodes(null); };
  const run = async (fn: () => Promise<void>) => {
    setBusy(true); setErrors({}); setFailure("");
    try { await fn(); } catch (e) {
      const err = e as ApiError;
      const fields = fieldErrors(err);
      setErrors(fields);
      if (!Object.keys(fields).length) setFailure(err.message);
    } finally { setBusy(false); }
  };
  const refresh = () => qc.invalidateQueries({ queryKey: ["me"] });

  const submit = (ev: React.FormEvent) => {
    ev.preventDefault();
    if (step === "password" || step === "renew" || step === "off") {
      if (!password) { setErrors({ password: "Enter your password." }); return; }
    }
    if (step === "scan" || step === "off") {
      const p = codeProblem(code, step === "off");
      if (p) { setErrors({ code: p }); return; }
    }
    if (step === "password") {
      void run(async () => { setSetup(await api<TwoFactorSetup>("/auth/two-factor/setup", { method: "POST", body: { password } })); setPassword(""); setStep("scan"); });
    } else if (step === "scan") {
      void run(async () => {
        const out = await api<RecoveryCodes>("/auth/two-factor/enable", { method: "POST", body: { code } });
        setCodes(out.codes); setStep("codes"); setSetup(null); void refresh();
        notify("Two-factor sign-in is on", "success");
      });
    } else if (step === "renew") {
      void run(async () => {
        const out = await api<RecoveryCodes>("/auth/two-factor/recovery-codes", { method: "POST", body: { password } });
        setCodes(out.codes); setPassword(""); setStep("codes"); void refresh();
      });
    } else if (step === "off") {
      void run(async () => {
        await api<void>("/auth/two-factor/disable", { method: "POST", body: { password, code } });
        close(); void refresh();
        notify("Two-factor sign-in is off", "success");
      });
    }
  };

  const title = { "": "", password: "Turn on two-factor sign-in", scan: "Turn on two-factor sign-in", codes: "Your recovery codes", renew: "New recovery codes", off: "Turn off two-factor sign-in" }[step];
  const passwordField = (
    <TextField label="Your password" type="password" autoComplete="current-password" autoFocus value={password} onChange={(ev) => setPassword(ev.target.value)}
      error={!!errors.password} helperText={errors.password} />
  );
  return (
    <Card title="Two-factor sign-in">
      <div className="p-4 flex flex-col gap-3 text-[13px]">
        {on ? (
          <>
            <div><b className="text-[var(--clp-ok)]">On</b>{me.two_factor_since ? ` since ${fmtDate(me.two_factor_since)}` : ""}. Signing in asks for your password and a code from your authenticator app.</div>
            <div className={left <= 3 ? "text-[var(--clp-warn)] font-semibold" : "text-[var(--clp-ink-2)]"}>
              {left} recovery code{left === 1 ? "" : "s"} left{left <= 3 ? ": make new ones before they run out." : "."}</div>
            <div className="flex flex-wrap gap-2">
              <Button variant="outlined" onClick={() => open("renew")}>New recovery codes</Button>
              <Button color="error" onClick={() => open("off")}>Turn off</Button>
            </div>
          </>
        ) : (
          <>
            <div><b>Off.</b> Signing in asks only for your password.</div>
            <div className="text-[var(--clp-ink-2)]">With two-factor sign-in, a code from an authenticator app on your phone (Google Authenticator, Microsoft Authenticator,
              FreeOTP or another) is asked for as well, so a password that leaks is not enough to sign in as you.</div>
            <div><Button variant="contained" onClick={() => open("password")}>Turn on</Button></div>
          </>
        )}
      </div>

      <Dialog open={!!step} onClose={() => { if (step !== "codes") close(); }} maxWidth="sm" fullWidth aria-label={title}>
        <form onSubmit={submit} noValidate>
          <DialogTitle>{title}</DialogTitle>
          <DialogContent className="!pt-2 flex flex-col gap-3 text-[13px]">
            {failure && <Alert severity="error">{failure}</Alert>}
            {step === "password" && <><p className="m-0 text-[var(--clp-ink-2)]">Enter your password to begin.</p>{passwordField}</>}
            {step === "scan" && setup && (
              <>
                <ol className="m-0 pl-5 flex flex-col gap-1 text-[var(--clp-ink-2)]">
                  <li>Open an authenticator app on your phone, and add an account in it.</li>
                  <li>Scan this code with it, or type in the key below.</li>
                  <li>Enter the six-digit code the app then shows for CivilLabPro.</li>
                </ol>
                <div className="flex flex-wrap items-center gap-4">
                  <img src={`data:image/svg+xml;utf8,${encodeURIComponent(setup.qr_svg)}`} alt="QR code of the key for the authenticator app" width={200} height={200} className="rounded" />
                  <div className="flex flex-col gap-1">
                    <span className="text-[11.5px] text-[var(--clp-ink-3)]">Key, to type in (time-based)</span>
                    <code className="text-[14px] tracking-wider select-all" aria-label="Key">{groupSecret(setup.secret)}</code>
                  </div>
                </div>
                <TextField label="Code from the app" autoFocus autoComplete="one-time-code" value={code} onChange={(ev) => setCode(ev.target.value)}
                  error={!!errors.code} helperText={errors.code} slotProps={{ htmlInput: { inputMode: "numeric", maxLength: 7, className: "!font-mono !tracking-wider" } }} />
              </>
            )}
            {step === "codes" && codes && <CodesView codes={codes} me={me} />}
            {step === "renew" && <><p className="m-0 text-[var(--clp-ink-2)]">New codes end the ones you have. Enter your password to make them.</p>{passwordField}</>}
            {step === "off" && (
              <>
                <p className="m-0 text-[var(--clp-ink-2)]">Signing in will ask only for your password. Enter it, and a code from the app or a recovery code.</p>
                {passwordField}
                <TextField label="Code" autoComplete="one-time-code" value={code} onChange={(ev) => setCode(ev.target.value)} error={!!errors.code}
                  helperText={errors.code ?? "Six digits from the app, or a recovery code."} slotProps={{ htmlInput: { maxLength: 40, className: "!font-mono" } }} />
              </>
            )}
          </DialogContent>
          <DialogActions className="!px-5 !pb-4">
            {step === "codes" ? <Button variant="contained" onClick={close}>I have kept them</Button> : (
              <>
                <Button onClick={close}>Cancel</Button>
                <Button type="submit" variant="contained" color={step === "off" ? "error" : "primary"} disabled={busy}>
                  {{ password: "Continue", scan: "Turn on", renew: "Make new codes", off: "Turn off", "": "", codes: "" }[step]}</Button>
              </>
            )}
          </DialogActions>
        </form>
      </Dialog>
    </Card>
  );
}

/** A new password; every session of the account then ends, this one included, and it signs in again. */
function PasswordCard() {
  const { session, clear, me } = useAuth();
  const notify = useUi((s) => s.notify);
  const navigate = useNavigate();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (ev: React.FormEvent) => {
    ev.preventDefault();
    setErrors({}); setFailure("");
    if (!current) { setErrors({ current: "Enter your current password." }); return; }
    const p = passwordProblem(next, repeat);
    if (p) { setErrors({ [p.field]: p.message }); return; }
    setBusy(true);
    try {
      await api<void>("/auth/change-password", { method: "POST", body: { current_password: current, new_password: next } });
      if (session) await api("/auth/logout", { method: "POST", auth: false }).catch(() => undefined);
      clear();
      notify("Password changed. Sign in with the new one.", "success");
      navigate("/login");
    } catch (e) {
      const err = e as ApiError;
      const rule = err.details?.find((d) => d.field === "new_password");
      if (rule) setErrors({ password: rule.message }); else setFailure(err.message);
    } finally { setBusy(false); }
  };
  return (
    <Card title="Password">
      <form onSubmit={submit} noValidate className="p-4 flex flex-col gap-3 text-[13px]">
        <p className="m-0 text-[var(--clp-ink-2)]">Changing it signs you out everywhere, here too; sign in again with the new one.</p>
        {failure && <Alert severity="error">{failure}</Alert>}
        <input type="email" name="email" autoComplete="username" value={me?.email ?? ""} readOnly hidden />
        <TextField label="Current password" type="password" autoComplete="current-password" value={current} onChange={(ev) => setCurrent(ev.target.value)}
          error={!!errors.current} helperText={errors.current} />
        <TextField label="New password" type="password" autoComplete="new-password" value={next} onChange={(ev) => setNext(ev.target.value)}
          error={!!errors.password} helperText={errors.password ?? PASSWORD_RULE} />
        <TextField label="Repeat the new password" type="password" autoComplete="new-password" value={repeat} onChange={(ev) => setRepeat(ev.target.value)}
          error={!!errors.repeat} helperText={errors.repeat} />
        <div><Button type="submit" variant="contained" disabled={busy}>Change password</Button></div>
      </form>
    </Card>
  );
}

/** Your account: two-factor sign-in and the password. */
export function AccountPage() {
  useTab("Your account");
  const me = useAuth((s) => s.me);
  if (!me) return <div className="p-6 text-[var(--clp-ink-3)]">Loading</div>;
  return (
    <div className="p-5 max-w-[1100px] mx-auto">
      <PageHeader title="Your account" subtitle={`${me.full_name}, ${me.email}; ${me.role} at ${me.organization.name}.`} />
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 items-start">
        <TwoFactorCard me={me} />
        <PasswordCard />
      </div>
    </div>
  );
}
