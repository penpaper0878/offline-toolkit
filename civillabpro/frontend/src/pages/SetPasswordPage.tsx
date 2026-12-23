import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import CircularProgress from "@mui/material/CircularProgress";
import TextField from "@mui/material/TextField";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { Link as RouterLink, useLocation, useNavigate } from "react-router-dom";
import { api, type ApiError } from "../api/client";
import type { LinkInfo, TokenPair, TwoFactorChallenge, TwoFactorSetUpChallenge } from "../api/types";
import { AuthLayout } from "../components/AuthLayout";
import { TwoFactorSetUpStep } from "../components/TwoFactorSetUpStep";
import { TwoFactorStep } from "../components/TwoFactorStep";
import { linkToken, linkWording, PASSWORD_RULE, passwordProblem } from "../lib/links";
import { isChallenge, isSetUpChallenge, type SignInAnswer } from "../lib/twofactor";
import { useAuth } from "../stores/auth";

interface Form { password: string; repeat: string }

/** Where an invitation or reset link lands (IDN-014): says what the link is for, then sets the password and signs in. */
export function SetPasswordPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { accessToken, clear, setTokens } = useAuth();
  // Read the token once, then drop it from the address bar so it stays out of the history and of anything copied from there.
  const [token] = useState(() => linkToken(location.hash));
  useEffect(() => { if (location.hash) navigate(location.pathname, { replace: true }); }, [location.hash, location.pathname, navigate]);
  const info = useQuery({
    queryKey: ["password-link", token],
    queryFn: () => api<LinkInfo>("/auth/password-reset/check", { method: "POST", body: { token }, auth: false }),
    enabled: !!token, retry: false, staleTime: Infinity,
  });
  const [failure, setFailure] = useState("");
  const [challenge, setChallenge] = useState<TwoFactorChallenge | null>(null); // the password is set; the account asks for a code (IDN-015)
  const [setUp, setSetUp] = useState<TwoFactorSetUpChallenge | null>(null); // the password is set; the organisation requires two factors (IDN-018)
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Form>();
  const signedIn = (tokens: TokenPair) => {
    clear(); // whoever was signed in on this browser is signed out, and what they had loaded is dropped
    setTokens(tokens);
    navigate("/", { replace: true });
  };

  const submit = handleSubmit(async (f) => {
    setFailure("");
    const problem = passwordProblem(f.password, f.repeat);
    if (problem) { setError(problem.field, { message: problem.message }); return; }
    try {
      const out = await api<SignInAnswer>("/auth/password-reset/confirm", { method: "POST", body: { token, password: f.password }, auth: false });
      if (isChallenge(out)) setChallenge(out); else if (isSetUpChallenge(out)) setSetUp(out); else signedIn(out);
    } catch (e) {
      const err = e as ApiError;
      for (const d of err.details ?? []) if (d.field === "password") setError("password", { message: d.message });
      setFailure(err.message);
    }
  });

  const signIn = <Button component={RouterLink} to="/login" variant="text">Go to sign in</Button>;
  if (challenge) {
    return (
      <AuthLayout>
        <TwoFactorStep challenge={challenge} intro="Your new password is set. Your account also asks for the code your authenticator app shows for CivilLabPro."
          onSignedIn={signedIn} onRestart={() => navigate("/login", { replace: true })} />
      </AuthLayout>
    );
  }
  if (setUp) {
    return (
      <AuthLayout>
        <TwoFactorSetUpStep challenge={setUp} email={info.data?.email ?? ""} organisation={info.data?.organization}
          intro={`Your password is set. ${info.data?.organization ?? "Your organisation"} asks everyone to sign in with a code from an authenticator app as well: set it up now to go in.`}
          onSignedIn={signedIn} onRestart={() => navigate("/login", { replace: true })} />
      </AuthLayout>
    );
  }
  if (!token || info.isError) {
    return (
      <AuthLayout>
        <div className="flex flex-col gap-3.5">
          <h2 className="text-xl font-semibold m-0">Set a password</h2>
          <Alert severity="error">
            {token ? (info.error as ApiError).message : "This page needs the link from your invitation or password reset email. Open that link again."}
          </Alert>
          <p className="m-0 text-[var(--clp-ink-2)]">
            An invitation that has run out can be sent again by an administrator of your organisation. A reset link can be asked for
            from the sign-in page.
          </p>
          <Button component={RouterLink} to="/forgot-password" variant="outlined">Ask for a new reset link</Button>
          {signIn}
        </div>
      </AuthLayout>
    );
  }
  if (info.isPending) {
    return <AuthLayout><div className="flex items-center gap-2 text-[var(--clp-ink-2)]"><CircularProgress size={16} />Checking the link</div></AuthLayout>;
  }

  const words = linkWording(info.data);
  return (
    <AuthLayout>
      <form onSubmit={submit} className="flex flex-col gap-3.5" noValidate>
        <h2 className="text-xl font-semibold m-0">{words.title}</h2>
        <p className="m-0 -mt-2 text-[var(--clp-ink-2)]">{words.intro}</p>
        {accessToken && <Alert severity="info">Someone is signed in on this browser. Setting this password signs them out and signs you in.</Alert>}
        {failure && <Alert severity="error">{failure}</Alert>}
        {/* The email, for password managers to file the new password under. */}
        <input type="email" name="email" autoComplete="username" value={info.data.email} readOnly hidden />
        <TextField label="New password" type="password" autoComplete="new-password" autoFocus
          {...register("password", { required: "Enter a password." })} error={!!errors.password} helperText={errors.password?.message ?? PASSWORD_RULE} />
        <TextField label="Repeat the password" type="password" autoComplete="new-password"
          {...register("repeat", { required: "Repeat the password." })} error={!!errors.repeat} helperText={errors.repeat?.message} />
        <Button type="submit" variant="contained" size="large" disabled={isSubmitting}>{words.action}</Button>
        {signIn}
      </form>
    </AuthLayout>
  );
}
