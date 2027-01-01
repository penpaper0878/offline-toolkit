# Module note: population forecast (WAT-001)

Built 26 December 2026; released in 0.13.0 on 1 January 2027. The first element of water engineering (phase 3), the **Population forecast** (`population_forecast`, engine 1.0.0). It forecasts a town's population at the base year, at an intermediate stage and at the end of the design period from its census figures:
* by the five methods of the CPHEEO manual that work from a census series, side by side;
* with the design period checked against Table 2.1 for the component the forecast is for;
* with one method, or the mean of those that apply, adopted.

It follows the CPHEEO Manual on Water Supply and Treatment (third edition, 1999), Cl. 2.2.7 and Table 2.1, cited "as commonly published" (D53). Interpretations 246 to 251 and the items to cross-check are in the code register.

**It is an element of the design registry, not a module of its own (D93).** The registry is every discipline's: an element declares its discipline (`structural` or `water`) and whether it is a member. A calculation that is not a member (this one) has no members to group, no bar schedule, take-off or drawing. It is saved, revised, approved, reported in PDF and Word, compared and archived as any design is, through the same table (`structural_designs`), endpoints and workspace. The water screen lists the water elements. The table `population_forecasts` planned in DATABASE_SCHEMA Part 2 is not built.

| Item | State |
|---|---|
| WAT-001 population forecast | done |
| The registry across disciplines (D93) | done: `discipline` and `member` on each element, the water screen, the project's "Designs" list |
| CPHEEO in the standards library (part of STD-005) | done: the manual in the built-in register, its references read and filed |

## What it does

* **Inputs.**
  * **Scheme**: the town or scheme.
  * **Census**: the census figures, year and population, oldest first, at equal intervals, 3 to 15 of them (interpretation 246).
  * **Design period**: what the forecast is designed for, one of the nine components of Table 2.1 (default: distribution system), the base year (the year the scheme is commissioned; default 2028), the design period (default 30 years) and the intermediate stage (default 15 years; nought for none).
  * **Forecast**: the figure adopted, one of the five methods or "Mean of the methods that apply" (the default).
  * Years are shown and printed as years (2028, not 2,028): a property marked `year` in the schema.
* **Census figures.** The increases x, the changes of the increase y, the rates of growth r and the falls of the rate d, interval by interval. Their means x_m and y_m, and the growth in the last interval as a key result.
* **Design period.** The years forecast: the base year, the intermediate stage and the design year, each n = (t − t_c) / T intervals from the last census (interpretation 247). Table 2.1's period for the component, checked: the period entered is not to be shorter.
* **The methods.** Each method is a section of the sheet, with its clause and every number substituted:
  * arithmetical increase (Cl. 2.2.7.1), P = P_c + n x_m;
  * incremental increase (Cl. 2.2.7.2), P = P_c + n x_m + n (n + 1) / 2 y_m;
  * geometrical increase (Cl. 2.2.7.3), P = P_c (1 + r_g)^n, r_g the geometric mean of the rates (interpretation 248);
  * decreasing rate of growth (Cl. 2.2.7.4), interval by interval, the rate falling by d_m and held at nought, a part interval compounded at its interval's rate (interpretations 247, 249);
  * logistic curve (Cl. 2.2.7.8), through the first, middle and last census figures (interpretation 250): the saturation P_s, the constants m and n, and the curve at each year.
* **Methods that do not apply.** A method does not apply where its premise fails for the figures: a fall in some interval for the geometric mean; a rate that has not fallen for the decreasing rate; no saturation above the last figure for the logistic curve. It also does not apply where it gives no population by a year asked for. The sheet says why, as a note, and the others go on. If the method adopted does not apply, or none does, the calculation stops and says why (interpretation 251).
* **Forecast adopted.** The figure at each year, the methods that apply, and the spread of the methods at the design year, (P_max − P_min) / P_mean, which is information, not a check (interpretation 251).
* **Key results.** The populations at the design year, the intermediate stage and the base year; the forecast adopted; the methods that apply ("5 of 5"); the spread; the growth in the last census interval. The resident population only: a note says so (interpretation 246).
* **Chart.** "Population forecast, <town>": the census figures as points; each method as a line from the last census, in its own colour, the same place in the palette whatever applies (the dataviz rule: colour follows the entity); the mean adopted as a dashed line in the strong ink; the adopted figures as points labelled with their years. The x axis is the years, not from nought. The table view, the calculation sheet and the PDF's sheet give every figure.
* **Outputs.** The calculation sheet, the checks, the chart, the PDF and Word reports. No bar schedule, take-off or drawing: the ribbon offers neither the workbook nor the DXF, and asking for them answers 409 "A population forecast has no bar schedule: it is a calculation, not a member."

## Worked example (the defaults)

A town counted 42350, 51870, 63410, 76920 and 92180 at the censuses of 1971 to 2011. The forecast is for a distribution system (30 years, Table 2.1) commissioned in 2028, with an intermediate stage 15 years on.

| | 2028 (n = 1.7) | 2043 (n = 3.2) | 2058 (n = 4.7) |
|---|---|---|---|
| Arithmetical increase (x_m 12457.5) | 113358 | 132044 | 150730 |
| Incremental increase (y_m 1913.3) | 117749 | 144902 | 176359 |
| Geometrical increase (r_g 21.442 %) | 128252 | 171641 | 229708 |
| Decreasing rate (d_m 0.880 %) | 123183 | 156406 | 195171 |
| Logistic curve (P_s 391771, m 8.2508, n −0.023291 per year) | 122911 | 154092 | 187663 |
| **Mean adopted** | **121091** | **151817** | **187926** |

The spread at 2058 is 42.0 %. The design period, 30 years, meets Table 2.1's 30 for a distribution system: the forecast is OK, 1 of 1 checks.

## How it extends the platform (D93)

* **The registry.** `ElementSpec` gains `discipline` (structural, water) and `member`. A non-member takes no `members` or `member_marks` (asking for them is refused as an unknown field); its schema and defaults have none; `run` validates the inputs alone. `GET /structural/elements` returns both fields. The water engines live in `app/modules/water/domain/`. The registry is the one domain file allowed to import another discipline's domain (an architecture test says so); every other rule of the domain's purity stands.
* **The screens.** The water screen and the structural screen are one component, `DisciplinePage`, listing the registry's elements of their discipline with their code basis and limits, started in the project chosen ("New population forecast"; "New RCC beam design"). The project's card is "Designs" and lists every discipline's. The workspace lays a calculation out with its chart above its sheet, and leaves the schedule, take-off and drawing panels out.
* **Charts.** The chart contract gains, for any element:
  * on an axis, `from_zero` (default true) and `year` (whole years, no separator);
  * on a series, `slot` (1 to 5, its place in the categorical palette), `ink` (muted or strong, for the census and the adopted figures), `dashed`, and `labels_left`.
  The screen, the PDF and the Word picture share one layout for the PDF and the picture (`exports/chart_layout.py`): the legend on one line inside the plot if it fits, otherwise wrapped above it; ticks as years when asked; the axis title without "()" when there is no unit. The palette's five slots are validated for light (on white) and dark (on #131a22). In light mode, slots 3 to 5 are below 3:1 on white, so the chart's table view and the sheet carry the figures.
* **Standards.** `CPHEEO Water Supply Manual` and `CPHEEO Sewerage Manual` are read as designations with a year after a colon. Dotted table numbers (`Table 2.1`) are read. The manual is in the built-in register, "not checked". The clause index is generated from the water engines too, and a design citing `Table 2.1` is found from the library's clause page.

## Limits

* Census figures at equal intervals; a missing census is not interpolated (interpretation 246).
* The methods that work from a census series by formula. The graphical method, the ratio and correlation method, comparison with similar towns and the master plan method are not implemented: they need data a census series does not hold.
* The resident population only; floating population and institutions are added in the demand (WAT-002).
* One town per forecast; the zones of a town are forecast separately.
* The design period is checked against Table 2.1 as commonly published; an organisation following the revised manual checks its periods (the code register lists them to cross-check).

## Tests

* Hand check `tests/handcheck/check_population.py`: six towns (149 values), by independent routes:
  * the arithmetical mean telescoped;
  * the incremental method tabulated interval by interval, a part interval by Lagrange's quadratic through the whole intervals around it;
  * the geometric mean as the product of the rates, the forecast through logarithms;
  * the decreasing rate as a running product;
  * the logistic curve in common logarithms, checked to pass through its three census figures;
  * the mean, the spread, Table 2.1, and the methods that do not apply.

  Planted faults caught: the arithmetic mean of the rates for the geometric, the earliest figure kept with an even count, the rate not held at nought, a method left out of the mean.
* `tests/unit/test_population.py` (17 tests, six of them refusals): Table 2.1 and the census series, the decreasing rate's part interval and floor, the logistic curve's conditions, refused inputs (too few, out of order, unequal intervals, the base year before the census, the intermediate stage at the design year, a population of nought), the period check not OK, the base year at the last census, methods that do not apply and the mean of the rest with their colours kept, a stop when the method adopted does not apply and when none does, one method adopted, years printed as years, a sweep of 300 towns.
* `tests/api/test_water.py`: the element in the registry (water, not a member, no member fields, the census year marked), calculate, a member field refused, unequal intervals refused, save, revise, PDF and Word, the workbook and DXF answering 409, approval, the library's clause page for Table 2.1 and Cl. 2.2.7.8 finding the design, another organisation's design not found.
* `tests/unit/test_groups.py`: a non-member takes no members. `tests/unit/test_architecture.py`: only the registry reaches another discipline's engines. `tests/unit/test_standards_domain.py`: the CPHEEO manuals' references. `tests/unit/test_reports.py`: the year axis, the legend wrapped, each method's colour.
* `src/pages/water.test.tsx`: the water screen lists the forecast and not the beam, and the structural screen the beam and not the forecast; the chart's axis title without a unit, its years and populations; a year printed without a separator.
* The walkthrough opens Water engineering from the sidebar, starts a forecast in the project, checks that it asks for no members and offers no bar schedule, waits for "Population in 2058" and the chart, makes the design period 20 years (Not OK) and 30 again, saves, and downloads the PDF (screenshot `16-population-forecast`).
