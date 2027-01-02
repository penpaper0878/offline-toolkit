# CivilLabPro OS: roadmap

The platform is built one module at a time. A module is done when its engines are hand-checked, its tests pass on both database engines, and it is reachable from the shell. Nothing is listed as done on the strength of a screen alone.

Phases are ordered by what the next one needs, not by size. No dates are given: each phase is planned when the one before it closes.

## Phase 1: platform core and structural design (done at 0.4.0)

| Item | State |
|---|---|
| Architecture, schema, roadmap, backlog, code register, project memory | done |
| Identity: organisations, users, JWT sessions, roles, audit trail | done |
| Projects | done |
| Shell: ribbon, sidebar, document tabs, command palette, calculator, shortcuts, themes, PWA | done |
| Dashboard (projects, design status, activity) | done |
| Engineering kernel: calculation sheet, IS 456 rules, drawing model | done |
| Beam engine (rectangular; simply supported and cantilever; flexure, shear, torsion, deflection, detailing) | done, engine 1.0.0 |
| Reports: PDF calculation, Excel bar schedule, DXF drawing | done |
| Revisions and approval | done |
| Section analysis kernel (strain compatibility, Cl. 39.1) | done |
| Column (axial load with biaxial bending, slenderness, ties) | done, engine 1.0.0; clauses not compared with a printed copy |
| Charts in the result contract (interaction diagrams) | done |
| Slab rules kernel (Tables 12, 13, 26, 27; Annex D) | done |
| Slab (one-way, two-way to Annex D, torsion steel) | done, engine 1.0.0; Table 26 rows not all compared with a printed copy |
| Isolated footing (uniform depth; plan, shear, central band, anchorage, bearing) | done, engine 1.0.0 |
| Beam extensions: flanged sections (T, L), continuous beams (Tables 12 and 13), curtailment and stirrup zones, anchorage at supports | done, beam 1.3.0 and continuous beam 1.2.0 |
| Continuous beams of any spans and point loads (elastic analysis, Cl. 37.1.1 redistribution); U-hooks | done at 0.5.0, beam 1.4.0 and continuous beam 1.5.0 |
| Face moments at monolithic supports; cantilever ends of continuous beams | done at 0.6.0, continuous beam 1.6.0 |
| Supports of their own widths (continuous beams, elastic method) | done at 0.7.0, continuous beam 1.7.0 |
| Spans of their own sections (STR-048); the coefficient method on the per-span pipeline (STR-043) | done at 0.9.0, continuous beam 1.8.0 and 2.0.0 |
| The beam's deflection and crack width by calculation, Annex C and F (STR-018) | done, beam 1.5.0 |
| The continuous beam's deflection and crack width by calculation, Annex C-2 with Table 25 (STR-068) | done, continuous beam 2.1.0 |
| The slab's deflection and crack width by calculation, on a metre strip (STR-069); each panel of a floor of slab panels on its moments after Cl. 24.4.1 (STR-070) | done, slab 1.1.0, slab panels 1.2.0 |
| IS 13920 ductile detailing | planned (needs frame context) |

Exit: beam, column, slab and isolated footing designed, hand-checked and issued from one workspace. Met at 0.3.0; the beam extensions followed at 0.4.0. The comparison of the clauses with the printed code (STR-009) was dropped by the owner on 9 December 2026.

## Phase 2: platform completion, estimation and standards library

* Desktop shell (Electron) for Windows and Linux on the single-process backend with SQLite; installer. **Done at 0.5.0** (installers not code-signed, by the owner's decision; auto-update and macOS later).
* Backup and restore; projects exported and imported between installations. **Done at 0.6.0** (`docs/OPERATIONS.md`).
* Files and document control; object storage port (**files done at 0.11.0**, PLAT-012: a project's files in a folder or an S3-compatible bucket, in the archive and the backup; **document control done**, PLAT-013: a project's register of documents and revisions, and its transmittals). Word export of reports (**done at 0.9.0**, PLAT-016), with the organisation's letterhead (PLAT-017).
* Per-project membership (**done at 0.9.0**, IDN-010) and custom roles per organisation (**done at 0.13.0**, IDN-011); OIDC single sign-on (**done at 0.13.0**, IDN-013); refresh token in an httpOnly cookie (**done at 0.9.0**, IDN-012); invitations and password reset by link, mailed or handed over (**done at 0.9.0**, IDN-014); limits per address on sign-in, beside the account lockout (**done at 0.11.0**, IDN-016); two-factor sign-in with an authenticator app, and a page for one's own account (**done at 0.13.0**, IDN-015).
* Job queue (Redis, Celery) and WebSocket notifications. **Deferred to the first work that takes seconds** (D11; ARCHITECTURE): phase 3 opened on 26 December 2026 without them, and the distribution network (WAT-030) did not need them, its largest solving in about 10 ms in the request (D95). Nor did the EPANET import (WAT-040): the largest network it brings, 3,000 junctions, solves in about 2 s and reports in seconds (D96). An extended period simulation (WAT-041) or reports made in batches may be the first.
* **Standards library**: register of IS, IRC, CPHEEO, MoRTH and NBC with status and amendments; clause index; search; bookmarks; organisation notes. **Done for 0.8.0** (STD-001 to STD-003): the register with the built-in entries for the standards the engines cite, the engines' clause index, references in calculations opening their clause and the designs citing it, search, notes and bookmarks; no code text shipped. **At 0.9.0**: hits in Ctrl K search, amendments in the import and export, reminders of status checks over a year old (STD-004, STD-006, STD-007). Other publishers' references are parsed when an engine first cites them (STD-005).
* **Quantity estimation**: SOR import (CPWD DSR, MoRTH, GWSSB, Gujarat R&B first), rate analysis, BOQ, abstract and detailed estimates, measurement book, running and final bills. Quantities flow in from designs. **Schedules, analyses (repriced from a new schedule, the estimates priced from them offered the new rates, EST-010), estimates with footings' earthwork (the levelling course, working space and side slopes entered, EST-011) and a history of revisions compared item by item, each change with its reason (EST-012), the measurement book and bills done for 0.8.0** (EST-001 to EST-008; the organisation imports its own schedule, none is shipped).
* Remaining structural members: combined footing (**done at 0.6.0**; column moments at 0.7.0, moments across at 0.9.0), strap footing (**done at 0.7.0**), trapezoidal footing (**done at 0.9.0**), pile cap (**done at 0.12.0**, STR-021; top bars for piles in tension and side-face bars **done at 0.13.0**, STR-051; three piles in a triangle **done at 0.13.0**, STR-050; a cap for two columns **done at 0.13.0**, STR-065; three or four columns in a line **done at 0.13.0**, STR-072), staircase (one flight spanning along its length **done at 0.12.0**, STR-022; stairs spanning across **done at 0.13.0** (STR-055), the landings across as slabs **done at 0.13.0** (STR-056), a whole dog-legged stair **done at 0.13.0** (STR-057), an open-well stair **done at 0.13.0** (STR-058), a quarter-turn stair and four flights **done at 0.13.0** (STR-059)), retaining wall (the cantilever wall **done at 0.12.0**, STR-023; the passive pressure in front and a shear key **done at 0.13.0**, STR-053; a water table behind the wall **done at 0.13.0**, STR-054; the earthquake by Mononobe and Okabe **done at 0.13.0**, STR-061; layered or cohesive soils **done at 0.13.0**, STR-062; a thinner, wider base where it costs less **done at 0.13.0**, STR-060; the counterfort wall **done at 0.13.0**, STR-052; the earthquake with a water table **done at 0.13.0**, STR-063; layers and cohesion under a slope and layers in the earthquake **done at 0.13.0**, STR-064; the counterfort wall in the earthquake **done at 0.13.0**, STR-066; a cohesive soil in the earthquake **done at 0.13.0**, STR-067). Punching with the moment's share carried by shear on the perimeter, for the isolated, combined and trapezoidal footings: **done at 0.10.0** (STR-049). The isolated footing's bending and shear from the linear pressure under moments: **done at 0.11.0** (STR-035). One design for several members of one size, the schedule and quantities for all of them: **done at 0.11.0** (STR-028). Circular columns with a helix or circular ties: **done at 0.11.0** (STR-029). Sloped and stepped isolated footings: **done at 0.11.0** (STR-034). A floor of slab panels with the support moments of adjacent panels made equal (Cl. 24.4.1): **done at 0.11.0** (STR-033).

Exit: a consultant can design a building frame's members, price them against a state SOR and issue the estimate, on a laptop with no network.

## Phase 3: water engineering

Population forecast (**done at 0.13.0**, WAT-001, 26 December 2026: five methods of the CPHEEO manual, Table 2.1's design periods, one method or the mean adopted; an element of the design registry, which serves every discipline, D93), water demand and fire demand, peak factors (**done at 0.13.0**, WAT-002, 26 December 2026: Tables 2.2 and 2.3, Cl. 2.2.8, losses, the peak factors and intermittent supply; its populations taken from a saved forecast, D94); transmission main (**done at 0.13.0**, WAT-010, 26 December 2026: pumped or by gravity, Hazen-Williams or Darcy-Weisbach, the economical diameter by present worth, the hydraulic gradient and pressures along the route, the surge by Joukowsky or Michaud; its demand taken from a saved water demand); distribution network with HGL and EGL (**done at 0.13.0**, WAT-030, 30 December 2026: the gradient method in the request, the residual heads, velocities and least sizes checked, the gradient and energy line to the critical junction, D95); EPANET import and export (**done at 0.13.0**, WAT-040, 31 December 2026: a network read from an INP file and written as one through the registry, up to 20 reservoirs, 3,000 junctions and 4,000 pipes, D96); pump selection (**done at 0.13.0**, WAT-050, 31 December 2026: pumps alike in parallel or series against the system's curve at the water's lowest and highest levels, the preferred region, NPSH, the motor and the standby, the energy; the main's figures and the sump's or the intake's levels taken from saved designs, D97); an extended period simulation (**done at 0.13.0**, WAT-041, 1 January 2027: the network through a day or up to a week, its tanks filled and drawn, the demand by patterns, pumps and valves changed by their controls, EPANET's method tested against EPANET 2.3; the residual heads, velocities, tanks and pumps checked at every time, and the energy; an element of its own reading and writing EPANET's files, D101; the network taken from a saved distribution network, rule-based controls, tank curves, tariffs, pressure-driven demand and water quality, WAT-043 to WAT-048, later); ESR, GSR and sump (**done at 0.13.0**, WAT-020, 30 December 2026: the balancing storage by the mass curve, the fire and breakdown reserves, the compartments, the levels against the critical point and an ESR's staging; the demand taken from a saved water demand) and the intake well (**done at 0.13.0**, WAT-021, 30 December 2026: the ports in tiers with bar screens for the entrance velocity, the well's diameter for the detention, the pumps and the ports, the floor and deck levels; the demand taken from a saved water demand); rectangular and circular tanks to IS 3370 (rectangular **done at 0.13.0**, STR-024, 31 December 2026: a GSR or sump of one to four compartments, the walls analysed together as plates, flexure with direct tension, the crack widths and the least steel, the floor, flotation and the ground; its plan and levels taken from a saved service reservoir, D98; circular **done at 0.13.0**, STR-073, 31 December 2026: the wall a cylindrical shell solved exactly, fixed, hinged or sliding at the floor, the hoops in bands, a dome and its ring beam, the floor's meshes for the wall's thrust; its diameter, levels and members taken from a saved circular service reservoir, D99; the elevated reservoir and its staging, STR-074, and the earthquake, STR-075, later); treatment plant units (**done at 0.13.0**, WAT-060, 1 January 2027: a cascade aerator, the alum, flash mixers, clariflocculators, rapid gravity filters with their underdrains, backwash and troughs, and chlorination, for one design flow; the plant's capacity and the year the demand reaches it; one element for the whole plant, D100; the demand taken from a saved water demand; other settling and filters, the hydraulic profile, the sludge and the chemical house, WAT-061 to WAT-065, later).

## Phase 4: sewerage engineering

Opened 2 January 2027 with its scope note and code set (module note 61; the backlog's epic SEW).

Sewer network design (CPHEEO sewerage manual) (**done**, SEW-001, 2 January 2027: a branched network of gravity sewers, up to 600 manholes and 500 reaches, designed reach by reach from the heads down; the flows with the peak factor for the population served and the infiltration, the bores and slopes by Manning's formula part full, the self-cleansing velocities and flushing at the heads, the levels, drops and drop connections, the cover, depth and spacing of manholes, the main sewer's section; the supply per head and the years taken from a saved water demand; an element of the design registry in the new sewerage discipline, D103), manholes (**done**, SEW-002, 2 January 2027: the manhole schedule of a saved sewer network, each chamber by its depth and the benching beside its largest sewer to IS 4111 (Part 1), the benching, steps, working chamber and access shaft, the drop connections, the schedule of manholes, and the network's quantities, the pipes by bore, the trenches' excavation by stages of depth, bedding, backfill, manholes, covers and steps, as lines of the design's own that price an estimate's items, D104), pumping stations (**done**, SEW-020, 2 January 2027: the sewage pumping station at a saved sewer network's outfall, its pumps for the peak 15 years on and its wet well for 30; the start and stop levels below the incoming sewer, the pumps in parallel on their curve against the rising main's with every number running, the wet well's plan by the lead pump's cycle and the detention at the first year's average flow, the main's velocities, the surge of a power failure and the energy), STP process design (the activated sludge process **done**, SEW-010, 2 January 2027: the treatment plant at a saved sewer network's outfall for the flows 15 years on; screens, grit channels held by proportional weirs, primary settling for the conventional process, the aeration tanks by the sludge age and the MLSS with Monod's kinetics, the return and waste sludge, the oxygen, air and blowers, the secondary tanks, the effluent against the standards notified for sewage treatment plants, and the plant's capacity; SBR, MBBR, UASB: SEW-011 to SEW-013, the sludge SEW-014), reuse planning (SEW-030). Box and pipe culverts (SEW-040, SEW-041).

## Phase 5: highway engineering

Flexible pavement (IRC 37), rigid pavement (IRC 58), horizontal and vertical curves, superelevation (IRC 38, IRC 73), cross sections and earthwork, drainage (IRC SP 42), road inventory, MoRTH specification references.

## Phase 6: laboratory information management

Sample register; tests for concrete, cement, steel, aggregate, soil, bitumen, bricks, paver blocks and tiles with code limits; pass and fail; NABL report format; QR verification; digital signature.

## Phase 7: GIS

Map interface (MapLibre GL), PostGIS layers, import and export of Shapefile, GeoJSON, KML and DXF, satellite base maps, utility networks linked to the water and sewer models, land parcels, road network.

## Phase 8: project management

Gantt schedule and dependencies, resources and equipment, inventory, DPR, RFI, daily progress, quality and safety inspections, document control workflows.

## Phase 9: AI assistant

Retrieval over the standards library with citations; calculation review using the kernel's engines as tools; drafting of DPRs, technical notes and BOQ descriptions; drawing review. Built last because it depends on the library, the engines and the document store all existing.

## Later

Android and iOS clients on the same API; 3D model viewer (Three.js) and BIM exchange (IFC); frame analysis.

## How a phase is run

1. Requirements and scope note for the module, with its code set.
2. Codes confirmed and recorded in the code register (edition, amendments, clauses used, interpretations).
3. Domain engine with its worked example, then an independent hand check.
4. API, persistence and migration.
5. Screens, on the shared shell and components.
6. Tests at every level; browser walkthrough.
7. Documents updated: module note, backlog, project memory.
