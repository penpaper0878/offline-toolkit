# Module note: water treatment plant (WAT-060)

Built 1 January 2027; released in 0.13.0 on 1 January 2027. The ninth element of water engineering (phase 3), the **Water treatment plant** (`treatment_plant`, engine 1.0.0), the last of the roadmap's water supply items. It designs the conventional plant for a river's water, its units in series for one design flow, and works out:
* the design flow, the day's demand of the design year with the water used in the plant, treated in the hours it runs, checked against Table 2.1's 15 years for treatment units;
* a cascade aerator at the inlet (optional), its area for the flow and its fall;
* the alum: the day's use, the store, the solution tanks and the dosing;
* flash mixers, square tanks sized for their detention, with the power for their velocity gradient and the motor;
* clariflocculators: paddle flocculation in the central zone (its detention, velocity gradient, G t, the paddles' velocity and area) and clarification in the ring round it (its surface loading, detention and weir loading);
* rapid gravity filters: their number and size, the rate, the sand, the underdrains (laterals, perforations and manifold), the backwash, its water against the water allowed for treatment, and the wash troughs;
* chlorination: the dose, the chlorinators and their standby, the store, the residual and the contact time;
* the plant's capacity: the demand at which the first check bound by the flow is reached, the year the demand reaches it, and the extension the last stage's demand needs.

Its demand is taken from a water demand saved in the project, as a table (D94).

It follows the CPHEEO Manual on Water Supply and Treatment (third edition, 1999), cited "as commonly published" (D53): Table 2.1's design period, and the manual as a whole for the units, whose clause numbers and figures are not confirmed. The water's viscosity is Vogel's equation, and the power to stir it Camp and Stein's. Interpretations 312 to 323 and the items to cross-check are in the code register.

**It is an element of the design registry (D93), and one element designs the whole plant (D100).** It is a calculation, not a member:
* it is saved, revised, approved, reported, compared and archived as any design is;
* it has no bar schedule, take-off or drawing: asking for them answers 409 "A water treatment plant has no bar schedule: it is a calculation, not a member."

| Item | State |
|---|---|
| WAT-060 the treatment plant's units | done |
| D100: one element for the whole plant | done: the units share the flow, and the wash water is checked against the water the design flow allows for treatment |
| The sheet's markup: a root as a power, `(V / k)^(1/3)` | done: raised on screen, in the PDF and in the Word report (it was printed as written) |
| The form's unit column fits the longest unit of the element | done: measured as drawn, 46 px at the least (m³/m²/day and N/mm² were cut) |

## What it does

* **Inputs.**
  * **Scheme**: the plant's name.
  * **Flow**:
    * the stages, one to six in order of their years, each with the average day's demand in MLD (default the water demand's 2028, 2043 and 2058 figures), taken from a water demand or entered, with the source of the demand;
    * the design year (default 2043, 15 years after the first stage);
    * a maximum day factor (1.0), the water used in the plant as a share of the demand (5 per cent), the hours the plant runs (20) and the water's temperature (20 °C; enter the coldest).
  * **Aeration**: a switch for the cascade aerator (on), its area for each m³/h of the flow (0.03 m²), its steps and their rise (four of 0.3 m), and a diameter entered (blank: sized). The aerator's rows show only with it.
  * **Coagulant**: the alum's average and greatest doses (30 and 60 mg/L, illustrative), the days stored (30), the solution's strength (10 per cent) and how often a batch is made up (8 hours).
  * **Flash mixer**: the mixers in parallel (one), the target detention (45 s), the velocity gradient (300 per second), the depth over the side (1.5) and the drive's efficiency (0.75, used for the flocculators too).
  * **Flocculation**: the clariflocculators in parallel (two), the target detention (30 minutes), the depth (3.5 m), the velocity gradient (30 per second), the paddles' tip velocity (0.5 m/s), the water's slip (0.75), the paddles' drag coefficient (1.8), a diameter entered (blank: sized) and the flocculator's wall (0.3 m).
  * **Clarification**: the surface loading (30 m³/m²/day, the most), the detention (2.5 hours, the least), the side water depth (3.5 m), the weir loading (300 m³/m/day, the most) and a diameter entered (blank: sized).
  * **Filters**: the rate (100 m³/m²/day, the most), a number entered (blank: sized), the largest area of a filter (100 m²), the length over the width (1.25), the sand's depth, effective size and uniformity coefficient (0.75 m, 0.5 mm, 1.5), the gravel (0.45 m), the water over the sand (1.5 m) and the free board (0.5 m).
  * **Underdrains**: the perforations' diameter (12 mm) and their least share of the bed (0.25 per cent), and the laterals' spacing (0.2 m).
  * **Backwash**: the rate (0.5 m/min) and time (8 minutes), the filter run (24 hours), the washes the tank holds (two), the troughs (blank: sized) and their width (0.35 m).
  * **Disinfection**: the chlorine demand and the residual (1.0 and 0.5 mg/L, illustrative), the greatest dose (3.0 mg/L), the chlorinators working and standby and the capacity of each (one and one, 5 kg/h), the days stored (30), the container (900 kg) and the contact time (30 minutes).
* **Flow.** The source of the demand first (interpretation 312), each stage, the design year and Table 2.1's period for treatment units, checked. The design year's demand straight between the stages either side, the water treated in the day Q_d = k_d D_t (1 + w) 10³, the design flow Q = Q_d / (3600 h), in an hour and as a day's volume; the water's viscosity by Vogel's equation (interpretation 313).
* **Aeration.** The area needed A_r = a Q_h, the lowest step's diameter, rounded up to 0.1 m, its area, checked, and the fall n r, checked within 1 to 3 m (interpretation 314).
* **Coagulant.** The alum for the day at the average and the greatest doses, the store, a batch at the greatest dose, each of the two solution tanks, and the solution dosed (interpretation 315).
* **Flash mixing.** The flow through each mixer, the volume for the target, the side (V_r / k)^(1/3) and the depth, each rounded up to 0.1 m, the volume, the detention checked within 30 to 60 s, the velocity gradient checked, the power P = G² μ V, the power at the motor and the motor (interpretations 316, 313).
* **Flocculation.** The flow through each clariflocculator, the volume for the target, the flocculator's diameter, rounded up to 0.1 m, its volume and detention, checked within 10 to 40 minutes; the velocity gradient, checked within 10 to 75 per second, and G t within 10⁴ to 10⁵; the power and the motor; the paddles' tip velocity, checked within 0.2 to 0.6 m/s, their velocity relative to the water, their area A_p = 2 P / (C_D ρ v_r³) and its share of the flocculator's section, checked within 10 to 25 per cent (interpretation 317).
* **Clarification.** The flow as a day's volume, the ring's inside diameter round the flocculator's wall, the areas and diameters for the surface loading, the detention and the weir, the diameter adopted (the greatest, rounded up to 0.1 m), the ring's area, and the three checked (interpretation 318).
* **Filtration.** The area needed, the number as commonly taken for the flow, N₀ = 1.22 √Q, the number adopted (even, at least two, none beyond the largest area), a filter's width and length, rounded up to 0.1 m, its area, checked, the rate checked, the rate with one filter washing, the sand checked (its depth, effective size and uniformity), and the box's depth (interpretation 319).
* **Underdrains.** The laterals either side of the manifold, a lateral's length, a perforation's area, the perforations in a lateral and their share of the bed, checked within 0.2 to 0.5 per cent; a lateral's bore, the next made for twice its perforations' area, and its length against 60 bores, checked; the manifold's bore, the next made for 1.5 times the laterals' area, checked (interpretation 320).
* **Backwash.** The flow and water for a wash, the washes in a day, the day's wash water checked against the water allowed for treatment, the wash water tank, the troughs across the filter, their spacing checked, and a trough's water and depth, h_t = (q_t / (1.38 b_t))^(2/3) (interpretation 321).
* **Disinfection.** The demand and the residual, the residual checked, the dose, the chlorine for the day, the chlorine in an hour at the greatest dose against the chlorinators working, the standby checked, the store and its containers, and the contact time, checked, with the water held for it (interpretation 322).
* **Capacity.** The flow each of the nine checks bound by the flow allows, as a multiple of the design flow; the least, naming its check; the average day's demand the plant can treat, D_c = F D_t; the year the demand reaches it; and the extension for the last stage's demand, or none (interpretation 323).
* **Notes.**
  * the doses are illustrative: jar tests settle the alum's and tests on the filtered water the chlorine's (always);
  * with one stage, the design period is not checked;
  * an underdrain's bore beyond the largest listed, 3000 mm, is made to order;
  * a motor beyond the largest rating, 1000 kW, is made to order.
* **Stop.** A clariflocculator's diameter entered that leaves no ring round the flocculator stops the calculation with a message.
* **Key results.** The design flow, the cascade aerator, the flash mixers ("1 of 2.3 x 2.3 x 3.1 m"), the clariflocculators ("2 of 28.3 m"), the filters ("8 of 7.0 x 5.6 m"), the chlorine for the day and the plant's capacity.
* **Chart.** "Demand and the plant's capacity, <plant>": the average day's demand through the stages (strong ink), the plant's capacity (slot 1, dashed) and the design year's demand (slot 2). Its note names the check that sets the capacity, the year the demand reaches it, and the extension. One axis, one unit; drawn with two stages or more.
* **Outputs.** The calculation sheet, the checks, the chart, the PDF and Word reports. No bar schedule, take-off or drawing.

## Worked example (the defaults)

Sahyadri Nagar's plant, fed by the raw water pumps from the intake well (WAT-021), treats the water demand's 24.803 MLD in 2043, 15 years after 2028 as Table 2.1 gives treatment units, with 5 per cent more used in the plant: **26,043 m³ in 20 hours, 361.7 L/s** (1302.2 m³/h). The water at 20 °C has a viscosity of 1.0017 mPa s.

* **Aerator:** 0.03 m² for each m³/h needs 39.06 m²: a cascade **7.1 m** across, four steps of 0.3 m, a fall of 1.2 m.
* **Alum:** 781 kg a day at 30 mg/L, 23.4 t stored for 30 days. At 60 mg/L a batch of 8 hours is 625 kg, two solution tanks of 6.25 m³ at 10 per cent, dosed at 781 L/h.
* **Flash mixer:** one, **2.3 m square and 3.1 m deep**, 45.3 s; 1.48 kW into the water at G 300 per second, 1.97 kW at the motor: a 2.2 kW motor.
* **Clariflocculators:** two. Each flocculator is **10.9 m across** and 3.5 m deep, 30.1 minutes at G 30 per second (G t 54,175), 294 W into the water (a 0.55 kW motor); its paddles at 0.5 m/s, moving at 0.375 m/s through the water, need 6.2 m², 16.3 per cent of its section. The clarifier round it, inside 11.5 m, is **28.3 m across**, set by the surface loading: 29.76 m³/m²/day, 2.82 hours, a weir loading of 176 m³/m/day.
* **Filters:** 313 m² at 100 m³/m²/day; 1.22 √31.25 = 6.8 gives **eight filters of 7.0 by 5.6 m**, 39.2 m² each, at 99.66 m³/m²/day (113.9 with one washing). Sand 0.75 m deep, 0.5 mm, uniformity 1.5; the box 3.2 m deep.
* **Underdrains:** 70 laterals of **65 mm**, 2.8 m long, each with 13 perforations of 12 mm, 0.263 per cent of the bed; a **700 mm** manifold.
* **Backwash:** 0.5 m/min for 8 minutes, 157 m³ a wash at 0.327 m³/s; 6.7 washes a day, **1045 m³, 4.21 per cent of the demand**, within the 5 per cent allowed. The tank holds 314 m³. **Four troughs** 1.75 m apart, 0.35 m wide, 0.31 m of water, **0.45 m deep**.
* **Chlorine:** 1.0 mg/L of demand and 0.5 mg/L residual, **39.1 kg a day**; the greatest dose needs 3.91 kg/h: one 5 kg/h chlorinator working and one standby. 1172 kg stored in two 900 kg tonners. 30 minutes of contact holds 651 m³ in the clear water sump.
* **Capacity:** the rate of filtration allows 1.003 times the design flow, the least of the nine (the clarifier's surface loading 1.008, the aerator's area 1.013, the chlorinators 1.280, the clarifier's detention 1.129, the flash mixer 1.511, the weir 1.707, the flocculator's detention 3.010 and G t 5.418). The plant treats **24.89 MLD**, which the demand reaches in 2043; the demand of 2058 needs **5.53 MLD more**.

OK, 38 of 38 checks (35 without the aerator).

Changes that fail checks:
* A clariflocculator of 24 m loads its clarifier at 44.8 m³/m²/day and holds the water 1.87 hours: Not OK, 36 of 38. The capacity falls to 16.60 MLD, below the demand of 2028, set by the surface loading.
* A clariflocculator of 11 m, within the flocculator's 11.5 m: stopped, with a message asking for a larger diameter.
* A rate of 80 m³/m²/day: eight larger filters of 7.8 by 6.3 m wash 1310 m³ a day, 5.28 per cent of the demand, beyond the 5 allowed: Not OK, 37 of 38.
* A velocity gradient of 80 per second in the flocculators: beyond 75, G t 144,467 beyond 10⁵, and paddles of 116 per cent of the section: Not OK, 35 of 38.

## How it extends the platform

* **D100: one element for the whole plant.** The units share the design flow, and the wash water, the filters' own figure, is checked against the water the design flow allows for treatment. The capacity is the least of what each unit allows. Separate elements for each unit would each repeat the flow and could not check either. The units are still designed by their own functions, so that the hand check plants a fault in one.
* **A kernel of unit processes.** `app/engineering/unit_processes.py` holds the physics a later unit can reuse: the power for a velocity gradient, the paddles' area for a power, a trough's depth for its flow, the number of filters for a flow, and the next nominal bore of a pipe. `hydraulics.dynamic_viscosity` is Vogel's equation.
* **A root as a power.** `(V / k)^(1/3)` in a formula line was printed as written. The sheet's markup raises a bracketed fraction as a power, on screen, in the PDF and in the Word report, and leaves any other bracket after a caret alone.
* **The form's unit column.** The grid's unit column was 46 px wide, which cut m³/m²/day (and N/mm² in some fonts). It now fits the widest unit of the element, measured on a hidden probe as the page draws it (its markup and font), and keeps 46 px at the least. Rows shown or hidden by other inputs do not move it, and a grid drawn while hidden is measured again when it is shown.
* **The water screen.** "Water treatment plant" joins the list ("New water treatment plant"); the next calculation is the extended period simulation of a network (WAT-041, note 60, since built).

## Limits

* One line of the conventional units: a cascade aerator, flash mixers, clariflocculators, rapid gravity filters and chlorination. No plain sedimentation, tube settlers, separate flocculators and rectangular clarifiers, slow sand or pressure filters, or other coagulants, softening or fluoridation.
* The doses are entered, not found: jar tests and tests on the filtered water settle them.
* The hydraulic profile through the plant, the sludge and its disposal, the chemical house, the pipework between the units and the plant's layout are not designed.
* The clear water sump and its pumps are designed elsewhere (WAT-020, WAT-050); the contact time's water is worked out for the sump to hold.
* The filters are checked with all of them filtering; the rate with one washing is given. The filter's head loss through its run, and the backwash's expansion of the bed, are not worked out.
* The manual's 1999 edition as commonly published, its clause numbers for treatment not confirmed (the code register lists them to cross-check).

## Tests

* Hand check `tests/handcheck/check_treatment.py`: 32 treatment plants (4419 values), by independent routes:
  * the design year's demand as a weighted mean of the stages either side, and the flow in litres over seconds;
  * Vogel's equation through the natural exponent, held to the tabulated viscosities from 10 to 40 °C within 0.6 per cent;
  * every size rounded up by a search in decimetres; the filters by counting up; the motors and bores by scanning the lists restated;
  * the paddles through their drag force; a trough's water by bisection on its discharge;
  * the capacity by bisection on each check's flow, and the year by bisection on the demand;
  * the checks, the status, the key results and the notes.

  The cases cover:
  * the worked example, with and without the aerator;
  * an aerator too small, too short or too tall a fall; a mixer held too short or too long, or at too low a gradient; two mixers in warm water;
  * flocculators too small or too large, stirred too hard or too gently, G t too small or too large;
  * a clariflocculator too small, a shallow clarifier, one clariflocculator with the weir governing;
  * filters too few, one filter, poor sand at a fast rate, sand too fine; perforations too few or too many;
  * a hard wash, troughs too few, no water allowed for treatment;
  * chlorination short of its capacity, standby, residual and contact;
  * a design year too soon, the last stage's year, one stage, the maximum day all day, stages unevenly spaced;
  * a large plant (200 MLD in 2043) and a small one (1.2 MLD);
  * tighter limits with more wash water.

  Seven inputs refused, and the impossible clariflocculator stopped. Eleven planted faults were caught:
  * the flow over 24 hours, not the hours the plant runs;
  * the aerator's diameter not rounded up;
  * the mixer's volume on the depth needed, not adopted;
  * the paddles' area on their own velocity, not their velocity through the water;
  * the clarifier's area the whole circle;
  * the rate of filtration with one filter washing;
  * a perforation too few;
  * the wash water against the water treated, not the demand;
  * the chlorine's dose without the residual;
  * a trough's exponent 1.5 for 2/3;
  * the viscosity at 25 °C whatever the temperature.
* `tests/unit/test_treatment.py` (18 tests, eight of them refusals):
  * Table 2.1's period for treatment units; the kernel's physics (the viscosity at 20 °C and its fall as the water warms, the power, the paddles, a trough, the filters, the bores);
  * the worked example, its keys, data and sections;
  * refused inputs: stages out of order; a design year outside the stages; the alum's and the chlorine's greatest doses too small; water too warm; no mixer; perforations too large; an aerator too small;
  * no aerator (35 checks, its section, key result and capacity left out); the aerator's rows shown only with it, and the demand's hint against the water demand's data;
  * sizes entered, checked, with the capacity below the demand;
  * the clariflocculator within its flocculator stopped;
  * the capacity beyond the stages, before them, and with one stage;
  * a plant beyond the largest pipes and motors, made to order;
  * a sweep of 300 plants: none fails to calculate, and the capacity is at least the design flow exactly when every check bound by the flow passes.
* `tests/unit/test_reports.py`: a root as a power raised in the Word report.
* `tests/api/test_water.py`: the element and its hint in the registry; the demand taken from a saved water demand as the client takes it; saved, revised with a clariflocculator too small (Not OK), refused doses (422), the stop, PDF and Word; no bar schedule (409); another organisation's design not found.
* Client:
  * `src/components/components.test.tsx`: a root as a power, and other brackets left alone; the grid's unit column widened to the widest unit measured, and 46 px where nothing is measured.
* The walkthrough:
  * takes the demand from the water demand saved earlier;
  * enters a clariflocculator too small (36 of 38) and clears it (38 of 38);
  * checks the chart;
  * saves the design and downloads its PDF.

  Screenshot: `docs/screenshots/treatment-plant.png`.
