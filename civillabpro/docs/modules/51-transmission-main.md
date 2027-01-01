# Module note: transmission main (WAT-010)

Built 26 December 2026; released in 0.13.0 on 1 January 2027. The third element of water engineering (phase 3), the **Transmission main** (`transmission_main`, engine 1.0.0). It carries the day's demand from its source (a clear water sump, or a reservoir high enough to feed by gravity) to a service or balancing reservoir. For a main pumped or by gravity it works out:
* the design flow, from the demand of each stage and the hours of pumping;
* the friction loss of each diameter offered, by Hazen-Williams or by Darcy-Weisbach with Colebrook-White;
* the diameter adopted: the one of least present worth for a pumped main (the pipe, the pumping plant and the energy of the period, discounted), the least whose losses the head covers for a gravity main;
* the velocities, the hydraulic gradient along the route and the pressures in the pipe;
* the surge of a pump trip or a valve's closure, against the pipe's pressure in a surge and the vapour pressure of water.

Its demand is entered, or taken from a water demand saved in the project (D94, the same pattern as the demand's populations from a forecast).

It follows the CPHEEO Manual on Water Supply and Treatment (third edition, 1999), cited "as commonly published" (D53). The manual's clause and table numbers for the transmission of water are not confirmed, so its values (the Hazen-Williams C by material, the velocity limits, the formulas) are cited to the manual as a whole. Interpretations 258 to 263 and the items to cross-check are in the code register.

**It is an element of the design registry (D93), and takes its demand without an endpoint of its own (D94).** It is a calculation, not a member:
* it is saved, revised, approved, reported, compared and archived as any design is;
* it has no bar schedule, take-off or drawing.

Its demand table is marked in the schema (`import_from`: designs of type `water_demand`, the column `year` from the list `years` of their data, `demand_mld` from `average_mld`, and the field `flow_source` to record which). The water demand now gives its `average_mld` to three decimals (a kilolitre a day), so the figures taken read as the demand's sheet prints them.

| Item | State |
|---|---|
| WAT-010 transmission main | done |
| The hydraulics kernel (`app/engineering/hydraulics.py`) | done: Hazen-Williams, Reynolds, Colebrook-White, Darcy-Weisbach, the wave speed, Joukowsky and Michaud, the standard atmosphere, Lea's estimate; the reservoirs and the network will use it |
| A chart axis with ticks of its own | done: `x.ticks` in the chart contract (the diameters offered, the points of the route), on screen and in the PDF and Word pictures |
| Its figures offered to the pump selection (WAT-050) | done: the adopted bore, the formula, the minor losses, the maximum day factor, the delivery level and the residual head in its data, without a new engine version (D97) |

## What it does

* **Inputs.**
  * **Scheme**: the main's name.
  * **Flow**:
    * the demand served, one to six stages in order of their years, each a year and the average daily demand in MLD (default the water demand's 2028, 2043 and 2058 figures, 20.018, 24.803 and 30.423 MLD);
    * the source of the demand, filled when it is taken from a water demand;
    * a maximum day factor (default 1.0);
    * pumped or by gravity, and for a pumped main the hours of pumping (default 20).
  * **Levels and route**:
    * the water level at the start (the sump's lowest, or the source's) and at the delivery (the reservoir's full supply level), and a residual head at the delivery;
    * the ground along the route, two to forty points of chainage and ground level, the last chainage the length of the main;
    * the cover over the pipe (default 1 m).
  * **Pipe**: the material (default ductile iron, cement mortar lined, C 140), Hazen-Williams or Darcy-Weisbach, a C or a roughness entered (blank for the material's), minor losses as a share of the friction loss (default 10 per cent).
  * **Diameters**: the diameters offered, one to ten, smallest first, each with its internal diameter (blank for the nominal), its wall thickness and a rate for supplying and laying a metre (default DN 500 to 800 at illustrative rates); a diameter entered instead of the one by cost or head.
  * **Limits**: the least and greatest velocities (0.6 and 3.0 m/s), the least head above the pipe (1 m), the pipe's working pressure (100 m) and its pressure in a surge (120 m).
  * **Surge**: the time to stop the flow (default 0, a pump trip), and the surge protection (default provided, the surge held to 15 m) or none.
  * **Costs** (pumped): the efficiency of pump and motor, the energy rate, the pumping plant's rate per kW, the rate of interest and the period of the comparison.
* **Flow.** The source of the demand first, each stage's demand, the design flow at the last stage and the least flow at the first, Q = k_d D 10^3 / (3600 h) in L/s (interpretation 258).
* **Levels and route.** The length; the static lift H_s = z_d + h_r − z_s of a pumped main, or the head available H_a = z_s − z_d − h_r of a gravity main (the calculation stops if it is nought or less).
* **Pipe.** The material, its C or its roughness and the viscosity of water; for a pumped main, Lea's first estimate of the economical diameter.
* **Diameters offered.** For a pumped main, the present worth factor of a rupee a year over the period. For each diameter:
  * the velocity at the design flow;
  * the friction loss (with Re and f for Darcy-Weisbach) and the losses with the minor losses (interpretation 259);
  * for a pumped main, the pump head, the power at the design flow, the pipe's cost, the plant's cost, the present worth of the energy of every year at that year's flow, and the present worth (interpretation 263).
* **Diameter adopted.** The one of least present worth that meets the velocity limits (pumped), the least that meets them and whose losses the head covers (gravity), or the one entered. The velocity at the design flow is checked against the greatest, and at the least flow against the least (interpretation 260). A gravity main's losses are checked against the head available.
* **Hydraulic gradient along the route.** The gradient at the start and its fall; at each point of the route, the pipe's level and the head above it; for a gravity main, the head to spare taken up by the control valve. The least head is checked against the least head above the pipe, the greatest against the pipe's working pressure (interpretation 261).
* **Water hammer.** The speed of the pressure wave and the time of its return; the surge, by Joukowsky or Michaud; the surge held to by the protection provided; the lowest absolute head in the down-surge, with the atmosphere at the pipe's height. The greatest head in the up-surge is checked against the pipe's pressure in a surge, the lowest absolute head in the down-surge against the vapour pressure of water (interpretation 262).
* **Notes.** The unprotected surge where protection is provided; the illustrative rates (pumped); a diameter entered, and those offered that meet the limits; none of those offered meeting the limits.
* **Key results.** The diameter adopted, the design flow and the velocity; the pump head, the power and the present worth (pumped), or the losses and the head available (gravity); the surge used.
* **Charts.**
  * "Hydraulic gradient, <main>", against the chainage in m, levels in m: the ground in the muted ink, the working gradient in the strong ink, the up-surge and down-surge envelopes dashed. Ticks at the points of the route (up to eight).
  * "Present worth by diameter" (pumped, two diameters or more), against the nominal diameter, in ₹ lakh: the pipe, the energy and the pumping plant in three slots, the total in the strong ink. Ticks at the diameters offered.

  One axis, one unit each. The table view and the sheet give every figure.
* **Outputs.** The calculation sheet, the checks, the charts, the PDF and Word reports. No bar schedule, take-off or drawing: asking for them answers 409 "A transmission main has no drawing: it is a calculation, not a member."

## Worked example (the defaults)

Sahyadri Nagar's rising main is 4.2 km of ductile iron (C 140). It runs from the clear water sump (lowest water level 557.5 m) to the master balancing reservoir (full supply level 610.0 m), carrying the water demand's 30.423 MLD in 2058 pumped in 20 hours: **422.5 L/s** (278.0 L/s in 2028). The static lift is 52.50 m. Over 30 years at 8 per cent a rupee a year is worth 11.258.

| | DN 500 | DN 600 | DN 700 | DN 800 |
|---|---|---|---|---|
| Velocity at the design flow, at the least (m/s) | 2.15, 1.42 | 1.49, 0.98 | 1.10, 0.72 | 0.84, 0.55 |
| Losses with 10 per cent minor (m) | 31.04 | 12.77 | 6.03 | 3.15 |
| Pump head (m) | 83.54 | 65.27 | 58.53 | 55.65 |
| Power at the design flow (kW) | 481.0 | 375.8 | 337.0 | 320.4 |
| Pipe, laid (₹ lakh) | 525.00 | 693.00 | 924.00 | 1155.00 |
| Pumping plant (₹ lakh) | 144.29 | 112.74 | 101.09 | 96.11 |
| Energy of the period, present worth (₹ lakh) | 1924.49 | 1621.64 | 1509.83 | 1462.05 |
| **Present worth (₹ lakh)** | 2593.78 | **2427.38** | 2534.92 | 2713.16 |
| Meets the velocity limits | yes | yes | yes | no (0.55 < 0.6) |

**DN 600 is adopted.** The gradient starts at 622.77 m and falls 3.041 m/km to 610.0 m at the reservoir. The head above the pipe is 62.07 m at the sump and 13.30 m at the delivery. The wave speed is 1081 m/s, and the wave returns in 7.77 s. A pump trip would raise **164.7 m** of surge (Joukowsky). With the protection provided holding it to 15 m:
* the greatest head in the up-surge is 77.07 m, within 120 m;
* the lowest absolute head in the down-surge, at the delivery, is 7.92 m, above the 0.24 m of the vapour pressure.

OK, 6 of 6 checks. Without protection, both surge checks fail: the up-surge reaches 226.7 m, and the down-surge falls far below the vapour pressure.

## How it extends the platform

* **The hydraulics kernel.** `app/engineering/hydraulics.py` is pure, like the code modules: water's constants, the friction formulas, the wave speed, the surge, the atmosphere at a height. The CPHEEO module (`cpheeo.py`) holds the manual's values: the pipe materials (label, C, roughness, Young's modulus) and the velocity limits.
* **Tables filled from another design (D94), a second use.** The pattern built for the demand's populations served unchanged. The transmission main declares `import_from` on its table, and the grid, dialog and source field follow with no client change. The demand rounds the list it offers to three decimals, so the rows read as the demand's sheet prints them.
* **A chart axis with ticks of its own.** An axis may give `ticks`, the values to mark: the axis then runs from the first to the last, rather than in round steps from nought. The cost chart marks the diameters offered (500, 600, 700, 800, not 480 to 800 in eighties), and the gradient marks the points of the route. On screen, recharts takes them as its ticks; in the PDF and the Word picture, `chart_layout.frame` takes them (`Frame.xt`). The chart legend has more room below it on screen, so it clears the top tick's label.
* **The water screen.** "Transmission main" joins the list ("New transmission main"); the next calculations start at the reservoirs.

## Limits

* One pipe of one diameter and material from the start to the delivery, flowing full. A branch, a booster or a change of diameter along the route is a main of its own.
* The gradient is a straight line: the losses spread evenly along the length. Only the points of the route entered are checked, so a high point between them must be entered as a point (interpretation 261).
* The pipe's pressure class is entered, not chosen.
* Surge:
  * by Joukowsky or Michaud, all along the main, on the safe side;
  * the protection is taken at the figure entered, to be confirmed by a surge analysis;
  * no transient analysis of the protection (interpretation 262).
* Air valves, scour valves, thrust and anchor blocks are not designed. The pumps themselves (number, duty point, NPSH, motor) are the pump selection's (WAT-050, note 56), which takes the main's figures from a saved main.
* The economical diameter counts the pipe, the plant and the energy. It does not count the pumps' replacement, other running costs or salvage. The worked example's rates are illustrative (interpretation 263).
* The demand taken from a water demand is copied, not linked (D94).
* The manual's 1999 edition as commonly published, its clause numbers for transmission not confirmed (the code register lists them to cross-check).

## Tests

* Hand check `tests/handcheck/check_transmission.py`: fourteen mains (595 values), by independent routes:
  * Hazen-Williams through logarithms, from the flow rather than the velocity;
  * Colebrook-White by bisection;
  * the yearly flows stepped through the stages, with a running discount product;
  * the pumped gradient worked back from the delivery;
  * the wave speed as sqrt(E e / (E e + K D));
  * the atmosphere through the temperature lapse of the standard atmosphere;
  * the checks, the status, the notes and the charts.

  The cases cover both formulas; ductile iron, cast iron, mild steel and PVC; gravity mains (least passing, over a hill, none passing, the stop); an entered diameter; Michaud; no protection; a maximum day factor; none of the diameters meeting the limits; one stage and one diameter; and a C entered. Eight planted faults were caught:
  * the discount a year early;
  * the energy at the design flow throughout;
  * a gravity main taking the largest passing diameter;
  * Joukowsky always;
  * the pipe's level without half its diameter;
  * the least velocity at the design flow;
  * Swamee-Jain without iterating;
  * the atmosphere at sea level everywhere.
* `tests/unit/test_transmission.py` (20 tests, nine of them refusals):
  * the kernel: Hazen-Williams, Colebrook-White (turbulent and laminar), a rigid pipe's wave speed of 1425 m/s, the surge's two branches, the atmosphere at 1000 m, Lea;
  * the worked example;
  * refused inputs: no stages, years out of order, one point of the route, chainage out of order, diameters not smallest first, a diameter not offered, the least velocity above the greatest, the surge rating below the working pressure, a demand of nought;
  * a gravity main taking the least passing diameter, with the head to spare;
  * a gravity main from a source below the delivery stopping;
  * no surge protection failing both surge checks, and a limit above the surge;
  * a diameter entered and the others named;
  * Darcy-Weisbach, and a C entered;
  * Michaud for a slow closure;
  * one diameter (no cost chart) and one stage;
  * the `import_from` schema, and the source "Entered";
  * a sweep of 200 mains, with the economical diameter always the cheapest passing.
* `tests/unit/test_reports.py`: an axis with ticks of its own runs from the first to the last; without them, round steps from nought.
* `tests/api/test_water.py`:
  * the element in the registry, with `import_from` from `water_demand`;
  * a main made from a saved demand as the client makes it (list, read, zip `years` with `average_mld`);
  * a revision with no protection, not OK;
  * a gravity main stopping;
  * a diameter not offered refused;
  * PDF and Word, the bar schedule answering 409;
  * another organisation's main not found.
* `src/pages/water.test.tsx`: the cost chart's ticks at the diameters offered.
* The walkthrough, after the demand:
  1. starts a transmission main and checks it offers no drawing;
  2. puts 1 in the third demand, takes the demand from the water demand saved, and checks the row (2058, 30.423) and the source "Water demand Sahyadri Nagar R0";
  3. waits for the gradient chart, sets the surge protection to none (Not OK) and back;
  4. saves, and downloads the PDF (screenshot `18-transmission-main`).
