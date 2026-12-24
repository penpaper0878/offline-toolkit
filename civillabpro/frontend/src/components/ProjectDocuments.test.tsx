import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";
import type { DocumentListing, DocumentRevision, Me, RegisterDocument, Transmittal, TransmittalSummary } from "../api/types";
import { freeFiles, notListed, recipient, sentText, sourceText, statusRefusal, today } from "../lib/documents";
import { TransmittalPage } from "../pages/TransmittalPage";
import { useAuth } from "../stores/auth";
import { blankRevision, revisionInput } from "./DocumentDialogs";
import { ProjectDocuments } from "./ProjectDocuments";

const file = (id: string, name: string) => ({ id, name, media_type: "application/pdf", size: 2048, sha256: "0".repeat(64) });
const rev = (id: string, code: string, current: boolean, more: Partial<DocumentRevision> = {}): DocumentRevision => ({
  id, document_id: "d1", seq: Number(code.slice(1)), code, status: "for_approval", revised_on: "2026-12-20", note: "", file: file(`f-${id}`, `${code}.pdf`),
  source: { kind: "file" }, created_by_name: "Asha Kulkarni", created_at: "2026-12-20T10:00:00Z", current, sent: [], ...more,
});
const doc = (id: string, number: string, title: string, revisions: DocumentRevision[]): RegisterDocument => ({
  id, project_id: "p1", number, title, kind: "drawing", created_by_name: "Asha Kulkarni", created_at: "2026-12-20T10:00:00Z", updated_at: "2026-12-20T10:00:00Z",
  current: revisions[0], revisions, next_code: "R2", sent: revisions.some((r) => r.sent.length > 0),
});
const SENT = [{ transmittal_id: "t1", reference: "SC-14-TR-001", issued_at: "2026-12-21T10:00:00Z", to: "A. Rao" }];
const GA = doc("d1", "SC-14-DWG-001", "General arrangement", [rev("r1", "R1", true, { status: "for_construction", sent: SENT }), rev("r0", "R0", false)]);
const FDN = doc("d2", "SC-14-DWG-002", "Foundation plan", [rev("r2", "R0", true)]);
const LISTING: DocumentListing = { items: [GA, FDN], suggested: { drawing: "SC-14-DWG-003", calculation: "SC-14-CAL-001", report: "SC-14-RPT-001",
  specification: "SC-14-SPC-001", schedule: "SC-14-SCH-001", other: "SC-14-DOC-001" } };
const SUMMARY: TransmittalSummary[] = [
  { id: "t2", number: 2, reference: "SC-14-TR-002", to: "", purpose: "for_comments", status: "draft", documents: 0, issued_at: null, received_on: null, updated_at: "2026-12-22T10:00:00Z" },
  { id: "t1", number: 1, reference: "SC-14-TR-001", to: "A. Rao, Municipal Corporation", purpose: "for_construction", status: "issued", documents: 1,
    issued_at: "2026-12-21T10:00:00Z", received_on: "2026-12-22", updated_at: "2026-12-22T10:00:00Z" },
];

function signIn(permissions: string[]) {
  useAuth.setState({ me: { permissions } as unknown as Me });
}

function client(): QueryClient {
  return new QueryClient({ defaultOptions: { queries: { staleTime: Infinity, retry: false } } });
}

afterEach(() => useAuth.setState({ me: null }));

describe("the register's small judgments", () => {
  it("says where a revision went and where it came from", () => {
    expect(sentText(SENT)).toBe("SC-14-TR-001");
    expect(sentText([...SENT, { ...SENT[0], reference: "SC-14-TR-004" }])).toBe("SC-14-TR-001, SC-14-TR-004");
    expect(sentText([])).toBe("Not sent");
    expect(sourceText({ kind: "file" })).toBe("A project file");
    expect(sourceText({ kind: "design", design_id: "x", label: "RCC beam B1", revision: 2, review_status: "approved", approved_by_name: "R" }))
      .toBe("RCC beam B1, R2, approved");
    expect(recipient({ to_name: " A. Rao ", to_organisation: "" })).toBe("A. Rao");
    expect(recipient({ to_name: "A. Rao", to_organisation: "Municipal Corporation" })).toBe("A. Rao, Municipal Corporation");
  });

  it("offers only files no revision keeps, and documents a draft does not list", () => {
    expect(freeFiles([{ id: "f-r1" }, { id: "f-x" }, { id: "f-r0" }], LISTING.items)).toEqual([{ id: "f-x" }]);
    expect(notListed(LISTING.items, { items: [{ document_id: "d1" } as Transmittal["items"][number]] }).map((d) => d.number)).toEqual(["SC-14-DWG-002"]);
  });

  it("keeps a calculation not approved from being released", () => {
    expect(statusRefusal("for_construction", false)).toMatch(/not yet approved/);
    expect(statusRefusal("as_built", false)).toMatch(/as built/);
    expect(statusRefusal("for_approval", false)).toBeNull();
    expect(statusRefusal("for_construction", true)).toBeNull();
    expect(statusRefusal("for_construction", null)).toBeNull();  // not a design's calculation
  });

  it("sends a revision as the server reads it", () => {
    const d = { ...blankRevision(), date: "2026-12-20", note: "Grid C moved" };
    expect(revisionInput({ ...d, fileId: "f9" })).toEqual({ status: "for_approval", revised_on: "2026-12-20", note: "Grid C moved", file_id: "f9" });
    expect(revisionInput({ ...d, source: "design", designId: "b1", code: " p1 " })).toEqual({ status: "for_approval", revised_on: "2026-12-20", note: "Grid C moved",
      code: "p1", design_id: "b1" });
    expect(revisionInput({ ...d, source: "upload" }, "f10").file_id).toBe("f10");
    expect(today(new Date(2026, 11, 24, 23, 30))).toBe("2026-12-24");
  });
});

function project(permissions: string[]) {
  signIn(permissions);
  const qc = client();
  qc.setQueryData(["documents", "p1"], LISTING);
  qc.setQueryData(["transmittals", "p1"], SUMMARY);
  render(<QueryClientProvider client={qc}><MemoryRouter><ProjectDocuments projectId="p1" projectCode="SC-14" /></MemoryRouter></QueryClientProvider>);
}

describe("the project's register and transmittals", () => {
  it("lists each document at its current revision, and each transmittal", () => {
    project(["project:read", "document:write"]);
    const reg = within(screen.getByRole("table", { name: "Document register" })).getAllByRole("row").slice(1);
    expect(reg.map((r) => r.textContent)).toEqual([
      "SC-14-DWG-001General arrangementDrawingR1Good for construction20 Dec 2026SC-14-TR-001",
      "SC-14-DWG-002Foundation planDrawingR0For approval20 Dec 2026Not sent",
    ]);
    const trs = within(screen.getByRole("table", { name: "Transmittals" })).getAllByRole("row").slice(1);
    expect(trs.map((r) => r.textContent)).toEqual([
      "SC-14-TR-002Not yet saidFor comments0Draft-",
      "SC-14-TR-001A. Rao, Municipal CorporationFor construction1Issued 21 Dec 202622 Dec 2026",
    ]);
    expect(screen.getByRole("button", { name: "Register document" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "New transmittal" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Register" })).toBeInTheDocument();
  });

  it("lets a reader read and print, not register or send", () => {
    project(["project:read"]);
    expect(screen.queryByRole("button", { name: "Register document" })).toBeNull();
    expect(screen.queryByRole("button", { name: "New transmittal" })).toBeNull();
    expect(screen.getByRole("button", { name: "Excel" })).toBeInTheDocument();
  });
});

const DRAFT: Transmittal = {
  id: "t2", project_id: "p1", number: 2, reference: "SC-14-TR-002", to_name: "", to_organisation: "Municipal Corporation", address: "", purpose: "for_construction",
  remarks: "", status: "draft", problems: ["SC-14-DWG-002 R0 is for approval; a transmittal for construction sends only revisions issued good for construction."],
  items: [{ document_id: "d2", number: "SC-14-DWG-002", title: "Foundation plan", kind: "drawing", copies: 2, revision_id: "r2", code: "R0", status: "for_approval",
    revised_on: "2026-12-20", file: file("f-r2", "R0.pdf") }],
  prepared_by_name: "Asha Kulkarni", issued_by_name: "", issued_at: null, received_by: "", received_on: null, receipt_recorded_by_name: "",
  created_at: "2026-12-22T10:00:00Z", updated_at: "2026-12-22T10:00:00Z",
};

function page(t: Transmittal, permissions: string[]) {
  signIn(permissions);
  const qc = client();
  qc.setQueryData(["transmittal", t.id], t);
  qc.setQueryData(["documents", "p1"], LISTING);
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/transmittals/${t.id}`]}><Routes><Route path="/transmittals/:transmittalId" element={<TransmittalPage />} /></Routes></MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("a transmittal", () => {
  it("shows a draft's problems and holds its issue back until they are settled", () => {
    page(DRAFT, ["project:read", "document:write", "document:issue"]);
    expect(screen.getByText("Before it is issued")).toBeInTheDocument();
    expect(screen.getByText(DRAFT.problems[0])).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Issue" })).toBeDisabled();
    expect(screen.getByRole("spinbutton", { name: "Printed copies of SC-14-DWG-002" })).toHaveValue(2);
    expect(screen.getByRole("button", { name: "Remove SC-14-DWG-002" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Organisation" })).toHaveValue("Municipal Corporation");
  });

  it("keeps an issued one as it went out, with its receipt", () => {
    const issued: Transmittal = { ...DRAFT, status: "issued", problems: [], purpose: "for_approval", issued_by_name: "Ravi Checker", issued_at: "2026-12-23T10:00:00Z",
      received_by: "S. Patel", received_on: "2026-12-24", receipt_recorded_by_name: "Ravi Checker" };
    page(issued, ["project:read", "document:write", "document:issue"]);
    expect(screen.getByText(/Issued for approval on 23 Dec 2026 by Ravi Checker/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Issue" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Remove / })).toBeNull();
    expect(screen.queryByRole("textbox", { name: "Organisation" })).toBeNull();
    const row = within(screen.getByRole("table", { name: "Documents sent" })).getAllByRole("row")[1];
    expect(row.textContent).toBe("1SC-14-DWG-002Foundation planR0For approval20 Dec 2026R0.pdf 2 KB2");
    expect(screen.getByText(/Received by/).textContent).toBe("Received by S. Patel on 24 Dec 2026; recorded by Ravi Checker.");
    expect(screen.getByRole("button", { name: "Correct the receipt" })).toBeInTheDocument();
  });

  it("lets a reader see a draft without changing it", () => {
    page(DRAFT, ["project:read"]);
    expect(screen.queryByRole("button", { name: "Issue" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();
    expect(screen.queryByRole("spinbutton")).toBeNull();
    expect(screen.getByRole("button", { name: "PDF" })).toBeInTheDocument();
  });
});
