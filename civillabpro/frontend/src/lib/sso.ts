import type { SsoInput, SsoSettings } from "../api/types";

/** Single sign-on (IDN-013): what the server's callback puts in the address, and what to say about it. */

/** Why a sign-in came back to the sign-in page, by the code the server sends (as `domain/sso.py` words it). */
export const SSO_ERRORS: Record<string, string> = {
  cancelled: "The sign-in at the provider was cancelled or refused.",
  expired: "The sign-in took too long or was started in another browser. Start again.",
  provider: "The provider could not be reached, or answered in a way CivilLabPro does not accept. Ask your administrator.",
  token: "The provider's answer did not prove who you are. Ask your administrator.",
  email: "The provider gave no email address at your organisation's domains.",
  unverified: "The provider says your email address is not verified.",
  no_account: "There is no account for you here. Ask your organisation's administrator to invite you.",
  deactivated: "Your account is deactivated.",
  other_identity: "Your account here is linked to another sign-in at the provider. Ask your administrator.",
  off: "Single sign-on is turned off for your organisation. Sign in with your password.",
};

/** Leaving for the provider: through this object, so a test can watch where the page would go. */
export const browser = { assign: (url: string) => window.location.assign(url) };

function fromHash(hash: string, key: string): string | null {
  const value = new URLSearchParams(hash.replace(/^#/, "")).get(key)?.trim();
  return value ? value : null;
}

/** The one-time ticket the callback sends the browser to `/sso` with. */
export const ssoTicket = (hash: string) => fromHash(hash, "ticket");

/** What to tell the person sent back to the sign-in page, or null when nothing went wrong. */
export function ssoFailure(hash: string): string | null {
  const code = fromHash(hash, "sso_error");
  if (!code) return null;
  return SSO_ERRORS[code] ?? "Single sign-on did not complete. Start again, or sign in with your password.";
}

/** Domains as the owner types them, one per line or separated by commas, cleaned as the server cleans them. */
export function parseDomains(text: string): string[] {
  const out: string[] = [];
  for (const raw of text.split(/[\s,;]+/)) {
    const d = raw.trim().toLowerCase().replace(/^@/, "").replace(/\.$/, "");
    if (d && !out.includes(d)) out.push(d);
  }
  return out;
}

/** The owner's settings card as it is being edited: the secret typed (never the saved one), or cleared on purpose. */
export interface SsoDraft {
  enabled: boolean; provider_name: string; issuer: string; client_id: string; secret: string; clearSecret: boolean; domains: string;
  create_accounts: boolean; default_role: string;
}

export const draftOf = (s: SsoSettings): SsoDraft => ({
  enabled: s.enabled, provider_name: s.provider_name, issuer: s.issuer, client_id: s.client_id, secret: "", clearSecret: false,
  domains: s.domains.join("\n"), create_accounts: s.create_accounts, default_role: s.default_role,
});

/** What is sent: the secret only when a new one is typed, or cleared on purpose; left out, the saved one stays. */
export function ssoInput(d: SsoDraft): SsoInput {
  const out: SsoInput = {
    enabled: d.enabled, provider_name: d.provider_name.trim(), issuer: d.issuer.trim(), client_id: d.client_id.trim(), domains: parseDomains(d.domains),
    create_accounts: d.create_accounts, default_role: d.default_role,
  };
  if (d.clearSecret) out.client_secret = "";
  else if (d.secret.trim()) out.client_secret = d.secret.trim();
  return out;
}
