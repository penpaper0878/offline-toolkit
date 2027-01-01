# Module note: service reservoir (WAT-020)

Built 30 December 2026; released in 0.13.0 on 1 January 2027. The fourth element of water engineering (phase 3), the **Service reservoir** (`service_reservoir`, engine 1.0.0). It works out the capacity and levels of three kinds of storage:
* a ground service reservoir (GSR);
* an elevated service reservoir (ESR);
* a clear water sump at the head works.

For each it works out:
* the day's demand at the design year, checked against Table 2.1's 15 years;
* the balancing storage, by the mass curve of the inflow against the outflow, or as hours of the day's demand;
* the fire reserve and a reserve for a breakdown;
* the compartments, sized or entered, with the capacity checked;
* the levels: the lowest water level checked against the critical point of the zone served, and an ESR's staging.

Its demand is taken from a water demand saved in the project (D94), with the fire provision beside each stage.

It follows the CPHEEO Manual on Water Supply and Treatment (third edition, 1999), cited "as commonly published" (D53):
* the design period from Table 2.1;
* the mass curve, the share of the fire demand held in storage and the residual heads by storeys, cited to the manual as a whole, since their clause numbers are not confirmed.

Interpretations 264 to 269 and the items to cross-check are in the code register.

**It is an element of the design registry (D93), and takes its demand without an endpoint of its own (D94).** It is a calculation, not a member:
* it is saved, revised, approved, reported, compared and archived as any design is;
* it has no bar schedule, take-off or drawing.

The structure (the walls, floor, roof and staging to IS 3370) is the water tank's design, STR-024.

The intake well, listed with the reservoirs when the roadmap was written, is a different calculation: raw water drawn through ports and screens, its levels set by the river or reservoir. It is now an item of its own, WAT-021.

| Item | State |
|---|---|
| WAT-020 service reservoir and sump | done |
| The water demand's fire provision offered to other designs | done: `fire_kld` to three decimals in its data, beside `average_mld` |
| The water demand's peak flows in its data | fixed: a comment added in WAT-010 had left the list out (the sheet was unaffected) |
| A sump whose inflow and pumping keep pace (31 December 2026) | fixed in WAT-050: with no reserve it holds nothing, and the plan divided by nought; it now stops with a message asking for the hours as they run or a reserve for a breakdown |

## What it does

* **Inputs.**
  * **Scheme**: the reservoir's name and its kind (GSR, ESR or clear water sump).
  * **Demand**:
    * the stages, one to six in order of their years, each with the day's demand in MLD and the fire provision in kL/d (default the water demand's 2028, 2043 and 2058 figures);
    * the source of the demand, filled when the figures are taken from a water demand;
    * the design year (default 2043, 15 years after the first stage);
    * a maximum day factor (default 1.0).
  * **Inflow and outflow**:
    * the hours of inflow, one to eight periods within the day (default 00:00 to 18:00 and 22:00 to 24:00, the rising main pumping for 20 hours and stopped in the evening's peak tariff);
    * for a service reservoir, the demand through the day as factors of the average over periods from 0 to 24 h (default an illustrative pattern, below);
    * for a sump, the hours of pumping out.
  * **Storage**: the balancing storage by the mass curve or as hours of the day's demand (8 by default); the fire reserve as hours of the fire flow (8, a third of the day's provision); a reserve for a breakdown, in hours of the day's demand (none by default).
  * **Plan**:
    * the shape, circular or rectangular, and the compartments (one to four; default two);
    * the depth of water (default 4.5 m), the dead depth below the outlet (0.3 m) and the free board (0.3 m);
    * for a rectangular plan, the length to width ratio (1.5);
    * a diameter, or a length and width, entered instead of sized.
  * **Levels**:
    * the ground at the site and the floor level;
    * for a service reservoir, the ground at the critical point, the storeys served (or a residual head entered) and the losses to the critical point at the peak.
* **Demand.**
  * The source of the demand first (interpretation 264), then each stage's demand and the design year.
  * The design period from the first stage, checked against Table 2.1's 15 years.
  * The design year's demand, straight between the stages either side, and the day's demand balanced in m3.
  * For a service reservoir, the design year's fire provision.
* **Inflow and outflow.**
  * The hours of inflow and its rate, the day's demand over them.
  * For a service reservoir: the factors of the demand, their mean over the day (to which they are scaled), and the peak.
  * For a sump: the hours of pumping out and their rate (interpretation 265).
* **Balancing storage.**
  * By the mass curve: the inflow, the outflow and the surplus since 00:00 at each breakpoint; the greatest surplus and the greatest deficit, with their times; V_b = S_max − S_min (interpretation 265).
  * Or as hours of the day's demand (interpretation 266).
  * Either way, its share of the day's demand.
* **Reserves and capacity.** The fire reserve V_f = F t_f / 24 for a service reservoir, a breakdown reserve V_e = D t_e / 24 if entered, and the capacity required V = V_b + V_f + V_e (interpretation 267).
* **Plan.**
  * The area of a compartment required, A = V / (n H).
  * Its diameter, or its width and then its length, each rounded up to 0.1 m, or the dimensions entered.
  * The capacity provided, checked against the capacity required.
  * The dead storage, the depth overall, and the time the day's demand would take to draw the capacity (interpretation 268).
* **Levels.**
  * For a service reservoir: the residual head, the losses and the lowest water level needed, z_r = z_c + p_r + h_l.
  * The floor: entered; for an ESR left blank, the least for z_r; otherwise at the ground.
  * The lowest water level, the full supply level and the underside of the roof; an ESR's staging.
  * For a service reservoir, the lowest water level is checked against z_r (interpretation 269).
* **Notes.**
  * factors that do not average 1, and their scaling;
  * the mass curve's figure where the hours of the day's demand were taken;
  * the illustrative pattern;
  * one stage, so no design period checked;
  * an ESR site high enough for a ground reservoir;
  * no fire reserve in a sump.
* **Key results.** The capacity required and provided, the balancing storage as a share of the day's demand, the diameter (or the length and width), the full supply level, and an ESR's staging.
* **Charts.**
  * "Inflow and outflow through the day, <reservoir>": the hour of the day against the rate in m³/h. The inflow is in the strong ink, the demand (or the pumping out) in the first slot, both as steps.
  * "Mass curve, <reservoir>": the volumes since 00:00 in m³, the two cumulative curves.

  Both have ticks every three hours, through the chart axis's own ticks (WAT-010). One axis and one unit each. The table view and the sheet give every figure.
* **Outputs.** The calculation sheet, the checks, the charts, the PDF and Word reports. No bar schedule, take-off or drawing: asking for them answers 409 "A service reservoir has no drawing: it is a calculation, not a member."

## Worked example (the defaults)

Sahyadri Nagar's master balancing reservoir is a GSR on the hill the rising main climbs (WAT-010). It is designed for the water demand's 24.803 MLD in 2043, 15 years after 2028. The main pumps 1240.2 m3/h for 20 hours, stopping from 18:00 to 22:00.

The town draws by an illustrative pattern:

| Hours | 0–4 | 4–6 | 6–8 | 8–10 | 10–12 | 12–17 | 17–20 | 20–22 | 22–24 |
|---|---|---|---|---|---|---|---|---|---|
| Factor of the average | 0.3 | 0.8 | 2.5 | 1.6 | 1.1 | 0.7 | 1.5 | 0.9 | 0.5 |

The factors average 1.000, and the peak is 2.5, the water demand's peak factor.

| Since 00:00, at | 04:00 | 06:00 | 08:00 | 10:00 | 12:00 | 17:00 | 18:00 | 20:00 | 22:00 | 24:00 |
|---|---|---|---|---|---|---|---|---|---|---|
| Inflow I (m3) | 4961 | 7441 | 9921 | 12402 | 14882 | 21083 | 22323 | 22323 | 22323 | 24803 |
| Outflow O (m3) | 1240 | 2894 | 8061 | 11368 | 13642 | 17259 | 18809 | 21909 | 23770 | 24803 |
| Surplus S (m3) | 3720 | **4547** | 1860 | 1033 | 1240 | 3824 | 3514 | 413 | **−1447** | 0 |

* **Balancing storage:** 4547 − (−1447) = **5994 m3**, 24.2 per cent of the day's demand. Eight hours of the day's demand would be 8268 m3.
* **Fire reserve:** 1232.1 kL/d × 8 / 24 = 411 m3.
* **Capacity required:** **6405 m3.**
* **Plan:** two compartments of 711.6 m² each at 4.5 m. A width of 21.8 m and a length of 32.7 m give 712.9 m² and **6416 m3 provided**. With 0.3 m of dead depth and 0.3 m of free board, the walls are 5.10 m overall.
* **Turnover:** the day's demand would draw the reservoir in 6.2 hours.
* **Levels:**
  * the floor is entered at 605.2 m, 0.8 m below the ground;
  * the lowest water level is 605.5 m and the full supply level **610.0 m**, the rising main's delivery level;
  * the critical point (ground 575.0 m, two storeys, so 12 m of residual head, and 12 m of losses) needs 599.0 m.

OK, 3 of 3 checks. A design year of 2035 is seven years after the first stage, short of Table 2.1's 15: Not OK.

An ESR for a ward is worked the same way, its floor left blank. The hand check's ward takes 2.4 MLD in 2043, pumped from 06:00 to 18:00, with three storeys at a critical point at 590 m and 8 m of losses. It needs 1060 m3: one circular tank 16.5 m across, 5 m deep. Its staging is 26.8 m.

## How it extends the platform

* **D94, a third use.** The stages table declares `import_from` the water demand, three columns of it (`years`, `average_mld`, `fire_kld`). The grid, the dialog and the source field served with no client change. The demand gives `fire_kld` to three decimals, so the rows read as its sheet prints them.
* **The chart axis's own ticks (WAT-010)** mark every three hours of the day on both charts. The step charts are polylines with two points at each breakpoint, so the same contract draws them on screen, in the PDF and in the Word picture.
* **The water screen.** "Service reservoir" joins the list ("New service reservoir"); the next calculations start at the intake well.

## Limits

* The capacity and levels only. The structure is the water tank's design (STR-024, to IS 3370). The inlet, outlet, overflow and scour pipes are not sized.
* One day's flows, the inflow at a steady rate in its hours. No hour-by-hour records, no flows varying through the year, and no reservoirs in series. A town's own demand through the day should replace the illustrative pattern.
* One critical point, with the losses to it entered. The network's analysis (WAT-030) gives them.
* No sump fire reserve. A sump's levels are not checked against the pumps' submergence against vortices (the maker's); the pump selection (WAT-050, note 56) takes them for its NPSH, from a saved sump.
* The manual's 1999 edition as commonly published, its clause numbers for storage not confirmed (the code register lists them to cross-check).

## Tests

* Hand check `tests/handcheck/check_reservoir.py`: sixteen reservoirs and sumps (1444 values), by independent routes:
  * the design year's demand as a weighted mean of the stages either side;
  * the mass curve by a minute-by-minute account of the day, 1440 steps;
  * the fire reserve through the fire flow in L/s;
  * the plan sized from the volume in one step, rounded up in whole decimetres;
  * the staging from the critical point down, the levels from the floor up;
  * the checks, the status, the key results, the notes, and each step of the flow chart against the minutes' account.

  The cases cover:
  * the worked example;
  * an ESR sized for its staging, an ESR on a high site, and an ESR on a floor entered too low;
  * a sump fed all day, and one pumped out in three periods;
  * hours of the day's demand, and a breakdown reserve with a maximum day factor;
  * factors that do not average 1, and half hours;
  * a design year between the stages, one stage, and stages unevenly spaced;
  * a plan entered too small, a circular plan entered, and a residual head entered and not met.

  Nine planted faults were caught:
  * the pattern not scaled;
  * the greatest surplus alone;
  * the fire reserve over 12 hours;
  * the length not rounded up;
  * an ESR's floor without the dead depth;
  * the design period counted to the last stage (caught only once the uneven stages were added);
  * the design year taken at the next stage;
  * a sump pumped out in the hours of inflow;
  * the capacity without the breakdown reserve.
* `tests/unit/test_reservoir.py` (24 tests, eleven of them refusals):
  * the manual's values;
  * the worked example;
  * refused inputs:
    * no stages, or stages out of order;
    * a design year outside the stages;
    * a period over midnight, overlapping periods, or an empty period of pumping;
    * a pattern with a gap, short of 24 h, or all nought;
    * a length without a width;
    * five compartments;
  * an ESR's staging, a high site and a floor too low;
  * a sump against its pumps;
  * a reservoir filled all day;
  * hours of the day's demand;
  * scaled factors;
  * Table 2.1 and one stage;
  * a plan entered, and a breakdown reserve;
  * a residual head entered;
  * the `import_from` schema;
  * the charts' steps;
  * a sweep of 250 reservoirs: the capacity always provided, the surplus returning to nought, an ESR's staging always meeting its critical point.
* `tests/unit/test_demand.py`: the lists the water demand offers other designs, all there and one per stage.
* `tests/api/test_water.py`:
  * the element in the registry, with `import_from` of three columns;
  * a reservoir made from a saved demand as the client makes it (list, read, zip the three lists);
  * a revision with a plan too small, not OK;
  * an ESR's staging;
  * a design year refused;
  * PDF and Word, the DXF answering 409;
  * another organisation's reservoir not found;
  * the library's Table 2.1 page now naming the reservoir beside the forecast.
* The walkthrough, after the transmission main:
  1. starts a service reservoir and checks it offers no drawing;
  2. puts 1 in the second fire provision, takes the demand from the water demand saved, and checks the row (2043, 24.803, 1232.14) and the source "Water demand Sahyadri Nagar R0";
  3. waits for the mass curve, sets the design year to 2035 (Not OK) and back;
  4. saves, and downloads the PDF (screenshot `19-service-reservoir`).
