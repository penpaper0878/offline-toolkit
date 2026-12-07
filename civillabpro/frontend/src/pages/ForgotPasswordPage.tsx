import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import CircularProgress from "@mui/material/CircularProgress";
import TextField from "@mui/material/TextField";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Navigate, Link as RouterLink } from "react-router-dom";
import { api, type ApiError } from "../api/client";
import { useAuthOptions } from "../api/hooks";
import { AuthLayout } from "../components/AuthLayout";
import { useAuth } from "../stores/auth";

/** Asks for a link to reset a forgotten password (IDN-014). The answer is the same whether or not the email has an account; where
 * the server has no mail, the page says who can send a link instead. */
export function ForgotPasswordPage() {
  const accessToken = useAuth((s) => s.accessToken);
  const options = useAuthOptions();
  const [done, setDone] = useState("");
  const [failure, setFailure] = useState("");
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<{ email: string }>();

  if (accessToken) return <Navigate to="/" replace />;

  const submit = handleSubmit(async ({ email }) => {
    setFailure("");
    try {
      setDone((await api<{ message: string }>("/auth/password-reset", { method: "POST", body: { email }, auth: false })).message);
    } catch (e) {
      setFailure((e as ApiError).message);
    }
  });

  const back = <Button component={RouterLink} to="/login" variant="text">Back to sign in</Button>;
  let body;
  if (options.isPending) body = <div className="flex items-center gap-2 text-[var(--clp-ink-2)]"><CircularProgress size={16} />Checking what this server offers</div>;
  else if (options.isError) body = <Alert severity="error">{(options.error as ApiError).message}</Alert>;
  else if (!options.data.password_reset_by_mail) {
    body = (
      <Alert severity="info">
        This server does not send email, so a reset link cannot be mailed. Ask an owner or administrator of your organisation: under
        Users and roles they can make a link for you to set a new password.
      </Alert>
    );
  } else if (done) body = <Alert severity="success">{done}</Alert>;
  else {
    body = (
      <form onSubmit={submit} className="flex flex-col gap-3.5" noValidate>
        {failure && <Alert severity="error">{failure}</Alert>}
        <TextField label="Email" type="email" autoComplete="email" autoFocus
          {...register("email", { required: "Enter your email.", pattern: { value: /^\S+@\S+\.\S+$/, message: "Enter a valid email address." } })}
          error={!!errors.email} helperText={errors.email?.message} />
        <Button type="submit" variant="contained" size="large" disabled={isSubmitting}>Email me a link</Button>
      </form>
    );
  }

  return (
    <AuthLayout>
      <div className="flex flex-col gap-3.5">
        <h2 className="text-xl font-semibold m-0">Forgotten password</h2>
        <p className="m-0 -mt-2 text-[var(--clp-ink-2)]">We email a link to the address you sign in with. The link sets a new password.</p>
        {body}
        {back}
      </div>
    </AuthLayout>
  );
}
