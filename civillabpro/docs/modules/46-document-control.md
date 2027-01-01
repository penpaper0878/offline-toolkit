# Module note: document control (PLAT-013)

Built 24 December 2026; released in 0.13.0 on 1 January 2027. A design office sends drawings, calculations and reports out of the office many times over a job, each time at a revision, and must be able to say afterwards what went to whom, at which revision, for what, and who signed for it. Until now a project kept its files (PLAT-012) but no numbers, revisions or record of what went out. Now each project keeps a **document register**: its documents under their numbers, each revision kept as a file with its status, and the **transmittals** that sent them, as they went out.

| Item | State |
|---|---|
| PLAT-013 document control register and transmittals | done |

## What it does

* **A Document register card on the project page**: each document at its current revision, with its number, title, kind, revision code, status, date and the transmittals that sent that revision. **Register (PDF)** and **Excel** print it.
  * **Register document** takes a kind (drawing, calculation, report, specification, schedule, other), a number (left blank, the next suggested, `<project code>-DWG-001` and so on), a title and the first revision.
  * **A revision** is one of the project's files not yet in the register, a new file (added to the project's files first, and kept there if the revision is then refused), or **a design's calculation**: its report at the design's current revision, rendered as a PDF and kept as a file of the project, named `<number> <code> <element> <name>.pdf`, so the revision stays as it was however the design is revised. A design is offered with its revision and whether it is approved.
  * Each revision has a code (left blank, the next by the habit of the codes so far: R0, R1; P09, P10; A, B), a status (preliminary, for comments, for approval, for information, for tender, good for construction, as built), a date and what changed.
* **A document's page**: its revisions newest first, the current one marked and the others superseded, each with its file (a download), where it came from, who recorded it and the transmittals that sent it, linked. **Add revision**; **Edit** (number, title, kind); a revision not yet sent can have its status, date and note changed; the latest, if not sent and not the only one, can be deleted. A document none of whose revisions has gone out can be deleted; its files stay with the project.
* **A Transmittals card**: each transmittal with its reference (`<project code>-TR-001`), to whom, its purpose, how many documents, draft or issued and when, and the date it was received.
  * **New transmittal** opens a draft. The draft takes a recipient (name, organisation, address), a purpose (for approval, for comments, for information, for tender, for construction, as built record, as requested) and remarks, and lists documents from the register, each with its number of printed copies (none: electronic only). It lists each document at its current revision, so a revision added before it is issued is the one that goes.
  * What stops it being issued is listed on the draft as it stands: no recipient, no documents, a document twice, a revision whose status does not suit the purpose, a calculation not approved. **Issue** (with `document:issue`) then freezes each document's current revision into it and keeps it as it went out.
  * **PDF**: the transmittal on the organisation's letterhead, with the documents, the electronic copies with their sizes and SHA-256 digests, the remarks and a receipt to sign and return. An issued one prints the same however the register changes later.
  * **Receipt**: who received it and on what date; recorded again to correct it.
* **Who may do what.** Everyone who opens the project reads the register and prints it (`project:read`). Registering, revising, editing and preparing transmittals need `document:write` (engineers, administrators, owners). Issuing a transmittal and recording its receipt need `document:issue` (engineers, reviewers, administrators, owners), so a reviewer can send what an engineer prepared. Another organisation's document, revision or transmittal, or one in a project closed to the reader, is "not found", as for any other record.
* **What went out stays.** A revision that has gone out on an issued transmittal is not changed or deleted; its document is not renumbered or deleted. Its file is not deleted either, nor is any file a revision keeps: the Files card's delete is refused with the document it belongs to. An issued transmittal is not changed or deleted.
* **The project archive** (format 5) carries the register: the documents, their revisions with their files (each file carrying a `ref` the revisions point to) and the transmittals with what they sent, checked on import (a revision whose file is not in the archive, or a transmittal sending a revision that is not, is refused as altered or damaged). Archives of versions 1 to 4 still import, with no register. `?files=false` leaves the register out with the files, since the revisions are files.

The rules are interpretations 242 to 245 in CODE_REGISTER.md: the number, the revision code, the transmittal, and a design's calculation.

## API

| Endpoint | Permission | What |
|---|---|---|
| `GET /projects/{id}/documents` | project:read | the documents in number order, each with its revisions newest first, and the number suggested for each kind |
| `POST /projects/{id}/documents` | document:write | `number?`, `title`, `kind`, `revision` (`code?`, `status`, `revised_on?`, `note`, and `file_id` or `design_id`); 201 |
| `GET /projects/{id}/documents/register.pdf`, `register.xlsx` | project:read | the register printed; the workbook's sheets Register, Revisions (with each file's digest) and Transmittals |
| `GET`, `PATCH`, `DELETE /documents/{id}` | project:read; document:write | one document; `number`, `title`, `kind`; 204 |
| `POST /documents/{id}/revisions` | document:write | a revision, as above; the document returned |
| `PATCH`, `DELETE /document-revisions/{id}` | document:write | `status`, `revised_on`, `note`; the latest revision deleted |
| `GET`, `POST /projects/{id}/transmittals` | project:read; document:write | the transmittals, newest first; a draft (`to_name`, `to_organisation`, `address`, `purpose`, `remarks`, `items` of `document_id` and `copies`) |
| `GET`, `PATCH`, `DELETE /transmittals/{id}` | project:read; document:write | one, with its `problems` while a draft; a draft changed; a draft deleted |
| `POST /transmittals/{id}/issue` | document:issue | 409 with the problems while there are any |
| `POST /transmittals/{id}/receipt` | document:issue | `received_by`, `received_on` |
| `GET /transmittals/{id}/transmittal.pdf` | project:read | the transmittal printed |

The audit trail records `document.registered`, `document.revised`, `document.updated`, `document.revision_updated`, `document.revision_deleted`, `document.deleted`, `transmittal.created`, `transmittal.issued` (with the documents and revisions sent), `transmittal.received` and `transmittal.deleted`, under the project. The recipient's name and address are not written to the audit trail or the logs (D47); the transmittal holds them.

## How it is built

* `app/modules/documents/domain/register.py`, pure: the kinds, statuses and purposes, `clean_number`, `clean_code`, `next_code`, `suggest_number`, `reference`, `natural_key`, and the checks `revision_problems` and `issue_problems`. No arithmetic beyond counting, so there is no hand check, as for the standards library; the unit tests cover each rule.
* `app/modules/documents/models.py` (migration 0014): `documents` (unique number in the project), `document_revisions` (unique code and sequence in the document; the file; the `source`, a file or a design with its revision and approval), `transmittals` (unique number in the project; `sent`, the snapshot taken at issue) and `transmittal_items` (a document, its copies and, once issued, the revision sent). Every foreign key cascades, so deleting a project takes its register (its files with it, by PLAT-012's session events); the services keep what went out.
* `service.py` applies the rules and records the audit. It renders a design's calculation through `structural.reports.report_pdf` (the report the design's page prints, with the title block moved there from the router as `title_block`) and stores it through `files.upload`. It adds a guard to `files.service.DELETION_GUARDS`, so files depends on nothing new.
* `exports.py`: the transmittal and the register as PDF (ReportLab, the calculation sheets' frame and letterhead, with the labels changed: "Transmittal", "Prepared", "Issued") and the register as a workbook (openpyxl, the letterhead at column H).
* `transfer`: `DocumentRecord`, `DocumentRevisionRecord`, `TransmittalRecord`, `TransmittalItemRecord`; `FileRecord.ref`; `FORMAT_VERSION = 5`. The import maps the files, designs, documents and revisions to their new ids, inside the transmittals' snapshots too, and needs `document:write` when the archive carries a register.
* Client: `ProjectDocuments` on the project page; `DocumentDialogs` (register, revise, edit); `DocumentPage` (`/documents/:id`) and `TransmittalPage` (`/transmittals/:id`); `lib/documents.ts` (labels, what may be offered, the status refused for a calculation not approved).

## Tests

* Unit tests `tests/unit/test_document_register.py` (25): numbers and codes cleaned and refused, the next code by each habit (widths kept, Z to AA), numbers suggested past a gap and past other kinds' and other patterns' numbers, natural order, references, the statuses refused for a calculation not approved, and each reason a transmittal is not issued.
* API tests `tests/api/test_documents.py` (9): a document registered from a file and revised, the codes counted on; numbers, codes and files checked (a number twice, ignoring case; a file of another project; a file that is a revision already; a code twice); a design's calculation kept as it was when recorded, a calculation not approved refused for construction; a transmittal prepared, its problems listed, issued and received, with its PDF; what went out kept (no change, renumbering or deletion; its file not deleted; the PDF the same after the register changes); another organisation finds nothing; the register printed and opened as a workbook; a deleted project takes its register (on PostgreSQL too, the cascades meeting from two sides); the register through the archive.
* `tests/api/test_project_access.py` walks the register's routes as a non-member; `test_transfer.py` and `test_files.py` read format 5.
* Client tests `src/components/ProjectDocuments.test.tsx` (9). The walkthrough registers the drawing and the beam's calculation, prepares a transmittal for approval, adds both with printed copies, issues it, downloads its PDF, records the receipt, downloads the register as PDF and workbook, and checks that the archive carries the register and the import says so.

## Limits

* The statuses, purposes and number pattern are fixed lists; an organisation's own (a client's codes, a department's statuses) are not yet configurable.
* A transmittal goes on paper or by hand: there is no e-mail, and no portal for the receiver to acknowledge it. The receipt is entered by the office.
* A design's calculation is kept as the report alone, not with the drawing sheets, BBS or schedules; a drawing exported from a design is registered as a file.
* No comment sheets or reviews of a revision by the client, and no hold or void status; a document is withdrawn by a revision saying so.
* No register across projects, and no distribution matrix (who gets which documents by default).
