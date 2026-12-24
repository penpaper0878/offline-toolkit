import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { Navigate, Link as RouterLink, useLocation, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import { useAuthOptions } from "../api/hooks";
import type { TokenPair, TwoFactorChallenge, TwoFactorSetUpChallenge } from "../api/types";
import { AuthLayout } from "../components/AuthLayout";
import { TwoFactorSetUpStep } from "../components/TwoFactorSetUpStep";
import { TwoFactorStep } from "../components/TwoFactorStep";
import { ORG_KINDS } from "../lib/organisation";
import { browser, ssoFailure } from "../lib/sso";
import { isChallenge, isSetUpChallenge, type SignInAnswer } from "../lib/twofactor";
import { useAuth } from "../stores/auth";

interface Form { email: string; password: string; full_name: string; organization_name: string; organization_kind: string }


export function LoginPage() {
  const location = useLocation();
  const navigate = useNavigate();
  // Single sign-on that did not complete comes back here with its reason in the fragment (IDN-013): said once, then dropped.
  const [returned] = useState(() => ssoFailure(location.hash));
  const [mode, setMode] = useState<"login" | "register" | "sso">(returned ? "sso" : "login");
  const [failure, setFailure] = useState(returned ?? "");
  const [leaving, setLeaving] = useState("");
  const [challenge, setChallenge] = useState<TwoFactorChallenge | null>(null); // the password was right; a code is asked for (IDN-015)
  const [setUp, setSetUp] = useState<{ challenge: TwoFactorSetUpChallenge; email: string } | null>(null); // the organisation requires two factors (IDN-018)
  const { accessToken, setTokens } = useAuth();
  const options = useAuthOptions();
  useEffect(() => { if (location.hash) navigate(location.pathname, { replace: true, state: location.state }); }, [location.hash, location.pathname, location.state, navigate]);
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Form>({ defaultValues: { organization_kind: "consultant" } });

  if (accessToken) return <Navigate to={(location.state as { from?: string } | null)?.from ?? "/"} replace />;
  const signedIn = (tokens: TokenPair) => {
    setTokens(tokens);
    navigate((location.state as { from?: string } | null)?.from ?? "/", { replace: true });
  };
  if (challenge) {
    return (
      <AuthLayout>
        <TwoFactorStep challenge={challenge} onSignedIn={signedIn} onRestart={(message) => { setChallenge(null); setFailure(message ?? ""); }} />
      </AuthLayout>
    );
  }
  if (setUp) {
    return (
      <AuthLayout>
        <TwoFactorSetUpStep challenge={setUp.challenge} email={setUp.email} onSignedIn={signedIn}
          onRestart={(message) => { setSetUp(null); setFailure(message ?? ""); }} />
      </AuthLayout>
    );
  }

  const submit = handleSubmit(async (f) => {
    setFailure("");
    if (mode === "sso") {
      try {
        const out = await api<{ url: string; provider_name: string }>("/auth/sso/start", { method: "POST", body: { email: f.email.trim() }, auth: false });
        setLeaving(out.provider_name);
        browser.assign(out.url);
      } catch (e) {
        setFailure((e as ApiError).message);
      }
      return;
    }
    try {
      const out = mode === "login"
        ? await api<SignInAnswer>("/auth/login", { method: "POST", form: { username: f.email, password: f.password }, auth: false })
        : await api<TokenPair>("/auth/register", { method: "POST", body: f, auth: false });
      if (isChallenge(out)) { setChallenge(out); return; }
      if (isSetUpChallenge(out)) { setSetUp({ challenge: out, email: f.email.trim().toLowerCase() }); return; }
      signedIn(out);
    } catch (e) {
      const err = e as ApiError;
      for (const d of err.details ?? []) if (d.field) setError(d.field as keyof Form, { message: d.message });
      setFailure(err.message);
    }
  });

  return (
    <AuthLayout>
      <form onSubmit={submit} className="flex flex-col gap-3.5" noValidate>
        <h2 className="text-xl font-semibold m-0">{mode === "register" ? "Create your organisation" : mode === "sso" ? "Single sign-on" : "Sign in"}</h2>
        <p className="m-0 -mt-2 text-[var(--clp-ink-2)]">{mode === "register" ? "You become its owner and can add your team afterwards."
          : mode === "sso" ? "Your work email; you sign in at your organisation's provider and come back here." : "Use your work email."}</p>
        {failure && <Alert severity="error">{failure}</Alert>}
        {leaving && <Alert severity="info">Taking you to {leaving}</Alert>}
        {mode === "register" && (
          <>
            <TextField label="Organisation" autoFocus {...register("organization_name", { required: "Enter the organisation name.", minLength: { value: 2, message: "Enter the organisation name." } })} error={!!errors.organization_name} helperText={errors.organization_name?.message} />
            <TextField label="Type of organisation" select defaultValue="consultant" {...register("organization_kind")}>
              {ORG_KINDS.map(([v, l]) => <MenuItem key={v} value={v}>{l}</MenuItem>)}
            </TextField>
            <TextField label="Your name" autoComplete="name" {...register("full_name", { required: "Enter your name.", minLength: { value: 2, message: "Enter your name." } })} error={!!errors.full_name} helperText={errors.full_name?.message} />
          </>
        )}
        <TextField label="Email" type="email" autoComplete="email" autoFocus={mode === "login"} {...register("email", { required: "Enter your email.", pattern: { value: /^\S+@\S+\.\S+$/, message: "Enter a valid email address." } })} error={!!errors.email} helperText={errors.email?.message} />
        {mode !== "sso" && (
          <TextField label="Password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"}
            {...register("password", { required: "Enter your password.", ...(mode === "register" ? { minLength: { value: 10, message: "At least 10 characters, with a letter and a digit." } } : {}) })}
            error={!!errors.password} helperText={errors.password?.message ?? (mode === "register" ? "At least 10 characters, with a letter and a digit." : undefined)} />
        )}
        {mode === "login" && <RouterLink to="/forgot-password" className="-mt-1.5 self-end text-[13px] text-[var(--clp-accent)]">Forgot your password?</RouterLink>}
        <Button type="submit" variant="contained" size="large" disabled={isSubmitting || !!leaving}>
          {mode === "login" ? "Sign in" : mode === "sso" ? "Continue" : "Create organisation"}
        </Button>
        {/* Offered when some organisation here signs in through its provider (IDN-013). */}
        {mode !== "register" && (mode === "sso" || options.data?.single_sign_on) && (
          <Button variant="outlined" onClick={() => { setMode(mode === "sso" ? "login" : "sso"); setFailure(""); }}>
            {mode === "sso" ? "Sign in with a password" : "Sign in with single sign-on"}
          </Button>
        )}
        {/* Signing up is offered unless the server turned it off; while the options load it is offered as before. */}
        {mode !== "sso" && (mode === "register" || options.data?.self_registration !== false) && (
          <Button variant="text" onClick={() => { setMode(mode === "login" ? "register" : "login"); setFailure(""); }}>
            {mode === "login" ? "New here? Create an organisation" : "Already registered? Sign in"}
          </Button>
        )}
      </form>
    </AuthLayout>
  );
}
