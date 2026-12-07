import { describe, expect, it } from "vitest";
import type { Organization } from "../api/types";
import { checkAddress, logoProblem, organisationChanges, organisationForm } from "./organisation";
import { addressLine } from "./print";

const ORG: Organization = {
  id: "o1", name: "Sahyadri Consultants", kind: "consultant", address: "Shanti Arcade\nRajkot 360005", contact: "office@sahyadri.example",
  logo_digest: null, created_at: "2026-12-07T10:00:00Z", updated_at: "2026-12-07T10:00:00Z",
};

describe("the organisation's letterhead (PLAT-017)", () => {
  it("sends only what changed, as the server keeps it", () => {
    const f = organisationForm(ORG);
    expect(organisationChanges(ORG, f)).toEqual({});
    // spaces and blank lines the server would drop are not a change
    expect(organisationChanges(ORG, { ...f, name: " Sahyadri Consultants ", address: "  Shanti Arcade \n\nRajkot 360005\n" })).toEqual({});
    expect(organisationChanges(ORG, { ...f, kind: "laboratory", contact: "" })).toEqual({ kind: "laboratory", contact: "" });
    expect(organisationChanges(ORG, { ...f, address: "Shanti Arcade\r\nNear Kalawad Road\r\nRajkot" })).toEqual({ address: "Shanti Arcade\nNear Kalawad Road\nRajkot" });
  });

  it("checks the address and the logo file as the server does", () => {
    expect(checkAddress("1\n2\n\n3\n4")).toBe(true);
    expect(checkAddress("1\n2\n3\n4\n5")).toBe("Keep the address to 4 lines; it has 5.");
    expect(checkAddress("x".repeat(401))).toBe("Not more than 400 characters.");
    expect(logoProblem({ type: "image/png", size: 2 * 1024 * 1024 })).toBeNull();
    expect(logoProblem({ type: "image/jpeg", size: 3 * 1024 * 1024 })).toBe("The image is 3.0 MB; the limit is 2 MB.");
    expect(logoProblem({ type: "image/gif", size: 10 })).toBe("Choose a PNG or JPEG image.");
  });

  it("joins the address and contact on one line, as the reports print it", () => {
    expect(addressLine(ORG.address, ORG.contact)).toBe("Shanti Arcade, Rajkot 360005  |  office@sahyadri.example");
    expect(addressLine("", " ")).toBe("");
    expect(addressLine("Rajkot", "")).toBe("Rajkot");
  });
});
