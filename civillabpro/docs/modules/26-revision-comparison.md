# Module note: two revisions of a design side by side (STR-027)

Built 15 December 2026; released in 0.11.0 on 16 December 2026. The Revisions panel (UI-011) compared a revision only with what is on screen. A checker reviewing R3 wants to know what changed since R1 was approved, and an estimator what it did to the steel. A design's revisions can now be compared with each other: the inputs that differ, the results, every check, the quantities and the steel by diameter. The comparison is also a PDF for the file.

| Item | State |
|---|---|
| STR-027 compare two revisions of a design side by side | done |

## What is compared

Each revision is taken as its engine worked it then, from the record. Nothing is re-run. Where two revisions were worked by different engine versions, the comparison says so.

* **Inputs that differ.** These are listed in the element's own order and words, as the calculation report prints them: labels, units, a table as a line per row. A field is compared where it shows for either revision; for a revision that does not show it, it reads "not used". A field the element no longer has is left out, as the report leaves it out. A value that prints alike although it differs (a fourth decimal) reads "edited".
* **Results.** The outcome, the checks met, the highest utilisation and each key result, by its label: the second revision's order, then any the first has alone.
* **Checks.** Every check of either revision is matched by its identifier in the calculation (the n-th of an identifier with the n-th). Each is marked changed, added, removed or the same:
  * a check with a utilisation is changed when its verdict differs or its utilisation differs as printed, to two decimals;
  * one without a utilisation (a cover or a spacing against its limit) is changed when its demand or capacity differs as printed.
  * A changed check is "worse" when it fails where it passed, or its utilisation rose.
* **Quantities.** Concrete, formwork, reinforcement, steel per volume, and a footing's levelling course, excavation and backfill, each with the change from the first revision to the second.
* **Steel by diameter.** From the two bar schedules, with the total. A diameter one revision does not use reads nought there.

The rules are in `app/modules/structural/domain/compare.py` (pure; no framework). The report's input rows come from the same module, so the comparison and the report print an input alike.

## Server

| Endpoint | Returns |
|---|---|
| `GET /designs/{id}/compare?a=0&b=1` | the two revisions' summaries (as in the history), the inputs that differ, the results, every check with its state, the quantities, the steel, and counts (changed, worse, added, removed, same; inputs) |
| `GET /designs/{id}/compare.pdf?a=0&b=1` | the same on A4 in the report's style, with the organisation's letterhead, named `beam_B1_R0_R1_comparison.pdf`. Only the checks that differ are listed, with a line counting the rest. The title block names who compared, today's date and "R0 and R1" |

Both need `design:read`. Another organisation's design, a design in a project the user may not open, or a revision not recorded is not found. Naming the same revision twice is refused (422). Either order works: `a=1&b=0` puts R1 first.

## The panel

An opened revision offers **Compare with**: what is on screen (as before, the default), or any other revision. Choosing a revision shows the server's comparison in the panel: a line of counts, the engine note where they differ, then the inputs, the results, the checks that differ, the quantities and the steel by diameter. A button downloads the PDF. Choosing "what is on screen" returns to the comparison with the editor.

## Tests

* **Unit** (`tests/unit/test_structural_compare.py`, 7):
  * the input rows printed as the report prints them (labels, units, tables, a blank with its description, a hidden field), and the report's grouping unchanged;
  * the inputs that differ: a field shown for one revision only, a table edited to the same print, a field the schema no longer has, a change in a field neither shows;
  * the checks: matched by identifier and occurrence, the same as printed (0.931 and 0.934), changed by verdict, by utilisation and, without one, by demand and capacity; added and removed; the counts, worse among them;
  * results by label in order, quantities with their change, steel by diameter with a diameter in one revision only;
  * the beam, footing and column engines: one input changed, every check accounted for, and a revision against itself with nothing changed.
* **API**:
  * the beam made deeper: its one input, the results, the checks (the two curtailment checks a deeper beam no longer needs are removed), the concrete and the steel against the designs' own numbers, the reversed order, the PDF, the same revision twice (422), a revision not recorded (404), the revisions not named (422);
  * another organisation gets 404 on both paths.
* **Client** (`Revisions.test.tsx`, 1 more): the comparison chosen and dropped, its counts, engine note, inputs, checks that differ, steel, quantities and PDF button.
* **Walkthrough**: R0 of beam B1 compared with R1 (the depth 550 found among the inputs), shot as `08c-revisions-compared`, and the PDF downloaded.
