import type { TokenPair, TwoFactorChallenge, TwoFactorSetUpChallenge } from "../api/types";

/** What a sign-in answers: the tokens, a challenge for a code (IDN-015), or a challenge to set up two factors (IDN-018). */
export type SignInAnswer = TokenPair | TwoFactorChallenge | TwoFactorSetUpChallenge;

/** The sign-in answered with a challenge for a code (IDN-015), not with tokens. */
export function isChallenge(x: SignInAnswer): x is TwoFactorChallenge {
  return (x as TwoFactorChallenge).two_factor_required === true;
}

/** The sign-in answered with a challenge to set up two factors, as the organisation requires (IDN-018). */
export function isSetUpChallenge(x: SignInAnswer): x is TwoFactorSetUpChallenge {
  return (x as TwoFactorSetUpChallenge).two_factor_setup_required === true;
}

const RECOVERY = /^[abcdefghjkmnpqrstuvwxyz23456789]{10}$/;

/** A code as typed, without the spaces and dashes some apps and the recovery codes show. */
export const cleanCode = (code: string) => code.replace(/[\s-]/g, "");

/** What is wrong with a code before it is sent: six digits from the app, or a recovery code of ten characters. */
export function codeProblem(code: string, recovery = true): string | null {
  const c = cleanCode(code);
  if (!c) return "Enter the code.";
  if (/^\d{6}$/.test(c)) return null;
  if (recovery && RECOVERY.test(c.toLowerCase())) return null;
  return recovery ? "Enter the 6 digits your app shows, or a recovery code." : "Enter the 6 digits your app shows.";
}

/** The key in groups of four, as it is easier to type into an app by hand. */
export const groupSecret = (secret: string) => secret.replace(/(.{4})(?=.)/g, "$1 ");

/** The recovery codes as a text file to keep. */
export function recoveryText(codes: string[], email: string, organisation: string, made: Date): string {
  return [
    `CivilLabPro recovery codes for ${email}${organisation ? ` (${organisation})` : ""}`,
    `Made ${made.toISOString().slice(0, 10)}. Each signs in once in place of a code from the authenticator app.`,
    "Keep them where you keep important papers; new codes end these.",
    "",
    ...codes,
    "",
  ].join("\n");
}
