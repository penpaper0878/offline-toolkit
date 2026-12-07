import type { LinkInfo, LinkOut } from "../api/types";
import { fmtDateTime } from "./format";

/** The token of an invitation or reset link. It travels in the fragment (`#token=`), which the browser never sends to a server, so
 * it stays out of access logs and of the Referer header. */
export function linkToken(hash: string): string | null {
  const token = new URLSearchParams(hash.replace(/^#/, "")).get("token")?.trim();
  return token ? token : null;
}

/** What to tell the administrator once a link is made: it was mailed, or it is theirs to hand over, and why. */
export function linkOutcome(out: LinkOut, who: string): { severity: "success" | "warning"; text: string } {
  const until = `It works once, until ${fmtDateTime(out.expires_at)}.`;
  if (out.sent) return { severity: "success", text: `An email with the link is on its way to ${who}. ${until}` };
  return { severity: "warning", text: `${out.reason ?? "The email was not sent."} Give ${who} this link yourself, by a channel you trust. ${until}` };
}

/** The set-password page's words for an invitation or a reset. */
export function linkWording(info: LinkInfo): { title: string; intro: string; action: string } {
  return info.purpose === "invitation"
    ? { title: `Join ${info.organization}`, intro: `Welcome, ${info.full_name}. Choose a password for ${info.email} to accept the invitation.`, action: "Join and sign in" }
    : { title: "Set a new password", intro: `Choose a new password for ${info.email} at ${info.organization}. Your other sessions end when you do.`, action: "Set password and sign in" };
}

export const PASSWORD_RULE = "At least 10 characters, with a letter and a digit.";

/** The server's rule (at least 10 characters, a letter and a digit), checked before sending, and the repeat. */
export function passwordProblem(password: string, repeat: string): { field: "password" | "repeat"; message: string } | null {
  if (password.length < 10 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) return { field: "password", message: PASSWORD_RULE };
  if (password !== repeat) return { field: "repeat", message: "The two passwords differ." };
  return null;
}
