import { describe, expect, it } from "vitest";
import type { Standard } from "../api/types";
import { lastChecked, statusCheckReminder, todayIso } from "./statusCheck";

const std = (key: string, checked_on: string | null, check_due: boolean) => ({ key, checked_on, check_due }) as Standard;

describe("the status check's reminder (STD-007)", () => {
  it("names the standards due, with when each was last checked", () => {
    expect(statusCheckReminder([std("IS 456:2000", "2026-11-16", false), std("IS 1786:2008", null, false)])).toBeNull();
    expect(statusCheckReminder([std("IS 456:2000", "2025-11-16", true), std("IS 1786:2008", null, false)])).toBe(
      "One standard's status wants checking again: IS 456:2000 (last checked 16 Nov 2025). "
      + "Confirm each with the Bureau of Indian Standards, or the body that issues it, and record the date on its page.");
    expect(statusCheckReminder([std("IS 456:2000", "2025-11-16", true), std("IS 800:2007", null, true)])).toMatch(
      /^2 standards' statuses want checking again: IS 456:2000 \(last checked 16 Nov 2025\), IS 800:2007 \(no date of check recorded\)\. /);
  });

  it("words the last check, and dates a check by the reader's own calendar day", () => {
    expect(lastChecked({ checked_on: "2025-11-16" })).toBe("last checked 16 Nov 2025");
    expect(lastChecked({ checked_on: null })).toBe("no date of check recorded");
    expect(todayIso(new Date(2027, 0, 5, 23, 59))).toBe("2027-01-05");
  });
});
