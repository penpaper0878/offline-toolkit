# Module note: extended period simulation (WAT-041)

Built 1 January 2027; released in 0.13.0 on 1 January 2027. The tenth element of water engineering (phase 3), the **Extended period simulation** (`network_simulation`, engine 1.0.0). It runs a water supply network through a day, or up to a week, and works out:
* the flows and heads at each time as the demand follows its patterns;
* the service reservoirs filling and emptying;
* pumps and valves changing with their controls.

The checks run at every time:
* the residual head at every junction;
* no junction cut off while it would draw water;
* the velocities;
* no tank standing empty;
* each pump within its curve and able to lift the head asked of it.

The energy of the pumps is worked out as well. The distribution network (WAT-030) designs the pipes at the peak; the simulation tests the storage, the pumps and the heads through the day.

It follows the CPHEEO Manual on Water Supply and Treatment (third edition, 1999), cited "as commonly published" (D53): Table 2.1's 30 years for the distribution system, the residual heads for the storeys served and the least sizes as the distribution network takes them, and the manual as a whole for the rest. The method is EPANET's (Rossman, EPANET 2 Users Manual, US EPA, 2000), taken in SI units in a new kernel, `engineering/extended_period.py`, tested against EPANET 2.3's own results.

**It is an element of the design registry (D93), and reads and writes EPANET's files (D96, D101).** No endpoint, table or screen of its own. It is a calculation, not a member:
* it is saved, revised, approved, reported, compared and archived as any design is;
* it has no bar schedule, take-off or drawing: asking for them answers 409 "An extended period simulation has no bar schedule: it is a calculation, not a member."

| Item | State |
|---|---|
| WAT-041 extended period simulation | done |
| D101: the simulation an element of its own, beside the distribution network | done |
| The kernel for pumps, valves and tanks (`engineering/extended_period.py`) | done: EPANET's method and states, tested against EPANET 2.3 on three networks |
| An EPANET file's pumps, valves, tanks, patterns and controls read; the simulation written as a file | done: `read_eps_inp` and `write_eps_inp`, the registry's file format `epanet` of this element |
| The import summary says "no pumps or valves" where a file has none | done (the simulation's reader) |
| Junctions and pipes taken from a saved distribution network | WAT-043 |

## What it does

* **Inputs.**
  * **Scheme**: the network's name, the first year of the scheme (2028) and the design year (2058), the town's population for the least size (1,87,926).
  * **Demand**:
    * the demand per head, the losses included (161.9 lpcd, the water demand's figure);
    * the default pattern (DAY);
    * further demands at junctions, each with its own pattern;
    * the patterns, each a list of multipliers.
  * **Times**: the duration (24 h, up to 168), the hydraulic step (60 min), the pattern step (60 min) and the time of day the simulation starts (0 h).
  * **Limits**: the storeys served (2: 12 m of residual head) or a residual head entered, and the most velocity (3.0 m/s).
  * **Network**: the pipe material (ductile iron, C 140) or a C entered, the imported file's account, and the tables:
    * reservoirs held at their levels (the sump at 572.0 m);
    * tanks: the floor, the least, full and starting levels, and the diameter;
    * junctions: the ground, the population served or a base demand entered, and a pattern;
    * pipes: length, nominal and internal bores, a C of their own, and open, closed or a check valve;
    * pumps: the ends, the curve, the relative speed, running or stopped at the start, and an efficiency of their own;
    * curves: one, three or more points of flow and head;
    * valves: PRV, PSV, FCV or TCV, with the bore, setting, minor loss, and active, open or closed;
    * controls: a link opened, closed or set when a tank's level or a junction's pressure head falls below or rises above a value, at a time after the start, or at a time of day;
    * the coordinates, kept from an import for the map and the file written.
* **Scheme.** The design period against Table 2.1's 30 years for the distribution system, checked; the counts of reservoirs, tanks, junctions, pipes, pumps and valves, and the loops (interpretation 324).
* **Demand.** The population served and the average flow by population, Q_a = P r / 86 400, the base demands entered, the further demands, each pattern's periods, mean and peak, the default pattern, and the peak factor for the population beside the patterns (interpretation 325).
* **Simulation.** The duration and steps, the start of day, the C, the network settled at each time by EPANET's method, the times and the trials, and the water drawn over the simulation, V_d = Σ Q Δt (interpretations 324, 325). A simulation that does not settle stops, saying when.
* **Junctions.** Each junction's base demand, least residual head p = H − z and when, greatest, and the hours cut off while drawing water. Checked: the least residual head at any time against that for the storeys (interpretation 329), and no junction cut off.
* **Pipes.** Each pipe's greatest flow, its velocity and when, and its loss a kilometre then. Checked: the greatest velocity, and the least bore against the least size for the town.
* **Tanks.** Each tank's area and volume between its levels, its lowest, highest and last levels, the water taken in and let out, the hours empty and full. Checked: the hours each stands empty (interpretation 327).
* **Pumps.** Each pump's hours running and starts, the flows and heads while running, its efficiency, energy and the hours it cannot lift the head asked. Checked for each pump that runs: its greatest flow within its curve, and no hours short of head. A pump that never runs stands by. The energy over the simulation, and for each megalitre pumped (interpretation 326).
* **Valves.** Each valve's hours active, open and closed (interpretation 328).
* **Through the simulation.** The network at each time: the demand, the water pumped, each tank's level and the least residual head (every few steps past 400 rows).
* **What changed and when.** The links that changed state or setting, with the control that changed them, and the tanks that filled or emptied (the first 100).
* **Notes.**
  * the worked example's figures are illustrative; or the network was imported, with the file's account;
  * patterns peaking below the peak factor, the distribution network at the peak governing the pipes;
  * junctions short of head, cut off, pipes too fast or below the least size;
  * a tank standing full while pumps run (a control should stop them), or filled by gravity and held full as a float valve holds it;
  * a tank ending below its start;
  * a PRV or PSV never active.
* **Key results.** The water drawn, the least residual head with its junction and time, the greatest velocity with its pipe, the lowest level of a tank, and the pumps' energy.
* **Charts.** One axis and one unit each:
  * "Tanks' levels": each tank's level above its floor (the first five), with the least and full levels of one tank alone;
  * "Demand and pumping": the demand and the water pumped, each held from one time to the next;
  * "Least residual head": the least at any junction not cut off, against the least needed.
* **Outputs.** The calculation sheet, the checks, the charts, the PDF and Word reports, and the EPANET file. No bar schedule, take-off or drawing.

## Worked example (the defaults)

Zone 1 of Sahyadri Nagar, the distribution network's worked example (WAT-030). The data:
* 10,000 persons in 2058 at 161.9 lpcd: 18.74 L/s on average, 1,619 m³ a day.
* Junction 21, the rising main's foot, is added at 574.0 m and draws nothing.
* An elevated service reservoir of 15 m diameter (176.7 m², 795 m³ between its levels): its floor at 605.0 m, drawn to 0.5 m, full at 5.0 m, starting at 3.0 m.
* A sump at 572.0 m fills it through a 1.8 km DN 250 rising main. Pump P1 works on an illustrative curve (52 m at shut-off, 42 m at 30 L/s, 30 m at 45 L/s); P2 is alike and stands by.
* P1 stops when the reservoir rises to 4.5 m and starts when it falls to 1.5 m.
* The junctions draw by an illustrative pattern of the day, peaking at 2.30 at 7 in the morning.

* **The day**, in 28 times:
  * P1 fills the reservoir to 4.5 m and stops at 2:36;
  * the morning's peak draws it down to 1.5 m by 8:37, when P1 starts again;
  * it falls to its lowest, **1.49 m**, at 9:00, refills through the afternoon and stops P1 at 20:21;
  * it ends the day at 3.70 m, above its start.
* **The heads:** the least residual head is **15.92 m**, at junction 11 at 8:37, the reservoir low in the morning's peak, against the 12 m for two storeys. The greatest velocity is **0.72 m/s**, in the rising main.
* **The pump:**
  * P1 runs 14.33 h with one start, delivering 32.3 to 35.5 L/s against 38.1 to 40.4 m, half its curve's last flow at most;
  * it pumps 1,742 m³, the day's demand and the 123 m³ the reservoir gains;
  * the energy is **249.2 kWh** at 75 per cent, 143 kWh a megalitre.

OK, 8 of 8 checks. Notes: the figures are illustrative, and the patterns peak at 2.30, below the peak factor 3.0 for 10,000 persons (the distribution network at the peak governs the pipes' sizes).

Changes that fail checks:
* Three storeys ask 17 m: junction 11's 15.92 m at the morning's peak falls short. Not OK, 7 of 8.
* A reservoir 630 m up, above P1's shut-off head, stops the pump from lifting anything. It drains empty by 7:39, and the zone is cut off from then: 5 of 8, with the pump's hours short of head, the hours cut off and the hours empty failing.
* A tank feeding two junctions by gravity with no pump runs empty in the morning. The junctions it feeds are cut off for the rest of the day.

## How it extends the platform

* **D101: an element of its own.** The simulation is a new element beside the distribution network, not a mode of it. The design at the peak (WAT-030) takes tanks as reservoirs at their lowest and refuses pumps and valves; the simulation takes them, with patterns and controls.
  * Its tables are the distribution network's, with tanks, pumps, curves, valves, patterns, demands and controls added. Its file format is EPANET's, read and written by its own functions (interpretations 330 and 331) through the registry's `imports` and `exports`.
  * A distribution network's file is still read as before. A file the distribution network refuses for its pumps or valves says so, and adds that the simulation takes them.
  * No endpoint, table or screen of its own.
* **The kernel** (`engineering/extended_period.py`, pure). EPANET's method and its tolerances:
  * the gradient method at each time;
  * pumps on curves of one, three or more points at a relative speed;
  * PRVs, PSVs, FCVs and TCVs with EPANET's states;
  * check valves;
  * tanks as cylinders, a link into a full tank or out of an empty one shut;
  * the time steps EPANET takes;
  * simple controls on levels, pressures, times and clock times;
  * the energy.

  Each instant is settled more tightly than EPANET settles it. The kernel departs from EPANET in one place, a junction cut off by closed links. EPANET forces its demand through the closed links' slight conductance, its head millions of metres below the rest. Here that demand is dropped, the links that cut it off are kept shut as EPANET keeps them, and the junction is reported cut off. The settling tests leave out the junctions cut off: their heads would otherwise hang on the round-off of so ill-conditioned a part. Outside them, the heads and flows are EPANET's.
* **Fixtures from EPANET itself.** `tests/fixtures/epanet_eps/generate.py` writes three networks as INP files and runs them through EPANET 2.3, the toolkit built from its source (MIT licence) and used only to write the fixtures:
  * `pumped`: the worked example;
  * `valves`: every kind of link and control;
  * `empty`: a tank run empty and a sump run dry, both refilled.

  The kernel's tests compare the times, every link's state, and the heads and flows with them.
* **The water screen.** "Extended period simulation" joins the list ("New extended period simulation"). It shows the import and export buttons of its file format, as the distribution network does.

## Limits

* Simple controls only: EPANET's rule-based controls are refused on import.
* No GPV, PBV or PCV valves, no constant-power pumps and no speed patterns.
* No tank volume curves, overflow or mixing, and no reservoir head patterns.
* No emitters or pressure-driven demand: each junction draws its demand whatever its head, except one cut off.
* Minor losses neglected in pipes, as in the distribution network; a valve's minor loss kept.
* No water quality (age, chlorine decay, tracing).
* Energy by each pump's single efficiency: no efficiency curves, tariffs or demand charges.
* Hazen-Williams only, the distribution network's law (`network.hazen_williams_law`), not EPANET's constants: the heads within a few millimetres of EPANET's on the same file.
* Junctions and pipes are entered or imported, not taken from a saved distribution network (WAT-043).
* The manual's 1999 edition as commonly published, its clause numbers for distribution not confirmed (the code register lists them to cross-check).

## Tests

* Hand check `tests/handcheck/check_simulation.py`: seventeen simulations (3,915 values), by independent routes:
  * Newton's method on the junctions' heads, the Jacobian dense and solved by Gaussian elimination;
  * its own pipe law and pump curves, and its own time steps, controls and tank levels;
  * the energy at 9.81 kN/m³.

  The cases cover:
  * the worked example, and the standby pump run by timers;
  * a smaller tank cycling its pump, and a steady demand over two days at half-hour steps;
  * a start at 6 in the morning with the standby run by the clock, and demands entered with further demands by a second pattern;
  * three storeys, a lower velocity limit, pipes of their own C and an old network's C;
  * pump curves of one and five points, and the pump at 0.95 of its speed;
  * a design year too soon, a DN 100 pipe in a large town, a second tank at the far end, and a pipe closed.

  Eight planted faults were caught:
  * a pump's shut-off head at a speed taken as s a, not s² a;
  * the demand a period late;
  * a tank's area 5 per cent small;
  * the demand per head over 86,000 s;
  * the energy over 3,000 s an hour;
  * the velocity through a bore 2 per cent wide;
  * the residual head 10 mm high;
  * a control's level 5 cm high.
* `tests/unit/test_extended_period.py` (24 tests), the kernel against EPANET 2.3:
  * the times, heads, flows, states, pump states and power at every time, for the pumped zone and for every kind of link and control;
  * a tank run empty and a sump run dry, both refilled: the times, every link's state, and the heads and flows outside the junctions cut off;
  * the pump curves of one, three and more points, and curves refused;
  * continuity at every junction and each tank carried at its inflow;
  * a junction cut off by an empty tank, a pump short of head, a check valve holding a tank's water;
  * valves placed as EPANET refuses, a node out of reach, and a simulation that does not settle.
* `tests/unit/test_simulation.py` (45 tests):
  * the worked example;
  * the engine on both EPANET files against EPANET's results;
  * 21 refusals, and a simulation too long for the request;
  * a tank run empty cutting off its junctions, pumps short of head and beyond their curve, a simulation that does not settle, and a week at quarter-hour steps listed every 30 min with the events capped;
  * the simulation written and read back;
  * a US file read in metres and litres;
  * 13 refusals of a file, and a pump opened at its rated speed.
* `tests/api/test_water.py`:
  * the element in the registry with its file format;
  * saved, and revised to three storeys (Not OK);
  * a control on a missing link refused (422);
  * the PDF and Word reports; no bar schedule (409);
  * a file imported, saved, written and read back, and a file with rules refused;
  * another organisation's design not found.
* The walkthrough:
  * opens the new element and checks the pump's controls;
  * makes it Not OK with three storeys and OK again;
  * checks the tanks' chart and the events;
  * saves it and downloads its PDF and its EPANET file;
  * reads zone 2 into it from EPANET's file (no pumps or valves; the tank, filled by gravity, standing full through the night) and saves it as R1.

  Screenshot: `docs/screenshots/network-simulation.png`.
