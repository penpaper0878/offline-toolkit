# Module note: sewage treatment plant (SEW-010)

Built 2 January 2027, for 0.14.0. The fourth element of sewerage engineering (phase 4, note 61), the **Sewage treatment plant** (`sewage_treatment_plant`, engine 1.0.0). It treats the sewage arriving at a sewer network's outfall (note 62) by the activated sludge process, the units in series for one design flow, and gives:
* the inflow: the plant's year, 15 years on, and its average and peak flows, between the first and design years' flows;
* the sewage's strength: its BOD and suspended solids, from the loads a head a day and the population, or as measured;
* the preliminary treatment: bar screens in their channels, and grit channels held at their velocity by proportional weirs, with the weir's profile;
* primary settling, for the conventional process: circular tanks, the BOD and solids they remove, their sludge;
* the aeration tanks by the sludge age and the MLSS, the soluble BOD the cells leave by Monod's kinetics, the F/M and the detention;
* the return and waste sludge;
* the oxygen for the BOD removed and the ammonia nitrified, the air from diffusers in the field, and the blowers with their motors;
* secondary settling: circular tanks by their surface, solids and weir loadings;
* the effluent's BOD and suspended solids against the standards notified for sewage treatment plants;
* the plant's capacity, the year the inflow reaches it, and the extension the design year's flow needs.

The checks: the design period; the standbys of the screens, the grit channels and the blowers; the velocities through and approaching the screens, and the head lost half clogged; the grit channels' least and greatest velocities, depth and length; the flow over the weir's base at the first year's average; for the conventional process, the primary tanks' surface loadings at the average and the peak, their least and greatest detention and their weir loading; the MLSS, the sludge age, the detention and the F/M within the process's ranges; the sludge age against the washout's; the aeration tanks' volume; the return ratio; the secondary tanks' surface and solids loadings at the average and the peak and their weir loading; the effluent's BOD and suspended solids. 30 checks for extended aeration, 35 for the conventional process.

It follows the CPHEEO Manual on Sewerage and Sewage Treatment Systems (2013), its values cited to it as a whole, as commonly published (D53), and the standards for the discharge of treated sewage notified for sewage treatment plants (the Ministry of Environment, Forest and Climate Change's notification of 13 October 2017), cited to the notification as a whole; a state pollution control board's stricter consent is entered. Interpretations 354 to 365 and the items to cross-check are in the code register.

**It is an element of the design registry (D93).** No endpoint, table or screen of its own: it is on the **Sewerage engineering** screen beside the sewer network, the manhole schedule and the pumping station. It is saved, revised, approved, reported, compared and archived as any design is. It has no bar schedule or drawing: asking for them answers 409 "A sewage treatment plant has no bar schedule: it is a calculation, not a member."

| Item | State |
|---|---|
| SEW-010 sewage treatment plant | done |
| The manual's values for a treatment plant: the design period, the screens' and grit channels' velocities, the primary and secondary tanks' loadings, the processes' ranges (`engineering/cpheeo_sewerage.py`) | done |
| The standards notified for sewage treatment plants (`engineering/discharge.py`), in the code register and the standards library | done |
| The unit processes' kernel: a grain's settling, the screens' head loss, the proportional weir (`engineering/unit_processes.py`) | done |
| The activated sludge kernel: the kinetics, the oxygen, its transfer, the air and the blowers (`engineering/activated_sludge.py`) | done |
| The inflow, years, populations and site's level taken from a saved sewer network's outfall (D97) | done: the network's data gained the first year's population |
| The sewerage screen and the walkthrough | done |
| Disinfection, nutrient removal, the sludge's treatment, the hydraulic profile, the later modules, the tanks' structure | not designed (limits; SEW-014 to SEW-019) |

## What it does

* **Inputs.**
  * **Plant**: its name and the process: extended aeration, without primary settling (the default, for a small plant), or the conventional process, with primary settling.
  * **Inflow**: the source, the first and design years, the average and peak flows of each (the sewage with the infiltration and other flows, as the network's outfall takes them), and the year the plant is for (blank: 15 years on).
  * **Sewage**: its strength from the loads a head a day (30 g of BOD, 40 g of suspended solids) and the populations of the two years, or measured (its BOD and suspended solids); its coldest temperature (20 °C), for the kinetics; the site's level.
  * **Effluent**: the standards, for metro cities and the state capitals named, for other areas, or the pollution control board's consent with its limits; the suspended solids leaving the secondary tanks (20 mg/L).
  * **Screens**: the working screens and the standby; the bars' clear spacing (20 mm), thickness (10 mm), shape (Kirschmer's factors: rectangular, rounded in front, circular, rounded, teardrop) and angle (60 degrees); the channel's width (blank: sized); the head lost allowed half clogged (0.15 m).
  * **Grit channels**: the working channels and the standby; the smallest grit removed (0.15 mm) and its specific gravity (2.65); the velocity the weirs hold (0.3 m/s); the most depth at the peak (0.3 m); the allowance for the turbulence (1.5); the least width of a channel (0.3 m); the width and length (blank: sized); the height of the weir's rectangular base (0.05 m).
  * **Primary tanks** (the conventional process): the number (2), side water depth (3.0 m), the BOD (30 per cent) and solids (60 per cent) they remove, the solids in their sludge (4 per cent), the diameter (blank: sized).
  * **Aeration tanks**: the MLSS (3,500 mg/L), sludge age (25 days) and volatile share (0.8); the kinetic coefficients at 20 °C, the yield (0.6), decay (0.06 a day), greatest rate of use (5 a day) and half-velocity constant (60 mg/L); the ammonia nitrified (25 mg/L as nitrogen); the number (2), depth (4.0 m) and length over width (2); the width and length (blank: sized).
  * **Return sludge**: the sludge volume index (100 mL/g).
  * **Air**: the sewage's warmest (30 °C) and the blowers' inlet's hottest (40 °C); the oxygen kept in the tanks (2.0 mg/L); alpha (0.5) and beta (0.95); the diffusers' standard transfer efficiency (20 per cent) and height above the floor (0.3 m); the peak oxygen demand over the average (1.5); the losses in the air mains and diffusers (0.5 m); the working blowers and the standby; the blowers' efficiency (70 per cent).
  * **Secondary tanks**: the number (2), side water depth (3.5 m), the diameter (blank: sized).
  * Refused, with the reason: a design year not after the first; the plant's year outside the two; a peak below its average; a return sludge, 10^6 / SVI, no thicker than the MLSS; a sludge age too short for the cells to grow at the coldest temperature (the least it must exceed given); the oxygen kept in the tanks not below its saturation in the sewage; the diffusers not below the water.
  * Stopped, with the reason: cells that would leave no less soluble BOD than reaches them; an effluent that carries away no less solids than the cells grow, leaving none to waste.
* **Inflow.** The source and the flows; the plant's year and the design period checked; its average and peak flows, straight between the two years; the design flow as a day's volume and in MLD; the peak factor at the plant (interpretation 354).
* **Sewage.** The populations of the two years and of the plant's, the loads a head a day, the loads and the concentrations; or the strength as measured; the coldest temperature (interpretation 355).
* **Screens.** The peak flow through each working screen; the depth of flow, the grit channels' (their floors level with the screens'); the bars and their open share; the channel's width, the greatest of that for the velocity through the openings at the peak, that for the head lost half clogged and the least; the approach velocity, the same at every flow the weirs hold; the velocity through the openings. Checked: the standby, the velocity through the openings, the approach. Kirschmer's head loss clean; the velocity through the openings half clogged, doubled, and its head loss as an orifice, checked (interpretation 356).
* **Grit chambers.** The standby checked; the grit's settling velocity in the transitional range, by iteration on its drag, with the sewage's viscosity at its temperature; the peak flow along each channel at the velocity the weirs hold, checked within the manual's band; the width for the most depth, adopted to 0.05 m; the depth at the peak, checked; the length for the grit to settle through that depth with the allowance, adopted to 0.1 m and checked; the detention and the surface loading (interpretation 357).
* **Proportional weir.** The height of its base, its base width, its crest below the channel's floor; the water over the crest and the flow over it at the peak; the depth and the water over the crest at the first year's average, checked above the base; a table of the opening's width by the height above the crest (interpretation 358).
* **Primary settling** (the conventional process). The areas for the surface loadings at the average and the peak and for the least detention, the diameter for the weir loading, the diameter adopted; the loadings and the detention, checked; the BOD and solids removed and leaving; the primary sludge's dry solids and volume (interpretation 359).
* **Aeration tanks.** The process; the BOD into the tanks; the MLSS, checked within the process's range; the MLVSS; the sludge age, checked within the range; the kinetic coefficients, corrected to the coldest temperature; the soluble BOD the cells leave, by Monod's kinetics; the washout's sludge age, checked at least twice over; the volume needed; the tanks' width and length, adopted to 0.1 m, or entered; the volume provided, checked; the detention and the F/M, checked within the process's ranges (interpretation 360).
* **Return and waste sludge.** The return sludge's solids by the sludge volume index; the return ratio holding the MLSS, checked; the return flow; the cells grown and the sludge wasted; the solids leaving in the effluent; the waste sludge drawn from the return (interpretation 361).
* **Oxygen and air.** The oxygen for the BOD removed, less the cells grown's, and for the ammonia nitrified; a kilogram of BOD's; the saturation at 20 °C and at the warmest by Benson and Krause, at the site's pressure; the oxygen to transfer at the standard conditions, the average and the peak; the air, the average and the peak; the blowers, the standby checked; a blower's air, its mass, the head it works against, the ratio of the pressures, its power by adiabatic compression and its motor, the next standard rating (interpretation 362).
* **Secondary settling.** The flows into each tank, the return with them; the areas for the surface loadings and the solids loadings at the average and the peak, the diameter for the weir loading; the diameter adopted; the five loadings checked against the process's; the detention (interpretation 363).
* **Effluent.** The standards chosen and their limits; the BOD of the effluent's suspended solids and the effluent's BOD, the soluble BOD with it; both checked; the BOD removed by the plant; a table of the sludge to the sludge works (interpretation 364).
* **Capacity.** For each check bound by the flow, the multiple of the design flow at which it is reached; the least, the unit that sets the capacity; the average flow the plant can treat; the year the inflow reaches it; the extension for the design year's average flow (interpretation 365).
* **Notes.** The loads a head a day and the kinetic coefficients illustrative; the faecal coliforms' limit calling for disinfection, and the pH, not designed; a blower's motor beyond the largest rating.
* **Key results.** The design flow, the primary tanks (the conventional process), the aeration tanks, the secondary tanks, the air at the peak, the effluent's BOD and the capacity.
* **Charts.** "Inflow and the plant's capacity": the average inflow from the first year to the design year, the capacity and the plant's year at its design flow. "Opening of the proportional weir": the edges of the opening against the height above the crest, with the water at the peak of the plant's year and at the first year's average. One axis and one unit each, their titles short for the workspace's chart panel, the notes saying what they measure.
* **Outputs.** The calculation sheet, the checks, the charts, and the PDF and Word reports. No bar schedule or drawing.

## Worked example (the defaults)

The plant for Sahyadri Nagar's sewer zone 1 at its outfall (MH12, note 62), the ground 584.35 m. Extended aeration, without primary settling, the effluent to the standards for other areas.

* **The inflow:** the network's outfall, 7.163 L/s on average and 21.421 L/s at the peak in 2028, 11.097 and 33.222 in 2058. The plant is for 2043, 15 years on: **9.130 L/s**, 788.8 m3 a day (0.789 MLD), and 27.32 L/s at the peak, 2.99 times.
* **The sewage:** 7,276.5 people in 2043, straight between 5,703 and 8,850, at 30 g of BOD and 40 g of suspended solids a head a day: 218.3 and 291.1 kg a day, **276.7 and 369.0 mg/L**.
* **The screens:** a screen of 10 mm bars at 20 mm and 60 degrees, and a standby, hand raked. The velocity through the openings needs a channel 0.114 m wide, the head lost half clogged 0.189 m; the least, **0.30 m**, is adopted. The sewage approaches at 0.35 m/s at every flow and passes through the openings at 0.45 m/s at the peak; the clean screen loses 0.005 m, the half clogged **0.060 m**, within 0.15 m.
* **The grit chambers:** a channel and a standby. The grit of 0.15 mm settles at **16.4 mm/s** (Re 2.46, C_D 12.0). At 0.3 m/s the peak needs 0.304 m of width for 0.3 m of depth: **0.35 m** wide, 0.260 m deep at the peak; its length for the grit to settle with the allowance, 7.14 m: **7.2 m**, 24 seconds at the peak.
* **The proportional weir:** a base 0.05 m high and **0.171 m** wide, its crest 0.017 m below the channel's floor; 0.277 m over the crest at the peak, and 0.085 m at the first year's average, above the base.
* **The aeration tanks:** at 3,500 mg/L of MLSS (2,800 of MLVSS) and a sludge age of 25 days, the cells leave **2.07 mg/L** of soluble BOD and wash out below 0.42 days. 464.3 m3 is needed: two tanks of **10.8 by 5.4 m, 4.0 m deep**, 466.6 m3, 14.2 hours at the average flow and an F/M of 0.134.
* **The sludge:** the return sludge at 10,000 mg/L, the return ratio **0.54**, 424.8 m3 a day; 52.0 kg of cells grow a day, 65.0 kg of sludge is wasted, 15.8 kg of it leaving in the effluent: **4.93 m3** a day drawn from the return.
* **The air:** 244.8 kg of oxygen a day for the BOD and 90.1 kg for 25 mg/L of ammonia nitrified, **334.9 kg**, 1.55 kg a kilogram of BOD removed. At 30 °C and 584 m the saturation is 7.05 mg/L; 42.6 kg an hour at the standard conditions on average, 63.9 at the peak; at 20 per cent transfer, **1,144 m3 of air an hour** at the peak. One blower and a standby, against 4.2 m of water: **18.7 kW**, a 22 kW motor.
* **The secondary tanks:** the surface loading at the peak, 35 m3/m2/day, asks the most, 33.7 m2 a tank: two tanks of **6.6 m**, 11.5 and 34.5 m3/m2/day, 62.1 and 142.5 kg/m2/day, 19.0 m3/m/day over the weir, 7.3 hours.
* **The effluent:** the 20 mg/L of suspended solids carry 12.6 mg/L of BOD, the effluent's BOD **14.6 mg/L**: within the 30 and 100 of the standards for other areas, 94.7 per cent of the BOD removed.
* **The capacity:** the aeration tanks' volume is reached first, at 1.005 times the design flow: the plant treats **0.793 MLD**, which the inflow reaches in 2043.3; the flow of 2058 needs **0.166 MLD** more.

OK, 30 of 30 checks. Notes: the loads a head a day and the kinetic coefficients illustrative; the faecal coliforms' limit calls for disinfection, and the pH is to lie within 6.5 to 9.0, neither designed.

Changes that fail checks:
* An existing plant's aeration tanks of 10.0 by 5.0 m: 400 m3, less than the 464.3 m3 needed; the plant treats 0.680 MLD. Not OK, 29 of 30.
* A sludge age of 35 days: beyond the 30 of extended aeration. Not OK, 29 of 30.
* An MLSS of 2,500 mg/L: below the 3,000 of extended aeration. Not OK, 29 of 30.
* An MLSS of 5,000 mg/L: the smaller tanks detain the sewage 10.0 hours, less than 12; the plant treats 0.655 MLD, set by the detention. Not OK, 29 of 30.
* The board's consent of 10 mg/L of BOD and 20 of suspended solids: 14.6 mg/L, more than 10. Not OK, 29 of 30.
* A grit channel entered 0.25 m wide: 0.364 m deep at the peak, more than 0.3 m, and the deeper sewage approaches the screen at 0.25 m/s, less than 0.3. Not OK, 28 of 30.
* A screen's channel entered 0.15 m wide: 0.239 m lost half clogged, more than 0.15 m. Not OK, 29 of 30.
* No standby blower. Not OK, 29 of 30.
* A first year's average of 2 L/s: 0.036 m over the weir's crest, below its base of 0.05 m. Not OK, 29 of 30.
* The plant for 2038: 10 years, fewer than the manual's 15. Not OK, 29 of 30.
* Secondary tanks entered 5.5 m: 16.6 and 49.7 m3/m2/day, more than 15 and 35, and 205.2 kg/m2/day at the peak, more than 170. Not OK, 27 of 30.
* The conventional process at 2,500 mg/L and 8 days: 7.4 hours, more than 6, and an F/M of 0.25, less than 0.3. Not OK, 33 of 35.

Other choices:
* The conventional process in a metro city, at 2,800 mg/L and 6 days, no ammonia nitrified: two primary tanks of 3.6 m (38.7 and 116.0 m3/m2/day, 1.86 hours) remove 30 per cent of the BOD and 60 of the solids, 174.6 kg of primary sludge a day (4.28 m3 at 4 per cent); two aeration tanks of 6.5 by 3.4 m, 5.4 hours and an F/M of 0.31; 430 m3 of air an hour at the peak, a 7.5 kW blower; two secondary tanks of 5.5 m; the effluent's BOD 17.5 mg/L, within the metro cities' 20. OK, 35 of 35.
* A sewage measured at 250 and 300 mg/L: aeration tanks of 10.1 by 5.2 m. OK, 30 of 30.
* A sewage at 15 °C at its coldest: the cells slower, aeration tanks of 11.4 by 5.7 m, the effluent's BOD 14.8 mg/L. OK, 30 of 30.
* An existing plant's larger units (aeration tanks of 11.5 by 6.0 m, secondary tanks of 7.5 m, grit channels 9.0 m long): it treats 0.909 MLD. OK, 30 of 30.
* A town of 88,000 (110 L/s on average in the design year): 7.776 MLD, two aeration tanks of 33.8 by 16.9 m, two secondary tanks of 18.9 m, 11,254 m3 of air an hour. OK, 30 of 30.

## How it extends the platform

* **The sewer network's data** gained its first year's population at the main outfall (`first_population`), the first year's share of the population it serves, for the treatment plant's field (D97). A figure it already held, so no new engine version.
* **The manual's values for a treatment plant** (`engineering/cpheeo_sewerage.py`): the design period (15 years), the velocities through and approaching the screens, the grit channels' band, the primary tanks' surface loadings, detention and weir loading, the secondary tanks' weir loading, and the two processes' ranges (the MLSS, F/M, detention, sludge age, the most return and the secondary tanks' surface and solids loadings).
* **The standards notified for sewage treatment plants** (`engineering/discharge.py`): the BOD and suspended solids for metro cities and the state capitals named and for other areas, the faecal coliforms and the pH. A new code in the code register and the built-in register of the standards library, `MoEFCC STP Standards:2017` (a notification, of kind "other"); the citation parser reads its designation, and the clause index files the plant's effluent checks under it.
* **The unit processes' kernel** (`engineering/unit_processes.py`, the water treatment plant's) gained a grain's settling in the transitional range, Kirschmer's head loss through bar screens and the loss through a clogged screen as an orifice, and the proportional weir.
* **The activated sludge kernel** (`engineering/activated_sludge.py`, new): Monod's kinetics at steady state, the washout, the volume, the cells grown, the oxygen, its saturation by Benson and Krause, its transfer at the standard conditions, the air that carries it and a blower's power.
* **The pump kernel's motor ratings** serve the blowers' motors; the hydraulics kernel gives the viscosity and the atmosphere at the site.
* **The standards library:** the CPHEEO sewerage manual is cited by all four sewerage elements; its entry names the plant's values.

## Validation

* **Hand check** (`tests/handcheck/check_sewage_treatment.py`), by other routes than the engine's: the flows and population as weighted means; the grit's settling by bisection on the grain's weight against its drag, the viscosity by Vogel's equation with the natural exponential; the widths, lengths, plans and diameters by stepping up until every criterion serves; the proportional weir from the flow over its opening integrated strip by strip by Simpson's rule after a substitution that smooths it; the soluble BOD and the washout by bisection on the cells' growth balance; the volume and the cells from the cells' mass balance; the return ratio from the solids balance round the secondary tanks; the saturation by Horner's rule; the atmosphere through the standard atmosphere's lapse; the capacity and its year by bisection; the checks, status, key results and notes, each check's values. 20 plants, 3,223 values, among them two stops. Planted faults in the engine (the secondary weir loading, the grit channels' band, the BOD of the solids, the sludge age's margin, the sludge's specific gravity, Kirschmer's formula, the kinetics' temperature factor) are each caught.
* **Unit tests** (`tests/unit/test_sewage_treatment.py`, 24): the manual's and the notification's values; a grain's settling; the screens' loss and the weir; the kinetics, oxygen and air; the constants the sheet prints, the kernels'; the worked example, its charts and notes; each refusal; the stops; the plant's year blank, entered and short; the strength per head or measured and the temperature; the screens sized for the velocity and the loss; the grit channels' velocity held by their weirs; the conventional process; the return ratio, the effluent and the standards; the capacity; the figures taken from a saved network, the worked example being its outfall; the registry entry; a sweep of 150 plants.
* **API tests** (`tests/api/test_sewerage.py`): the registry lists the element and its hint; a plant taken from a saved network, filed under the notification while its effluent is checked against it, revised to the conventional process in a metro city and to the board's consent, refused a plant's year outside the two, its reports, no bar schedule or drawing, and out of another organisation's reach, on SQLite and PostgreSQL.
* **Client tests:** the sewerage screen offers the treatment plant under its two codes and no longer lists it next.
* **Walkthrough:** the plant is opened from the sewerage screen, its inflow, years, populations and level taken from the network saved (a first year's average entered too low for the weir put back), its checks, aeration tanks and disinfection note seen, its charts shown, saved and its PDF downloaded.

## Limits

* The units in series for one design flow, the average and peak of the plant's year straight between the first and design years'; the modules for the later years are a design of their own (SEW-018; interpretations 354, 365).
* The activated sludge process only, conventional or extended aeration, with diffused air: trickling filters, sequencing batch reactors, moving bed reactors, ponds and surface aerators are not designed. The kinetic coefficients, the loads a head a day and the diffusers' transfer efficiency of the worked example are illustrative (interpretations 355, 360, 362).
* The effluent's BOD and suspended solids are checked against the standards; its faecal coliforms call for disinfection (SEW-015) and a stricter consent's nitrogen and phosphorus for nutrient removal (SEW-017), neither designed. The sludge's thickening, digestion and drying are not designed (SEW-014): the sheet gives the sludge to be handled (interpretations 361, 364).
* The channels, tanks and weirs are sized in plan and depth: their levels through the plant, the hydraulic profile (SEW-016), the inlet and outlet arrangements, the scrapers and the tanks' structure (IS 3370, SEW-019) are not designed (interpretations 356 to 359, 363).
* The manual's values are as commonly published, cited to it as a whole, and the standards to their notification as a whole (D53).

## Files

* `backend/app/engineering/cpheeo_sewerage.py`, `discharge.py`, `unit_processes.py`, `activated_sludge.py`
* `backend/app/modules/sewerage/domain/sewage_treatment.py`, `network.py` (the first year's population offered)
* `backend/app/modules/structural/domain/registry.py` (the entry)
* `backend/app/modules/standards/domain/catalogue.py`, `citation.py` and `cited.py`
* `backend/tests/handcheck/check_sewage_treatment.py`, `tests/unit/test_sewage_treatment.py`, `tests/unit/test_standards_cited.py`, `tests/unit/test_standards_domain.py`, `tests/api/test_sewerage.py`, `tests/api/test_structural.py`, `tests/api/test_design_groups.py`
* `frontend/src/pages/SeweragePage.tsx`, `app/modules.ts`, `pages/water.test.tsx`
* `e2e/walkthrough.js`
