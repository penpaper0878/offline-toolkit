# Module note: standards library (STD-001 to STD-003)

Built and released in 0.8.0, 6 December 2026; STD-004, STD-006 and STD-007 released in 0.9.0 on 9 December 2026. The organisation's register of the standards it works to, the clauses CivilLabPro's engines cite in each, the organisation's own entries and notes on those clauses, and each user's bookmarks. A reference in any calculation sheet opens the clause it cites, with the designs that cite it.

| Item | State |
|---|---|
| STD-001 register: editions, status, amendments, the built-in register, import and export | done |
| STD-002 clause index: the engines' citations, the organisation's entries, search, references in calculations opening their clause, the designs citing a clause | done |
| STD-003 notes on clauses, signed; bookmarks with a private note | done |
| STD-004 hits from the library in Ctrl K search | done, released in 0.9.0 |
| STD-006 amendments in the register's CSV import and export | done, released in 0.9.0 |
| STD-007 a reminder when a standard's status was last checked over a year ago | done, released in 0.9.0 |

The rules are interpretation 123 in [CODE_REGISTER.md](../CODE_REGISTER.md); the decision is D41 in [PROJECT_MEMORY.md](../PROJECT_MEMORY.md).

**No code text is shipped** (D13). The library holds references, the status of each edition, and what the organisation writes or holds a licence for. Clause titles in the index come from the engines' own step and check titles ("Minimum tension steel"), not from the code.

## The register (STD-001)

**Standards library** in the sidebar (Alt 5, Ctrl K "Go to Standards library") opens the register. It starts empty. **Load the built-in register** (permission `standards:manage`: engineers, administrators, owners) adds the standards CivilLabPro's engines and estimates rest on:

| Standard | Status as loaded | What CivilLabPro takes from it |
|---|---|---|
| IS 456:2000 | current, reaffirmed 2021, amendments 1 to 6 (No. 6 detailed) | the design of every concrete element |
| SP 16:1980 | not checked | doubly reinforced sections; design aids in tests and hand checks |
| SP 24:1983 | not checked | the expressions behind Fig. 4 and Fig. 5 of IS 456 |
| IS 2502:1963 | not checked | bar bending schedules |
| IS 1786:2008 | not checked | bar sizes, unit mass of steel |
| IS 875 (Part 1):1987 | not checked | unit weight of reinforced concrete |
| IS 875 (Part 2):1987 | not checked | the least imposed load on the circular water tank's dome |
| IS 2911 (Part 1/Sec 2):2010 | not checked | the pile cap's spacing of piles, overhang, cover and embedment |
| IS 1893 (Part 1):2016, (Part 3):2014 | not checked | the retaining walls in the earthquake |
| IS 3370 (Part 1):2009, (Part 2):2009, (Part 4):1967 | not checked | the rectangular and circular water tanks |
| CPHEEO Water Supply Manual:1999 | not checked | the water supply engines, from the population forecast to the pumps and the treatment plant |
| IS 1200 (Part 1), (Part 2) | not checked, edition not entered | measurement of earthwork and concrete in estimates |

A standard the register already holds is left as it is, so loading again only adds what is missing. Only IS 456's status was confirmed for the code register, on 16 November 2026, and the built-in register records that date as its **Status checked on** (from 0.9.0). The rest say "not checked" until the organisation confirms them and records the date.

Each edition has its designation and year (the year may be left blank until confirmed), title, kind (code of practice, specification, handbook, method of measurement, other), publisher, committee, status (current, under revision, superseded, withdrawn, not checked), the year reaffirmed, what supersedes it, the date its status was checked, notes, and its amendments (number, date, what it changes, the clauses it touches). An edition marked superseded or withdrawn that the engines still cite raises a warning on the register and on its page: review the designs that rest on it.

**Import** reads a CSV file or the first sheet of an Excel workbook with a header row in the first 15 rows:

```
Standard,Title,Kind,Status,Reaffirmed,Superseded by,Checked on,Notes
IS 456:2000,Plain and reinforced concrete: code of practice,Code of practice,Current,2021,,01-12-2026,
IS 1893 (Part 1):2016,Criteria for earthquake resistant design of structures,Code of practice,Current,,,,
IS 800:1984,General construction in steel,Code of practice,Superseded,,IS 800:2007,,
```

* The standard as cited (`IS 456:2000`), or the designation and year in two columns. Common spellings of the headers are read (Code, IS No., Reference; Edition; Remarks; Publisher, Issued by).
* Kind and status by their label or key, in any case. Dates as 2026-12-01 or 01-12-2026.
* A standard the register holds is updated; an empty cell keeps what is there. Rows that cannot be read are skipped and reported by row number with the reason.
* **CSV** exports the register in the same form, so an export reads back.

**Amendments** (STD-006, 0.9.0) travel in a file of their own, one row per amendment, because a standard has any number of them:

```
Standard,Amendment,Date,Changes,Clauses
IS 456:2000,6,April 2024 (published August 2024),Cement references revised ...,Cl. 5.1; Cl. 17.5; Cl. 17.6
IS 456:2000,7,January 2027,Our note on a later amendment,Cl. 26.5.1.1; Table 19
```

* The same **Import** reads it: a header naming a standard and an amendment marks an amendments file.
* **Columns.** The standard as cited, and the amendment's number, written 6, No. 6, Amd 6 or Amendment No. 6. Then, as the file has them:
  * the date, as printed ("April 2024");
  * what it changes;
  * the clauses it touches, separated by ";" or ",".
* **Adding and updating.** The standard must be in the register already. An amendment it lists is updated, and an empty cell keeps what is there. The others are added in the order of their numbers, up to 100 a standard.
* **Skipped rows** are reported by row number with the reason: a standard not in the register, a number that is not one, a clause that is not one, a repeat.
* **Amendments CSV** on the register exports every standard's amendments in this form, so it reads back.
* The import is in the audit trail (`standard.amendments_imported`). The clause index shows an imported amendment against the clauses it touches.

**Status checks** (STD-007, 0.9.0). A status the register relies on goes stale: an amendment is issued, a revision is published, an edition is withdrawn. So each standard whose status says it is in force, **current** or **under revision**, wants checking again a year after its last check:

* **When it is due.** Once the day a year after **Status checked on** has passed, or at once when no date is recorded. A check on 29 February runs to 28 February. A standard marked not checked says so itself; one superseded or withdrawn stays so. Neither is due.
* **The register** says which standards are due, with when each was last checked, above the table. Their **Checked** cells are in the warning colour.
* **The standard's page** says the same in a warning, with **Record a check today** (`standards:manage`), which sets today's date. Its **Status checked on** adds "(over a year ago)". Editing the standard records any other date.
* It is a reminder, never a refusal: designs, estimates and the clause index are not touched. Which edition applies to a project is the engineer's decision (interpretation 123). Whether a standard is due is worked out on the server's calendar day, as each standard is read (`check_due`); nothing is stored.
* **Earlier registers.** A register loaded before 0.9.0 holds IS 456 without a date of check, so it shows as due until the organisation confirms its status and records the date. That is the intended reading: the earlier register had no record of the check.

## The clause index (STD-002)

A standard's page lists its clauses: those the engines cite (with the elements whose engines cite them), those the organisation has entered, noted or bookmarked, and those an amendment touches; each with its entry's title, the number of notes, and the amendments touching it. A filter narrows the list by clause, title or element; **Open a clause** goes to any clause by its number (`Cl. 5.4`, `26.5.1.1`, `Table 19`, `Annex D-1.2`), listed or not.

The engines' citations are read from their source and default designs into `domain/cited.py`: IS 456:2000 has 99 clauses in it, with up to eight of the titles each is cited under. A test fails when the engines cite a clause the index does not hold; `python -m tests.unit.test_standards_cited --write` regenerates it.

**A clause's page** (`/standards/{id}/clauses/{clause}`) shows:

* **Your organisation's entry**: a title and a summary, in the organisation's words or licensed text (`standards:manage`). Clearing both removes the entry. Entries import from a CSV or Excel file with the columns clause and title (or summary); **CSV** exports them in that form.
* **In CivilLabPro**: the elements whose engines cite the clause and the titles of the steps and checks that cite it.
* The amendments that touch it.
* **Notes** (STD-003, below) and the reader's bookmark.
* **Your designs citing it**: every design of the organisation whose calculation, as last saved, cites the clause, with its project, status and review, the sub-clauses and notes it cites ("(b)", "Note 1") and the steps that cite it. The 300 most recently saved candidates are read; if there are more, the page says how many.

**References in calculations are links.** Every reference in a calculation sheet in the design workspace (steps, checks, flags) opens its clause: `IS 456:2000, Cl. 26.5.1.1(b)` opens Cl. 26.5.1.1 of the organisation's IS 456:2000. A reference citing several clauses (`Cl. 26.2.3.1, 26.2.1`) offers each. A standard the register lacks is said to be missing, with the built-in register offered where it holds that edition (`/standards/cite?ref=`).

**Search** reads the register, the clause entries, the notes, and what the engines cite each clause for; every word must match. A clause written out (`Cl. 26.5.1.1`, `26.5.1.1`, `Table 19`, or `IS 456:2000, Cl. 26.5.1.1`) comes first, in every standard of the register that has it. Each hit says where it was found: register, clause entry, note or the engines. Searching "minimum tension steel" finds Cl. 26.5.1.1 from the engines' check of that name.

**Ctrl K searches the library too** (STD-004, 0.9.0).
* The palette asks the library's search alongside the projects and designs, for anyone whose role reads the library (every role today).
* Under **Standards library** it lists up to six lines, after the projects and designs and before the commands, in the library's order, so a clause written out comes first.
* A clause found in its entry, in a note and among the engines' uses is one line, labelled where it was found first. Each line opens the clause, or the standard.
* When the library found more, **Show all N results in the standards library** opens the register with the same search. The register follows its `?q=` even when it is already open.

## Notes and bookmarks (STD-003)

* **Notes** are the organisation's own, on a clause or on the standard as a whole, signed and dated: how the office reads a clause, a reference to a circular, a correction to watch for. Engineers, reviewers, administrators and owners write them (`standards:note`); everyone reads them. A note is edited only by its author and deleted by its author or by someone with `standards:manage`. Search finds them.
* **Bookmarks** are each user's own, on a clause or a standard, with a private note of up to 300 characters, and are listed under **My bookmarks** on the register. Anyone who can read the library can bookmark.

Removing a standard from the register removes its entries, notes and bookmarks; designs are not touched.

## API

| Route | Permission |
|---|---|
| `GET /standards`, `GET /standards/{id}`, `GET /standards/export.csv`, `GET /standards/amendments/export.csv`, `GET /standards/{id}/clauses/export.csv`, `GET /standards/{id}/clause?key=`, `GET /standards/search?q=`, `GET /standards/resolve?ref=` | standards:read |
| `PUT` and `DELETE /standards/{id}/bookmark?key=`, `GET /standards/bookmarks` | standards:read (one's own) |
| `POST /standards`, `PATCH` and `DELETE /standards/{id}`, `POST /standards/load-built-in`, `POST /standards/import`, `POST /standards/{id}/clauses/import`, `PUT /standards/{id}/clause?key=` | standards:manage |
| `POST /standards/{id}/notes`, `PATCH` and `DELETE /standards/notes/{id}` (author, or `standards:manage` to delete) | standards:note |

`standards:read` is given to every role, `standards:manage` to engineers, administrators and owners, `standards:note` to engineers, reviewers, administrators and owners. Every service filters by organisation; another tenant's standard, note or bookmark is "not found". Changes to the register and the entries, and notes added or deleted, are in the audit trail (`standard.*`).

## Code

* `backend/app/modules/standards/domain/`: `citation.py` (references parsed into standard, edition, clause and detail; clauses and designations normalised and sorted in the code's order), `catalogue.py` (the built-in register with the one date of check it holds, the status and kind vocabularies, `status_check_due`), `cited.py` (generated: the engines' clause index). Pure: no framework imports.
* `models.py`, migration `0006_standards_library.py` (`standards`, `standard_clauses`, `standard_notes`, `standard_bookmarks`); see DATABASE_SCHEMA.md.
* `service.py`, `schemas.py`, `router.py`. The designs citing a clause come through `structural.service.designs_mentioning`, a prefilter on the saved results that the library confirms by parsing each sheet's references.
* `app/core/tabular.py`: reading CSV and Excel rows and writing CSV, shared with the estimation import.
* Client: `pages/StandardsPage.tsx` (register, search, bookmarks), `lib/librarySearch.ts` (the palette's lines, the found-in labels), `lib/statusCheck.ts` (the reminder's wording), `shell/CommandPalette.tsx` (the library group), `pages/StandardPage.tsx` (an edition and its clause index), `pages/ClausePage.tsx`, `pages/CitePage.tsx` (a reference resolved), `components/Standards.tsx` (status chip, dialogs, `RefLink`, the bookmark toggle); `components/CalcSheet.tsx` renders references with `RefLink`.

## Validation

There is no hand check: the library does no engineering arithmetic. It files and finds references; the engines' numbers are untouched. What it rests on is tested instead:

* The citation parser (`tests/unit/test_standards_domain.py`, 36 tests): every form of reference the engines write (sub-clauses, notes, lists, "and", tables, figures, annexes with bare follow-on clauses, sections, parts, editions without a year), labels that cite nothing, normalisation of clauses and designations as typed, the code's order, the built-in register covering every standard the engines cite.
* The clause index (`tests/unit/test_standards_cited.py`): regenerated from the engines' source and default designs on every run and compared with the committed file; every clause in it is in the library's form, sorted, once.
* Amendments' cells (`tests/unit/test_standards_domain.py`, 16 more): the forms an amendment's number is written in, and the clauses a cell lists.
* Status checks (`tests/unit/test_standards_domain.py`, 10 more): a year to the day not yet due and the day after due; under revision; no date; 29 February; not checked, superseded and withdrawn never due; the built-in register dating IS 456 alone. The API test (`test_a_status_checked_over_a_year_ago_is_due_again`) loads the built-in register, then records a check 400 days old, today's and none, and marks the edition superseded, reading `check_due` on the register and the page each time. The client's wording (`src/lib/statusCheck.test.ts`, 2 tests).
* Looked at in a browser (1440 px, light): the register's reminder and the due date in its Checked column; the page's warning; **Record a check today** dating the check today and clearing the warning; 0 console errors.
* API tests (`tests/api/test_standards.py`, on SQLite and PostgreSQL 16): loading the built-in register twice, editing and its refusals, a clause with the designs citing it (a beam citing Cl. 26.5.1.1(a) and (b); punching shear the footing's alone; Cl. 26.2.1 also where it is cited without its "Cl."), entries, notes (author rules) and bookmarks, search, resolving references, imports and exports of the register, of the amendments (the export reading back; added, updated and each skip reason; another organisation's register untouched) and of clause entries from CSV and Excel with skipped rows reported, permissions by role, tenant isolation; the migration up, checked and down on both databases.
* The browser walkthrough loads the built-in register, downloads its amendments, searches, opens Cl. 26.5.1.1 from a beam's calculation sheet, finds the simple beam, both continuous beams and the strap footing among the designs citing it, writes an entry and a note, bookmarks the clause and finds it under My bookmarks, then finds the new entry with Ctrl K and opens the clause from the palette, with 0 console errors.
* The palette (`src/shell/palette.test.tsx`, 4 tests): one line per standard or clause in the library's order; six lines after the projects with "Show all" for the rest, which opens the register's search; a clause opened from its line; no library request for a role without `standards:read`.

## Not yet

* STD-005: references of other publishers in the parser (`IRC:112-2020`, `IRC SP:16`, `NBC 2016 Part 6`): their editions are not split from the designation yet, and no engine cites them.
* Full-text and vector search over the entries for the assistant: AI-002.
