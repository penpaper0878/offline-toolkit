# Module note: circular water tank (STR-073)

Built 31 December 2026; released in 0.13.0 on 1 January 2027. The **RCC circular water tank** (`circular_tank`, engine 1.0.0) is a structural member that rests on the ground: a ground service reservoir or a clear water sump of a circular plan. It designs the wall, the floor, and a domed roof with its ring beam, to IS 3370 (Parts 1 and 2):2009 with the shell theory of IS 3370 (Part 4):1967 and IS 456:2000 for the sections. It works out:
* the wall's ring tension, vertical moment and shear. The wall is analysed as a thin cylindrical shell, fixed at the floor, hinged on it or free to slide on it, and its top is free or held by a roof tied to it;
* two cases: the tank full with no earth outside, and empty with the earth at rest, a surcharge and the groundwater outside;
* the wall's bars:
  * the hoop bars in one to six bands up the wall, alike on both faces;
  * the vertical bars of each face, with extra bars at the foot where its moment needs them;
  * checked for collapse with the ring tension, the width of the cracks (0.2 or 0.1 mm), the stress in service, the least steel of the surface zones, the spacing and the shear at the foot; the empty wall in ring compression;
* a spherical dome by the membrane theory: its compression, its buckling, its imposed load, its least steel and spacing; and its ring beam in direct tension from the dome's thrust;
* the floor's meshes, top and bottom, for the wall's thrust across the floor, and radial extra bars at the wall's foot as far as the moment spreading into the ground needs them;
* the floor against the groundwater's uplift, the empty tank against flotation, and the full tank's net pressure on the ground;
* the pull a tied roof slab takes at the wall's top, for its own design;
* the bar schedule of the whole tank, the quantities with the earthwork, and a drawing: the plan, a section through the tank, the wall's foot and the ring beam.

The diameter, the levels and the number of tanks can be taken from a service reservoir saved in the project, as fields of the form (D97). Only a circular reservoir resting on the ground, a GSR or a sump, can be taken (D98): a rectangular or elevated one is refused with the reason. A reservoir's compartments are as many tanks alike: the members of one design (D99, new here).

The codes are cited "as commonly published" (D53). IS 3370's clause numbers were not compared with a printed copy, so each Part is cited as a whole, and IS 456's clauses by number. Interpretations 306 to 311 are the circular tank's own. It shares 297 to 300 and 302 to 304 with the rectangular tank. The register lists both, and the items to cross-check.

**It is an element of the design registry.** It is a member like the others: it takes the number of members and their marks, and has a bar schedule, quantities and a drawing. It needed no endpoint, table or screen of its own, and no change to the client.

| Item | State |
|---|---|
| STR-073 the circular tank resting on the ground (GSR, sump) | done |
| The shells kernel (`engineering/shells.py`) | done: a cylindrical wall under an axisymmetric pressure solved exactly, its foot fixed, hinged or sliding and its top free or held; a spherical dome's membrane forces, its thrust and its classical buckling pressure; tested against classical solutions |
| The tanks' sections (`structural/domain/tank_sections.py`) | done: a face's bars, a floor's mesh and the extra bars at its edge, the earth at rest and the sheet's materials, moved out of the rectangular tank to be shared; the points that can govern a face (`governing`) |
| D99: a circular reservoir's compartments as the members of one design | done |
| The rectangular tank, engine 1.0.1 | done: the moment about the bars at every point that can govern it ([note 57](57-rectangular-tank.md)) |
| Tanks sharing a wall, in a ring or round a central column; a tapered wall; an elevated tank and its staging; the tank in the earthquake | not done: STR-074, STR-075, STR-078 |
| The dome's bending near its foot, the joints of a hinged or sliding foot | not done: STR-079, STR-080 |

## What it does

**The plan and the levels.**
* The diameter is inside the wall. The wall and the floor each have one thickness, and the floor projects beyond the wall's outer face.
* The floor's top, the full supply level and the wall's top give the wall's height H and the liquid's depth. The wall may be 1 to 10 m high.
* The ground outside gives the earth against the wall. It may stand at the wall's top for a sump buried to its roof.
* The groundwater, when entered, gives its pressure on the wall and its uplift on the floor. The ground cannot be below the floor's underside or above the wall's top, and the groundwater cannot be above the ground.

**The analysis** (interpretation 306).
* The wall is a thin cylindrical shell of radius R to its mid-surface, under an axisymmetric pressure (Poisson's ratio 0.2). Its outward displacement w obeys D w'''' + (E t / R^2) w = p.
* The equation is solved exactly, not read from IS 3370 (Part 4)'s tables of the same theory:
  * the height is cut where the pressure steps or bends;
  * in each part, w is the pressure's share carried as rings plus four waves, two decaying from each end of the part, e^(-beta s) (A cos beta s + B sin beta s), with beta^4 = 3 (1 - nu^2) / (R t)^2;
  * the constants follow from the ends' conditions and from w and its first three derivatives continuous between the parts.
* The foot is fixed by a rigid floor, hinged on it or free to slide. The top is free, or held from moving under a roof tied to it, free to turn.
* The forces follow from w: the ring tension N = E t w / R, the vertical moment M = -D w'' (positive with the outer face in tension), the shear, and the ring moment nu M.
* The sheet gives the shell's parameter H^2 / (D t) of Part 4's tables, beta and beta H, so the solution can be compared with the tables.

**The cases** (interpretation 300).
* Full: the liquid hydrostatic to the full supply level, with no earth outside, as when the tank is tested for watertightness before it is backfilled.
* Empty: the earth at rest, K_0 = 1 - sin phi', on the effective stress, with the groundwater's own pressure below its level and K_0 q for a surcharge.
* Each case is worked in service and, with gamma_f = 1.5 on the liquid and the earth alike, at collapse. A full tank's earth outside relieves its wall, so the two are not combined.

**The wall's bars** (interpretations 297 to 299, 302, 307).
* The hoop bars are outermost on both faces, in bands up the wall. They are alike on both faces and over each band's height:
  * each band is designed for every point within it, each point's ring tension with the ring moment nu M beside it;
  * the far face's bars count in the width of the cracks in direct tension.
* The vertical bars are inside the hoops, uniform round each face:
  * the main bars pass the points above the foot's zone;
  * where they do not pass the points at the foot, extra bars of one size go between them, the smallest that passes. They run from the floor to the height above which the main bars alone pass, then on by d or 12 phi, and not less than L_d (Cl. 26.2.3.1, 26.2.1);
  * the shear at the foot is checked on the bars in tension there, without shear reinforcement (Table 19, with k for a slab).
* Each face's bars are its size at the widest spacing, in 10 mm steps from 100 mm to 3 d or 300 mm, that passes every point. They must pass:
  * collapse, by the moment about the bars with the tension added, or with both faces in tension sharing it;
  * the crack width by IS 456 Annex F with IS 3370's stiffening, the modular ratio halved for creep;
  * the stress in service, not above 0.8 f_y;
  * the least steel of the surface zone: 0.35 per cent, or 0.24 where no dimension exceeds 15 m.
  Of the sizes, the least steel is taken. Each face is designed against the far face's least steel, then checked again with the far face's bars as chosen.
* Each point keeps its own moment with its own tension. Only the points that can govern are kept (`tank_sections.governing`):
  * those that no other point exceeds in both, for the steel, the width of the cracks and the stress;
  * those that no other point exceeds in moment with no more tension, for M_s = M_u - N_u (d - h/2), which falls as the tension rises.
* Where the empty tank's earth puts the wall in ring compression, the concrete alone is checked at collapse: 1.5 N / t <= 0.4 f_ck (Cl. 39.3).

**The dome and its ring beam** (interpretations 308, 309).
* The dome is a spherical cap on the wall's mid-surface, its rise a share of the span. Its radius and the angle of its foot follow.
* Its forces are by the membrane theory, under its weight and finishes on its surface and an imposed load on its plan:
  * N_phi = -g a / (1 + cos phi) - q a / 2;
  * N_theta = g a [1 / (1 + cos phi) - cos phi] - (q a / 2) cos 2 phi.
* The checks:
  * the compression at collapse on the concrete alone, within 0.4 f_ck;
  * buckling: 1.5 (g + q) within a quarter of Zoelly's classical pressure, with the long-term modulus E_c / 2;
  * the imposed load, not less than IS 875 (Part 2)'s for a curved roof without access, as commonly published: 0.75 - 0.52 (h/l)^2 kN/m2, and not less than 0.4;
  * the least steel each way, 0.12 per cent (Cl. 26.5.2.1), its spacing within 5 d and 450 mm (Cl. 26.3.3(b)(2)), and the cover at mid-thickness.
* The bars are one mesh both ways at mid-thickness, as much steel meridionally as round the dome.
* The dome's thrust H = -N_phi cos phi_0 pulls the ring beam, T = H R:
  * the ring beam's bars go round its section, one at each corner and the rest along its sides;
  * they are checked for the tension at collapse, the width of the cracks in direct tension by the bars alone, the stress in service and their clear spacing (Cl. 26.3.2);
  * the wall's top is free beneath it.
* A note says that the dome bends near its foot where the ring beam holds it: it is customary to thicken it there and add bars. The bending is not worked.
* A flat roof, tied to the wall or resting on it, is designed with the slab elements. A tied roof's pull at the wall's top is given in service and at collapse.

**The floor** (interpretations 303, 310).
* The floor rests on the ground. Its weight and the liquid's go straight to the ground, and it is not designed as a slab.
* Its meshes are the least steel of their surface zones (the bottom zone 100 mm on the ground), in the lightest size and spacing within 3 d and 300 mm.
* The wall's foot pushes outward on the floor with the foot's shear. Across the disc, that thrust is a direct tension, the same both ways. Where the two meshes do not carry it at collapse, both are raised by a tenth at a time. The width of its cracks is checked.
* At the wall's foot, the floor's edge takes the wall's base moment, with the thrust as tension. Where the mesh does not carry it, radial extra bars go between the mesh's bars:
  * they run to where the moment, spreading into the floor as into a beam on an elastic foundation (lambda = [k_s / (4 E_c I)]^(1/4)), falls to the mesh's share;
  * they continue by d or 12 phi, and not less than L_d.
* The floor's own weight must hold the uplift by 1.2. It does not span against the uplift; where its weight falls short, a warning asks for a raft or for relief under the floor.

**Flotation and the ground** (interpretation 304).
* The empty tank must outweigh the uplift by 1.2, counting the wall, the floor, the roof and the earth on the projection.
* The full tank's net pressure, its whole weight over the floor's plan less the earth dug out, must be within the safe bearing pressure.

**The detailing** (interpretation 311).
* The hoop bars are rings at the band's spacing or closer, the first half a spacing above the band's foot. A ring longer than the 12 m stock is in as many lengths as it needs, each joint lapped by 2 L_d and not less than 30 phi (Cl. 26.2.5.1(c), the bars in direct tension), and the laps of neighbouring rings are staggered.
* The vertical bars are spaced round each face.
  * With the wall fixed at the floor, they stand on its bottom mesh: the inner face's with their feet outward to the floor's edge, and the outer face's with their feet inward by L_d.
  * Hinged or sliding, they stop at the joint, whose detail is not designed.
  * Under a dome, they run on into the ring beam.
* The floor's meshes are straight chords with the cover at the floor's edge, scheduled at their mean length. The radial extra bars are spaced along the wall's inner face. The top ones turn up the wall's outer face by L_d, and the bottom ones run to the floor's edge.
* The dome's mesh is arcs across the dome at their offsets, run into the ring beam by L_d and scheduled at their mean. The ring beam's bars are rings at its mean radius, lapped as the hoops, with closed links.

**The schedule, quantities and drawing.**
* The schedule covers the wall, the floor, and a dome with its ring beam. A roof slab is scheduled with its own element.
* The quantities are:
  * the concrete of the wall, the floor, the dome and the ring beam;
  * the formwork of both faces of the wall, the floor's edge, the dome's soffit, and the ring beam's sides and its soffit beyond the wall;
  * the steel;
  * the levelling course, the excavation as an exact frustum of a cone and the backfill, from the inputs shared with the footings (EST-011).
* The member's length is the tank's outside diameter.
* The drawing has four views: the plan with the section's cut line; the section A-A through the tank, with the levels; the bars at the wall's foot; the ring beam's section.

**The charts.**
* The ring tension up the wall, full and empty, with a dashed line for the ring alone carrying the liquid, gamma_w (h_w - x) R. The floor takes the rest near the foot.
* The vertical moment up the wall, full and empty. The x axis is not held to start at nought, since the moment changes sign up the wall.

**The sheet.**
* It has nine sections: the materials; the plan and levels; the loads and cases; the wall analysed as a cylindrical shell; the hoop bars; the vertical bars; the dome and its ring beam; the floor; flotation and the ground.
* The notes:
  * the hoop bars alike over each band's height;
  * the dome's bending near its foot;
  * a tied roof's pull, and the roof designed with its own elements;
  * a hinged or sliding foot's joint not designed;
  * warnings for hoops, vertical bars, a floor, a dome or a ring beam that fail at their most, for the floor's uplift, flotation and an overloaded ground.

## Worked example (the defaults)

Sahyadri Nagar's master balancing reservoir, as the service reservoir designs it with a circular plan (WAT-020): two compartments 30.2 m across inside. The defaults design one of them:
* the floor at 605.2 m, the full supply level at 610.0 m and the wall's top at 610.3 m (H = 5.1 m, the liquid 4.8 m deep), the ground at 606.0 m;
* a dome of 125 mm with a rise of an eighth of its span, on a ring beam 600 by 500;
* a wall of 400 mm fixed at the floor, a floor of 400 mm projecting 300 mm, the hoops in three bands;
* M 30, Fe 500, 45 mm cover, cracks to 0.2 mm, phi' 30 degrees, a safe bearing pressure of 150 kN/m2.

Results:
* The shell's parameter H^2 / (D t) is 2.13, beta 0.5266 /m and beta H 2.69: a wall short enough that its foot's hold is still felt at its top.
* 78 of 78 checks are OK. The highest utilisation, 0.992, is the dome's spacing, 310 mm against 5 d.
* Full, in service: the moment at the foot is 49.3 kN m/m with the inner face in tension, and 14.5 up the wall at 2.3 m with the outer face in tension. The foot's shear is 69.4 kN/m. The greatest ring tension is 191 kN/m at 2.98 m, against 274 kN/m that the rings alone would carry there.
* The dome is 32.5 m in radius, its foot at 28.1 degrees: N_phi -83.4 kN/m at the foot, 1.00 N/mm2 at collapse, its pressure at collapse 7.3 kN/m2 against 59.6 kN/m2 allowed. Its thrust of 73.6 kN/m puts 1126 kN in the ring beam.
* Bars:
  * hoops T12 @ 160 on each face in each band (the least steel governs);
  * vertical T12 @ 160 on both faces, with no extra bars at the foot;
  * floor: T12 @ 160 on top and T10 @ 220 below;
  * dome: T10 @ 310 both ways;
  * ring beam: 38 T12.
* The widest crack is 0.192 mm, in the ring beam. The net pressure on the ground is 43.9 kN/m2.
* The tank holds 3438 m3. It takes 636.3 m3 of concrete and 34.2 t of steel (54 kg/m3).

The walkthrough first takes the figures from the rectangular reservoir saved, which is refused with the reason, and the form keeps its own. It then makes two members, thins the wall to 150 mm (82 of 84 checks: the foot's inner face) and thickens it back to 400 mm (78 of 78).

## How it extends the platform

* **No new endpoint, table or screen, and no change to the client.** The element is a registry entry with a domain module (`circular_tank.py`, `circular_tank_detailing.py`), the shells kernel in `app/engineering/` and the tanks' shared sections, all pure. D98's `only` takes a circular GSR or sump, as it took a rectangular one for the rectangular tank.
* **D99.** The hint maps the reservoir's `compartments` to the design's `members` (STR-028). One calculation serves every tank, and the schedule and the quantities are for all of them, as the design groups do for any member.
* **The shells kernel** (`engineering/shells.py`) solves the cylinder exactly in parts. It gives the ring tension, the moment, the shear and the reactions of the foot and the top, and the dome's membrane forces and classical buckling pressure.
* **The tanks' sections** moved from the rectangular tank into `tank_sections.py`, to be shared. The rectangular tank's results were unchanged, byte for byte, in its hand check's ten cases. Its hand check's planted faults now patch the shared module.
* **The clause index** files a module that the tanks share under each element that uses it. Before, the index scanned each engine's file under its own element only, and the shared module's titles fell out.
* **The rectangular tank, engine 1.0.1.** The circular tank's hand check checks every point, and found that the moment about the bars, M_s, was printed too low where a point of less tension had the larger M_s. The rectangular tank's bars and verdicts stood (note 57).
* **Two fixes found while building:**
  * the rectangular tank's extra bars at the floor's edge now cite Cl. 26.2.3.1 with 26.2.1, the general rule for curtailment, not Cl. 26.2.3.3;
  * a circular reservoir's plan rounded up to 0.1 m came out as 30.200000000000003 m, a figure a tank taking it would carry into its inputs. The step's multiple is now rounded to 1e-9 m (data only, no new engine version).

## Limits

* One circular tank resting on the ground, its wall of one thickness. A reservoir of two or more compartments is as many tanks alike (D99). Tanks sharing a wall, in a ring or round a central column, and a tapered or conical wall are not designed (STR-078). An elevated tank and its staging (STR-074) are not designed.
* The earthquake is not worked: neither the liquid's impulsive and convective pressures nor the wall's inertia (IS 1893 (Part 2), STR-075).
* The wall is a thin shell of elastic, uncracked concrete. A fixed foot is held by a rigid floor, whose own turning under the moment is not worked back into the wall.
* The hoop bars are alike on both faces and over each band's height. The vertical bars are uniform round the wall.
* The dome is by the membrane theory. Its bending near the ring beam is not worked; a note says to thicken it and add bars there (STR-079). The ring beam takes the dome's thrust alone, as a tie.
* The joints of a hinged or sliding foot, their dowels, water bars and bearing strips, are not designed (STR-080).
* The floor rests on the ground and does not span. Where the uplift exceeds its weight, a raft, relief or piles are needed (STR-077), and a warning says so.
* A flat roof, its beams and columns are designed with their own elements.
* The method is the limit state with IS 3370 (Part 2)'s crack widths. The working stress method that the code also allows is not offered.
* IS 3370's clause numbers are as commonly published and were not compared with a printed copy (D53). The register lists what to cross-check.

## Tests

* `tests/unit/test_shells.py` (13 tests), the shells kernel:
  * the membrane state of a wall free at both ends;
  * Timoshenko's long tank with a fixed and with a hinged foot;
  * the short wall as a cantilever and as a propped cantilever;
  * the whole wall's equilibrium for every condition of its foot and top;
  * superposition, and continuity where the pressure steps;
  * a held top taking no ring tension;
  * the refusals, and the dome's statics.
* Hand check `tests/handcheck/check_circular_tank.py`: eleven tanks (5464 values), by independent routes:
  * the wall by integrating the shell's equation step by step (fourth-order Runge-Kutta in steps of 4 mm or less), the foot's free values found by shooting to the top's conditions; the whole wall's equilibrium by Simpson's rule;
  * the pressures again, and the points of each face from the forces, every point checked;
  * the sections by bisection and regula falsi on their own equations, Table 19 written out;
  * the bars searched again, scanning down from the widest;
  * the dome and its ring beam from their geometry;
  * the floor stepped in 1 mm;
  * the weights from the outlines and the dome's cap;
  * the take-off from the schedule's rows, and the excavation as a frustum;
  * every check on the sheet.

  The cases cover:
  * the worked example, hinged on the floor and free to slide;
  * a roof tied to the wall;
  * a small open tank, also hinged and tied;
  * a tall wall in six bands;
  * a sump buried in groundwater, which fails the floor's uplift and flotation;
  * the groundwater under the floor, with a sloped pit;
  * tight cracks with Fe 415 and M 35;
  * a large tank of M 40.

  Nine inputs are refused. Twenty-three planted faults are caught:
  * the partial factor 1.4, Poisson's ratio 0.15, the moments 3 per cent low;
  * the least steel of a small tank, the short-term modular ratio, a_cr measured to the bar's surface, k for a thin slab, spacing up to 450 mm, the floor's bottom zone half its thickness;
  * the water 5 per cent heavier, the floor taking no tension, the points cut to those not exceeded in both;
  * the dome against half the classical pressure, its thrust a tenth low, the curved roof's least load with 52 for 0.52, the ring beam's cracks at its closest bars;
  * the earth a fifth heavier, the groundwater at 10 kN/m3, flotation's margin 1.0, the earth on the projection left out;
  * a ring too many in a band, laps of 30 phi, L_d halved.
* `tests/unit/test_circular_tank.py` (17 tests):
  * the worked example;
  * the cases and their pressures, the bands and the heights read;
  * a wall free to slide carrying the liquid as rings, N = gamma (h_w - x) R with no moment;
  * a long wall fixed at the floor against the classical solution: M_0, Q_0 and N(x);
  * a hinged foot and a tied roof;
  * the dome's membrane forces and its ring beam;
  * the groundwater's uplift and flotation;
  * the refusals, and sections that fail warning of it;
  * the outputs: the sheet's sections, the schedule, the quantities and the member's length, the views, the charts;
  * the hint, the detailing's helpers, and a sweep over the roofs, feet, crack widths and bands.
* `tests/unit/test_rectangular_tank.py` tests the cut to the points that can govern, and of 200 random sets, the cut keeping the greatest M_s for any lever.
* `tests/api/test_circular_tank.py`:
  * the element and its hint, with the kinds it takes and its members;
  * a circular sump saved and its figures taken as the client takes them, its two compartments the design's two members;
  * the tank saved, then revised with the groundwater at the ground, which fails the floor's uplift and flotation;
  * an input refused (422);
  * the PDF, Word, schedule workbook, DXF and the estimate's quantities for both members;
  * another organisation's design not found.
  It passes on SQLite and PostgreSQL 16.
* The registry-wide tests take the tank in with the other members:
  * `test_design_groups.py` and the design groups' hand check, over 19 members;
  * `test_reports.py`, Word against the PDF;
  * `test_standards_cited.py`, the clause index, with the shared module filed under both tanks;
  * `test_architecture.py`, purity.
* The walkthrough:
  * opens the tank from the project's ribbon and takes the figures from the rectangular reservoir saved, which is refused with the reason, the diameter unchanged;
  * makes two members, thins and thickens the wall;
  * opens the charts, the section A-A and the calculation, with the members' note;
  * saves the design and downloads its PDF, schedule workbook and DXF.

  Screenshots: `27-circular-tank-charts`, `28-circular-tank-section`, `29-circular-tank-calculation`.
* The desktop smoke test designs the tank in the packaged app.
