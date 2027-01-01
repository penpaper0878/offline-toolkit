# Module note: intake well (WAT-021)

Built 30 December 2026; released in 0.13.0 on 1 January 2027. The fifth element of water engineering (phase 3), the **Intake well** (`intake_well`, engine 1.0.0). It is the jack well at a river or reservoir from which the raw water pumps draw. It works out:
* the design flow: the raw water for the design year's demand with the water used in treatment, over the hours of pumping, the design year checked against Table 2.1's 30 years for the pump house;
* the ports in tiers between the lowest water level and the highest flood level, the lowest clear of the bed;
* the bar screens on the ports and the entrance velocity through them, the ports' width sized or entered and checked;
* the well's inside diameter, the greatest of the room for the detention, the pumps and the ports, sized or entered and checked;
* the floor and deck levels, and the velocity through the screens at every level of the river.

Its demand is taken from a water demand saved in the project (D94).

It follows the CPHEEO Manual on Water Supply and Treatment (third edition, 1999), cited "as commonly published" (D53):
* the design period from Table 2.1, the line for the pump house's civil works;
* the arrangement of ports and screens, cited to the manual as a whole, since the chapter's clause numbers are not confirmed.

The values commonly taken (the entrance velocity, the detention, the depths over and under the ports, the share used in treatment) are inputs with defaults. Interpretations 270 to 275 and the items to cross-check are in the code register.

**It is an element of the design registry (D93), and takes its demand without an endpoint of its own (D94).** It is a calculation, not a member:
* it is saved, revised, approved, reported, compared and archived as any design is;
* it has no bar schedule, take-off or drawing.

The well's structure and its foundation below the deepest scour are the structure's design. The pumps' suction and duty are the pump selection's (WAT-050, note 56), which takes the river's lowest water level and highest flood level from a saved intake well.

| Item | State |
|---|---|
| WAT-021 intake well | done |
| The 409 for a calculation that is not a member | fixed: "An intake well has no ..." (the article follows the title's first letter) |
| The river's levels offered to the pump selection (WAT-050) | done: `lwl` and `hfl` in its data, without a new engine version (D97) |

## What it does

* **Inputs.**
  * **Scheme**: the intake well's name.
  * **Flow**:
    * the stages, one to six in order of their years, each with the day's demand in MLD (default the water demand's 2028, 2043 and 2058 figures);
    * the source of the demand, filled when the figures are taken from a water demand;
    * the design year (default 2058, 30 years after the first stage) and a maximum day factor (default 1.0);
    * the water used in treatment (default 5 per cent) and the hours of pumping (default 20).
  * **Levels**: the bed at the intake, the lowest water level and the highest flood level (default 547.0, 551.5 and 559.0 m, illustrative).
  * **Ports and screens**:
    * the tiers (default 3), the ports in a tier (4) and a port's height (1.0 m);
    * a port's width, sized or entered;
    * the least water over a port's top (0.5 m) and the lowest ports' least height above the bed (1.0 m);
    * the entrance velocity's limit (0.15 m/s);
    * the screens' bars, 10 mm thick at 25 mm clear, and a share blocked by debris (none);
    * the wall between ports (1.0 m).
  * **Well**:
    * the detention (5 minutes) and the floor's depth below the lowest water level (3.0 m, the pumps' suction);
    * the pumps, working and standby (3), and the room for each (2.0 m);
    * the inside diameter, sized or entered;
    * the deck's free board above the highest flood level (1.5 m).
* **Flow.**
  * The source of the demand first (interpretation 270), then each stage's demand and the design year.
  * The component of Table 2.1, the pump house's civil works, and the design period from the first stage checked against its 30 years.
  * The design year's demand, the raw water drawn in the day with the share used in treatment, and the design flow over the hours of pumping.
* **Ports and screens.**
  * The tiers: the lowest's sill, its top the least depth below the lowest water level, checked clear of the bed; the highest's sill below the highest flood level; the tiers evenly between, checked apart by a port's height (interpretation 271).
  * The screens' open share, and what is blocked; the clear openings a tier needs for the limit, and the ports' area.
  * A port's width, needed and adopted to 0.1 m above, or entered.
  * The velocity approaching the screens, and the velocity through them with one tier drawing, checked against the limit (interpretation 272).
* **Well.**
  * The water held for the detention and the diameter for it, the diameter for the pumps across the well, and the diameter for the ports and the walls between them round it.
  * The inside diameter, the greatest to 0.1 m above, or entered.
  * Its area, and the three checks: the detention, the room for the pumps, and the ports round the well (interpretation 273).
* **Levels.** The bed, the lowest water level and the highest flood level; the floor, checked below the lowest ports; the deck above the highest flood level, and the well's height (interpretation 274).
* **Notes.**
  * the illustrative levels of the worked example;
  * one stage, so no design period checked;
  * one tier, which draws from near the bed at every level of the river.
* **Key results.** The design flow, a port's width, the entrance velocity, the inside diameter, the floor and the deck.
* **Chart.** "Entrance velocity as the river rises, <intake well>": the level of the water from the lowest water level to the highest flood level against the velocity through the screens. The velocity steps down as each tier starts to draw, and the limit is dashed. The level axis has round ticks of its own over the river's range (the chart axis's ticks, WAT-010). The table view and the sheet give every figure (interpretation 275).
* **Outputs.** The calculation sheet, the checks, the chart, the PDF and Word reports. No bar schedule, take-off or drawing: asking for them answers 409, for example "An intake well has no bar schedule: it is a calculation, not a member."

## Worked example (the defaults)

Sahyadri Nagar's intake is on the river that feeds the treatment works, whose clear water the rising main pumps to the master balancing reservoir (WAT-010, WAT-020). It is designed for the water demand's 30.423 MLD in 2058, 30 years after 2028:
* **Flow:** with 5 per cent used in treatment, 31,944 m3 is drawn in the day. Pumped in 20 hours, that is **0.4437 m3/s** (443.7 L/s).
* **The river** (illustrative): the bed at 547.0 m, the lowest water level 551.5 m and the highest flood level 559.0 m.
* **Tiers:** three tiers of four ports 1.0 m high, 0.5 m below the water at their top:
  * the lowest's sill is at 550.0 m, 3.0 m above the bed (1.0 m needed);
  * the highest's is at 557.5 m;
  * the middle tier's is at 553.75 m, the tiers 3.75 m apart.
* **Screens:** bars 10 mm thick at 25 mm clear leave 0.714 of a screen open.
  * At 0.15 m/s, a tier needs 2.958 m² of clear openings: 4.141 m² of ports, so each port is 1.035 m wide and **1.1 m** adopted.
  * Through the screens the velocity is **0.141 m/s**; approaching them, 0.101 m/s.
* **Well:** its diameter is the greatest of three:
  * 5 minutes of the flow is 133.1 m3, held in the 3.0 m between the floor and the lowest water level by a well 7.52 m across;
  * the three pumps need 6.0 m;
  * the ports with their walls need 8.4 m round it, a diameter of 2.67 m.

  **7.6 m** is adopted. It holds 5.11 minutes.
* **Levels:** the floor is at **548.5 m**, below the lowest ports. The deck is at **560.5 m**, 12.0 m above the floor.

OK, 8 of 8 checks.

As the river rises past 555.25 m, the middle tier draws too and the velocity halves to 0.071 m/s. At the highest flood level all three draw, at 0.047 m/s. Ports entered 0.8 m wide would pass 0.194 m/s: Not OK.

## How it extends the platform

* **D94, a fourth use.** The stages table declares `import_from` the water demand, two columns of it (`years`, `average_mld`), as the transmission main's does. The grid, the dialog and the source field served with no client change.
* **The chart axis's own ticks (WAT-010)** give the level axis a round step over the river's range (at most eight intervals). Without them the axis ran from nought to the river's level.
* **The message for a calculation that is not a member** now takes "An" before a vowel: "An intake well has no bar schedule: ...".
* **The water screen.** "Intake well" joins the list ("New intake well"); the next calculations start at the distribution network.

## Limits

* The hydraulic sizes and levels only. The well's structure, its foundation below the deepest scour (Lacey's), the approach bridge and the pump house are the structure's design.
* Coarse bar screens on the ports. Not designed:
  * fine screens or strainers on the pumps' suction;
  * a gravity conduit from a well in the river to a jack well on the bank;
  * the velocity in the well.
* The pumps' suction depth and room are entered from their maker. Their duty and NPSH are the pump selection's (WAT-050, note 56); their submergence against vortices is the maker's.
* The river's levels are entered; the hydrology that gives the lowest water level and the highest flood level is not worked.
* The values commonly taken for intakes are inputs, and the manual is cited as a whole, its clause numbers not confirmed (the code register lists them to cross-check).

## Tests

* Hand check `tests/handcheck/check_intake.py`: sixteen intakes (13,622 values, most of them the velocity at each centimetre of a river), by independent routes:
  * the design year's demand as a weighted mean of the stages either side, and the flow in litres a second from the litres of the day;
  * the lowest ports against the river's depth at its lowest water level, s + h_p + h_b, and the tiers by interpolation;
  * the screens' open share from the bars and gaps in a metre of screen;
  * a port's width and the well's diameter by searching whole decimetres for the least that meets every requirement;
  * the detention from the water held at the lowest water level;
  * the velocity at every centimetre of the river from the count of tiers drawing, against the chart;
  * the level axis's ticks: spanning the river evenly, at most eight intervals;
  * the checks, the status, the key results and the notes.

  The cases cover:
  * the worked example, and one tier;
  * a river too shallow for the ports, tiers too close for the river's range, and a floor too shallow for the lowest ports;
  * a port entered too narrow, and a well entered too small;
  * fine bars partly blocked;
  * a large intake whose ports govern the diameter, and a small one whose pumps govern it;
  * a design year too soon for Table 2.1, one stage, and stages unevenly spaced;
  * the maximum day pumped all day with nothing used in treatment;
  * a reservoir's intake tower with six tiers;
  * deeper water over the ports and less clearance off the bed.

  Eleven planted faults were caught:
  * the screen's bars ignored, or the share blocked by debris ignored;
  * the water used in treatment ignored;
  * the lowest ports' top at the lowest water level (caught by a value once the chart's reading no longer stopped the check);
  * the detention over the well's full depth;
  * a port's width rounded to the nearest;
  * the pumps left out of the diameter;
  * the reservoirs' 15 years for Table 2.1's 30;
  * the velocity through the ports' gross area;
  * the tiers spaced over their number rather than their intervals;
  * the deck at the highest flood level.
* `tests/unit/test_intake.py` (20 tests, eight of them refusals):
  * the pump house's design period;
  * the worked example;
  * refused inputs:
    * no stages, or stages out of order;
    * a design year outside the stages;
    * levels that do not rise from the bed to the lowest water level to the highest flood level;
    * seven tiers, too little water over a port, or a port too narrow to enter;
  * a shallow river and tiers too close;
  * one tier;
  * sizes entered and checked;
  * blocked screens;
  * the greatest need setting the diameter;
  * Table 2.1, and one stage;
  * a floor too shallow;
  * the `import_from` schema;
  * the chart's steps and ticks;
  * a sweep of 300 intakes: the sized checks always met, the tiers at their levels, the chart spanning the river, its velocity never rising.
* `tests/api/test_water.py`:
  * the element in the registry, with `import_from` of two columns;
  * an intake made from a saved demand as the client makes it;
  * a revision with ports too narrow, not OK;
  * levels refused;
  * PDF and Word, and the bar schedule answering 409 "An intake well has no bar schedule: it is a calculation, not a member.";
  * another organisation's intake not found;
  * the library's Table 2.1 page now naming the intake beside the forecast and the reservoir.
* The walkthrough, after the service reservoir:
  1. starts an intake well and checks it offers no bar schedule;
  2. puts 1 in the third demand, takes the demand from the water demand saved, and checks the row (2058, 30.423) and the source "Water demand Sahyadri Nagar R0";
  3. waits for the chart, enters ports 0.8 m wide (Not OK) and clears them (8 of 8 checks OK);
  4. saves, and downloads the PDF (screenshot `20-intake-well`).
