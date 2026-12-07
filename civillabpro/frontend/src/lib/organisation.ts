import type { Organization, OrgKind } from "../api/types";

export const ORG_KINDS: [OrgKind, string][] = [
  ["consultant", "Consultant"], ["contractor", "Contractor"], ["government", "Government department"], ["laboratory", "Laboratory"],
  ["academic", "University or college"],
];

/** The server's limits on the letterhead (`OrganizationUpdate`, `identity/logo.py`). */
export const ADDRESS_LINES = 4;
export const ADDRESS_MAX = 400;
export const CONTACT_MAX = 200;
export const LOGO_MAX_BYTES = 2 * 1024 * 1024;
export const LOGO_TYPES = ["image/png", "image/jpeg"];

export interface OrganisationForm { name: string; kind: OrgKind; address: string; contact: string }

export const organisationForm = (o: Organization): OrganisationForm => ({ name: o.name, kind: o.kind, address: o.address, contact: o.contact });

/** The address as the server keeps it: each line trimmed, blank lines dropped. */
export const tidyAddress = (address: string) => address.split(/\r?\n/).map((l) => l.trim()).filter(Boolean).join("\n");

/** The fields that differ from the organisation as saved, each as the server would keep it; empty when nothing changed. */
export function organisationChanges(o: Organization, f: OrganisationForm): Partial<OrganisationForm> {
  const tidy: OrganisationForm = { name: f.name.trim(), kind: f.kind, address: tidyAddress(f.address), contact: f.contact.trim() };
  return Object.fromEntries(Object.entries(tidy).filter(([k, v]) => v !== o[k as keyof OrganisationForm])) as Partial<OrganisationForm>;
}

/** Why the address cannot be saved, or true. */
export function checkAddress(address: string): string | true {
  const lines = tidyAddress(address).split("\n").filter(Boolean).length;
  if (lines > ADDRESS_LINES) return `Keep the address to ${ADDRESS_LINES} lines; it has ${lines}.`;
  if (tidyAddress(address).length > ADDRESS_MAX) return `Not more than ${ADDRESS_MAX} characters.`;
  return true;
}

/** Why a file cannot be the logo, or null. The server checks it again, and reads the image itself. */
export function logoProblem(file: { type: string; size: number }): string | null {
  if (!LOGO_TYPES.includes(file.type)) return "Choose a PNG or JPEG image.";
  if (file.size > LOGO_MAX_BYTES) return `The image is ${(file.size / 1048576).toFixed(1)} MB; the limit is 2 MB.`;
  return null;
}
