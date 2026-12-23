# Module note: quantity estimation (EST-001 to EST-008, EST-010 to EST-012)

Built from 21 November 2026; released in 0.8.0 on 6 December 2026. The first module of phase 2 beyond the platform: an estimate priced from the organisation's schedules of rates and rate analyses, with quantities measured or taken from the project's designs, worked out by the server, issued by a second person and carried with the project. The measurement book (EST-004) records the work done against an issued estimate, and running account and final bills (EST-005, 3 December 2026) pay for it.

| Item | State |
|---|---|
| EST-001 schedules of rates: import from CSV or Excel, search | done |
| EST-002 rate analysis in the CPWD form | done |
| EST-003 estimates: items, measurements, quantities from designs, additions, abstract, issue, revisions, Excel and PDF, project archives | done |
| EST-004 measurement book: entries checked by a second person, progress per item, PDF, project archives | done |
| EST-005 running account and final bills: tender premium, deductions, passed by a second person, the final bill closing the book; PDF, project archives | done |
| EST-006 rate analyses priced from a schedule's basic rates, repriced from a new schedule by item code | done |
| EST-007 the levelling course, excavation and backfill of a footing design, for an estimate item | done |
| EST-008 revision history: each revision recorded as issued, two revisions compared item by item, as a PDF too | done |
| EST-010 items priced from a rate analysis offered its new rate once it changes | done (23 December 2026) |
| EST-011 the levelling course's thickness and margin, a working space and side slopes as inputs | done (23 December 2026) |
| EST-012 a reason recorded against each deviation of a revised estimate, printed in the comparative statement | done (23 December 2026) |

The rules are interpretations 111 to 122, 213 and 214 in [CODE_REGISTER.md](../CODE_REGISTER.md); the decisions are D38 and D39 in [PROJECT_MEMORY.md](../PROJECT_MEMORY.md).

## Schedules of rates (EST-001)

No schedule is shipped: schedules are the departments' copyright and change every year or two. An organisation imports its own on the **Quantity estimation** page (permission `rates:manage`: engineers, administrators, owners), from a CSV file or the first sheet of an Excel workbook:

```
Code,Description,Unit,Rate
,Chapter 5: Concrete work,,
5.1,"Providing and laying in position cement concrete of specified grade, excluding centering and shuttering",,
5.1.2,M20 grade,cum,"7,240.00"
5.22,"Steel reinforcement for R.C.C. work including straightening, cutting, bending, placing in position and binding",kg,96.75
```

* A header row in the first 15 rows names the columns code, description, unit and rate (common spellings such as "Item No.", "Particulars", "Rate (Rs)" are recognised); a chapter column is optional. Rows above the header (a title) are ignored.
* A row with a code and a description but no unit or rate is a heading. It is put before the items whose codes start with its code and a dot (the longest such heading), so 5.1.2 reads "Providing and laying ... : M20 grade".
* A row with only a description starts a chapter.
* Rates may carry "Rs", "₹" and thousands separators. A row without a code, description, unit or a numeric rate, or with a repeated code, is skipped and reported by its row number; the rest import.
* Keep item codes as text in Excel, so that 5.10 stays 5.10.

The import stores the rates in paise. A schedule is searched by code and words (every word must match the code, description or chapter). Deleting a schedule leaves the estimates priced from it as they are: an item keeps its rate, the schedule's title and the item code.

## Rate analysis (EST-002)

For an item not in the schedule, or to check one. The lines are materials, labour, plant and carriage, and sundries, each quantity x rate (rounded to the paisa). Cost is their sum; water charges are a percentage of the cost (1 by default); overheads and profit a percentage of cost plus water charges (15 by default); the rate is the total over the output quantity (the quantity of the item the lines produce), rounded to the paisa. The server works the rate out as the lines are typed (`POST /rate-analyses/calculate`), so the screen and the saved rate cannot differ.

Worked example (the hand check): cost 7702.42, water charges 77.02, overheads and profit 1166.92, total 8946.36 for an output of 1, rate 8946.36.

**Basic rates from a schedule (EST-006).** A line can take its rate from a schedule (the search button beside its description): cement, sand, a beldar's day, a mixer's hire, as the department lists them. The line keeps the item's code and the schedule's title; typing over the rate keeps the code and marks the rate as entered. When the next year's schedule is imported, **Reprice from a schedule** on the Rate analyses card shows, for every analysis with coded lines, each line's rate now and in the schedule chosen, and the analysis's rate before and after; **Reprice** saves it. A code the schedule does not hold, or of another unit (per bag against per tonne), is listed and its line left alone (interpretation 120). Estimates already priced from an analysis keep their rates until they take the new ones (EST-010, below).

Worked example (the API test): cement 0.384 t at 7100, sand, a beldar and a mixer give 6030.11 per cum; with cement at 7450 in the next schedule, the beldar now listed per "each" (left alone) and the mixer gone (left alone), 0.384 x 7450 = 2860.80, cost 5326.05, water 53.26, overheads and profit 806.90, rate 6186.21. In the walkthrough: 3.4 bags at 410 and labour 1250 give 3071.01; at 425 a bag, 3130.24.

## Estimates (EST-003)

An estimate belongs to a project. **New estimate** on the project's page or on the Quantity estimation page opens the editor.

**Items** come from a schedule (searched in a picker; several can be added in a row), from a rate analysis, as a quantity from a design, or blank. Each has a number (automatic unless entered), a description, a unit, a rate, and its quantity from one of three sources:

* **Measured**: lines of description, number, length, breadth and depth; a blank dimension is not measured; each line is rounded to 0.01 and the item is their sum; a deduction is a negative line (interpretation 111).
* **From a design**: concrete (m3), formwork (m2) or reinforcement steel (kg) of a design of the project, or a footing's levelling course, excavation or backfill (m3, EST-007; see below), converted to the item's unit where it differs (kg to tonne or quintal). The design's revision and value are recorded when the link is made. A later revision of the design marks the item stale: the estimate keeps the recorded quantity, shows the design's new figure, and is not issued until **Take the current quantities** is chosen (interpretation 114). The client cannot alter a recorded value: an unchanged link keeps what the server recorded, whatever is sent.
* **Entered**: a quantity typed in.

Editing a schedule item's rate makes it an entered rate (the code is kept). **Additions** are percentages of the cost of the items: contingencies, work-charged establishment, a cost index, a tax (interpretation 113). The abstract is the cost of the items, each addition, the total and the figure carried, rounded to the rupee.

Every figure on screen comes from the server: as the estimate is edited the client sends the document to `POST /estimates/{id}/preview`, which works it out without saving (D38). Ctrl S saves.

**Issue** (permission `estimate:issue`: reviewers, administrators, owners) needs a saved estimate with items and no stale quantities, and someone other than the preparer (unless `CLP_ALLOW_SELF_APPROVAL`). An issued estimate is not changed or deleted; **Revise** reopens it as the next R number.

**Outputs.** Excel: an abstract with live formulas (`ROUND(quantity * rate, 2)`, the sub-total, each addition, the total, `ROUND(total, 0)`) and the details of measurement; the formulas give the same figures as the PDF. PDF: the shared title block (estimate, preparer, issuer, revision), the abstract, then the details of measurement with each design-linked quantity's source and revision.

**Projects travel with their estimates.** The project archive is format version 2: each design carries its reference and each estimate its document; on import the links are remapped to the imported designs and a link to a design the file does not hold is refused. Version 1 files still import. Schedules and analyses belong to the organisation and do not travel; an estimate keeps its rates.

### Earthwork from footing designs (EST-007)

The isolated, combined and strap footings take a **founding depth** (Soil group): the ground to the underside of the footing. Their quantities then hold, besides concrete, formwork and steel (interpretation 121):

* **Levelling course**: plain concrete 75 mm thick, 150 mm wider all round each pad by default (both entered since EST-011); reported with or without a founding depth.
* **Excavation**: each levelling course's plan from the ground to its underside, by default with vertical sides and no working space (both entered since EST-011); a strap's trench its own width down to the founding level between the pads.
* **Backfill**: the excavation less the levelling course, the concrete and the columns below the ground (each from the top of the concrete under it).

A founding depth above the footing's top is a warning, and excavation and backfill are left out. An estimate item links to any of them as to concrete; if the founding depth is later removed, the item stands stale ("no longer reports this quantity") and a refresh is refused until the link is changed. Dewatering, lift and lead, disposal and shoring are measured items of the estimator's own. The pile caps (STR-021, STR-050) and the retaining walls (STR-023, STR-052) report the same quantities on the same rules. Worked for the base isolated footing (2200 x 2050 x 450 under a 300 x 450 column) founded at 1500: levelling course 2.5 x 2.35 x 0.075 = 0.441 m3; excavation 2.5 x 2.35 x 1.575 = 9.253 m3; backfill 9.253 - 0.441 - 2.030 - 0.3 x 0.45 x 1.05 = 6.641 m3.

### The levelling course, working space and side slopes (EST-011)

Every element with earthwork (isolated, combined, strap and trapezoidal footings, pile caps on a rectangle or three piles, cantilever and counterfort walls) has an **Earthwork** group of four inputs (interpretation 214):

| Input | Default | Range | Meaning |
|---|---|---|---|
| Levelling course (its thickness) | 75 mm | 0 to 300 | 0 for none: then no levelling course is measured or drawn, and the pit starts from the concrete's own plan |
| Levelling course margin, beyond the footing (the cap, the base, the pads) | 150 mm | 0 to 1000 | all round, mitred at the corners of a triangle cap |
| Working space | 0 | 0 to 3000 mm | at the bottom of the excavation, beyond the levelling course all round |
| Side slope, of the excavation | 0 | 0 to 3 H : 1 V | 0 for vertical sides |

The defaults give the figures before EST-011 exactly. Each pit is the levelling course's plan widened by the working space at its bottom (the course's underside), then by the slope going up. A strap's trench is the strap's own plan widened by the working space at the founding level, sloping the same; where it meets the pads' pits, or the pits' slopes cross, the ground is dug once: the excavation is the volume of the union, worked out exactly between the depths where the union changes form. A wall's shear key is cut through the levelling course (the course left out where the key is) and its trench dug the rest of its depth. The basis lines say what was taken: "Excavation from the ground to the underside of the levelling course, 1575 mm deep, to its plan with a working space of 300 mm all round and its sides sloping 0.5 horizontal to 1 vertical", or "No levelling course under the footing" and "to the plan of the footing". The drawings show the levelling course as entered, and none when it is nil; the pile cap's and wall's notes give its thickness.

Worked for the base isolated footing founded at 1500 with a working space of 300 mm and sides at 1 in 2: the pit is 2500 + 600 = 3100 by 2350 + 600 = 2950 at its bottom, 1575 deep; by the prismoid, V = h a b + s h^2 (a + b) + 4/3 s^2 h^3 = 1.575 x 3.1 x 2.95 + 0.5 x 1.575^2 x 6.05 + 4/3 x 0.25 x 1.575^3 = 14.403 + 7.504 + 1.302 = 23.210 m3; the backfill gains all that the pit gains, 6.641 + (23.210 - 9.253) = 20.598 m3. For the base strap footing with a working space of 300 mm and vertical sides: pits 2500 x 4100 and 3350 x 3350 at 1575, and the strap's trench 1000 wide, 975 long beyond them at 1500: 21.4725 x 1.575 + 0.975 x 1.5 = 35.282 m3.

### History and the comparative statement (EST-008)

Each revision is recorded as it is issued: its document and its figures, which are not worked out again (interpretation 122). **History** on an issued or revised estimate opens its page:

* **Revisions**: each recorded revision and the current one, newest first, with its total, items, preparer, issuer and notes, and its PDF as issued (`GET /estimates/{id}/revisions/{rev}/estimate.pdf`).
* **Comparative statement**: two revisions chosen (the newest against the one before, to start), item by item: each side's quantity, rate and amount, the excess or saving, items added and omitted, quantity and rate differences where the unit is the same; then the abstracts side by side, and the change of the figure carried in rupees and percent. As a PDF too (`compare.pdf`).

Items are matched by the identifier they keep from revision to revision. A draft is compared as it stands. An estimate issued before this version has its earlier revisions reported as not kept; its current one is recorded when it is next revised. An estimate once issued is not deleted, even as a revised draft. Revisions travel in the project archive.

Worked (the API test): R0 of Rs 96,927 (5.83 cum at 7240, 527.9 kg at 96.75, 18.04 sqm at 45.50, contingencies 3 percent) against R1 of Rs 1,20,434 (a fifth footing, steel at 98.35, the anti-termite item omitted, 40 m3 of excavation at 250 added, work-charged establishment 2 percent added): excess 10,570.40 + 844.64 + 10,000.00 = 21,415.04, saving 820.82, the figure carried up Rs 23,507, 24.25 percent.

### A reason against each deviation (EST-012)

A revision records why it differs from the revision before, item by item (interpretation 215):

* The editor of R1 or later lists **Changes against R0** (the revision before, as issued): each item added, changed or omitted, its change in rupees, and a field for its reason. The list follows the edits as they are made; a revision just opened shows none.
* A change without a reason is counted ("1 of the 3 changes against R0 has no reason recorded") and the count is repeated when it is issued; issue is not refused (D81). An issued revision shows its reasons, or "No reason recorded.".
* A reason is kept with the revision's document (`doc.reasons`, by item identifier; at most 1000 characters); a blank one is none, and one for an item in neither revision is dropped when saved. A new revision starts with none.
* The **comparative statement**, on screen and in the PDF, prints under each line that deviates the reasons given for it: over one revision the reason alone, over more each named by its revision ("R1: a fifth footing on grid C; R2: deeper strata"), and "No reason recorded." where none was given. Unchanged lines carry none.
* `GET /estimates/{id}` and the preview return `result.deviations` {against, lines [{item_id, kind, no, description, change, reason}], without_reason} for a revision after R0 whose revision before was recorded; the comparison's lines carry `reason`.

Worked (the API test): R1 above gives reasons for the fifth footing and the omitted anti-termite item, none for the steel or the excavation: two of its four changes are without a reason. R2 deepens the excavation (40 to 45 m3) with its reason. R1 against R2 shows only R2's reason; R0 against R2 shows "R1: A fifth footing on grid C.", "R2: Deeper excavation at grid C." and "R1: Termite treatment by the owner.", and nothing against the steel.

### Rates offered from a changed analysis (EST-010)

An item added from a rate analysis keeps the analysis it came from, and its caption names it. When the analysis's rate changes (repriced from a new schedule, or edited), the item is offered the new rate (interpretation 213):

* The estimate shows how many items take their rates from an analysis changed since, and each such item says "the analysis now gives 3,130.24 per cum". The rate shown, the amount and the abstract stay on the rate taken until the estimator chooses.
* **Take the new rates** on the warning takes every rate offered; **Take it** under an item takes that one. Either is an edit of the draft, seen in the figures at once and kept when saved. To keep the old rate, type it: it becomes an entered rate.
* A draft with a rate offered is not issued, as with a design quantity revised since.
* An analysis now of another unit (per sqm against an item per cum) is reported with its rate and not offered. An analysis since deleted, or of another organisation (an estimate from another organisation's archive), leaves the rate as it is: the caption says so.
* An issued estimate shows the rates offered and keeps its own; a revision opened from it is offered them. The Excel and the PDF note "rate analysis (since changed to 3,130.24)" against such an item; a revision recorded as issued prints none.

Worked (the API test): an analysis at 6030.11 per cum prices 10 cum (60,301.10); repriced from the next year's schedule to 6186.21, the item is offered it and the estimate is refused for issue; taken, 10 x 6186.21 = 61,862.10. A rate of 6186.20 sent as the analysis's is still offered the right one. Another analysis edited to give 3015.06 per sqm is reported, not offered; a deleted one, and another organisation's, offer nothing.

## Measurement book (EST-004)

Once an estimate is issued, **Measurement book** on its page opens the book: work done is recorded against the items of the estimate's current revision, entry by entry (**Record a measurement**: the item, the date, the location, and the lines, measured as in the estimate, their quantities worked out by the server as they are typed).

* Entries are numbered in order. A recorded entry can be corrected or deleted; once **checked** (permission `estimate:issue`, by someone other than the one who measured it) it is kept as it is, and an error is put right by a further entry, which may be a deduction.
* Progress per item: estimated, measured to date, checked to date, balance, percentage done, and the excess beyond the estimated quantity, each valued at the estimate's rate (interpretation 117). The excess is shown, not judged: deviation limits are the department's.
* A revision of the estimate keeps the book. An item taken out of the current revision keeps its entries, shown apart (interpretation 118). An estimate with entries is not deleted.
* PDF: the progress table, then every entry with its lines, who measured it and who checked it.
* The book travels with its estimate in the project archive.

Worked example (the walkthrough): 2 x 1.8 x 1.8 x 0.45 = 2.916, entered as 2.92 cum of 5.83 estimated; 50.1 percent; balance 2.91; valued at 7240 = 21,140.80.

## Bills (EST-005)

**Prepare a bill** on the measurement book (permission `estimate:write`, on an issued estimate) opens a running account bill or the final bill, with the date up to which it pays, the tender premium (percent above the estimate, negative below) and the deductions (security deposit, income tax, labour cess: each a percentage of this bill). A new bill starts from the last one's premium and deductions. The bill opens on its own page.

* A bill pays the entries checked on or before its date that no earlier bill paid. Its abstract shows, per item, the quantity and amount up to date, paid before and in this bill; then the value up to date, the premium, the total up to date, less the total of the last bill passed, this bill, the deductions, and the net paid to the rupee, in words (interpretation 119).
* A draft follows the book: it is worked out afresh each time it is opened, can be changed or deleted, and says how many entries up to its date are not yet checked. One draft at a time.
* **Pass the bill** (permission `estimate:issue`, someone other than its preparer) fixes its figures and marks the entries it pays; the book shows which bill paid each entry. A passed bill is not changed or deleted; a bill that pays nothing is not passed.
* What earlier bills paid is taken from the last bill passed, as passed. If a revision of the estimate changes a rate, the next bill pays the difference on the quantity already paid. No bill is prepared or passed while a revision is being made.
* A final bill must pay every entry not yet paid (check or delete the others, or date it after them). Once it is passed the book is closed.
* PDF: the abstract (ten columns), the payment, the amount in words, the entries paid and the notes, under the shared title block (prepared by, passed by).
* Bills travel with their estimate in the project archive, with each entry's bill; a file whose bills do not hang together (an entry paid twice, two drafts, a passed bill without its figures) is refused.

Worked example (the API test and the hand check): 5.83 cum at 6544.15 = 38,152.39 and 2.48 cum at 5210.40 = 12,921.79; 51,074.18 plus 5 percent (2,553.71) = 53,627.89; less security deposit 5 percent (2,681.39) and income tax 2 percent (1,072.56): Rs 49,874. A revision raises the second rate to 5300; the final bill pays 9.14 cum of the first (59,813.53, less 38,152.39) and 222.21 for the change of rate on the second: this bill 22,977.52, net Rs 21,369. In the walkthrough: 2.92 cum at 7240 = 21,140.80, plus 5 percent = 22,197.84, less 5 percent = Rs 21,088.

## API

| Route | Permission |
|---|---|
| `GET /sor-books`, `GET /sor-books/{id}/items?q=` | estimate:read |
| `POST /sor-books/import`, `DELETE /sor-books/{id}` | rates:manage |
| `GET /rate-analyses`, `GET /rate-analyses/{id}`, `POST /rate-analyses/calculate` | estimate:read |
| `POST /rate-analyses`, `PUT` and `DELETE /rate-analyses/{id}`, `POST /rate-analyses/reprice` (with `apply: false` it only reports) | rates:manage |
| `GET /estimates`, `GET /projects/{id}/estimates`, `GET /projects/{id}/design-quantities`, `GET /estimates/{id}`, `POST /estimates/{id}/preview`, `GET /estimates/{id}/estimate.xlsx`, `GET /estimates/{id}/estimate.pdf` | estimate:read |
| `POST /projects/{id}/estimates`, `PUT /estimates/{id}`, `POST /estimates/{id}/refresh`, `POST /estimates/{id}/revise`, `DELETE /estimates/{id}` (drafts never issued) | estimate:write |
| `POST /estimates/{id}/issue` | estimate:issue |
| `GET /estimates/{id}/measurement-book`, `GET /estimates/{id}/measurement-book.pdf`, `POST /measurement-book/calculate` | estimate:read |
| `POST /estimates/{id}/measurement-book`, `PUT` and `DELETE /mb-entries/{id}` (recorded entries) | estimate:write |
| `POST /mb-entries/{id}/check` | estimate:issue |
| `GET /estimates/{id}/bills`, `GET /bills/{id}`, `GET /bills/{id}/bill.pdf` | estimate:read |
| `POST /estimates/{id}/bills`, `PUT` and `DELETE /bills/{id}` (drafts) | estimate:write |
| `POST /bills/{id}/pass` | estimate:issue |
| `GET /estimates/{id}/history`, `GET /estimates/{id}/compare?a=&b=` (each line with its reasons, EST-012), `GET /estimates/{id}/compare.pdf?a=&b=`, `GET /estimates/{id}/revisions/{rev}/estimate.pdf` | estimate:read |

Every service filters by organisation; another tenant's schedule, analysis or estimate is "not found", and a design of another project cannot be linked.

## Code

* `backend/app/modules/estimation/domain/`: `money.py` (exact decimals, half-up rounding), `measure.py`, `rates.py` (the analysis), `abstract.py` (amounts, additions, design quantities and unit factors), `progress.py` (the measurement book against the estimate), `billing.py` (a bill from the quantities up to date and the last bill passed), `compare.py` (the comparative statement of two revisions, and the reasons shown against its lines, EST-012); `money.py` also gives an amount in words. Pure: no framework imports.
* `models.py`, migrations `0002_quantity_estimation.py` (`sor_books`, `sor_items`, `rate_analyses`, `estimates`) `0003_measurement_book.py` (`mb_entries`) and `0004_bills.py` (`bills`, `mb_entries.bill_id`); see DATABASE_SCHEMA.md.
* `service.py` (import parser, links, compute, issue), `exports.py`, `router.py`.
* Client: `pages/EstimationPage.tsx` (estimates, schedules, analyses), `pages/EstimatePage.tsx` (the editor), `components/Estimation.tsx` (schedule picker, import dialog, rate analysis dialog, reprice dialog), `components/EstimateCommon.tsx`, `lib/estimate.ts` (the rate's caption and the new rates taken, EST-010; the reasons missing and set, EST-012), `pages/MeasurementBookPage.tsx` (with the bills), `pages/BillPage.tsx`, `components/Bills.tsx` (the bill dialog); the Estimates card on the project page. Alt 4 opens the module.

## Validation

* Hand check `tests/handcheck/check_estimate.py`: 1185 values. Measurement lines, analyses, abstracts and progress worked in exact fractions with a half-up rounding of its own, against the engine's decimals: 60 random analyses, 200 random measurement lines, 40 random abstracts, 60 random items' progress, the worked analysis above, a worked measurement with a deduction (8.12 + 0.65 - 0.23 = 8.54) and a worked excess (14.97 of 10 cum: 4.97 x 6544.15 = 32,524.43, 149.7 percent). Two sabotaged progress engines (an excess not valued, a balance below zero) each fail it. Bills (EST-005): 25 random chains of up to four bills on up to six items, with rates changed between bills, premiums above and below and up to three deductions, each bill started from the engine's last as the service does; the two worked bills above; half a rupee paid and recovered. 2507 values in all. Four sabotaged billing engines (deductions on the total, this bill's amount as its quantity times the rate, a premium below the estimate off by a paisa, the net rounded half to even) each fail it.
* Unit tests of the domain; API tests: import from CSV and Excel with skipped rows reported, analyses, the whole estimate flow (preview, stale design, refresh, four-eyes issue, revise, exports), tampered design links, tenant isolation, roles; analyses repriced from a new schedule (found, unchanged, missing, unit differs; seen before it is saved; one analysis or all; another organisation's schedule or analysis not found); project archives with estimates and design links remapped; bills worked by hand (two bills with a change of rate between them, a tender below the estimate), four-eyes passing, drafts only changed, one draft, the final bill closing the book, archives with bills and tampered ones refused, tenant isolation. Run on SQLite and PostgreSQL 16.
* Comparisons of revisions (EST-008): the estimate hand check works 40 random pairs of revisions (items kept, added, omitted, changed in quantity, rate or unit; additions matched by label in another case) with amounts by its own rounding, and the worked pair above; 3573 values in all. Four sabotages (a difference across units, omitted items dropped, the percentage rounded half to even, additions matched by exact label) each fail it; the third needed cases of exactly half a hundredth of a percent, added. API tests: the worked pair, the other way round, issuing R1, the PDFs, refusals, tenant isolation; an archive from before the history (not kept, recorded at the next revision); revisions in archives and five tampered ones refused.
* Reasons against deviations (EST-012): the estimate hand check builds 30 chains of three to six revisions (items kept, added, omitted, changed in quantity or rate), each revision giving reasons for some of its items, deviating or not, some blank, and some revisions not held, and compares every pair: the hand finds each line's deviation from the two revisions' own figures and gathers the reasons of the revisions between, in order; 241 values, and three worked; 3817 values in all. Three faulty versions (all the reasons given as if over one revision, a reason shown against an unchanged line, the reasons in reverse order) each fail it. A unit test of the helper; an API test of the deviations as edited (none yet, four, the preview's reasons), reasons stripped and pruned when saved, the comparison over one and two revisions and the other way round, the PDF, R2 starting with none, an archive carrying them, a reason too long refused, and R0 with no deviations. A client test of the reasons missing and set.
* Rates offered (EST-010): an API test of an item priced from an analysis repriced, one of another unit, one deleted and another organisation's (not looked at), the warning's count, the refusal to issue, the Excel's note, the rate taken or entered by preview, a rate a paisa off still offered, issue, an issued estimate repriced back (marked, its figures kept, its recorded revision unmarked), and a revision offered the rate again. A client test of the rate's caption and of the new rates taken (only items the server marks, the rest left as they are, never one of another unit). Deleting a draft on its own page no longer fetches it again (a "not found" the walkthrough caught); a client test of the shared mutation hook covers it. No new arithmetic: the rate offered is the analysis's rate as saved, compared to the paisa.
* Earthwork (EST-007): the three footing hand checks re-derive the levelling course, excavation and backfill by another arrangement of the volumes (the ring beside the footing, then the plan above it; for the strap, zone by zone along it), for five cases each including a worked one, no founding depth, and one above the footing's top. Unit tests of `earthwork()` and of the three engines; an API test links excavation, backfill and levelling course into an estimate, then takes the founding depth away.
* The levelling course, working space and side slopes (EST-011): a shared by-hand module, `tests/handcheck/earthwork_by_hand.py`, works a rectangular pit by the prismoid in closed form, a triangle cap's pit from its widened area (a quadratic in the widening, integrated by Simpson's rule on one interval, exact) and pits and trenches that meet by inclusion and exclusion over the rectangles, each common part integrated exactly piece by piece; the engine works the union from boxes by Simpson's rule between the depths where it changes form. The eight hand checks of the footings, pile caps and walls use it, with 27 new cases (working spaces, slopes from 1 in 4 to 1.5 to 1, thick and thin courses, none, a key within the course, one below it, one with no course), five worked by hand. Unit tests: a single pit against the prismoid; a hexagon widened with mitred corners against A + P d + K d^2; pits and a trench that meet against a fine integral by inclusion and exclusion, for six working spaces, slopes and gaps; the inputs' limits; each element taking the inputs; the key and the course; the drawings with a course of any thickness or none. The API test now enters a working space and slope on a linked footing and takes the new figures (23.21 cum x 250 = 5,802.50).
* The browser walkthrough gives the isolated footing a founding depth and shows its earthwork, then a working space of 300 and sides at 1 in 2 (23.210 m3 dug, 20.598 m3 refilled, EST-011), revises the estimate for a fifth footing after its bill, finds the change listed against R0 (+10,570.40) and reported until its reason is entered (EST-012), and finds the comparison and the reason on screen as by hand (Rs 96,082 to Rs 1,06,970, 11.33 percent) and downloads it, imports a schedule, writes a rate analysis with cement taken from the schedule, imports the next year's schedule and reprices the analysis from it, finds a draft estimate priced from it (2 cum at 3071.01 = 6,142.02) offered the new rate, takes it (6,260.48), saves and deletes that draft (EST-010), writes an estimate with a measured item and a design quantity, saves it, downloads the Excel and PDF; adds a reviewer, who issues it in a second session; records a measurement, which the reviewer checks; downloads the measurement book; prepares a running account bill, which the reviewer passes, and downloads it; and exports the project with the estimate, its book and its bill. The figures on screen agree with a hand calculation (5.83 cum x 7240 = 42,209.20; 527.9 kg x 96.75 = 51,074.33; 3 percent of 93,283.53 = 2,798.51; say Rs 96,082).

## Not yet

EST-009 advances, recoveries of materials issued and price variation in bills. A reason for a change of an addition (a percentage added or changed) is not asked; the revision's notes carry it. Benching, shoring, stepped sides and a different slope on each face are not modelled (interpretation 214).
