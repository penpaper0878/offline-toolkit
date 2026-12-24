/** Document control (PLAT-013): the register's words, as the server names them, and the small judgments the screens make. */
import type { DocumentKind, RegisterDocument, RevisionSource, RevisionStatus, SentOn, Transmittal, TransmittalPurpose } from "../api/types";

export const KINDS: Record<DocumentKind, string> = {
  drawing: "Drawing", calculation: "Calculation", report: "Report", specification: "Specification", schedule: "Schedule", other: "Document",
};

/** What a revision is issued for, in the order a document usually goes through them. */
export const STATUSES: Record<RevisionStatus, string> = {
  preliminary: "Preliminary", for_comments: "For comments", for_approval: "For approval", for_information: "For information",
  for_tender: "For tender", for_construction: "Good for construction", as_built: "As built",
};

export const PURPOSES: Record<TransmittalPurpose, string> = {
  for_approval: "For approval", for_comments: "For comments", for_information: "For information", for_tender: "For tender",
  for_construction: "For construction", as_built: "As built record", as_requested: "As requested",
};

/** Statuses to build from, or that record what was built: a design's calculation in them must be approved. */
export const RELEASED: readonly RevisionStatus[] = ["for_construction", "as_built"];

/** The transmittals a revision went out on, or "Not sent". */
export function sentText(sent: readonly SentOn[]): string {
  return sent.length ? sent.map((s) => s.reference).join(", ") : "Not sent";
}

/** Where a revision came from: a file of the project, or a design's calculation at one of its revisions. */
export function sourceText(source: RevisionSource): string {
  return source.kind === "design" ? `${source.label}, R${source.revision}${source.review_status === "approved" ? ", approved" : ", not approved"}` : "A project file";
}

/** To whom a transmittal goes, on one line. */
export function recipient(t: Pick<Transmittal, "to_name" | "to_organisation">): string {
  return [t.to_name.trim(), t.to_organisation.trim()].filter(Boolean).join(", ");
}

/** The project's files no revision keeps yet: each file is one revision of one document. */
export function freeFiles<F extends { id: string }>(files: readonly F[], documents: readonly RegisterDocument[]): F[] {
  const held = new Set(documents.flatMap((d) => d.revisions.map((r) => r.file.id)));
  return files.filter((f) => !held.has(f.id));
}

/** Why a status cannot be chosen for a design's calculation, or null when it can. */
export function statusRefusal(status: RevisionStatus, designApproved: boolean | null): string | null {
  return designApproved === false && RELEASED.includes(status)
    ? `A calculation not yet approved is not issued ${STATUSES[status].toLowerCase()}: have the design approved first.`
    : null;
}

/** The register's documents a draft transmittal does not list yet. */
export function notListed(documents: readonly RegisterDocument[], t: Pick<Transmittal, "items">): RegisterDocument[] {
  const listed = new Set(t.items.map((i) => i.document_id));
  return documents.filter((d) => !listed.has(d.id));
}

/** Today in the browser's time zone, as the server reads a date (YYYY-MM-DD). */
export function today(now: Date = new Date()): string {
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}
