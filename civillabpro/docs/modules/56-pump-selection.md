# Module note: pump selection (WAT-050)

Built 31 December 2026; released in 0.13.0 on 1 January 2027. The eighth element of water engineering (phase 3), the **Pump selection** (`pump_selection`, engine 1.0.0). It selects the pumps that lift the design flow from a clear water sump or an intake well into a rising main, and works out:
* the design flow, the day's demand of the design year with any water used in treatment, pumped in the hours entered, checked against Table 2.1's 15 years for pumps and their motors;
* the system's curve, the static head at the water's lowest and highest levels plus the main's friction and minor losses;
* the operating points of pumps alike, in parallel (all the working pumps and fewer, down to one) or in series, where their head, net of their own pipework's losses, meets the system's;
* the checks at those points: the design flow met, every point within the curve published, the duty within the preferred region about the best efficiency flow, and the velocities in a pump's pipework;
* the net positive suction head available at every point, against that required with a margin;
* the motor for the greatest shaft power with a margin, the next of the ratings commonly made, and the standby pumps;
* the energy for a megalitre, for the day and for the year.

Its figures are taken from designs saved in the project:
* the demand from a water demand, as a table (D94);
* the rising main's figures from a transmission main, and the levels from a sump or an intake well, as fields of the form (D97, new here).

It follows the CPHEEO Manual on Water Supply and Treatment (third edition, 1999), cited "as commonly published" (D53): Table 2.1's design period, and the manual as a whole for pumping, whose clause numbers are not confirmed. The preferred operating region is as commonly taken from the Hydraulic Institute's guideline, and the motor ratings from IEC 60072's series as IS 325 and IS 12615 follow it. Interpretations 286 to 295 and the items to cross-check are in the code register.

**It is an element of the design registry (D93).** It takes its figures without an endpoint of its own (D94, D97). It is a calculation, not a member:
* it is saved, revised, approved, reported, compared and archived as any design is;
* it has no bar schedule, take-off or drawing: asking for them answers 409 "A pump selection has no bar schedule: it is a calculation, not a member."

| Item | State |
|---|---|
| WAT-050 pump selection | done |
| D97: a form's fields taken from a saved design | done: the registry, the grid's buttons, the dialog and the workspace; no endpoint, table or screen of its own |
| The transmission main's figures offered to other designs | done: `bore_mm`, `formula`, `minor_pct`, `max_day_factor`, `delivery_level`, `residual` in its data (no new engine version: data only) |
| The intake well's levels offered | done: `lwl`, `hfl` in its data |
| A sump whose inflow and pumping keep pace (WAT-020) | fixed: it stopped with a division by nought; it now stops with a message asking for the hours or a reserve |
| Point labels that would run into each other on a chart | done: a series may set each label's side, or none (`label_sides`), and a label that would run off the chart reads to the other side, on screen, in the PDF and in the Word picture |

## What it does

* **Inputs.**
  * **Station**: the pumping station's name.
  * **Flow**:
    * the stages, one to six in order of their years, each with the day's demand in MLD (default the water demand's 2028, 2043 and 2058 figures), taken from a water demand or entered, with the source of the demand;
    * the design year (default 2043, 15 years after the first stage);
    * a maximum day factor (1.0), the water used in treatment as a share of the demand (none; about 5 per cent for raw water pumps), and the hours of pumping (20).
  * **Rising main**: its source (filled when taken from a transmission main), length (4200 m), bore (600 mm), the friction loss by Hazen-Williams (C 140) or Darcy-Weisbach (roughness 0.1 mm), the minor losses as a share of the friction (10 per cent), the water level at the delivery (610.0 m) and a residual head there (none).
  * **Suction**: the source of the levels (filled when taken from a sump or an intake well), the lowest and highest water levels in the sump or well (557.5 and 561.0 m), the pump's centreline (556.5 m), the elevation of the site (blank: the pump's level) and the water's temperature (30 °C).
  * **Pumps**:
    * the source of the curve (default "Illustrative: replace with the tested curve of the pump offered");
    * the curve, three to twenty points of flow, head, efficiency and NPSH required, from shut-off;
    * the arrangement, in parallel or in series, the pumps working (2) and the standby (1).
  * **Pipework of a pump**: the suction's length, bore and fittings' K (5 m, 450 mm, 1.0), and the delivery's (10 m, 350 mm, 4.0).
  * **Motor**: its efficiency (94 per cent), the margin over the greatest shaft power (10 per cent), and a rating entered (blank: the next made).
  * **Limits**: the NPSH margin (1.0 m), the preferred region (70 to 120 per cent of the best efficiency flow), the velocities in the suction and the delivery (1.5 and 3.0 m/s), and the standby as a share of the working (50 per cent).
  * **Energy**: the rate (₹ 7.5 a kWh, illustrative).
* **Flow.** The source of the demand first (interpretation 286), each stage, the design year and Table 2.1's period for electric motors and pumps, checked. The design year's demand straight between the stages either side, the water pumped in the day V = k_d D_t (1 + w) 10³, and the station's design flow Q_d = V / (3600 h); in parallel, a pump's q_d = Q_d / n.
* **Rising main and levels.** The source of the main and its figures, the source of the levels, the static heads at the water's lowest and highest (interpretation 287), the velocity in the main and its friction slope, its loss at the design flow, h_m = (1 + m) S L, and the system's head there.
* **Pump.** The source and the table of the curve published, the best efficiency point (the published point of the greatest efficiency, interpretation 288), the pumps working and standby. Checked: the standby (interpretation 293) and the head at shut-off over the greatest static head.
* **Pipework of a pump.** Its suction and delivery pipes, their velocities and losses at a pump's design flow, h_b = S_s L_s + K_s v_s²/2g + S_p L_p + K_p v_p²/2g (interpretation 289).
* **Operating points.** For k pumps in parallel, H_p(q) − h_b(q) = H_st + h_m(k q); in series, n H_p(q) − h_b(q) = H_st + h_m(q). A table gives each case: the pumps running, the level, the station's flow and a pump's, the head, the losses, the efficiency, the power and the NPSH. Checked:
  * each point within the curve published (interpretation 288);
  * the duty, all the working pumps with the water at its lowest, delivering at least the design flow;
  * the duty within the preferred region: not below 70 per cent of the best efficiency flow with the water at its lowest, nor above 120 per cent with it at its highest (interpretation 290);
  * the velocities in a pump's suction and delivery at the duty with the water at its highest (interpretation 294).
* **Net positive suction head.** The pump's level, the site's elevation, the atmosphere's head there, H_a = 10.33 (1 − 2.25577 × 10⁻⁵ z)^5.25588, the water's vapour head at its temperature by Antoine's equation, and NPSH_a = H_a − h_v + (z_w − z_p) − h_s(q), checked at every point against the NPSH required with the margin (interpretation 291).
* **Motor.** The greatest shaft power at any point, P = ρ g q H / η, the least rating with the margin, and the motor: the least of the ratings commonly made that covers it, or the rating entered, checked (interpretation 292).
* **Energy.** At the duty with the water at its lowest and its highest, the input power P_in = n P / η_m and the energy for a megalitre E = P_in / (3.6 Q); the overall efficiency; their mean; the energy for the day's water; and its cost for a year (interpretation 295).
* **Notes.**
  * take the pump's curve from the maker's tested curve: the worked example's is illustrative;
  * the pumps for the later stages are a selection of their own on the same main;
  * with one stage, the design period is not checked;
  * a case that cannot lift the water at all (an error), and a case running beyond the curve published (a warning);
  * a suction lift needs priming;
  * the energy not worked where the duty runs off the curve.
* **Key results.** The design flow, the duty flow, a pump's head and efficiency at the duty, the motor, the least NPSH margin and the energy for a megalitre.
* **Charts.**
  * "Head and flow, <station>": the system's curve at the water's lowest (slot 1) and highest (slot 1, dashed), one pump's curve net of its pipework (slot 2), the n pumps together (slot 3), the operating points (strong ink) and the design flow (muted). Each pair of operating points at the two levels lies close together: the lowest's label is drawn to its left, the highest's to its right.
  * "Efficiency of a pump": the curve (slot 2), the preferred region's two limits (muted, dashed) and the operating points.
  * "Net positive suction head of a pump": the NPSH required (slot 2), available at the water's lowest (slot 4) and highest (slot 4, dashed), and the operating points on the required.

  A pump's points crowd its curve on the last two: only the least and the greatest flow of a pump are labelled there, and the table names every point. One axis and one unit each.
* **Outputs.** The calculation sheet, the checks, the charts, the PDF and Word reports. No bar schedule, take-off or drawing.

## Worked example (the defaults)

Sahyadri Nagar's clear water pumps lift from the sump at the treatment plant (lowest water level 557.5 m, full supply level 561.0 m) through the 4.2 km DN 600 rising main (C 140, WAT-010) to the master balancing reservoir (610.0 m, WAT-020). Table 2.1 gives the pumps 15 years from 2028: the water demand's 24.803 MLD in 2043, pumped in 20 hours, is a design flow of **344.5 L/s**.

* **The system:** a static head of 52.5 m with the sump at its lowest and 49.0 m with it full. At the design flow the main runs at 1.22 m/s and loses 8.75 m (1.894 m/km, with 10 per cent for its fittings), so the system needs 61.25 m.
* **The pumps:** two working in parallel and one standby, on an illustrative curve from 76.0 m at shut-off to 49.5 m at 250 L/s, best at **175 L/s, 63.0 m and 84.0 per cent**. A pump's own pipework (450 mm suction, 350 mm delivery) loses 0.80 m at its 172.2 L/s.

| Running | Level | Station's flow (L/s) | A pump's flow (L/s) | Head (m) | Efficiency (%) | Shaft power (kW) | NPSH available (m) | NPSH required (m) |
|---|---|---|---|---|---|---|---|---|
| 2 | lowest | **355.0** | 177.5 | **62.60** | **83.8** | 130.1 | 10.16 | 4.38 |
| 2 | highest | 381.0 | 190.5 | 60.52 | 82.8 | 136.7 | 13.65 | 4.80 |
| 1 | lowest | 210.1 | 210.1 | 57.18 | 79.8 | 147.7 | 10.13 | 5.54 |
| 1 | highest | 225.7 | 225.7 | 54.36 | 76.2 | **157.9** | 13.61 | 6.24 |

* **The duty:** 355.0 L/s, above the design flow. A pump's flow, 177.5 to 190.5 L/s, lies within 122.5 to 210.0 L/s, the preferred region. Its suction runs at 1.20 m/s and its delivery at 1.98 m/s at the greatest.
* **The suction:** flooded, the pumps 1.0 m below the lowest water level. The atmosphere's head at 556.5 m is 9.666 m, and water at 30 °C has a vapour head of 0.431 m. The NPSH available exceeds that required by at least **4.59 m** (one pump alone, the sump low).
* **The motor:** one pump alone with the sump full needs 157.9 kW at its shaft; with 10 per cent more, 173.7 kW. The next rating made is **200 kW**.
* **The energy:** with the sump low the two pumps draw 276.8 kW, 216.6 kWh a megalitre (pump and motor 78.8 per cent efficient). With it full they draw 290.8 kW, 212.0 kWh a megalitre. The mean is **214 kWh a megalitre**: 5,315 kWh a day for 2043's water, ₹ 145.5 lakh a year at an illustrative ₹ 7.5 a kWh.

OK, 17 of 17 checks.

Changes that fail checks:
* Raising the pumps to 562.0 m, 4.5 m above the lowest water level, leaves too little NPSH with the sump low: Not OK, 15 of 17. A note says the suction lift needs priming.
* A delivery at 640 m is beyond the pumps' 76 m at shut-off with the sump low: no case delivers, and the sheet says so.
* A delivery at 585 m lets the pumps run beyond their curve: the points there are flagged and their efficiency is not known.

## How it extends the platform

* **D97: a form's fields taken from a saved design.** D94 fills a table from the lists in a saved design's data. A pump selection also needs single figures of other designs: the main's bore, formula and C, and the sump's levels.
  * An `import_from` hint with `fields` (an input field for each figure of the design's data, in the input's units), and no `columns`, is put on a text field. The grid shows a "Take from a …" button under it.
  * The dialog chooses a saved design of that type in the project. Each field named takes its figure (a number, a word, or nothing where the design leaves it blank, a whole number rounded), and the text field records "{title} {name} R{revision}".
  * A field may name more than one kind of design: `import_from` may be a list, one button each. The levels come from a sump (a service reservoir) or an intake well.
  * A design saved before it offered a figure answers "That … has no figure for "…": open it and save it again."
  * No endpoint, table or screen of its own: the same dialog, the grid's buttons and the workspace's take. The figures go into the editor; the user checks and saves them as a revision.
* **Data offered without a new engine version.** The transmission main's data gains the adopted bore and its own figures, and the intake well's the river's levels. Only figures in the data were added, as in WAT-020, so neither engine's version changed.
* **Labels of points close together.** A point series may give each label's side, `label_sides` ("left", "right" or "none"), honoured on screen, in the PDF and in the Word picture. The labels are kept for the table and the tooltip where they are not drawn. A label that would run off the chart reads to the other side where it fits (the last point of a curve on a narrow panel), for every chart. `chart_layout.label_places` replaces the two helpers the PDF and the Word picture shared.
* **The water screen.** "Pump selection" joins the list ("New pump selection"); the next calculations are the treatment plant's units (WAT-060, note 59, since built) and the extended period simulation (WAT-041, note 60, since built).

## Limits

* Pumps alike, at a fixed speed, on one main from one sump or well. No pumps of different sizes together, no variable speed, no booster in a network, and no pumps in parallel that each run in series pairs.
* The header's losses are neglected. Each pump in parallel has its own suction and delivery pipes; in series, one of each.
* The curve is the maker's published points joined straight, at the rated speed and impeller. No affinity laws for another speed or a trimmed impeller, and no correction of the curve for a viscous liquid.
* One steady state at each level. The water level through the day, the system's other demands on the main, and the time a pump runs at each point are not modelled: the energy takes the mean of the two levels.
* The submergence of the suction against vortices, and the sump's or well's plan for the pumps, are the maker's and the sump's (WAT-020, WAT-021).
* Water hammer on a pump's trip is the main's design (WAT-010).
* The manual's 1999 edition as commonly published, its clause numbers for pumping not confirmed (the code register lists them to cross-check).

## Tests

* Hand check `tests/handcheck/check_pumps.py`: fourteen pumping stations (1050 values), by independent routes:
  * the design year's demand as a weighted mean of the stages either side;
  * Hazen-Williams in logarithms, and Colebrook-White solved by bisection;
  * the curve read by bisection on its points, and the operating points by the Illinois variant of regula falsi on each segment;
  * the atmosphere's head through the temperature's lapse with height;
  * the vapour head by Antoine's equation in natural logarithms, against Tetens's formula within 1.5 per cent;
  * the motor's rating searched from the largest down;
  * the checks, the status, the key results and the notes.

  The cases cover:
  * the worked example;
  * three working with one standby, on a curve of their own;
  * a suction lift too high, and warm water at a high site;
  * two pumps in series;
  * Darcy-Weisbach with an older main's roughness;
  * pumps too weak, and pumps running beyond their curve;
  * a small town's one pump, and raw water in an intake well with water used in treatment;
  * a design year too soon, a motor entered too small, the maximum day all day, and one stage.

  Eight planted faults were caught:
  * the pipework's losses left on the curve;
  * the main's loss at a pump's flow, not the station's;
  * the main's minor losses left out;
  * the vapour head, or the suction's loss, left out of the NPSH;
  * the motor's margin left out;
  * the energy over a pump's flow, not the station's;
  * the motor's efficiency left out.
* `tests/unit/test_pumping.py` (5 tests): the kernel's curve read, root, operating flow, shaft power and ratings, and the vapour head.
* `tests/unit/test_pumps.py` (22 tests, nine of them refusals):
  * the worked example;
  * refused inputs: a design year outside the stages; a curve not starting at shut-off, out of order, drooping, or missing an efficiency; no C, or no roughness; levels upside down; one pump in series;
  * a suction lift, the standby's share, pumps in series, pumps too weak, pumps beyond their curve;
  * one working pump with the rating entered, and the largest motor;
  * Darcy-Weisbach with the site's elevation entered;
  * the import hints against the data the main, the sump and the intake well offer;
  * raw water with treatment;
  * a sweep of 150 stations.
* `tests/unit/test_transmission.py`, `test_intake.py`: the figures each offers the pump selection. `test_reservoir.py`: a sump whose inflow and pumping keep pace stops with its message.
* `tests/unit/test_reports.py`: labels on the side given, or not drawn, in the report's charts.
* `tests/api/test_water.py`: the element and its hints in the registry; the main's and the sump's figures taken from saved designs as the client takes them; saved, revised with a suction lift (Not OK), refused levels (422), PDF and Word; no bar schedule (409); another organisation's design not found.
* Client:
  * `src/components/TakeFrom.test.tsx`: the fields taken, a figure missing, the buttons under a text field (one for each kind of design), the dialog's article and wording;
  * `src/pages/water.test.tsx`: the labels drawn on their side or not at all, a label near the chart's edge read to the other side, the table naming every point.
* The walkthrough:
  * takes the demand from the water demand, and the main's figures from the transmission main, both saved earlier;
  * checks the buttons for a service reservoir and an intake well;
  * raises the pumps to a suction lift (15 of 17) and lowers them again (17 of 17);
  * saves the design and downloads its PDF.

  Screenshot: `docs/screenshots/pump-selection.png`.
