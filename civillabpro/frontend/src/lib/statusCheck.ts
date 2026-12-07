import type { Standard } from "../api/types";
import { fmtDate } from "./format";

/** When a standard's status was last checked, for a reminder that it is due again (STD-007). */
export const lastChecked = (s: Pick<Standard, "checked_on">) => (s.checked_on ? `last checked ${fmtDate(s.checked_on)}` : "no date of check recorded");

/** The register's reminder: the standards whose status the organisation relies on and last checked over a year ago, or never
 * dated; null when none is due. */
export function statusCheckReminder(standards: Standard[]): string | null {
  const due = standards.filter((s) => s.check_due);
  if (due.length === 0) return null;
  const which = due.map((s) => `${s.key} (${lastChecked(s)})`).join(", ");
  return `${due.length === 1 ? "One standard's status wants" : `${due.length} standards' statuses want`} checking again: ${which}. `
    + "Confirm each with the Bureau of Indian Standards, or the body that issues it, and record the date on its page.";
}

/** Today's date as the register records it (the reader's own calendar day). */
export function todayIso(now = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}
