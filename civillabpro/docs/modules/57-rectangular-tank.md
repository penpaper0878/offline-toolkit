# Module note: rectangular water tank (STR-024)

Built 31 December 2026; released in 0.13.0 on 1 January 2027. The **RCC rectangular water tank** (`rectangular_tank`, engine 1.0.1) is a structural member that rests on the ground: a ground service reservoir or a clear water sump of one to four compartments side by side. It designs the walls and the floor, to IS 3370 (Parts 1 and 2):2009 with the plate theory of IS 3370 (Part 4):1967 and IS 456:2000 for the sections. It works out:
* the walls' moments and forces, the walls analysed together as plates joined at the corners and where the dividing walls meet the side walls, fixed or hinged at the floor, their tops free or held by a roof tied to them;
* the cases: every compartment full; each full alone; each emptied with three or more; and the tank empty with the earth at rest, a surcharge and the groundwater outside;
* each face's bars in each direction, uniform over the side walls, the end walls and the dividing walls. They are checked for:
  * collapse, with the direct tension that the walls meeting a wall put on it;
  * the width of the cracks (0.2 or 0.1 mm), the stress in service and the least steel of the surface zones;
  * the spacing, and the shear at the base and at the joints;
* the floor's meshes, top and bottom, and extra bars at the walls' feet, as far as the moment spreading into the ground needs them;
* the floor against the groundwater's uplift, the empty tank against flotation, and the full tank's net pressure on the ground;
* the force the roof slab takes as a tie, for its own design;
* the bar schedule of the whole tank, the quantities with the earthwork, and a drawing: the plan, the section across the compartments and the bars at the walls' feet.

The plan, the depth and the levels can be taken from a service reservoir saved in the project, as fields of the form (D97). Only a rectangular reservoir resting on the ground, a GSR or a sump, can be taken: a circular or elevated one is refused with the reason (D98, new here).

The codes are cited "as commonly published" (D53): IS 3370's clause numbers were not compared with a printed copy, so each Part is cited as a whole, and IS 456's clauses by number. Interpretations 296 to 305 and the items to cross-check are in the code register.

**It is an element of the design registry.** It is a member like the others: it takes the number of members and their marks, and has a bar schedule, quantities and a drawing. It needed no endpoint, table or screen of its own.

| Item | State |
|---|---|
| STR-024 the rectangular tank resting on the ground (GSR, sump) | done |
| The plate kernel (`engineering/plates.py`) | done: thin plates by conforming finite elements, walls joined along vertical lines, tested against classical solutions |
| The IS 3370 kernel (`engineering/is3370.py`) | done: flexure with direct tension at collapse, the cracked section and the width of its cracks, the surface zones and the least steel |
| D98: a hint taking only from designs of the kinds it names | done: `only` and `only_why` on an `import_from` hint; the client refuses another kind with the reason, before any field changes, and asks for a design saved before it gave the figure to be saved again |
| The service reservoir's shape and ground level offered | done: `shape`, `ground` in its data (data only, no new engine version) |
| IS 3370 (Parts 1, 2 and 4) in the standards library | done: built-in entries, cited by the tank |
| A circular tank | done: STR-073, its own element ([note 58](58-circular-tank.md)) |
| An elevated reservoir and its staging, the tank in the earthquake | not done: STR-074, STR-075 |

## What it does

**The plan.** The compartments lie side by side across their widths (along x, the side walls running along all of them), and the dividing walls run along their length. The outer walls and the dividing walls each have one thickness, uniform up the height. The floor projects beyond the outer walls' faces, and its edge carries the earth on the projection.

**The levels.**
* The floor's top, the full supply level and the walls' top give the walls' height H and the liquid's depth.
* The ground outside gives the earth against the walls. It may stand at the walls' top for a sump buried to its roof.
* The groundwater, when entered, gives its pressure on the walls and its uplift on the floor.
* The walls may be 1 to 10 m high. The ground cannot be below the floor's underside or above the walls' top, and the groundwater cannot be above the ground.

**The analysis** (interpretation 296).
* Each wall is a thin plate (Kirchhoff's theory, Poisson's ratio 0.2), divided into conforming rectangles of Bogner, Fox and Schmit. The rectangles are square at the joints and grow away from them.
* The joints share a rotation, so the corners' moments come from the analysis, not from balancing one panel's against another's.
* The base is fixed or hinged. The top is free, or hinged under a roof tied to the walls.
* One factorisation serves every case.
* The moments are taken at the nodes. At a fixed edge or a joint they are found by equilibrium, which converges faster there than the curvatures do.

**The cases** (interpretation 300). Every case is worked in service and, with gamma_f = 1.5 on the liquid and the earth alike, at collapse.
* The liquid is hydrostatic to the full supply level.
* The empty tank's earth is at rest, K_0 = 1 - sin phi'. It acts on the effective stress, with the groundwater's own pressure below its level and K_0 q for a surcharge.
* A full tank's earth outside relieves its walls, so the liquid and the earth are not combined.

**The direct tension** (interpretation 301). Each wall pulls on the joints at its ends. Along a wall, the tension between two joints is found by statics from either end, and the greater taken. Each point of a wall, in each case, carries its own moment with its own tension. Only the points that no other exceeds in both are kept.

**The walls' bars** (interpretations 297 to 299, 302).
* A face's bars are its size from 10 to 25 mm (not more than an eighth of the thickness) at the widest spacing, in 10 mm steps from 100 mm to 3 d or 300 mm, that passes every point. They must pass:
  * collapse by the moment about the bars with the tension added, or both faces in tension sharing it;
  * the crack width by IS 456 Annex F with IS 3370's stiffening, the modular ratio halved for creep;
  * the stress in service, not above 0.8 f_y;
  * the least steel of the surface zone: 0.35 per cent, or 0.24 where no dimension exceeds 15 m;
  * the shear without shear reinforcement, at the base on the vertical bars and at the joints on the horizontal bars.
* Of the sizes, the least steel is taken. Each face is designed against the far face's least steel and then checked again with the far face's bars as chosen.
* The vertical bars are outermost, and the horizontal bars inside them.

**The floor** (interpretation 303).
* Its meshes are the least steel of their surface zones (the bottom zone 100 mm on the ground), checked for the walls' thrust across the floor as direct tension.
* At the walls' feet, the edge takes the wall's base moment with its shear; under a dividing wall, half the moment on each side. Where the mesh does not carry it, extra bars of one size go between the mesh's bars.
* The extra bars run to where the moment, spreading into the floor as a beam on an elastic foundation (lambda = [k_s / (4 E_c I)]^(1/4)), falls to the mesh's share. They continue by d or 12 phi, and not less than L_d.
* The floor's own weight must hold the uplift by 1.2; it does not span against the uplift.

**Flotation and the ground** (interpretation 304).
* The empty tank must outweigh the uplift by 1.2, counting the walls, the floor, the roof and the earth on the projection.
* The full tank's net pressure, its weight over the floor's plan less the earth dug out, must be within the safe bearing pressure.

**The detailing** (interpretation 305).
* The vertical bars stand on the floor's bottom mesh with their feet along it.
* At the corners, the inner horizontal bars cross the meeting wall and turn along its outer face. The side walls' outer bars turn round the corners and lap with the end walls'.
* The floor's extra top bars under an outer wall turn up its outer face.
* Runs over the 12 m stock are lapped by 2 L_d, not less than 30 phi, and the laps are staggered.

**The schedule, quantities and drawing.**
* The schedule covers the walls and floor of the whole tank. The roof slab is scheduled with its own element.
* The quantities are:
  * the concrete of the walls and the floor;
  * the formwork of both faces of every wall and of the floor's edges;
  * the steel;
  * the levelling course, excavation and backfill, the inputs shared with the footings (EST-011).
* The member's length is the tank's outside length across the compartments.
* The drawing has five views:
  * the plan, with the section's cut line;
  * the section A-A across the compartments, with the levels and the walls' height;
  * the bars at the feet of a side wall, an end wall and a dividing wall.

**The charts.**
* The vertical moment up the walls, at the middle of each group's first wall: the side wall within the first compartment and the end wall with every compartment full, and the dividing wall with compartment 1 full alone. Profiles that agree within 1 per cent at every height are drawn as one line, named for all their groups. The x axis is not held to start at nought, since the moment changes sign up the wall.
* The horizontal moment along the south wall at mid-height, with every compartment full, through the corners and the dividing walls' feet.

**The sheet.**
* It has nine sections: the materials; the plan and levels; the loads and cases (a numbered table); the walls analysed as plates; the side, end and dividing walls; the floor; flotation and the ground.
* The forces table refers to the cases by number, so its columns fit a page.
* The notes:
  * the roof's tie force;
  * the roof designed with its own elements;
  * the bars uniform over a group;
  * warnings for walls or a floor that fail at the largest bars, for the floor's uplift, flotation and an overloaded ground.

## Worked example (the defaults)

Sahyadri Nagar's master balancing reservoir, as the service reservoir designs it (WAT-020):
* two compartments, 21.8 by 32.7 m inside;
* the floor at 605.2 m, the full supply level at 610.0 m and the walls' tops at 610.3 m (H = 5.1 m, the liquid 4.8 m deep), the ground at 606.0 m;
* a roof slab of 200 mm tied to the walls;
* outer walls of 450 mm, a dividing wall of 400 mm and a floor of 450 mm projecting 300 mm;
* M 30, Fe 500, 45 mm cover, cracks to 0.2 mm, phi' 30 degrees, a safe bearing pressure of 150 kN/m2.

Results:
* The plates have 3180 unknowns, solved once for four cases.
* 95 of 95 checks are OK. The highest utilisation, 0.99, is the shear at the side walls' base.
* In service: the vertical moment at the base is 77.3 kN m/m with the inner face in tension, and 33.9 up the wall with the outer face in tension. The horizontal moment at the corners is 41.8. The walls' direct tension is 61.0 kN/m, the base shear 93.1 kN/m, and the roof's tie 21.3 kN/m (32.0 at collapse).
* Bars:
  * side and end walls: vertical T16 @ 220 inside and T16 @ 250 outside, horizontal T16 @ 250 on both faces;
  * dividing wall: vertical T16 @ 180, horizontal T12 @ 160;
  * floor: T16 @ 250 on top and T10 @ 220 below, with extra T10 bars on top under the outer walls for 1.92 m and below under the dividing wall for 2.72 m.
* The widest crack is 0.183 mm. The net pressure on the ground is 46.2 kN/m2.
* The tank holds 6843 m3. It takes 1123.1 m3 of concrete and 62.9 t of steel (56 kg/m3).

The walkthrough takes the figures from the service reservoir saved and checks them. It then thins the outer walls to 200 mm (87 of 95 checks) and thickens them back to 450 mm (95 of 95).

## How it extends the platform

* **No new endpoint, table or screen.** The element is a registry entry with a domain module (`rectangular_tank.py`, `rectangular_tank_detailing.py`) and the two kernels in `app/engineering/`, all pure.
* **D98.** An `import_from` hint may name the kinds of design it takes from:
  * `only` maps a figure of the design's data to the words it may hold;
  * `only_why` says why another is refused.
  The client's `takeFields` refuses a design of another kind, before any field changes. A design saved before it gave the figure (a reservoir saved before today has no `shape`) is asked to be opened and saved again, as D97 asks for any figure missing, rather than called circular. The dialog still lists every design of the element type, so a refusal says why instead of the design going missing from the list.
* **The service reservoir offers its shape and ground level** in its data, for the hint. A reservoir saved before must be opened and saved again, as D97 says of any figure newly offered.
* **The standards library** has IS 3370 Parts 1, 2 and 4 as built-in entries, and the clause index includes the tank.
* **The design groups' hand check** allows for the unit weight's four places over a size's whole length. The tank's 17.6 km of T10 bars was the first schedule long enough to show the gap.
* **The PDF report** gives a view with the id `section` a narrow box, meant for a member's cross-section. The tank's section across the compartments is `section_aa`, so it takes the page's width.
* **Engine 1.0.1** (with STR-073). The points kept for each face now include those that no other point exceeds in moment with no more tension (`tank_sections.governing`), for the moment about the bars, M_s, which falls as the tension rises (interpretation 297).
  * Engine 1.0.0 kept only the points that no other exceeds in both. Its bars and verdicts stand.
  * Where a point of less tension had the larger M_s, it printed M_s too low. In the worked example, the side walls' horizontal outer bars show 3.79 kN m/m for 2.86, and the end walls' 4.08 for 3.02.
  * The circular tank's hand check, which checks every point, found it. This one checks the points as the engine lists them, so `test_rectangular_tank.py` tests the cut itself.

## Limits

* A rectangular tank resting on the ground, of one to four compartments in a row. An elevated reservoir and its staging (STR-074), compartments in two rows, and walls of varying thickness are not designed. A circular tank is an element of its own (STR-073, [note 58](58-circular-tank.md)).
* The earthquake is not worked: neither the liquid's impulsive and convective pressures nor the walls' inertia (IS 1893 (Part 2), STR-075).
* Each face's bars are uniform over a group of walls. Extra bars at the corners over a lighter field are not worked (STR-076).
* The floor rests on the ground and does not span. Where the uplift exceeds its weight, a raft, relief or piles are needed (STR-077), and a warning says so.
* The base is fixed by a rigid floor, or hinged. The floor's rotation under the base moment is not worked back into the walls.
* The roof slab, its beams and its columns are designed with their own elements. Here the roof holds the walls' tops or rests on them, and its weight bears on the floor and the ground.
* The method is the limit state with IS 3370 (Part 2)'s crack widths. The working stress method that the code also allows is not offered.
* IS 3370's clause numbers are as commonly published and were not compared with a printed copy (D53). The register lists what to cross-check.

## Tests

* `tests/unit/test_plates.py` (14 tests), the plate kernel:
  * Navier's simply supported plate and Timoshenko's clamped plate;
  * the edge moment by equilibrium converging faster than by curvature;
  * a long wall's middle as a cantilever;
  * a square box's corners that do not turn;
  * a box's equilibrium and its joints' balance, and the box mirrored;
  * the edge values recovering a parabola, the mesh's growth and its cap;
  * the largest tank within its work, and the refusals.
* `tests/unit/test_is3370.py` (17 tests): the steel with direct tension at both eccentricities, the cracked section, the crack widths in flexure and in tension for both limits, the surface zones and the least steel.
* Hand check `tests/handcheck/check_rectangular_tank.py`: ten tanks (3417 values), by independent routes:
  * the walls by finite differences: a quarter of a one-compartment tank unfolded at the corner, the thirteen-point molecule, two grids extrapolated by Richardson's rule;
  * the middle of a long wall as a beam, by the unit load method with Simpson's rule;
  * the sections by bisection and regula falsi on their own equations;
  * the bars searched again, scanning down from the widest;
  * the floor stepped in 1 mm;
  * the weights from the outlines;
  * the take-off from the perimeters and the schedule's rows;
  * every check on the sheet.

  The cases cover:
  * the worked example;
  * a square tank, fixed and hinged on the floor;
  * a long tank, its roof tied;
  * a long open tank, without and with the earth, the groundwater and a surcharge;
  * a sump buried to its top;
  * three compartments in groundwater;
  * tight cracks with Fe 415 and M 35;
  * four large compartments.

  Seven inputs are refused. Seventeen planted faults are caught:
  * the partial factor 1.4, Poisson's ratio 0.15;
  * no direct tension in the walls;
  * the least steel of a small tank, the short-term modular ratio, a_cr measured to the bar's surface;
  * k for a thin slab, spacing up to 450 mm, the floor's bottom zone half its thickness;
  * the water 5 per cent heavier, the earth a fifth heavier, the groundwater at 10 kN/m3;
  * flotation's margin 1.0, the earth on the projection left out;
  * laps of 30 phi, a bar too many, L_d halved.
* `tests/unit/test_rectangular_tank.py` (17 tests):
  * the worked example;
  * the cases and their loads;
  * the earth at rest with the groundwater and a surcharge;
  * the points cut to those that can govern, and of 200 random sets, the cut keeping the greatest M_s for any lever;
  * a square tank's symmetry;
  * a long open wall's middle as a cantilever;
  * the uplift and flotation;
  * a hinged base and a resting roof;
  * the refusals, and a failure of the plates stopping the engine;
  * walls too thin failing with a warning;
  * the outputs: the sheet's sections, the schedule's marks, the quantities and the member's length, the views, the charts, their merged profiles and notes;
  * the hint, the detailing's helpers, and a sweep over one to four compartments.
* `tests/api/test_rectangular_tank.py`:
  * the element and its hint with the kinds it takes;
  * a sump saved and its figures taken as the client takes them;
  * the tank saved and its source recorded, then revised with the groundwater at the ground, which fails the floor's uplift and flotation;
  * an input refused (422);
  * the PDF, Word, schedule workbook, DXF and the estimate's quantities;
  * another organisation's design not found.
* The registry-wide tests take the tank in with the other members:
  * `test_design_groups.py` and the design groups' hand check, over 18 members;
  * `test_reports.py`, Word against the PDF;
  * `test_standards_cited.py`, the clause index;
  * `test_architecture.py`, purity.
* Client `src/components/TakeFrom.test.tsx`: a figure taken only from a design of the kind named. A rectangular sump is taken; a circular reservoir and an ESR are refused with the reason, and the default reason given where the hint gives none; a design without a shape is asked to be saved again.
* The walkthrough:
  * opens the tank from the project's ribbon and takes the figures from the service reservoir saved, checking six fields;
  * thins and thickens the walls;
  * opens the charts, the section A-A and the calculation;
  * saves the design and downloads its PDF, schedule workbook and DXF.

  Screenshots: `24-rectangular-tank-charts`, `25-rectangular-tank-section`, `26-rectangular-tank-calculation`; `docs/screenshots/rectangular-tank.png`.
* The desktop smoke test designs the tank in the packaged app.
