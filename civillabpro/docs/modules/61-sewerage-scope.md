# Module note: sewerage engineering, the scope of phase 4

Opened 2 January 2027 with the sewer network (SEW-001, note 62). This note is the phase's requirements and scope note, the first step of a phase in the roadmap: what the phase covers, in what order, the codes it works to, and how its elements fit the platform.

## What the phase covers

The roadmap's phase 4:
* sewer network design, to the CPHEEO sewerage manual;
* manholes;
* pumping stations;
* sewage treatment plants: the activated sludge process (ASP), sequencing batch reactors (SBR), moving bed biofilm reactors (MBBR) and upflow anaerobic sludge blanket reactors (UASB);
* reuse planning;
* box and pipe culverts.

The backlog's epic SEW breaks it into items, built one at a time in this order:

| Item | What it designs | Takes from |
|---|---|---|
| SEW-001 sewer network | the gravity sewers of a branched network, reach by reach: flows, bores, slopes, levels, drops, the main sewer's section | a saved water demand: the supply per head, the years, the first year's share of the population |
| SEW-002 manholes and drop connections | each manhole's size by its depth and the bores, the drop connections, the schedule of manholes, the network's quantities into an estimate | a saved sewer network: the manholes' depths and drops |
| SEW-020 sewage pumping station | the wet well by the pumps' cycle, the pumps against the rising main's curve, the rising main | a saved sewer network's outfall: its flows and invert |
| SEW-010 sewage treatment plant | preliminary treatment, primary settling, the activated sludge process | a saved sewer network's outfall: its population and flows |
| SEW-011 to SEW-014 | SBR, MBBR, UASB with post-treatment, and the sludge | the same |
| SEW-030 reuse | the quality each use needs, the tertiary treatment, storage and distribution | a saved treatment plant |
| SEW-040, SEW-041 culverts | a box culvert of one or more cells, a pipe culvert, under a road | |

SEW-003 (SWMM files), SEW-004 (a buried pipe's strength), SEW-005 (a variable n) and SEW-050 (storm water drains) are later items of the same epic.

## How the elements fit

Each item is an element of the design registry (D93), as phase 3's were:
* an engine in `app/modules/sewerage/domain/`, pure;
* the manual's values in the kernel `app/engineering/cpheeo_sewerage.py`, the hydraulics of a sewer running part full in `app/engineering/sewers.py`;
* a registry entry with `discipline="sewerage"`, listed on the **Sewerage engineering** screen (`SeweragePage`, the shared `DisciplinePage` filtered to the discipline);
* saved, revised, approved, reported and archived as any design, a row of `structural_designs`; no endpoint, table or migration of the phase's own.

A scheme's figures pass from one calculation to the next as fields of the form (D97): the water demand (WAT-002) gives the sewer network its supply per head, its first and design years and the first year's share of the population; the network's result data gives its main outfall's manhole, ground and invert levels, population, average flow and the design and present peaks, for the pumping station and the treatment plant. A figure copied so records the design and revision it came from; a saved design still reproduces itself from its own inputs.

The sewer network holds its manholes and reaches as tables of its inputs (D95), as the distribution network does, and is designed in the request: 500 reaches in about 0.1 s. Its geometry (the routes on a map) waits for GIS (phase 7).

The culverts are structural members (a bar schedule, quantities and a drawing), designed to the road codes; which screen lists them is settled when they are built.

## The code set

No code text is read (D53): each code's values are taken as commonly published and cited to the code, or to the manual as a whole where its clause numbers are not confirmed, and listed in the code register to be cross-checked. A code enters the code register and the built-in register of the standards library with the first engine that cites it.

| Code | For | State |
|---|---|---|
| CPHEEO, Manual on sewerage and sewage treatment systems, Part A: Engineering (2013) | the whole phase: the design period, the sewage and its peaks, the infiltration, the sewers' velocities and depth of flow, the manholes, the pumping stations, the treatment processes, reuse | in the code register and the built-in register with SEW-001, not checked; its values cited to the manual as a whole |
| CPHEEO, Manual on water supply and treatment (1999) | the water supplied, through the water demand (WAT-002) | in both registers since phase 3 |
| IS 458, precast concrete pipes | the bores offered by default (the internal diameters commonly made); the pipes' classes for SEW-004 | the bores only, SEW-001; entered with SEW-004 |
| IS 4111 (Part 1), ancillary structures in sewerage systems: manholes | SEW-002 | entered with SEW-002 |
| IS 783, laying of concrete pipes | the bedding and the loads on a buried pipe, SEW-004 | entered with SEW-004 |
| IS 3370 | the water-retaining structures of a pumping station's wet well and a treatment plant's tanks | in both registers since STR-024 |
| IRC 6, loads on road bridges; IRC 112, concrete road bridges; IRC SP 13, small bridges and culverts | SEW-040, SEW-041 | entered with SEW-040 |
| The standards for the discharge of treated sewage notified for sewage treatment plants (`MoEFCC STP Standards:2017`), as the state's pollution control board applies them | SEW-010 to SEW-014, SEW-030 | in the code register and the built-in register with SEW-010, not checked; cited to the notification as a whole, a board's stricter consent entered |
| EPA SWMM's input file (INP) | SEW-003 | a file format, not a code; as EPANET's for WAT-040 |

## What the phase does not do

* Combined sewers and storm water: the sewers are of a separate system; storm drains are SEW-050.
* Sewers running full under pressure, siphons and rising mains within the network: the pumping station's rising main is SEW-020's.
* Loops and overflows: a network with two sewers leaving a manhole is refused (D103).
* The manual's operation and maintenance and management parts (Parts B and C).
