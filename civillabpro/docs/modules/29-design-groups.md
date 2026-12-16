# Module note: design groups (STR-028)

Built 15 December 2026; released in 0.11.0 on 16 December 2026. A building has many members of one size and reinforcement: twelve footings F1 under twelve columns of one load, six beams B2 on one grid line. Until now a design was one member. The schedule and the quantities were for that one member, and an estimate had to multiply them by hand. Now any design can be for several members. The calculation is done once, for each of them; the bar schedule and the quantities are written for all of them.

| Item | State |
|---|---|
| STR-028 design groups: one design applied to several members, schedule multiplied | done |

## What it does

* **Two inputs on every element**, after the member's mark in the Member group:
  * **Number of members** (Nos, 1 to 500, default 1).
  * **Marks of the members**, optional: one for each member, separated by commas, such as grid positions A1, A2, B1. Their number must match the members, each is at most 20 characters, and none may be given twice (letter case aside). Spaces and empty entries are dropped.
* **The calculation is one member's.** The engine never sees the two inputs. Its sheet, checks, verdicts, utilisations, data and drawing are exactly what one member gives. A note on the sheet says the design is for n members (naming up to a dozen marks), the calculation for each of them, the schedule and quantities for all of them.
* **The bar schedule** keeps each bar's number in one member, and adds the total number, n times it. Each bar's total length and mass, the summary by diameter and the total mass are for all the members. One member's total mass is kept beside it. A note under the schedule says so.
* **The quantities** that add up (concrete, formwork, reinforcement, levelling course, excavation, backfill) are for all the members, and one member's are kept beside them. The reinforcement is the schedule's total mass to 0.1 kg, as it is for one member, so it can differ by 0.1 kg from n times one member's rounded figure. The steel per volume of concrete is a ratio and stays as it is. The member's length is its own.
* **The key results** start with Members (n). Steel and Concrete become the group's, each followed by one member's ("Steel, one member").
* **One member with a mark** is the engine's result as it was, with the mark on the schedule.

## Where it shows

| Place | What it shows |
|---|---|
| Property grid | the two fields under the member's mark; an empty marks field reads "none" |
| Workspace, bar schedule | "For 4 members: A1, A2, B1, B2. One member's steel: 79.90 kg."; columns Nos. each and Total nos.; lengths and masses for all |
| Workspace, quantities | each quantity "for 4 members", with one member's under it ("2.030 m3 each") |
| PDF and Word reports | the two inputs, printed only away from their defaults; the summary's Members, Steel and Concrete; the schedule headed "member F1, 4 members", the marks under it, the two count columns |
| Schedule workbook | Members in the heading block (with the marks); columns Nos. per member, Members and Total nos.; total nos. = nos. × members, total length = total nos. × cutting length, both live formulas |
| Estimate | the design's quantities are the group's; the picker and the link's label say "4 Nos"; a new item's description ends "(4 Nos)" |
| Comparison of revisions | "Number of members 4 → 6"; the quantities and the steel change with them |
| Print from the browser | as the report |

## How it is built

* `structural/domain/groups.py` (pure): `GroupInput`, the two fields with their limits; `split` takes them off the inputs; `apply(result, group)` returns a new result with the schedule, the quantities, the key results and the note for the group.
* `ElementSpec.input_schema()` puts the group's fields after `mark`; `ElementSpec.defaults()` adds their defaults; `ElementSpec.run(inputs)` validates the group, then the engine's input, designs one member and applies the group. `service.calculate` calls `run`, and stores the inputs with the group's fields.
* The fields carry `quiet_default` in the schema: a value left out reads as its default, and a report prints the field only away from it. A design saved before groups therefore opens as one member, prints as before, and compares with a later revision as "1 → n".
* The result is stored with the totals, so the estimate (`design_quantities`), the comparison of revisions and every export read the totals without knowing about groups. No table, endpoint, screen or migration was added.

## Tests

* Hand check `tests/handcheck/check_groups.py`: for every element and 2, 3, 7 and 40 members, from the engine's result for one member, each bar's total number, total length (total number × cutting length) and mass, the summary by diameter afresh, the total, every quantity, the key results, and the calculation, data, drawing and outcome unchanged; one member without a group exactly the engine's result. 1316 values.
* Unit tests `tests/unit/test_groups.py` (22): the marks' trimming and limits, the field named in an error, the schema and defaults of every element, the argument not changed, one member with its mark, a stopped calculation, the note's dozen marks, the report's quiet fields, a revision saved before groups.
* API tests `tests/api/test_design_groups.py` (5): the elements' defaults, a group saved and estimated, a change of members compared, the schedule workbook, marks that do not match refused.
* Client tests: the schedule and quantities for a group and for one member, the print's quiet fields.

## Limits

* A group is members alike in every input. A member with a different load or size is its own design; nothing checks that the members named really carry the same loads.
* The marks are labels only: they are not linked to a grid or to the column a footing carries.
* The drawing is one member's.
