# Module note: sewer network (SEW-001)

Built 2 January 2027, for 0.14.0. The first element of sewerage engineering (phase 4, note 61), the **Sewer network** (`sewer_network`, engine 1.0.0). It designs the gravity sewers of a branched network reach by reach, from its heads down to its outfalls:
* the flows: each reach's sewage from the population it serves, at the peak factor for that population, with the infiltration and any other flow, in the design year and the first year of the scheme;
* the sewers: each reach's bore and slope, by Manning's formula for a pipe running part full, for the depth of flow and the velocities allowed;
* the levels: the inverts down the network, the drops at the manholes and the drop connections;
* the main sewer's longitudinal section.

The checks: the design period, the depth of flow, the self-cleansing velocities at the design and present peaks, the greatest velocity, the least bore, no sewer smaller than one arriving, the spacing of manholes, the cover over the crowns and the depth to the inverts.

It follows the CPHEEO Manual on Sewerage and Sewage Treatment Systems (2013, Part A: Engineering), its values cited to the manual as a whole, as commonly published (D53). Interpretations 332 to 339 and the items to cross-check are in the code register.

**It is an element of the design registry (D93), the first of the sewerage discipline.** No endpoint, table or screen of its own: the **Sewerage engineering** screen is the shared discipline page filtered to it. It is a calculation, not a member:
* it is saved, revised, approved, reported, compared and archived as any design is;
* it has no bar schedule, take-off or drawing: asking for them answers 409 "A sewer network has no bar schedule: it is a calculation, not a member."

| Item | State |
|---|---|
| SEW-001 sewer network | done |
| D103: a branched network, each reach's bore for the slope the ground and the self-cleansing velocities give, the heads flushed | done |
| The kernels: a sewer part full (`engineering/sewers.py`), the manual's values (`engineering/cpheeo_sewerage.py`) | done |
| The supply per head, the years and the first year's share taken from a saved water demand (D97) | done: the demand's data gained `first_year`, `last_year` and `first_share_pct` |
| The CPHEEO sewerage manual in the standards library | done: the built-in register and the clause index |
| The sewerage screen, the module map and the sidebar | done |
| Manholes' sizes, the drop connections' details, the quantities | SEW-002 |

## What it does

* **Inputs.**
  * **Scheme**: the network's name, the first year of the scheme (2028) and the design year (2058).
  * **Flow**:
    * the source of the supply, filled when the figures are taken from a water demand;
    * the water supplied per head, the losses excluded (135 lpcd), and the share reaching the sewers (80 per cent);
    * the first year's population as a share of the design year's (64.44 per cent, the water demand's 2028 over 2058);
    * the peak factor, blank for that of the population each reach serves;
    * the infiltration, per kilometre of sewer (5,000 L/km/d) or as a share of the average flow.
  * **Sewers**: the pipe material (reinforced concrete, n 0.013) or an n entered; the bores offered (IS 458's commonly made internal diameters, 150 to 1,800 mm); the least bore (200 mm); the depth of flow at the peak (0.8 of the bore); the self-cleansing velocities (0.6 m/s at the present peak, 0.8 m/s at the design peak); the greatest velocity (3.0 m/s); the steepest slope sought for the self-cleansing velocities (1 in 100).
  * **Levels**: the least cover over a crown (1.0 m), the greatest depth to an invert (6 m), crowns or inverts matched at a manhole, and a fall through each manhole.
  * **Network**: the manholes, each an ID and its ground level (up to 600), and the reaches (up to 500), each its ID (blank: its row's number), the manholes it runs from and to, its length, the population it takes in along its length in the design year, any other flow at its head and a bore entered where it is not to be designed. IDs are text as in EPANET and SWMM.
  * A network that is not a tree draining down is refused, with the reason: a manhole or reach named twice, a reach from a manhole to itself or to one not entered, two reaches leaving a manhole, a manhole no reach joins, a loop, or a reach carrying nothing at the design peak.
* **Scheme.** The design period against the manual's 30 years for sewers, checked; the manholes and reaches, the heads and the outfalls, and the length of sewer.
* **Flows.** The sewage per head, q = r w; for the reach into the main outfall the population served, the average flow Q_a = P q / 86 400, the peak factor, the infiltration and the design peak Q_d = k Q_a + Q_i + Q_o, and the same for the first year (interpretations 332, 333). A table of every reach: its population taken in and served, peak factor, average, infiltration, other flow, and both peaks.
* **Sewers.** The material's n, the bores offered, the limits, the rule for a bore and a slope (interpretation 336), and for the outfall's reach its velocity and discharge running full, the share of the full discharge, the depth of flow by the central angle and the velocity at both peaks (interpretation 334). A table of every reach's bore, slope, full velocity and discharge, depths and velocities at both peaks, and whether it is self-cleansing or flushed; and the lengths of sewer by bore. Checked: the greatest depth of flow, the least velocities at both peaks of the reaches not flushed, the greatest velocity, the least bore, no sewer smaller than one arriving, and the longest reach against the spacing of manholes for its bore.
* **Levels.** The cover, the sewers matched at a manhole, the outfall reach's inverts and cover worked out (interpretation 337), and a table of every reach's ground and inverts at both ends and the cover over its crown. Checked: the least cover.
* **Manholes.** A table of every manhole: its ground, the invert leaving, the lowest arriving, the drop, the depth and its kind (head, through, junction, drop or outfall). Checked: the greatest depth to an invert (interpretation 338). The drop connections counted.
* **Main sewer.** From its head to the main outfall: each manhole's distance, ground, inverts in and out, the bore leaving and the depth (interpretation 339).
* **Notes.**
  * the worked example's ground levels and populations are illustrative;
  * the reaches flushed, too small a flow for the self-cleansing velocities within the steepest slope sought (interpretation 335);
  * the drop connections, each reach into its manhole and the drop;
  * a reach whose bore cannot carry its peak within the depth of flow at a velocity within the greatest, offered or entered;
  * manholes deeper than the greatest depth, with a pumping station or a route on lower ground to be considered;
  * reaches longer than the spacing of manholes for their bores, manholes to be added.
* **Key results.** The design and present peaks at the main outfall, the largest bore, the greatest depth to an invert and its manhole, the reaches flushed and the drop connections.
* **Chart.** "Longitudinal section of the main sewer": the ground, the crown, the water at the design peak (dashed) and the invert against the distance from the head, a drop a step in the invert; one axis, in metres.
* **Offered to the next designs (D97).** The main outfall's manhole, ground and invert levels, population served, average flow and design and present peaks, and every outfall's, for the sewage pumping station (SEW-020) and the treatment plant (SEW-010).
* **Outputs.** The calculation sheet, the checks, the chart, and the PDF and Word reports. No bar schedule, take-off or drawing.

## Worked example (the defaults)

Zone 1 of Sahyadri Nagar, the water supply's town: a trunk of eleven reaches from MH1 to the outfall at MH12, and three branches joining it, A from MH13 at MH4, B from MH16 at MH8 and C from MH20 at MH10. Twenty reaches of 30 m, 600 m of sewer, serving 8,850 persons in 2058 (illustrative ground levels and populations). At 80 per cent of 135 lpcd, 108 lpcd reaches the sewers.

* **The flows at the outfall:** 11.06 L/s on average, at the peak factor 3.0 for 8,850 persons, with 0.035 L/s of infiltration for the 600 m: **33.22 L/s** at the design peak in 2058; 5,703 persons in 2028, **21.42 L/s** at the present peak.
* **The sewers:**
  * the trunk is 200 mm from MH1 to MH8 and **250 mm** below it; every branch is 200 mm;
  * reaches 1 to 3, at the trunk's head, follow the ground at 1 in 100 and are flushed: reach 1's 1.31 L/s would need 1 in 27 for 0.8 m/s;
  * across the flat ground from MH4 to MH8 the trunk is laid at its self-cleansing slopes, 1 in 148 to 1 in 199, and deepens;
  * the outfall's reach 11 is 250 mm at 1 in 247, the slope that brings it to the least cover at MH12; it runs 0.73 full at the design peak, the greatest depth of flow;
  * branch B comes down steep ground at 1 in 33 to 1 in 56, at 0.92 m/s in reach 17, the greatest velocity;
  * reaches 1, 2, 3, 12, 13, 15, 19 and 20, at the heads, are flushed; the least velocity of the rest is 0.80 m/s at the design peak (reach 9) and 0.71 m/s at the present peak (reach 4).
* **The levels:** the deepest manhole is **MH8, 1.87 m** to its invert, where branch B enters by a **drop connection of 0.66 m**; the outfall's invert is 583.100 m, 1.25 m down.

OK, 10 of 10 checks. Notes: the figures are illustrative; eight reaches flushed; the drop connection at MH8.

Changes that fail checks:
* The greatest depth held to 1.5 m: MH8's 1.87 m is too deep, and MH7, MH8 and MH9 are named, a pumping station or a route on lower ground to be considered. Not OK, 9 of 10.
* Reach 11 entered at 150 mm: laid at 1 in 20 to carry its peak, it is smaller than the least bore and than the 250 mm arriving, and the outfall is 2.63 m deep. Not OK, 8 of 10.
* A design year of 2048: 20 years against the manual's 30. Not OK, 9 of 10.
* Reach 1 of 45 m: longer than the 30 m spacing of manholes for a 200 mm sewer, a manhole to be added. Not OK, 9 of 10.

Other choices: inverts matched, the deepest manhole is 1.82 m; a cover of 1.2 m, 2.07 m; the self-cleansing velocities sought up to 1 in 60, reach 3 is no longer flushed and MH8 is 2.36 m deep. Taken from a water demand of 150 lpcd, the outfall takes 36.91 L/s and its last two reaches are 300 mm.

## How it extends the platform

* **D103: the network's design rules.** A branched network of gravity sewers, one sewer leaving each manhole, designed in the request from the heads down. Each reach takes the least bore offered that carries its peak at the slope the ground and the self-cleansing velocities give, rather than the least that carries it at any slope. The reaches at the heads, whose flows are too small for the self-cleansing velocities within the steepest slope sought, are laid no steeper and flushed.
* **The kernel for a sewer part full** (`engineering/sewers.py`, pure): the wet area and hydraulic radius as fractions of the full bore's by the central angle; the velocity and discharge ratios; the depth of the greatest discharge (0.938 of the bore, 1.076 times the full discharge); the depth that carries a flow and the depth of a wet area, on the rising branch; the slope that fills a bore to a depth, and the slope at which a flow reaches a velocity.
* **The manual's values** (`engineering/cpheeo_sewerage.py`, pure): the design period, the sewage's share of the water, the peak factors, the velocities, the depth of flow, the drop for a drop connection, the spacing of manholes, Manning's n by material and the bores offered.
* **The water demand's data** gained the first and last years and the first year's share of the population, figures it already held, so no new engine version (D97).
* **The distribution network's distance ticks** moved to a shared helper (`engineering/charts.py`), used by both networks' sections.
* **The sewerage discipline:** the registry's disciplines are structural, water and sewerage; the client's discipline type, the module map (sewerage available, at `/sewerage`), the sidebar and the route. The water screen's list of what comes next now names the backlog's later items, the roadmap's water calculations being all built.
* **The standards library:** the CPHEEO sewerage manual in the built-in register, "not checked", and the clause index's scan of the sewerage domain.

## Validation

* **Hand check** (`tests/handcheck/check_sewer_network.py`), by other routes than the engine's: the flows summed over the reaches found above each reach; a pipe part full by the half angle from the vertical, the discharge's peak from its own condition and the depths by a safeguarded Newton's method; a bore's fit from the velocity at the greatest depth; the reaches designed by recursion up the network, each slope found by a search over whole numbers; the design then shown to keep its rules; the levels, drops, kinds and drop connections; the main sewer walked up from the outfall. 28 networks, among them inverts matched with a fall, the infiltration as a share, plastic pipes, a zone ten times as large and a town of eight lakh, bores entered larger, smaller and too small, flat ground too deep, two outfalls, other flows, steep ground held to 2 m/s, text IDs entered from the outfall up, a zone flushed throughout and a zone just past a step of the peak factor: 23,666 values agree.
* **Unit tests:** the kernel (`tests/unit/test_sewers.py`, 14: the geometry full and half full, the peaks of the discharge and the velocity, the depths inverting the ratios, the slopes for a depth and a velocity, a share no depth carries and a flow that would surcharge, the manual's bands, the ticks of a distance); the engine (`tests/unit/test_sewer_network.py`, 40: the worked example and its tables, each refusal, crowns and inverts, a bore too small, failing checks and their notes, a zone flushed throughout, the present peak the greater, inputs cited as entered, two outfalls, text IDs and a long list, the water demand's figures, a random sweep of networks, a network at the limits designed in the request, the report's inputs).
* **API tests** (`tests/api/test_sewerage.py`): the registry lists the element with its discipline, limits and hint; a network taken from a saved water demand, saved, revised, refused with its reason, reported in PDF and Word, refused a schedule and a drawing, filed under the manual in the standards library, and kept from another organisation.
* **Client test:** the sewerage screen offers the sewer network in the project chosen, under its code, and lists what joins it next.

## Limits

* A branched network of gravity sewers: no loops, no overflows, no sewers running full, no rising mains. A pumping station where the sewers would be too deep is SEW-020.
* One share of the design year's population for the first year, for the whole network; the storm water excluded.
* Manning's formula with n the same at every depth; circular bores only; one depth of flow for every bore (SEW-005).
* The manholes' sizes, the drop connections' details and the quantities are SEW-002; a buried pipe's strength SEW-004; SWMM files SEW-003.
* The manual's values are as commonly published, cited to the manual as a whole (D53).

## Files

* `backend/app/engineering/sewers.py`, `cpheeo_sewerage.py`, `charts.py`
* `backend/app/modules/sewerage/domain/network.py`
* `backend/app/modules/structural/domain/registry.py` (the entry), `water/domain/demand.py` (the figures offered), `standards/domain/catalogue.py` and `cited.py`
* `backend/tests/handcheck/check_sewer_network.py`, `tests/unit/test_sewers.py`, `tests/unit/test_sewer_network.py`, `tests/api/test_sewerage.py`
* `frontend/src/pages/SeweragePage.tsx`, `App.tsx`, `app/modules.ts`, `api/types.ts`
