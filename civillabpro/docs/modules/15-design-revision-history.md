# Module note: design revision history (UI-011)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. Saving changed inputs has always archived the design's state as a revision, but only the API could list the archive. The design workspace now has a **Revisions** panel, a tab beside **Properties**. It shows every revision, reissues any of them, compares any of them with the screen, and can bring an old revision's inputs back.

| Item | State |
|---|---|
| UI-011 revision history panel in the workspace | done |

## The panel

* **The list**, newest first: the revision (the current one marked), its result, its review state, who saved it and when. The revision before the current one opens first, as it holds the last change.
* **A revision opened** shows:
  * who saved it and when;
  * who approved it and when: "not approved", or "the checker was not recorded" (see below);
  * when it was superseded, and the engine version that worked it;
  * three buttons that download its report (PDF), bar schedule (Excel) and drawing (DXF), as worked then. The schedule and drawing are disabled where that revision stopped before detailing.
* **Inputs against those on screen**: the fields that differ, in the property grid's order and words (labels, Yes or No, a table's row count, "edited" where a table's rows changed but not their number). A field is compared where it shows for either set. A field the engine no longer has is left out.
* **Results against those on screen**: the result, checks OK, the highest utilisation and each key result, side by side, the changed ones in bold. Where the engines differ, a line says so: the old result is shown as worked then, not re-run.
* **Load these inputs** (with `design:write`, superseded revisions only): puts the revision's inputs in the editor, with today's defaults for fields added since. Nothing is saved until **Save revision**; **Revert** undoes it. Loading and saving R0's inputs over R3 makes R4, so the record stays complete.

A layout saved before 0.9.0 gains the panel beside the property grid; **Reset layout** gives the default.

## Server

| Endpoint | Returns |
|---|---|
| `GET /designs/{id}/history` | every revision, newest first, the current one first of all: saver, saved at, checker, approved at, superseded at, engine version, status, checks, highest utilisation |
| `GET /designs/{id}/revisions/{rev}` | one revision with its inputs and its result as stored (not re-run) |
| `GET /designs/{id}/revisions/{rev}/report.pdf`, `report.docx` (PLAT-016), `bbs.xlsx`, `drawing.dxf` | that revision's documents. For a superseded revision the title block names its own designer, checker ("not recorded" where it was approved before 0.9.0 without an audit entry) and date. Every PDF and Word page's footer, and the schedule's header, say "R0 superseded by R1 on ..." |

`GET /designs/{id}/revisions` (the archive alone) is unchanged, with the checker added. All read endpoints need `design:read`; another organisation's design is not found.

When a revision was saved is not stored separately: it is when the revision before it was superseded, and revision 0 is the design's creation. Archiving and saving now share one timestamp, so the two agree exactly.

**Migration 0007** adds `approved_by_name` and `approved_at` to `structural_design_revisions`; a revision superseded from now on keeps them. For revisions superseded earlier, it takes the checker from the audit log's `design.approved` entry for that design and revision (the latest, where a revision was approved, revised away and approved again). Where there is no entry the name stays empty, and the panel and report say the checker was not recorded.

**Project archives** are format version 3: a superseded revision carries its checker. Versions 1 and 2 still import.

## Tests

* API:
  * the history after an approval, a revision and a rename;
  * the saved and superseded times agreeing;
  * a revision's inputs and result;
  * a revision not recorded (404);
  * the three documents of R0, with its title block and status line.

  Another organisation gets 404 on every new path. A superseded revision's checker travels in an archive, and a version 2 archive still imports.
* Migration: 0007's backfill against a made-up audit log. A revision approved twice takes the later checker; a revision with no entry, and a draft, stay empty.
* Client (`src/components/Revisions.test.tsx`, 8): the input and result comparisons, loading, the approval wording, the panel's list, default selection, comparison tables, read-only and new-design states.
* Walkthrough: revises beam B1 to R1, opens the panel, finds the depth change against R0, downloads R0's report, loads R0's inputs (the comparison then reads "the same inputs as on screen") and reverts.
