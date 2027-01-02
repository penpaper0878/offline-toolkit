# Module note: sewage pumping station (SEW-020)

Built 2 January 2027, for 0.14.0. The third element of sewerage engineering (phase 4, note 61), the **Sewage pumping station** (`sewage_pumping_station`, engine 1.0.0). It lifts the sewage at a sewer network's outfall (note 62) and gives:
* the inflow: the pumps' design flow, the peak of the year 15 years on, between the first and design years' flows;
* the wet well: its levels from the incoming sewer's invert, the working pumps' start levels and the stop level, the floor;
* the rising main: the static heads, its losses, its velocities with one pump and with all, and the surge of a power failure;
* the pumps in parallel on their curve against the main's, with every number of them running at the wet well's lowest and top water levels;
* the wet well's plan by the lead pump's cycle and the starts an hour allowed, and the sewage's detention;
* the motor and the energy.

The checks: the design periods of the civil works (30 years) and of the pumps (15), the standby, the head at shut-off, each operating point within the curve, the duty against the design flow, the preferred region, the velocity in a pump's delivery, the main's least and greatest velocities and its velocity at the design year's peak, the cycle's volume, the detention, the motor, the working pressure, the pressure in the up-surge and the down-surge above the vapour pressure.

It follows the CPHEEO Manual on Sewerage and Sewage Treatment Systems (2013), its values cited to it as a whole, as commonly published (D53). It reuses the pump kernel of the pump selection (WAT-050, note 56) and the transmission main's surge (WAT-010). Interpretations 346 to 353 and the items to cross-check are in the code register.

**It is an element of the design registry (D93).** No endpoint, table or screen of its own: it is on the **Sewerage engineering** screen beside the sewer network and the manhole schedule. It is saved, revised, approved, reported, compared and archived as any design is. It has no bar schedule or drawing: asking for them answers 409 "A sewage pumping station has no bar schedule: it is a calculation, not a member."

| Item | State |
|---|---|
| SEW-020 sewage pumping station | done |
| The manual's values: the design periods of a station's civil works and machinery, the detention (`engineering/cpheeo_sewerage.py`) | done |
| The inflow, years and levels taken from a saved sewer network's outfall (D97) | done: the network's data gained the outfall's averages and peaks with the infiltration, its years and invert |
| The sewerage screen and the walkthrough | done |
| The wet well's structure (IS 3370), screens, grit removal, a dry well, variable speed drives | not designed (limits) |

## What it does

* **Inputs.**
  * **Station**: its name.
  * **Inflow**: the source, the first and design years, the average and peak flows of each (the sewage with the infiltration and other flows, as the network's outfall takes them), and the year the pumps are for (blank: 15 years on).
  * **Wet well**: the ground, the incoming sewer's invert, the top water level below it (none), the lead pump's band (1.0 m), the start levels apart (0.15 m), the floor below the lowest water level (0.6 m, the pumps' submergence), the starts an hour (6), the shape (circular or rectangular, with its breadth), the least size for the pumps' layout (3.0 m), and the size (blank: the least for the cycle and the layout).
  * **Pumps**: the curve's source and the curve (3 to 20 points of flow, head and efficiency from shut-off), the working pumps (1) and the standby (1).
  * **Pipework of a pump**: the delivery pipe's length (6 m), bore (150 mm) and fittings' K (5).
  * **Rising main**: its length (1,500 m), bore (200 mm), material and wall (for the wave speed), the formula (Hazen-Williams, C 120 for sewage, or Darcy-Weisbach with k), the minor losses (10 per cent), the delivery's level and residual head, and the main's level at the station.
  * **Surge**: the protection (held to 15 m) and the sewage's temperature.
  * **Motor**: its efficiency (88 per cent), margin (10 per cent) and rating (blank: the next made).
  * **Limits**: the main's least (0.6 m/s) and greatest (3.0 m/s) velocities, a delivery's greatest (3.0 m/s), the preferred region (70 to 120 per cent), the standby's share (50 per cent), the detention (30 minutes), the pipe's working (100 m) and surge (120 m) pressures; the energy rate.
  * Refused, with the reason: a design year not after the first; the pumps' year outside the two; a peak below its average; the invert above the ground; a curve not from shut-off, not in order, drooping towards shut-off or without efficiencies; the main's C or roughness missing; a surge pressure below the working pressure.
* **Inflow.** The source and the flows; the design periods checked; the pumps' year; their design flow and the average flow of their year, each straight between the two years (interpretation 346).
* **Levels of the wet well.** The top water level at the invert less the margin; the working pumps' starts stepped below it, the lead pump's lowest; the lowest water level the band below that, where the pumps stop; the floor the submergence below; the depth from the ground. A table of the levels from the top (interpretation 347).
* **Rising main.** The static heads from the lowest and top water levels to the delivery; the velocity, friction slope and loss at the design flow; the system's head; Lea's economical bore as a first estimate (interpretation 348).
* **Pumps and their pipework.** The curve as a table, the best efficiency point, the working and standby pumps; the delivery's velocity and loss at a pump's design flow. Checked: the standby and the head at shut-off (interpretations 288, 293, 349).
* **Operating points.** With k pumps in parallel, each gives q where its head less its pipework's loss meets the static head and the main's loss at k q, for k from all the working pumps down to one, at the lowest and top water levels. A table of each point: the flows, the head, the losses, the efficiency, the shaft power and the main's velocity. Checked: each within the curve, the duty (all working, the well lowest) against the design flow, the preferred region, the delivery's velocity (interpretations 288, 290, 349).
* **Velocities in the rising main.** Checked: one pump alone with the well lowest, the least flow, not below the self-cleansing velocity; all the working pumps with the well at its top, not above the greatest; the design year's peak, for the pumps that follow, not above the greatest (interpretation 348).
* **Wet well.** The lead pump's greatest flow, alone at the top water level; the least time between its starts, 60 over the starts an hour; the band's volume for that cycle, V = T q / 4, the inflow half the pump's flow; the plan area and the diameter, or length, for it; the size, the greater of that and the layout's, up to 0.1 m. Checked: the band's volume against the cycle's; the time between starts and the starts an hour as built. The volume between the lowest and top water levels, and checked, the detention at the first year's average flow (interpretations 350, 351).
* **Motor.** The greatest power at a pump's shaft at any operating point, its margin, the rating commonly made, checked (interpretation 292).
* **Surge.** The wave speed from the pipe's material and wall, Joukowsky's surge of a power failure at the greatest velocity, the surge held to by the protection; the greatest working head at the station. Checked: the working pressure, the up-surge within the pipe's surge pressure, the down-surge above the vapour pressure (interpretation 352).
* **Energy.** The pumps that carry the average flow of the pumps' year; their input power and the energy for a megalitre at the two levels, the mean; an average day's sewage, its energy and the year's cost (interpretation 353).
* **Notes.** The curve illustrative; the pumps for the later years a selection of their own where the design year's peak is more than the pumps deliver; the wet well as large as the layout asks; the protection to be confirmed by a surge analysis; a point that cannot lift the sewage, or runs beyond the curve.
* **Key results.** The pumps' design flow, the duty flow and head, the motor, the wet well, the detention and the main's velocity with one pump.
* **Charts.** "Head and flow": the system at the two levels, one pump and all the working pumps net of their pipework, the operating points and the design flow. "Cycle of the lead pump": the time between its starts against the inflow, least at half its flow, with the least allowed and the first year's and the pumps' year's average inflows marked. One axis and one unit each.
* **Outputs.** The calculation sheet, the checks, the charts, and the PDF and Word reports. No bar schedule or drawing.

## Worked example (the defaults)

The pumping station at the outfall of Sahyadri Nagar's sewer zone 1 (MH12, note 62): the ground 584.35 m, the incoming sewer's invert 583.10 m. It lifts the sewage through a 1.5 km, 200 mm ductile iron rising main (C 120) to the treatment plant's inlet at 596.50 m.

* **The inflow:** the network's peaks, 21.421 L/s in 2028 and 33.222 L/s in 2058, give the pumps **27.32 L/s** in 2043; the average then is 9.13 L/s.
* **The levels:** the top water level at the invert, 583.10 m, where the pump starts; the lowest 582.10 m, where it stops; the floor 581.50 m, **2.85 m** below the ground. The static head 14.40 m with the well lowest, 13.40 m at the top.
* **The pump:** one working and one standby, on an illustrative curve of 30 L/s at 25.0 m and 72 per cent at its best. It delivers **30.14 L/s at 24.91 m** with the well lowest (the main losing 9.62 m) and 30.91 L/s at the top, both within 70 to 120 per cent of its best efficiency flow; the main runs at **0.96 to 0.98 m/s**, and would at 1.06 m/s with the design year's peak.
* **The wet well:** a cycle of 10 minutes (6 starts an hour) needs 4.64 m3 in the 1.0 m band, a well 2.43 m across; the pumps' layout asks **3.0 m**. The pump starts at most 3.9 times an hour (15.2 minutes apart), and the well holds the first year's average, 7.163 L/s, for **16.4 minutes**.
* **The motor:** 10.34 kW at the shaft with the well at its top, 11.37 kW with the margin: **15 kW**.
* **The surge:** the wave runs at 1,202 m/s; a power failure would raise **120.6 m** in the main unprotected. The protection holds it to 15 m: the working head at the station is 23.24 m, 38.24 m in the up-surge.
* **The energy:** 106.4 kWh a megalitre, 83.9 kWh on an average day of 2043, ₹ 2.30 lakh a year at ₹ 7.5 a kWh.

OK, 19 of 19 checks. Notes: the curve illustrative; the design year's peak, 33.222 L/s, beyond the pump's 30.14 L/s, for a selection of its own in the same wet well; the well as large as the layout asks; the protection to be confirmed by a surge analysis.

Changes that fail checks:
* A wet well of 2.0 m: 3.14 m3 in its band, less than the cycle's 4.64 m3. Not OK, 18 of 19.
* A wet well of 5.5 m with a band of 1.2 m: the sewage stands 66.3 minutes. Not OK, 18 of 19.
* No protection: 143.8 m in the up-surge, more than the pipe's 120 m, and the down-surge far below the vapour pressure. Not OK, 17 of 19.
* The pumps for 2036: 8 years, fewer than the manual's 15. Not OK, 18 of 19.
* A motor of 11 kW: less than 11.37 kW. Not OK, 18 of 19.
* A main of 300 mm: the pump runs out to 40.75 L/s, beyond 120 per cent of its best, and the main at 0.56 m/s. Not OK, 17 of 19.
* Two working pumps of half the flow: one alone runs the main at 0.59 m/s, too slow to clean it. Not OK, 20 of 21.
* The delivery at 620 m: the pump's 33 m at shut-off does not clear the 37.9 m static head; nothing is pumped. Not OK, 13 of 17.

Other choices: a rectangular well 2.0 m wide, 2.5 m long for the layout (16.4 becomes 11.6 minutes); Darcy-Weisbach with k 0.6 mm (29.51 L/s at 25.25 m); two pumps of half the flow in a 150 mm main of 400 m to 594 m (21 of 21); a larger pump whose well is sized by its cycle, 2.6 m (19 of 19).

## How it extends the platform

* **The sewer network's data** gained its main outfall's inflow: the first and design years, the averages and peaks with the infiltration and other flows, and the invert, rounded as a form shows them, for the pumping station's fields (D97). Figures it already held, so no new engine version.
* **The manual's values for a pumping station** (`engineering/cpheeo_sewerage.py`): the design periods of the civil works (30 years) and the pumping machinery (15), and the most the sewage may stand in a wet well (30 minutes).
* **The pump kernel and the surge** of the water elements (`engineering/pumping.py`, `engineering/hydraulics.py`) are reused as they are: the curve read straight between its points, the operating flow, the shaft power, the motors' ratings, the wave speed, the atmosphere and the vapour head.
* **The standards library:** the CPHEEO sewerage manual is cited by all three sewerage elements; its entry names the station's values.

## Validation

* **Hand check** (`tests/handcheck/check_sewage_pumping_station.py`), by other routes than the engine's: the flows as weighted means of the two years'; the levels counted up from the lowest water level; Hazen-Williams in logarithms from the flow and Colebrook-White by bisection; the curve read by a binary search and the operating point by regula falsi in the segment where the balance changes sign; the lead pump's least cycle by a golden-section search over the inflow; the size stepped up by tenths; the detention in litres; the wave speed as 1425 sqrt(E e / (E e + K D)); the motor from a table searched from the top; the checks, status, key results and notes. 15 stations, 1,303 values.
* **Unit tests** (`tests/unit/test_sewage_pumping_station.py`, 24): the manual's values; the worked example, its charts and notes; each refusal; the pumps' year blank, entered and short; three pumps' start levels; a well sized by its cycle, entered too small, too large, rectangular; one pump alone too slow for a main sized for two; the energy of two of three pumps; pumps too weak; a pump beyond its curve; a main unprotected and Darcy-Weisbach; a motor entered; the figures taken from a saved network, the worked example being its outfall; a sweep of 150 stations.
* **API tests** (`tests/api/test_sewerage.py`): the registry lists the element and its hint; a station taken from a saved network, saved, revised to two pumps, refused a pumps' year outside the two, its reports, no bar schedule or drawing, filed under the manual in the standards library, and out of another organisation's reach, on SQLite and PostgreSQL.
* **Client tests:** the sewerage screen offers the pumping station under its code and no longer lists it next.
* **Walkthrough:** the station is opened from the sewerage screen, its inflow and invert taken from the network saved (a first year's peak entered too high put back), its checks, wet well and surge note seen, its charts shown, saved and its PDF downloaded. The PDF and the Word report were read page by page.

## Limits

* Submersible pumps alike, in parallel, on a flooded suction: no NPSH check, no dry well, no pumps in series or at variable speed.
* The pumps' design flow is the peak of their year, straight between the two years; the pumps for the later years are a selection of their own.
* The wet well's plan holds the lead pump's cycle and the layout's least size; the screens, grit removal, overflow, ventilation and the well's structure are not designed.
* The rising main is one pipe of one bore: its profile, air valves and scour valves are not designed; the surge is Joukowsky's at the station, the protection's limit entered, to be confirmed by a surge analysis.
* The curve of the worked example is illustrative; the manual's values are as commonly published, cited to it as a whole (D53).

## Files

* `backend/app/engineering/cpheeo_sewerage.py`
* `backend/app/modules/sewerage/domain/pumping_station.py`, `network.py` (the outfall's inflow offered)
* `backend/app/modules/structural/domain/registry.py` (the entry)
* `backend/app/modules/standards/domain/catalogue.py` and `cited.py`
* `backend/tests/handcheck/check_sewage_pumping_station.py`, `tests/unit/test_sewage_pumping_station.py`, `tests/unit/test_standards_cited.py`, `tests/api/test_sewerage.py`
* `frontend/src/pages/SeweragePage.tsx`, `app/modules.ts`, `pages/water.test.tsx`
* `e2e/walkthrough.js`
