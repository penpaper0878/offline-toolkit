import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import CircularProgress from "@mui/material/CircularProgress";
import { useEffect, useRef, useState } from "react";
import { Link as RouterLink, useLocation, useNavigate } from "react-router-dom";
import { api, type ApiError } from "../api/client";
import type { TokenPair, TwoFactorChallenge, TwoFactorSetUpChallenge } from "../api/types";
import { AuthLayout } from "../components/AuthLayout";
import { TwoFactorSetUpStep } from "../components/TwoFactorSetUpStep";
import { TwoFactorStep } from "../components/TwoFactorStep";
import { ssoTicket } from "../lib/sso";
import { isChallenge, isSetUpChallenge, type SignInAnswer } from "../lib/twofactor";
import { useAuth } from "../stores/auth";

/** Where single sign-on lands (IDN-013): the server's callback sends the browser here with a one-time ticket, which is exchanged for
 *  the session, or for the code step where the account (or the organisation's rule) asks for two factors. */
export function SsoPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { clear, setTokens } = useAuth();
  // Read the ticket once, then drop it from the address bar so it stays out of the history.
  const [ticket] = useState(() => ssoTicket(location.hash));
  useEffect(() => { if (location.hash) navigate(location.pathname, { replace: true }); }, [location.hash, location.pathname, navigate]);
  const [failure, setFailure] = useState(ticket ? "" : "This page is reached from your organisation's sign-in. Start again from the sign-in page.");
  const [challenge, setChallenge] = useState<TwoFactorChallenge | null>(null);
  const [setUp, setSetUp] = useState<TwoFactorSetUpChallenge | null>(null);
  const sent = useRef(false); // the ticket is good once: never sent twice, a remount included
  const signedIn = (tokens: TokenPair) => {
    clear(); // whoever was signed in on this browser is signed out, and what they had loaded is dropped
    setTokens(tokens);
    navigate("/", { replace: true });
  };
  useEffect(() => {
    if (!ticket || sent.current) return;
    sent.current = true;
    api<SignInAnswer>("/auth/sso/finish", { method: "POST", body: { ticket }, auth: false })
      .then((out) => { if (isChallenge(out)) setChallenge(out); else if (isSetUpChallenge(out)) setSetUp(out); else signedIn(out); })
      .catch((e: ApiError) => setFailure(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ticket]); // once, for the ticket read at the start

  const restart = () => navigate("/login", { replace: true });
  if (challenge) {
    return (
      <AuthLayout>
        <TwoFactorStep challenge={challenge} intro="Your organisation's sign-in knows you. Your account also asks for the code your authenticator app shows for CivilLabPro."
          onSignedIn={signedIn} onRestart={restart} />
      </AuthLayout>
    );
  }
  if (setUp) {
    return (
      <AuthLayout>
        <TwoFactorSetUpStep challenge={setUp} email=""
          intro="Your organisation's sign-in knows you. Your organisation also asks everyone to sign in with a code from an authenticator app: set it up now to go in."
          onSignedIn={signedIn} onRestart={restart} />
      </AuthLayout>
    );
  }
  return (
    <AuthLayout>
      <div className="flex flex-col gap-3.5">
        <h2 className="text-xl font-semibold m-0">Single sign-on</h2>
        {failure ? (
          <>
            <Alert severity="error">{failure}</Alert>
            <Button component={RouterLink} to="/login" variant="contained">Go to sign in</Button>
          </>
        ) : <div className="flex items-center gap-2 text-[var(--clp-ink-2)]"><CircularProgress size={16} />Signing you in</div>}
      </div>
    </AuthLayout>
  );
}
