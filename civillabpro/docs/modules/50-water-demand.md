# Module note: water demand (WAT-002)

Built 26 December 2026; released in 0.13.0 on 1 January 2027. The second element of water engineering (phase 3), the **Water demand** (`water_demand`, engine 1.0.0). For each stage of the design period it works out:
* the average daily demand of a scheme, from the per capita supply for the kind of town, the floating population, institutions and bulk consumers, and losses;
* the fire demand, beside it;
* the peak flow of the distribution system, with the peak factor for the population served, or the factor of the hours of an intermittent supply.

Its populations are entered, or taken from a population forecast saved in the project.

It follows the CPHEEO Manual on Water Supply and Treatment (third edition, 1999), Table 2.2 and its note, Cl. 2.2.8 and Table 2.3, cited "as commonly published" (D53). The peak factors are cited to the manual as a whole, since their clause is not confirmed. Interpretations 252 to 257 and the items to cross-check are in the code register.

**It is an element of the design registry (D93), and takes its populations without an endpoint of its own (D94).** It is a calculation, not a member, like the forecast:
* it is saved, revised, approved, reported, compared and archived as any design is;
* it has no bar schedule, take-off or drawing.

Its populations table is marked in the schema with where it can be filled from (`import_from`: designs of type `population_forecast`, the column `year` from the list `years` of their data, `population` from `adopted`, and the field `population_source` to record which). The property grid offers "Take from a population forecast". The workspace lists the project's forecasts from the designs list, reads the one chosen, and zips its lists into the rows. Any element can declare a table filled this way from any other.

| Item | State |
|---|---|
| WAT-002 water demand | done |
| Tables filled from another design saved in the project (D94) | done: `import_from` in the schema, the grid's button, the dialog, the source recorded |
| The property grid's tables | a choice column shown as a list (its labels), a blank cell showing what blank means; the report and the print give a choice's label and a blank cell's meaning |

## What it does

* **Inputs.**
  * **Scheme**: the town or scheme.
  * **Population**:
    * the stages, one to six in order of their years, each a year with its resident and floating populations (default: the forecast's 2028, 2043 and 2058 figures, with 3000, 3500 and 4000 visitors);
    * the source of the populations, filled when they are taken from a forecast.
  * **Per capita supply**:
    * the kind of town (Table 2.2, default a city with piped supply and sewerage, 135 lpcd);
    * the per capita supply, blank for the table's or a larger figure entered;
    * the floating population's kind (Cl. 2.2.8, default without bathing, 25 lpcd).
  * **Other demands**:
    * institutions, each a kind of Table 2.3, a number, and a rate, blank for the table's (default a hospital of 300 beds and a junction station used by 5000 persons a day);
    * industrial and other bulk demand in kL/d (default 500).
  * **Losses and fire**:
    * losses, default 15 per cent;
    * the fire demand: the manual's, entered, or none.
  * **Supply**:
    * the hours of supply (default 24);
    * the peak factor, blank for the manual's by population.
* **Population served.** The source of the populations first (interpretation 257), then each stage's resident and floating populations.
* **Per capita supply.** The kind of town and Table 2.2's figure, checked: a figure entered is not to be less (interpretation 252). The floating population's rate.
* **Domestic demand.** For each stage, the resident D_r = P q and the floating D_f = F q_f, in MLD.
* **Institutional and bulk demand.** Each institution, D_i = n w at its rate. The total, D_inst, and the bulk demand D_b, the same at every stage (interpretation 254).
* **Losses and average daily demand.** For each stage:
  * the net demand D_n = D_r + D_f + D_inst + D_b;
  * the average daily demand D = D_n (1 + u) (interpretation 253);
  * at the design year, the supply per head of the resident population, losses included.
* **Fire demand.** For each stage, F_d = 100 sqrt(P / 1000) kL/d, as a flow at the design year in L/s, and the daily demand with it added; given beside the average, not in it (interpretation 255).
* **Peak flow.** For each stage, the peak factor for the population served. For an intermittent supply it is 24 / h where larger, the factor adopted. The peak flow is Q_p = k D / 86400 in L/s. A factor entered is checked against the largest of the stages' factors (interpretation 256).
* **Notes.** Losses other than 15 per cent; the fire provision taken for a community of 50,000 or fewer; intermittent supply; institutions added to the per capita demand; the fire demand held in reservoirs.
* **Key results.**
  * at the design year: the average daily demand, the peak flow and the fire demand;
  * at the base year: the average daily demand;
  * the supply per head with losses, and the peak factor.
* **Chart** (two stages or more). "Water demand, <town>", against the year, in MLD:
  * the average daily demand in the strong ink;
  * the demand with the fire provision, dashed;
  * the peak flow as the volume it would deliver in a day.

  One axis, one unit. The table view and the sheet give every figure.
* **Outputs.** The calculation sheet, the checks, the chart, the PDF and Word reports. No bar schedule, take-off or drawing: asking for them answers 409 "A water demand has no drawing: it is a calculation, not a member."

## Worked example (the defaults)

Sahyadri Nagar is a city with piped supply and sewerage (135 lpcd). Its forecast gives the populations, with visitors who do not bathe (25 lpcd). The demand adds a hospital of 300 beds (450 l a bed), a junction station used by 5000 persons a day (70 l) and 500 kL/d of bulk demand, with 15 per cent losses and continuous supply.

| | 2028 | 2043 | 2058 |
|---|---|---|---|
| Resident, floating (persons) | 121091, 3000 | 151817, 3500 | 187926, 4000 |
| Resident's demand D_r (MLD) | 16.347 | 20.495 | 25.370 |
| Floating demand D_f (MLD) | 0.075 | 0.087 | 0.100 |
| Institutions 0.485 + bulk 0.500 (MLD) | 0.985 | 0.985 | 0.985 |
| Net demand D_n (MLD) | 17.407 | 21.568 | 26.455 |
| **Average daily demand D = 1.15 D_n (MLD)** | **20.018** | **24.803** | **30.423** |
| Fire demand (kL/d) | 1100 | 1232 | 1371 |
| Peak factor | 2.5 | 2.5 | 2.5 |
| **Peak flow (L/s)** | **579.2** | **717.7** | **880.3** |

At 2058 the supply per head with losses is 161.9 lpcd. The fire demand is 15.9 L/s, and the daily demand with the fire provision 31.794 MLD. The per capita supply meets Table 2.2's: OK, 1 of 1 checks.

## How it extends the platform (D94)

* **Tables filled from another design.** A table field may carry `import_from`: the element type it is filled from, a title ("Population forecast"), a map from each column to a list in that design's result data, and optionally the field that records the source. On "Take from a population forecast":
  1. The property grid shows the button only where the workspace can take (a design in a project).
  2. The dialog lists the project's designs of that type from the designs list. It leaves out the design itself, and offers a stopped one disabled, "stopped: no figures".
  3. The workspace reads the design chosen through `GET /designs/{id}` and zips the lists into rows (`takeRows`):
     * a whole-number column is rounded;
     * the other columns are kept from the row in the same place, or take their default;
     * the rows are no more than the table allows.
  4. The source field is set to "<title> <name> R<revision>". A toast says what was taken.

  Nothing is linked on the server: the inputs hold the figures as taken, so a saved design reproduces itself, and a later revision of the forecast does not change the demand until the figures are taken again. No endpoint, table or migration was needed.
* **The property grid's tables.** A column with choices is a list showing its labels, with a long label cut short in the cell. An optional number column shows what blank means as its placeholder ("Table 2.3"). The report and the printed sheet give a choice's label and a blank cell's meaning, not the stored value.
* **The water screen.** "Water demand" joins the list ("New water demand"); the next calculations start at the transmission main.

## Limits

* One per capita figure for every stage; institutions and bulk demand as expected at the end of the design period, the same at every stage (interpretations 252, 254).
* The fire demand beside the daily demand, not added (interpretation 255).
* One peak factor per stage for the whole population served. No hourly demand pattern, and no peak factors for zones: the distribution network (WAT-030) takes its own.
* The transmission main's and the treatment works' design flows (average daily demand over their hours of working) are not worked: the transmission main (WAT-010) takes them.
* Populations taken from a forecast are copied, not linked (D94).
* The manual's 1999 edition as commonly published; the revised manual's figures may differ (the code register lists them to cross-check).

## Tests

* Hand check `tests/handcheck/check_demand.py`: thirteen demands (440 values), by independent routes:
  * the supply per head first, then the town's demand, in kilolitres;
  * losses as one multiplier on the total;
  * fire through logarithms;
  * the peak factor from (upper population, factor) pairs walked in order, with the boundaries 50,000 and 2,00,000 on both sides, and 24 / h for intermittent supply;
  * the peak flow through m3/h;
  * the checks, the status, the notes and the chart.

  Planted faults caught:
  * losses as a share of the supply, D_n / (1 − u);
  * a population at 50,000 given the lower factor;
  * the factor of the hours multiplied, not compared;
  * an entered factor checked against the last stage's, not the largest;
  * the floating population at the town's rate.
* `tests/unit/test_demand.py` (17 tests, seven of them refusals):
  * Tables 2.2 and 2.3, the fire formula and the peak factors at their boundaries;
  * the worked example;
  * refused inputs: no stages, seven, out of order, a repeated year, losses over 50 per cent, no hours of supply, an unknown institution;
  * the per capita check, below and above;
  * an entered factor across a boundary;
  * intermittent supply at 8 and 12 hours;
  * fire entered, none, and the note for a small town;
  * the losses notes;
  * institutions at rates entered, and no floating population;
  * the chart and the source "Entered";
  * a sweep of 300 towns.
* `tests/api/test_water.py`:
  * the element in the registry, with `import_from` and the blank rate;
  * a demand made from a saved forecast as the client makes it (list, read, zip);
  * save, the source on the sheet, a revision not OK, PDF and Word, the DXF answering 409;
  * the library's clause page for Table 2.2 finding the design;
  * another organisation's forecast and demand not found.
* `src/components/TakeFrom.test.tsx`:
  * the rows zipped, rounded and kept, cut to the table's length, refused from a design with no figures;
  * the source text;
  * the button only where the grid can take;
  * a choice column as a list, and a blank cell's placeholder;
  * a choice and a blank printed by label and meaning;
  * the dialog listing the project's forecasts (not a beam, not the design itself, a stopped one disabled), reading the one chosen, and saying so when there are none.
* The walkthrough, after the forecast:
  1. starts a water demand and checks it offers no bar schedule;
  2. puts 1 in the third resident population, takes the populations from the forecast saved, and checks the row (2058, 187926, the floating 4000 kept) and the source "Population forecast Sahyadri Nagar R0";
  3. waits for the chart, enters 120 lpcd (Not OK) and clears it;
  4. saves, and downloads the PDF (screenshot `17-water-demand`).
