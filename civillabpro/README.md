# CivilLabPro OS

An Indian civil engineering operating system: design to Indian Standards, estimation, laboratory, GIS and project control in one application, for the web, as a PWA and as a desktop install for Windows and Linux.

**Version 0.13.0.** Phase 1 is complete: the platform core and the structural engines (beam, continuous beam, column, slab, isolated, combined, trapezoidal and strap footing) are built and tested. Release 0.8.0 opened phase 2 with quantity estimation (schedules of rates, rate analysis, estimates priced with quantities from the designs, the measurement book, running account and final bills, and a history of revisions compared item by item) and the standards library (the register of standards, the clauses the engines cite, notes and bookmarks, every reference in a calculation opening its clause). Release 0.9.0 added the trapezoidal footing, reports in Word with the organisation's letterhead, a revision history in the workspace, projects restricted to their members, invitations and password resets by link, and the standards library's search, amendments and reminders. Release 0.10.0 added punching with the share of a column's moment carried by shear on the perimeter, for the isolated, combined and trapezoidal footings. Release 0.11.0 added RCC slab panels with the support moments of adjacent panels made equal, circular columns with a helix or ties, sloped and stepped isolated footings, the isolated footing's pressure under moments, one design for several members, two revisions of a design compared, a project's files, and limits on sign-in per address. Release 0.12.0 added the last three structural members of the roadmap: the RCC pile cap, the cantilever retaining wall and the staircase.

Release 0.13.0 opens phase 3, water engineering, with every calculation of a water supply scheme that the roadmap lists, from the population forecast to the extended period simulation of the network. It adds RCC water tanks to IS 3370 and four more kinds of stair, takes the pile cap under several columns and the retaining wall to counterforts, water, layered soils and the earthquake, and works out the deflection and crack widths of beams and slabs by calculation. On the platform's side it adds two-factor sign-in, single sign-on, an organisation's own roles, and the document register with transmittals. Each element has an independent hand check:

* **RCC pile caps** on 2 to 16 piles under one column, or three in a triangle under a cap with its corners cut: the fewest piles that carry the load, or a chosen layout; the piles' reactions under a rigid cap with moments both ways, against their safe load and uplift; bending at the column's faces and the truss, and on three piles bands of bars over each pair of piles checked on sections every 30 degrees; top bars where piles in tension bend the cap upward, and side-face bars in a cap deeper than 750 mm; one-way shear, and punching round the column and each pile; the bars of the cap and the column developed. The default column of 3000 kN takes four piles at 1500 mm under a cap 2300 x 2300 x 800.
* **RCC pile caps for two, three or four columns in a line** on 2 to 24 piles in rows: the piles' group on the loads' resultant, the fewest piles that carry the loads and the least concrete among them, the rows long enough to reach under the outer columns; the cap along as a beam on the lines of piles, with bottom and top bars, and bands across under each column; one-way shear with the other columns in the free body; punching round each column, or round neighbouring columns where they meet, less the piles within. The default columns of 2500 and 3500 kN, 3600 mm apart, take eight piles 4 x 2 under a cap 5300 x 2300 x 1100; a third column of 2500 kN 3600 beyond takes ten, 5 x 2 under 7900 x 2300 x 1550.
* **Cantilever and counterfort retaining walls**, per metre run: Rankine's pressure for a level or sloping backfill with a surcharge, of one soil or two or three layers parallel to its surface, cohesive or not (Bell's pressure with its tension crack, Mazindrani and Ganjali's under a slope), drained or with a water table behind the wall (its pressure and the uplift under the base), and in the earthquake (Mononobe and Okabe's pressure and the inertia of the wall, any counterforts and the soil over the heel, IS 1893 (Part 3), drained or below a water table, of one soil or layers, a cohesive soil's static pressure raised as a cohesionless soil's is); overturning and sliding (Cl. 20), by friction alone, with the passive pressure in front of the base, or with a shear key below the stem; the pressure under the base within the middle third and the safe bearing pressure; the stem with every other bar stopped where the rest suffice, the heel and the toe; the least base, stem, width and toe that pass, or a thinner, wider base where it costs less. With counterforts, the stem and the heel span between them as continuous slabs and each counterfort is a T-beam with its ties. A wall retaining 4 m stands on a base 3500 x 350 with its stem bars T20 @ 110; one retaining 6 m with counterforts on a base 5350 x 550, 4 counterforts 300 thick at 2620 in a 10 m panel; in the earthquake at alpha_h 0.1, on 8350 x 550 with the counterforts 550 thick.
* **RCC staircases**: one flight of a waist-slab stair spanning along its length, on beams at its risers, on landings spanning across it, or with its landings as one slab (Cl. 33.1); sides built into walls and an open well's landings (Cl. 33.2); bending, shear and deflection; the bars into the supports and crossing below the top landing, each developed past the kink; the least waist that passes. A flight of 10 risers with 1200 mm landings has a waist of 250 with T12 @ 120.
* **RCC dog-legged stairs**: a whole stair from floor to floor, the riser from the height and the two flights' risers, each flight with its part of the mid landing as one slab (Cl. 33.1(c)), the landing over the well carried half by each, one waist for both, the landing's bars across its whole breadth, and the well's strip checked as a slab. A storey of 3000 mm in 20 risers has a waist of 190 with T10 @ 110 in both flights.
* **RCC quarter-turn and open-well stairs**: two flights at right angles, or three or four round a well, turning at quarter landings; each flight with its landings as one slab (Cl. 33.1(c)), each landing common to two flights at half its load (Cl. 33.2), one waist for the stair, and the flights' bars crossing in the landings checked. A storey of 3000 mm in 20 risers, 4 in the middle flight, has a waist of 160 with T8 @ 100, T8 @ 130 and T8 @ 100; as a quarter-turn stair of two flights of 10, a waist of 190 with T10 @ 130 in each.
* **Population forecast for a water supply scheme** (the first element of phase 3, water engineering): a town's population at the base year, an intermediate stage and the end of the design period from its census figures, by the arithmetical, incremental and geometrical increase, the decreasing rate of growth and the logistic curve of the CPHEEO manual side by side, each shown where it does not apply and why; the design period checked against Table 2.1; one method or the mean of those that apply adopted, with the methods' spread; a chart of every method against the census. A town counted 42350 to 92180 from 1971 to 2011, served by a distribution system commissioned in 2028, is forecast at 187926 in 2058.
* **Water demand of a supply scheme** at each stage of its design period: the per capita supply of Table 2.2 for the kind of town (or a larger figure, checked), the floating population, Table 2.3's institutions and bulk consumers, losses added on the net demand; the fire demand, 100 sqrt(P) kL/d, beside the average; the peak flow of the distribution system with the peak factor for the population served, or the factor of the hours of an intermittent supply. Its populations are taken from a population forecast saved in the project with one button, the forecast and its revision recorded on the sheet. Sahyadri Nagar's 187926 people in 2058, with visitors, a hospital, a junction station and bulk consumers, need 30.42 MLD on average and 880 L/s at the peak.
* **Transmission main**, pumped or by gravity, from the sump to a reservoir: the design flow from the demand over the hours of pumping; the friction loss of each diameter offered by Hazen-Williams with the CPHEEO manual's C, or by Darcy-Weisbach with Colebrook-White; the economical diameter by present worth (the pipe, the pumping plant and the energy of every year, discounted), or the least the head covers by gravity; the velocities; the hydraulic gradient along the route with the head above the pipe; the surge of a pump trip by Joukowsky or Michaud against the pipe's rating and the vapour pressure. Its demand is taken from a water demand saved in the project. Sahyadri Nagar's 30.42 MLD pumped in 20 hours through 4.2 km of ductile iron is cheapest in DN 600: 1.49 m/s, a 65.3 m pump head, 376 kW.
* **Service reservoir**, ground or elevated, or the clear water sump at the head works: the day's demand at the design year, checked against the manual's 15 years; the balancing storage by the mass curve of the inflow against the demand through the day (or the pumps drawing from a sump), or as hours of the day's demand; the fire reserve and a reserve for a breakdown; the compartments sized or entered; the lowest water level against the residual head at the critical point of the zone, and an elevated reservoir's staging. Its demand and fire provision are taken from a water demand saved in the project. Sahyadri Nagar's master reservoir, filled 20 hours a day for 24.8 MLD, balances 5994 m3 (24.2 per cent of the day) and holds 6405 m3 with the fire reserve, in two compartments of 32.7 by 21.8 m, 4.5 m deep.
* **Intake well** at a river or reservoir, from which the raw water pumps draw: the design flow for the demand with the water used in treatment, checked against the manual's 30 years for the pump house; the ports in tiers between the lowest water level and the highest flood level, the lowest clear of the bed; their bar screens sized for the entrance velocity; the well's diameter for the detention, the pumps and the ports; the floor and deck levels; and the velocity through the screens as the river rises. Its demand is taken from a water demand saved in the project. Sahyadri Nagar's 443.7 L/s is drawn through three tiers of four ports 1.1 m wide at 0.141 m/s, into a well 7.6 m across with its floor at 548.5 m and its deck at 560.5 m.
* **Distribution network**, looped or branched, from one or more service reservoirs: the reservoirs, junctions and pipes entered as tables or read from an EPANET file (up to 20, 3,000 and 4,000), named by text IDs; each junction's draw, its population's share of the peak flow for the manual's peak factor, or entered; the heads and flows by the gradient method (Todini and Pilati, as EPANET solves them), each pipe by Hazen-Williams; the residual head at every junction checked against the least for the storeys served, the velocity in every pipe, and the least bore against the least size for the town; tables of the junctions and the pipes at the peak; and the hydraulic gradient and energy line along the route the most water takes to the critical junction. Sahyadri Nagar's zone 1 draws 56.22 L/s at the peak through four loops, and its far junction keeps 12.38 m of head against 12 m for two storeys, 4.62 m lost on the way. A network modelled in EPANET is read from its INP file, each junction's draw taken at the period of greatest demand and its tanks as reservoirs at their lowest levels, pumps and valves refused and what the design leaves out named; a design is written as an INP file for EPANET to run.
* **Pump selection** for a pumping station on a rising main: the design flow from the demand over the hours of pumping, checked against the manual's 15 years for pumps; the system's curve, the static head at the sump's or well's lowest and highest levels with the main's losses; pumps alike in parallel (all the working pumps and fewer, down to one) or in series, each curve net of its own suction and delivery pipes; the operating points, checked against the design flow, the curve published and the preferred region about the best efficiency flow; the NPSH available at every point against that required with a margin; the motor, the next rating made over the greatest shaft power; the standby; and the energy for a megalitre and the year. The main's figures and the sump's or the intake's levels are taken from saved designs into the form. The defaults, two pumps and a standby lifting 344.5 L/s through the 4.2 km DN 600 main, deliver 355.0 L/s at 62.6 m and 83.8 per cent, with a 200 kW motor and 4.59 m of NPSH to spare, at 214 kWh a megalitre.
* **Water treatment plant**, the conventional plant for a river's water, its units in series for one design flow: the day's demand of the design year with the water used in the plant, treated in the hours it runs, checked against the manual's 15 years for treatment units; a cascade aerator for its area and fall; the alum's daily use, store, solution tanks and dosing; flash mixers for their detention and velocity gradient, with the power (the water's viscosity by Vogel's equation) and the motor; clariflocculators, paddle flocculation for its detention, gradient, G t and the paddles' velocity and area, and the clarifier round it for its surface loading, detention and weir loading; rapid gravity filters, their number and size, the rate, the sand, the underdrains' laterals, perforations and manifold, the backwash's water against the water allowed for treatment, and the troughs; chlorination, the dose, chlorinators and standby, store, residual and contact. The plant's capacity is the least flow the checks bound by the flow allow, with the year the demand reaches it and the extension the last stage needs. The demand is taken from a saved water demand. The defaults treat 361.7 L/s in a 7.1 m aerator, a 2.3 m flash mixer, two clariflocculators of 28.3 m and eight filters of 7.0 by 5.6 m, with 39.1 kg of chlorine a day: the plant treats 24.89 MLD, and the demand of 2058 needs 5.53 MLD more.
* **Extended period simulation** of a water supply network through a day, or up to a week: the demand following its patterns; the service reservoirs filling and emptying; pumps on their curves and valves (PRV, PSV, FCV, TCV) opened, closed or set by controls on a tank's level, a junction's pressure, a time or the time of day, by EPANET's method, tested against EPANET 2.3 itself. At every time the residual head at every junction is checked, with the hours a junction is cut off, the velocities, the hours a tank stands empty, and each pump within its curve and able to lift the head asked of it; the pumps' hours, starts and energy; charts of the tanks' levels, the demand and pumping and the least residual head; and the events, what changed and when. The network is entered or read from an EPANET file with its pumps, valves, tanks, patterns and controls, and written back as one. Sahyadri Nagar's zone 1, its reservoir filled by a pump that stops at 4.5 m and starts at 1.5 m, keeps 15.92 m of head through the morning's peak, the reservoir at its lowest 1.49 m, and its pump runs 14.3 h for 249 kWh.
* **RCC stairs spanning across**: each step with its share of the waist spanning across the flight, between walls or stringer beams, or cantilevered from a wall or beam at one side; the load perpendicular to the flight bending it, the bars a step, the deflection (basic 20 or 7), the cantilever's bars bent down into the support, and the reactions on the supports per metre. The defaults, 1200 mm between walls, take an 80 mm waist with 3-T8 a step; as a cantilever, 2-T8 a step.
* **RCC rectangular water tanks** to IS 3370, a ground service reservoir or a sump of one to four compartments: the walls analysed together as plates joined at the corners and the dividing walls, fixed or hinged at the floor, their tops free or held by a roof; every compartment full, each alone, each emptied, and the tank empty with the earth at rest and the groundwater outside; each face's bars for the moment with the direct tension the walls meeting it put on it, the width of the cracks, the stress in service, the least steel of the surface zones and the shear; the floor's meshes, and extra bars at the walls' feet as far as the moment spreading into the ground needs them; flotation and the net pressure on the ground; the plan, depth and levels taken from a saved service reservoir; the bar schedule, quantities and a drawing of the plan, the section and the walls' feet
* **RCC circular water tanks** to IS 3370, a ground service reservoir or a sump of a circular plan: the wall analysed as a cylindrical shell solved exactly, fixed, hinged or free to slide at the floor, its top free or held by a roof; the tank full, and empty with the earth at rest and the groundwater outside; the hoop bars in bands for the ring tension, the vertical bars for the moment with extra bars at the foot, the width of the cracks, the stress in service, the least steel and the shear; a domed roof by the membrane theory, with its buckling and its ring beam in direct tension; the floor's meshes for the wall's thrust, and its edge for the wall's moment; flotation and the net pressure on the ground; the diameter, levels and number of tanks taken from a saved circular service reservoir; the bar schedule, quantities and a drawing of the plan, the section, the wall's foot and the ring beam

Since 0.13.0, phase 4, sewerage engineering, has begun:

* **Sewer network** of a sewerage scheme (the first element of phase 4), the gravity sewers of a branched network designed reach by reach from its heads down to its outfalls, to the CPHEEO sewerage manual: up to 600 manholes and 500 reaches named by text IDs; each reach's flow from the population it serves, the sewage a share of the water supplied, at the peak factor for that population, with the infiltration and any other flow, in the design year and the first year; the least bore offered that carries the peak within 0.8 of its depth at the slope the ground and the self-cleansing velocities give (0.6 m/s at the present peak, 0.8 m/s at the design peak), by Manning's formula running part full, within 3 m/s; the slopes as 1 in a whole number, the reaches too small for the self-cleansing velocities flushed; the inverts down the network with crowns or inverts matched at the manholes, the drop connections, the cover, the depth and the spacing of manholes checked; the main sewer's longitudinal section. The supply per head and the years can be taken from a saved water demand. Sahyadri Nagar's zone 1, twenty reaches serving 8,850 persons, reaches its outfall at 33.22 L/s in a 250 mm sewer, 1.87 m deep at its deepest manhole, with one drop connection.
* **Manhole schedule** of a sewer network, taken as laid from a saved sewer network, to IS 4111 (Part 1) and the CPHEEO sewerage manual: each manhole's chamber, the smallest of the code's sizes for its depth, circular or rectangular to 2.5 m, that leaves the benching beside its largest sewer, or, where none does, a larger chamber named beyond them; the benching at the crown of the sewer leaving, the steps, the working chamber and the access shaft of a deep manhole; the drop connections and their concrete; the schedule of manholes; and the network's quantities for its estimate, the pipes by bore between the manholes' inner faces, the trenches' excavation in stages of depth, the bedding, the backfill, the manholes by chamber with their depths, the covers, steps and shafts. Each quantity is a line an estimate item takes, marked when the schedule is revised. Zone 1's 21 manholes are 19 of 900 mm and 2 of 1200 mm, with 465.3 m of 200 mm pipes, 116.0 m of 250 mm and 763.4 m3 of excavation, 725.6 m3 of it within 1.5 m of the ground.
* **Sewage pumping station** at a sewer network's outfall, to the CPHEEO sewerage manual: its pumps for the peak of the year 15 years on and its wet well for 30, as the manual designs pumping machinery and civil works; the top water level at the incoming sewer's invert, the working pumps' start levels stepped below it, the stop level and the floor; submersible pumps alike in parallel on their curve against the rising main's, with every number of them running at the well's lowest and top levels, checked against the design flow, the curve published and the preferred region; the rising main's velocities with one pump (self-cleansing) and with all; the wet well's plan by the lead pump's cycle and the starts an hour allowed, no smaller than the pumps' layout asks, and the sewage's detention at the first year's average flow within 30 minutes; the motor; Joukowsky's surge of a power failure, the working and surge pressures and the down-surge; and the energy. The inflow, years and invert are taken from a saved sewer network. Zone 1's outfall, 27.32 L/s in 2043, is lifted 14.4 m through a 1.5 km, 200 mm main by one 15 kW pump and a standby, delivering 30.14 L/s from a wet well 3.0 m across and 2.85 m deep that holds the first year's average flow for 16.4 minutes.
* **Sewage treatment plant** at a sewer network's outfall, by the activated sludge process, to the CPHEEO sewerage manual and the standards notified for sewage treatment plants: the plant for the flows of the year 15 years on, as the manual designs a treatment plant; the sewage's strength from the loads a head a day or as measured; bar screens in their channels, sized for the velocity through the openings and the head lost half clogged; grit channels held at their velocity by proportional weirs, the grit's settling and the weir's profile; primary settling for the conventional process; the aeration tanks by the sludge age and the MLSS with Monod's kinetics, the F/M and the detention within the process's ranges; the return and waste sludge; the oxygen with the nitrification, its transfer from diffused air, the air and the blowers; the secondary tanks by their surface, solids and weir loadings; the effluent's BOD and suspended solids against the standards for the area, or the pollution control board's stricter consent; and the plant's capacity, the year the inflow reaches it and the extension. The inflow, years, populations and level are taken from a saved sewer network. Zone 1's 0.789 MLD in 2043, by extended aeration, passes a 0.30 m screen and a 0.35 m grit channel into two aeration tanks of 10.8 by 5.4 by 4 m at 3,500 mg/L and 25 days, 1,144 m3 of air an hour at the peak from an 18.7 kW blower, and two secondary tanks of 6.6 m: an effluent of 14.6 mg/L of BOD, the plant's capacity 0.793 MLD.

The remaining modules are designed and scheduled; see the roadmap.

| Module | State |
|---|---|
| Dashboard, projects (restricted to their members where wanted), users and roles, invitations by link | built |
| Desktop app for Windows and Linux (Electron, offline, SQLite) | built (installers on the repository's [Releases page](https://github.com/penpaper0878/offline-toolkit/releases); not code-signed) |
| Backup, restore, project export and import | built ([docs/OPERATIONS.md](docs/OPERATIONS.md)) |
| Structural design: RCC beam (rectangular, T, L) to IS 456:2000; deflection and crack width by calculation | built (engine 1.5.0) |
| Structural design: RCC continuous beam (Tables 12 and 13, or elastic analysis of any spans, point loads and cantilever ends with redistribution, supports of their own widths and spans of their own sections; deflection and crack width by calculation) | built (engine 2.1.0) |
| Structural design: RCC column to IS 456:2000 | built (engine 1.0.0); clauses not compared with a printed copy of the code |
| Structural design: RCC circular column with a helix or circular ties to IS 456:2000 | built (engine 1.0.0); clauses not compared with a printed copy of the code |
| Structural design: RCC slab (one-way, two-way) to IS 456:2000; deflection and crack width by calculation | built (engine 1.1.0); Table 26 rows not all compared with a printed copy of the code |
| Structural design: RCC slab panels, a floor of two-way panels with the support moments of adjacent panels made equal (Cl. 24.4.1) | built (engine 1.2.0); Cl. 24.4.1 as commonly published |
| Structural design: RCC isolated footing to IS 456:2000 (flat, sloped or stepped top) | built (engine 1.6.0) |
| Structural design: RCC combined footing under two columns (moments both ways, horizontal shears) | built (engine 1.5.0) |
| Structural design: RCC trapezoidal footing (two columns, the heavier at a property line) | built (engine 1.2.0) |
| Structural design: RCC strap footing (a column at a property line) | built (engine 1.2.0) |
| Structural design: RCC pile cap on 2 to 16 piles under one column (bending and, on two and four piles, the truss; top and side-face bars; three piles in a triangle) | built (engine 1.3.0); IS 2911 and the pile-cap clauses of IS 456 as commonly published |
| Structural design: RCC pile cap for columns in a line (two to four columns; 2 to 24 piles in rows; a beam along and bands across) | built (engine 1.1.0) |
| Structural design: RCC cantilever and counterfort retaining wall (Rankine's pressure, stability, stem, heel and toe, the passive pressure in front, a shear key, a water table, the earthquake, layered or cohesive soils, a thinner, wider base where it costs less, counterforts, in the earthquake too, a cohesive soil in the earthquake) | built (engine 1.11.0) |
| Structural design: RCC staircase (one flight spanning along its length, on beams or landings, Cl. 33; landings spanning across designed as slabs carrying its reactions) | built (engine 1.1.0) |
| Structural design: RCC dog-legged stair (both flights and the mid landing as one design, Cl. 33) | built (engine 1.0.0) |
| Structural design: RCC quarter-turn and open-well stair (two flights at right angles, or three or four round a well, the quarter landings at half load each way, Cl. 33) | built (engine 1.1.0) |
| Structural design: RCC stair spanning across (each step between walls or stringer beams, or cantilevered from one side) | built (engine 1.0.0) |
| Structural design: RCC rectangular water tank to IS 3370 (a GSR or sump of one to four compartments; the walls as plates together, flexure with direct tension, crack widths, the least steel, the floor, flotation), its plan and levels taken from a saved service reservoir | built (engine 1.0.1); IS 3370's clause numbers as commonly published, not compared with a printed copy (D53) |
| Structural design: RCC circular water tank to IS 3370 (a GSR or sump of a circular plan; the wall a cylindrical shell solved exactly, the hoops in bands, a dome and its ring beam, the floor's thrust, flotation), its diameter, levels and number of tanks taken from a saved service reservoir | built (engine 1.0.0); IS 3370's clause numbers as commonly published, not compared with a printed copy (D53) |
| Structural design: buttressed retaining wall and others | phase 2 |
| Quantity estimation: schedules of rates, rate analysis, estimates with quantities from the designs, measurement book, running account and final bills | built |
| Standards library: register, clause index, the designs citing a clause, notes and bookmarks, Ctrl K search | built (no code text shipped) |
| Water engineering: population forecast (five methods of the CPHEEO manual, Table 2.1's design periods, one method or the mean adopted) | built (engine 1.0.0); the manual's clauses as commonly published |
| Water engineering: water demand (Table 2.2's per capita supply, floating population, Table 2.3's institutions, losses, fire demand, peak factors and intermittent supply), its populations taken from a saved forecast | built (engine 1.0.0); the manual's clauses as commonly published |
| Water engineering: transmission main (pumped or by gravity, Hazen-Williams or Darcy-Weisbach, the economical diameter by present worth, the gradient and pressures along the route, the surge), its demand taken from a saved water demand | built (engine 1.0.0); the manual's values for transmission cited to the manual as a whole, its clause numbers not confirmed |
| Water engineering: service reservoir (GSR, ESR or clear water sump; the mass curve or hours of the day's demand, the fire and breakdown reserves, the compartments, the levels against the critical point and an ESR's staging), its demand taken from a saved water demand | built (engine 1.0.0); the manual's values for storage cited to the manual as a whole, its clause numbers not confirmed |
| Water engineering: intake well (the raw water flow, ports in tiers with bar screens for the entrance velocity, the well's diameter for the detention, the pumps and the ports, the floor and deck levels), its demand taken from a saved water demand | built (engine 1.0.0); the values commonly taken for intakes are inputs, the manual cited as a whole, its clause numbers not confirmed |
| Water engineering: distribution network (the gradient method for up to 20 reservoirs, 3,000 junctions and 4,000 pipes, the residual heads, velocities and least sizes, the gradient and energy line to the critical junction), read from an EPANET file and written as one | built (engine 1.1.0); the manual's values for distribution as commonly published, its clause numbers not confirmed; the file's reading tested against EPANET 2.2 |
| Water engineering: pump selection (pumps alike in parallel or series against the system's curve at the water's lowest and highest levels, the preferred region, NPSH, the motor, the standby, the energy), the main's figures and the sump's or intake's levels taken from saved designs | built (engine 1.0.0); the manual's values for pumping, the preferred region and the motor ratings as commonly published |
| Water engineering: water treatment plant (a cascade aerator, the alum, flash mixers, clariflocculators, rapid gravity filters with their underdrains, backwash and troughs, chlorination; the capacity and the year the demand reaches it), its demand taken from a saved water demand | built (engine 1.0.0); the manual's criteria for treatment as commonly published |
| Water engineering: extended period simulation (tanks filled and drawn through the day, demand patterns, pumps and valves with their controls, the residual heads, velocities, tanks and pumps checked at every time, the energy), read from an EPANET file and written as one | built (engine 1.0.0); the manual's values for distribution as commonly published; the method tested against EPANET 2.3 |
| Sewerage engineering: sewer network (a branched network of gravity sewers, up to 600 manholes and 500 reaches; the flows with the peak factor and infiltration, the bores and slopes by Manning's formula part full, the self-cleansing velocities and flushing, the levels, drops and drop connections, the cover, depth and spacing of manholes, the main sewer's section), the supply per head taken from a saved water demand | built (engine 1.0.0); the manual's values cited to the manual as a whole, its clause numbers not confirmed |
| Sewerage engineering: manhole schedule (each chamber by its depth and the benching beside its largest sewer, the benching, steps, working chamber and shaft, the drop connections, the schedule of manholes; the pipes, trenches by stages of depth, bedding, backfill, manholes, covers and steps as quantities an estimate takes), the network taken as laid from a saved sewer network | built (engine 1.0.0); IS 4111 (Part 1)'s values cited to the code as a whole, its clause numbers not confirmed |
| Sewerage engineering: sewage pumping station (the pumps for 15 years and the wet well for 30; the start and stop levels, the pumps in parallel on their curve against the rising main's with every number running, the wet well's plan by the lead pump's cycle and the detention, the main's velocities, the surge of a power failure, the motor and the energy), the inflow, years and invert taken from a saved sewer network | built (engine 1.0.0); the manual's values cited to the manual as a whole, its clause numbers not confirmed |
| Sewerage engineering: sewage treatment plant by the activated sludge process (the plant for 15 years; screens, grit channels and proportional weirs, primary settling for the conventional process, the aeration tanks by the sludge age and the MLSS, the return and waste sludge, the oxygen, air and blowers, the secondary tanks, the effluent against the notified standards or the board's consent, the capacity), the inflow, years, populations and level taken from a saved sewer network | built (engine 1.0.0); the manual's and the notification's values cited to them as a whole, their clause numbers not confirmed |
| Sewerage (other treatment processes, the sludge, reuse), highway, laboratory, GIS, project management, AI assistant | designed, not started |

## What works today

* Organisations, users, five system roles and the organisation's own (named sets of the permissions, never beyond the permissions of whoever gives them), an audit trail, tenant isolation; a project can be restricted to its members. People are invited by a link and choose their own password; a forgotten password is reset by a link, mailed, or handed over by an administrator where no mail server is set. Sign-in is guarded by each account's lockout and, on a server, by limits per address on failed sign-ins, reset requests and registrations. Each person may turn on two-factor sign-in with an authenticator app (with recovery codes), and changes their own password, on **Your account**; the owner may ask everyone to sign in with two factors, each setting them up at the next sign-in. On a server, an organisation may have its people sign in through its own OpenID Connect provider (Microsoft Entra ID, Google Workspace, Keycloak, Okta), accounts made for them with a role it chooses.
* Projects, with a settings page for their details, and the project's files (drawings, soil reports, letters, photographs) kept with it: in a folder on the desktop or a small server, in an S3-compatible bucket on a larger one; each checked against its digest when read.
* Beam design: rectangular, T and L sections; flexure, shear, torsion, deflection and detailing checks, each line with its clause and each limit with a verdict; bars curtailed and stirrups zoned along the span, with the anchorage at the supports checked (Cl. 26.2.3). Deflection by the span/depth rule, or calculated (Annex C: short-term, shrinkage and creep) with the crack width (Annex F).
* Continuous beam design: equal spans by Tables 12 and 13, or any spans, point loads and cantilever ends by elastic analysis with redistribution, the supports at their centre lines or (monolithic) at their faces; spans of their own sections, a deeper span's stiffness entering the analysis; both methods on one pipeline of bars, cut-offs, anchorage and stirrup bands; one schedule and an elevation of every span. Deflection by the span/depth rule, or calculated for every span and cantilever (Annex C, the support and middle sections weighted by Table 25) with the crack widths over the spans and supports (Annex F).
* Column design: effective length, slenderness, minimum eccentricity, additional moments, biaxial bending by strain compatibility, ties and cross-ties, with interaction diagrams.
* Slab design: one panel by its spans and the condition of its four edges; one-way strips (simply supported or Tables 12 and 13) or two-way panels (Table 26 held down, Table 27 free), flexure, shear, deflection, corner torsion steel, top and bottom steel with Annex D extents. Deflection by the span/depth rule or calculated on a metre strip across the short span (Annex C: a continuous one-way strip as one of equal spans, a two-way panel by its short span's middle strip under the panel's moments), with the crack width of each reinforced face (Annex F).
* Slab panels: a floor of two-way panels on a grid of beams, each by Table 26; where adjacent panels' support moments differ, the difference distributed by stiffness and the spans adjusted (Cl. 24.4.1), or the larger taken; top bars run past the point of contraflexure where a support moment rises; every panel checked, its deflection by the span/depth rule or calculated (Annex C, on its middle strip) with the crack widths (Annex F); one bar schedule, take-off and plan for the floor.
* Isolated footing design: plan size from the bearing pressure with moments both ways, depth from bending, one-way and punching shear (with the share of the column's moments carried by eccentric shear on the perimeter), bending and shear from the pressure as it varies under the moments (or its largest value, as chosen), central band steel, development length (with end bends where needed), bearing at the column base. A sloped or stepped top: the compression zone on the section's own width (Cl. 34.1.1), bending, shear and punching at every section, development beyond the step, the least concrete found when the depths are left blank.
* Combined footing design: two columns on one footing, centred on their loads and moments or set from a property line; bending and shear along and across, bands of steel under the columns, punching round each (with the moment about the perimeter's centroid carried by eccentric shear), development at the stress of each section, bearing under both columns; moments across and horizontal shears, with sliding and overturning.
* Trapezoidal footing design: two columns with the heavier at a property line, on a trapezoid whose centroid sits on their resultant; bars along fanned to the taper, bands across under each column, punching round each (with the moment about the perimeter's centroid), bearing.
* Strap footing design: a column at a property line on an eccentric pad, tied by a strap beam to an interior column; reactions by statics, the strap's bending and shear with stirrups, both pads, bearing.
* Pile cap design: a rectangular cap on 2 to 16 piles under one column, or three piles in a triangle under a cap with its corners cut, bands of bars over each pair of piles and a mesh above them; the fewest piles that carry the load or a chosen layout; the piles' reactions under a rigid cap with moments both ways, checked against their safe load and uplift; bending at the column faces and, on two and four piles, the ties of a truss; top bars where piles in tension bend the cap upward; side-face bars in a deep cap; one-way shear, the shear at the faces, punching round the column and round each pile; the cap's, the column's and the piles' bars developed in its depth; the least depth and bar found.
* Pile cap design for two, three or four columns in a line: 2 to 24 piles in 1 to 3 rows along the line of the columns, the group set out on the loads' resultant; the fewest piles that carry the loads with a cap that passes, rows of up to six tried or up to eight under a long line, the least concrete among layouts of one number, or a chosen layout; the cap along as a beam on the lines of piles, its greatest sagging and hogging at a column's face or a line of piles, with bottom and top bars; bands across under each column carrying its load to the rows; one-way shear with the other columns in the free body, the shear at the faces, punching round each column or round neighbouring columns where their perimeters meet, less the piles within, and round the most loaded pile; bearing, the bars developed, side-face bars in a deep cap.
* Retaining wall design: a cantilever or counterfort wall per metre run, retaining a level or sloping backfill with a surcharge; Rankine's earth pressure, of one soil or two or three layers parallel to the backfill, with Bell's term for cohesion (Rankine's pressure with cohesion for a slope, as Mazindrani and Ganjali give it), the tension crack and a least pressure, drained or with a level water table (the soil's effective pressure below it, the water's pressure, and the uplift under the base between the heads behind and in front); the earthquake by the pseudo-static method of IS 1893 (Part 3), Mononobe and Okabe's active and passive pressures in both senses of the vertical acceleration and the inertia of the wall and the soil over the heel, below a water table on the submerged soil with its water moving with it, and in layers of cohesionless soil each on its own coefficients; overturning and sliding by Cl. 20, with friction alone, the passive pressure in front of the base, or a shear key below the stem designed with its U-bars; the pressure under the base within the middle third and the safe bearing pressure, with and without the surcharge's weight; the stem with every other bar stopped where the rest suffice, the heel's top bars and the toe's bottom bars, shear, and the bars developed with their bends and legs; the least base thickness, stem, width and toe that pass, or a thinner, wider base where it costs less with the steel weighed against the concrete at a ratio of rates entered; Rankine's least founding depth. A counterfort wall: the counterforts at even centres with the panel's ends s / sqrt 6 beyond them, their weight in the stability; the stem in three bands and the heel as slabs continuous over them (Table 12 and Table 13), the stem's bottom a cantilever from the base; each counterfort a T-beam with the stem its flange, its shear reduced for the varying depth, horizontal and vertical ties; in the earthquake the stem's bands, its bottom and the counterforts with the pressure's increments and their own inertia, the heel in all six cases; the section through a counterfort and the plan of a panel.
* Staircase design: one flight of a waist-slab stair spanning along its length, on beams at its risers, on landings spanning across it, or with its landings as one slab (Cl. 33.1); the loads on plan, sides built into walls and an open well's landings (Cl. 33.2); bending, shear at d from the faces and deflection on the horizontal span; top bars at the supports; the bars into the supports and crossing below the top landing, each developed past the kink; the least waist that passes.
* Dog-legged stair design: the riser and the two flights from the floor-to-floor height; each flight with its part of the mid landing spanning as one slab (Cl. 33.1(c)), designed as the staircase; the landing over the well carried half by each flight; one waist, the least at which both flights and the landing pass; the landing's distribution bars across its whole breadth and bars along between the flights; the well's strip as a slab spanning across it (Cl. 22.2(a)); a plan, a section along each flight and one across the landing.
* Open-well stair design: the riser and three flights from the floor-to-floor height, the well as wide as the middle flight's going; each flight with its quarter landings spanning as one slab (Cl. 33.1(c)), designed as the staircase; each landing common to two flights at half its load (Cl. 33.2); one waist, the least at which the three flights and the landings pass; in each landing the larger moment's bars outermost and the other flight's checked at their smaller depth, each flight's main bars as the other's distribution bars; a plan and a section along each flight.
* Stair spanning across: each of the flight's steps, with its share of the waist, a slab across the flight, simply supported between walls or stringer beams (Cl. 22.2(a)) or a cantilever from one side (Cl. 22.2(c)); the load perpendicular to the flight bending it about the slope, the waist alone designed between walls and the step's mean depth for a cantilever; the fewest bars a step, at most four by their clear spacing, more for the deflection; shear with the slabs' k; the bars into the supports, a cantilever's bent down with a leg; the distribution bars along the flight; the reactions per metre on the supports; a section along the flight and one across a step.
* Rectangular water tank: a ground service reservoir or a sump of one to four compartments to IS 3370, its plan, depth and levels taken from a saved service reservoir (only a rectangular one resting on the ground); the walls analysed together as plates by conforming finite elements, in every case full and empty, with the earth and the groundwater outside; each face's bars, uniform over the side, end or dividing walls, for collapse with the direct tension, the crack width (0.2 or 0.1 mm), the stress in service, the least steel of the surface zones (less where no dimension exceeds 15 m), the spacing and the shear; the floor's meshes for the least steel and the walls' thrust, extra bars at the walls' feet; the floor against the uplift, the empty tank against flotation and the net pressure on the ground; the roof's tie force given for the slab's design
* Circular water tank: a ground service reservoir or a sump of a circular plan to IS 3370, its diameter, levels and number of tanks taken from a saved service reservoir (only a circular one resting on the ground, its compartments as tanks alike); the wall a cylindrical shell solved exactly, fixed, hinged or sliding at the floor, its top free or held, full and empty with the earth and the groundwater outside; the hoop bars in bands alike on both faces and the vertical bars with extra bars at the foot, for collapse with the ring tension, the crack width, the stress in service, the least steel, the spacing and the shear; a dome by the membrane theory, its compression, buckling and imposed load, and its ring beam in direct tension; the floor's meshes for the least steel and the wall's thrust, extra bars at its edge; the floor against the uplift, the empty tank against flotation and the net pressure on the ground
* Bar bending schedule, quantities and a to-scale drawing from the same calculation.
* Calculation report (PDF, and Word to edit or annotate), bar schedule (Excel), drawing (DXF). Reports and schedules carry the organisation's letterhead: its logo in the title block, its address and contact details.
* A design for several members of one size: the number of members and their marks, the calculation for each, the bar schedule (the number in one member and in all), the quantities and the estimate for all of them.
* Revisions, listed beside the inputs, each reissued, compared with the screen, or compared with another revision (the inputs that differ, the results, every check, the quantities and the steel by diameter, as a PDF too); approval by a second engineer. The calculation on screen prints from the browser (Ctrl P).
* Quantity estimation: the organisation's schedules of rates imported from CSV or Excel (none shipped), rate analyses in the CPWD form whose basic rates follow a new schedule by item code, and project estimates whose items are measured, entered or taken from the designs (concrete, formwork, steel, and a footing's, pile cap's or wall's levelling course, excavation and backfill from its founding depth, with the course's size, a working space and side slopes entered, and with the design's revision recorded and later revisions flagged); percentage additions and the abstract; issued by a second person, revised as R numbers, each issued revision recorded and compared with another item by item (a comparative statement, PDF too); Excel with live formulas and PDF; a measurement book of the work done against an issued estimate, each entry checked by a second person, with progress, balance and excess per item; running account and final bills from the checked entries, with the tender premium and deductions, passed by a second person, the final bill closing the book; carried with the project when it is exported.
* Standards library: the organisation's register of standards (editions, status, amendments; the standards the engines cite loaded on request; CSV and Excel import), the clauses the engines cite in each, every reference in a calculation opening its clause with the designs that cite it, search (from Ctrl K too), the organisation's entries and signed notes on clauses, and each user's bookmarks; amendments imported and exported in a file of their own; a reminder when a standard's status was last checked over a year ago. No code text is shipped: the organisation writes its own entries or adds text it holds a licence for.
* Document control: each project's register of drawings, calculations and reports under their numbers, every revision kept as a file with its status (a design's calculation kept as it was when recorded, and not released for construction until approved); transmittals prepared, issued with the revisions frozen as they went out, printed with each file's digest and a receipt, and their receipt recorded; the register as PDF and Excel.
* Backup of the database (the project files inside it), restore on the desktop, and projects exported and imported between installations as calculated, with their files and document register.
* A request id on every answer and a line in the log (JSON on a server, text on the desktop), Prometheus metrics behind a token, and an unexpected error given to the user as a reference that finds it in the log; a screen that fails says so and reports itself.
* A workspace with dockable panels, a ribbon, document tabs, Ctrl K search, a floating calculator, light and dark themes.

## Screens

Design workspace: inputs on the left, drawings above the calculation, every panel dockable.

![Design workspace](docs/screenshots/workspace-light.png)

| Checks, worst first | Dark theme | Dashboard |
|---|---|---|
| ![Checks](docs/screenshots/workspace-checks.png) | ![Dark theme](docs/screenshots/workspace-dark.png) | ![Dashboard](docs/screenshots/dashboard.png) |

Column workspace with its interaction diagrams:

![Column interaction diagrams](docs/screenshots/column-charts.png)

Water engineering: a population forecast by the five methods of the CPHEEO manual, the mean adopted:

![Population forecast](docs/screenshots/population-forecast.png)

The water demand at each stage, its populations taken from that forecast:

![Water demand](docs/screenshots/water-demand.png)

The transmission main, its demand taken from that water demand: the hydraulic gradient along the route with the surge envelopes, and the diameters offered by present worth:

![Transmission main](docs/screenshots/transmission-main.png)

The service reservoir, its demand taken from that water demand: the inflow against the demand through the day, and the mass curve whose greatest surplus and deficit give the balancing storage:

![Service reservoir](docs/screenshots/service-reservoir.png)

The intake well, its demand taken from that water demand: the velocity through the screens stepping down as each tier of ports starts to draw while the river rises:

![Intake well](docs/screenshots/intake-well.png)

The distribution network: its pipes entered as a table, the gradient along the route the most water takes to the critical junction against the ground and the least head needed, and the pipes' flows and velocities at the peak in the calculation:

![Distribution network](docs/screenshots/distribution-network.png)

A zone read from its EPANET file: what was read, the period of greatest demand its draws were taken at, the tank taken as a reservoir, and what was left out:

![EPANET import](docs/screenshots/epanet-import.png)

The pump selection, the main's figures taken from the transmission main saved: the two pumps' curve against the system's at the sump's lowest and highest levels, the four operating points, and a pump's efficiency with the preferred region:

![Pump selection](docs/screenshots/pump-selection.png)

The water treatment plant, its demand taken from the water demand saved: the form's clarification and filters, the units in the header, and the demand through the stages against the plant's capacity, set by the rate of filtration:

![Water treatment plant](docs/screenshots/treatment-plant.png)

The extended period simulation of zone 1: the reservoir's level through the day, the pump stopped at 4.5 m and started at 1.5 m, with the checks and the events:

![Extended period simulation](docs/screenshots/network-simulation.png)

The sewer network of zone 1, its supply per head and years taken from the water demand saved: the main sewer's longitudinal section from MH1 to the outfall at MH12, the ground, the crown, the water at the design peak and the invert, deepening across the flat ground to MH8, where it grows to 250 mm; the flows, the largest bore and the deepest manhole in the header:

![Sewer network](docs/screenshots/sewer-network.png)

The manhole schedule of zone 1, its network taken as laid from the sewer network saved: the chambers against the manholes' depths beside the code's sizes, MH8 and MH9 in 1200 mm chambers, the quantities an estimate takes, and the manholes, pipes, excavation and steps in the header:

![Manhole schedule](docs/screenshots/manhole-schedule.png)

The sewage pumping station at zone 1's outfall, its inflow, years and invert taken from the sewer network saved: the pump's curve against the rising main's with the well at its lowest and top water levels, the lead pump's cycle against the inflow with the first year's and 2043's averages marked, and the design flow, duty, motor, wet well and detention in the header:

![Sewage pumping station](docs/screenshots/sewage-pumping-station.png)

The sewage treatment plant at zone 1's outfall, its inflow, years, populations and level taken from the sewer network saved: the average inflow against the plant's capacity, set by its aeration tanks' volume, and the proportional weir's opening with the water at the peak and at the first year's average, the design flow, the tanks, the air, the effluent's BOD and the capacity in the header:

![Sewage treatment plant](docs/screenshots/sewage-treatment-plant.png)

The rectangular water tank, its plan and levels taken from the service reservoir saved: the vertical moment up the walls and the horizontal moment along the south wall, the side, end and dividing walls' bars in the header, and the calculation's notes on the roof's tie:

![Rectangular water tank](docs/screenshots/rectangular-tank.png)

The circular water tank, two tanks alike: the ring tension up the wall, full and empty, against the ring alone carrying the liquid, and the vertical moment; the members, the diameter and the widest crack in the header, and the calculation's notes on the dome, the hoops and the members:

![Circular water tank](docs/screenshots/circular-tank.png)

| Two-way slab panel | Isolated footing |
|---|---|
| ![Slab plan](docs/screenshots/slab-plan.png) | ![Footing plan](docs/screenshots/footing-plan.png) |

A floor of slab panels: six panels on a grid of beams, the support moments of adjacent panels made equal (Cl. 24.4.1), top bars over every beam with their extents, and one schedule for the floor:

| Plan and summary | Section along x, and the schedule lettered by panel |
|---|---|
| ![Slab panels](docs/screenshots/slab-panels.png) | ![Slab panels section](docs/screenshots/slab-panels-section.png) |

Circular column with a helix, and isolated footings with a sloped and a stepped top, each section checked:

| Circular column | Sloped footing | Stepped footing |
|---|---|---|
| ![Circular column](docs/screenshots/circular-column.png) | ![Sloped footing](docs/screenshots/footing-sloped.png) | ![Stepped footing](docs/screenshots/footing-stepped.png) |

Continuous beam: the whole beam in one design, with long and short top bars over the supports and curtailed bottom bars:

![Continuous beam](docs/screenshots/continuous-beam-sections.png)

Continuous beam by elastic analysis: spans of any length and point loads in tables, redistribution of support moments, an elevation of every span, and the design envelopes:

| Span 2 deeper than the rest: the elevation of span 3, where the soffit steps | Moment and shear envelopes, and the schedule |
|---|---|
| ![Elastic method](docs/screenshots/continuous-beam-elastic.png) | ![Envelopes](docs/screenshots/continuous-beam-elastic-charts.png) |

Combined footing: two columns on one footing, with its bending and shear along, bands of steel under the columns, a plan and two sections:

| Plan and summary | Section along, and the schedule |
|---|---|
| ![Combined footing](docs/screenshots/combined-footing.png) | ![Combined footing section](docs/screenshots/combined-footing-section.png) |

Strap footing: a column at a property line on an eccentric pad, tied by a strap beam to an interior column; here one design for two members, S1 and S2, the schedule giving each bar's number per member and in all:

| Plan and summary | Section along the strap, and the schedule for both members |
|---|---|
| ![Strap footing](docs/screenshots/strap-footing.png) | ![Strap footing section](docs/screenshots/strap-footing-section.png) |

Trapezoidal footing: two columns with the heavier at a property line, the bars along fanned to the taper:

| Plan and summary | Section along, and the schedule |
|---|---|
| ![Trapezoidal footing](docs/screenshots/trapezoidal-footing.png) | ![Trapezoidal footing section](docs/screenshots/trapezoidal-footing-section.png) |

Pile cap: the fewest piles that carry a column of 3000 kN, four at 1500 mm, with the bars both ways bent up at the ends:

| Plan and summary | Section along L, and the schedule |
|---|---|
| ![Pile cap](docs/screenshots/pile-cap.png) | ![Pile cap section](docs/screenshots/pile-cap-section.png) |

Cantilever retaining wall: 4 m of level backfill with a surcharge, every other bar of the stem stopped 1350 above the base:

| Section through the wall and summary | Elevation of the earth face, and the schedule |
|---|---|
| ![Retaining wall](docs/screenshots/retaining-wall.png) | ![Retaining wall elevation](docs/screenshots/retaining-wall-section.png) |

Staircase: a flight with its landings spanning as one slab between walls, the bars crossing below the top landing:

| Section along the flight and summary | Section across the waist, and the schedule |
|---|---|
| ![Staircase](docs/screenshots/staircase.png) | ![Staircase section](docs/screenshots/staircase-section.png) |

Revision history: every revision of a design beside its inputs, one loaded back, compared with the screen or with another revision (the inputs that differ, the results, every check, the steel):

| Revisions | Two revisions compared |
|---|---|
| ![Revision history](docs/screenshots/revision-history.png) | ![Revisions compared](docs/screenshots/revision-comparison.png) |

A project's files, kept with it: a soil report and a drawing on the project page, to add by choosing or dropping them, download, describe or delete:

![Project files](docs/screenshots/project-files.png)

Backup and moving projects: a project exported from one installation and imported into another as calculated, and the backup page:

| Imported project | Data and backup |
|---|---|
| ![Imported project](docs/screenshots/project-imported.png) | ![Data and backup](docs/screenshots/data-and-backup.png) |

Quantity estimation: an estimate whose steel is taken from a continuous beam's design (its revision recorded), worked out by the server as it is typed; the running account bill passed by a second person; and the history of an estimate, its revisions compared item by item:

![Estimate](docs/screenshots/estimate.png)

| Running account bill | History and the comparative statement |
|---|---|
| ![Bill](docs/screenshots/bill.png) | ![Estimate history](docs/screenshots/estimate-history.png) |

Standards library: the register with a search, and a clause opened from a beam's calculation, with the organisation's entry and note, what the engines cite it for, and the designs that cite it:

| Register and search | A clause |
|---|---|
| ![Standards library](docs/screenshots/standards-library.png) | ![A clause](docs/screenshots/standards-clause.png) |

Sample output of the worked examples, produced by the running application:

| Element | Report | Word | Bar schedule | Drawing |
|---|---|---|---|---|
| Beam B1 | [PDF](docs/samples/beam_B1_R0_report.pdf) | [Word](docs/samples/beam_B1_R0_report.docx) | [Excel](docs/samples/beam_B1_R0_bbs.xlsx) | [DXF](docs/samples/beam_B1_R0.dxf) |
| Continuous beam CB1 | [PDF](docs/samples/continuous_beam_CB1_R0_report.pdf) | [Word](docs/samples/continuous_beam_CB1_R0_report.docx) | [Excel](docs/samples/continuous_beam_CB1_R0_bbs.xlsx) | [DXF](docs/samples/continuous_beam_CB1_R0.dxf) |
| Continuous beam CB2 (elastic, four unequal spans, a point load, span 2 deeper) | [PDF](docs/samples/continuous_beam_CB2_R0_report.pdf) | [Word](docs/samples/continuous_beam_CB2_R0_report.docx) | [Excel](docs/samples/continuous_beam_CB2_R0_bbs.xlsx) | [DXF](docs/samples/continuous_beam_CB2_R0.dxf) |
| Column C1 | [PDF](docs/samples/column_C1_R0_report.pdf) | [Word](docs/samples/column_C1_R0_report.docx) | [Excel](docs/samples/column_C1_R0_bbs.xlsx) | [DXF](docs/samples/column_C1_R0.dxf) |
| Circular column C1 (a helix) | [PDF](docs/samples/circular_column_C1_R0_report.pdf) | [Word](docs/samples/circular_column_C1_R0_report.docx) | [Excel](docs/samples/circular_column_C1_R0_bbs.xlsx) | [DXF](docs/samples/circular_column_C1_R0.dxf) |
| Slab S1 | [PDF](docs/samples/slab_S1_R0_report.pdf) | [Word](docs/samples/slab_S1_R0_report.docx) | [Excel](docs/samples/slab_S1_R0_bbs.xlsx) | [DXF](docs/samples/slab_S1_R0.dxf) |
| Slab panels SP1 (six panels) | [PDF](docs/samples/slab_panels_SP1_R0_report.pdf) | [Word](docs/samples/slab_panels_SP1_R0_report.docx) | [Excel](docs/samples/slab_panels_SP1_R0_bbs.xlsx) | [DXF](docs/samples/slab_panels_SP1_R0.dxf) |
| Footing F1 | [PDF](docs/samples/footing_F1_R0_report.pdf) | [Word](docs/samples/footing_F1_R0_report.docx) | [Excel](docs/samples/footing_F1_R0_bbs.xlsx) | [DXF](docs/samples/footing_F1_R0.dxf) |
| Combined footing CF1 | [PDF](docs/samples/combined_footing_CF1_R0_report.pdf) | [Word](docs/samples/combined_footing_CF1_R0_report.docx) | [Excel](docs/samples/combined_footing_CF1_R0_bbs.xlsx) | [DXF](docs/samples/combined_footing_CF1_R0.dxf) |
| Trapezoidal footing TF1 | [PDF](docs/samples/trapezoidal_footing_TF1_R0_report.pdf) | [Word](docs/samples/trapezoidal_footing_TF1_R0_report.docx) | [Excel](docs/samples/trapezoidal_footing_TF1_R0_bbs.xlsx) | [DXF](docs/samples/trapezoidal_footing_TF1_R0.dxf) |
| Strap footing SF1 (two members, S1 and S2) | [PDF](docs/samples/strap_footing_SF1_R0_report.pdf) | [Word](docs/samples/strap_footing_SF1_R0_report.docx) | [Excel](docs/samples/strap_footing_SF1_R0_bbs.xlsx) | [DXF](docs/samples/strap_footing_SF1_R0.dxf) |
| Pile cap PC1 (four piles) | [PDF](docs/samples/pile_cap_PC1_R0_report.pdf) | [Word](docs/samples/pile_cap_PC1_R0_report.docx) | [Excel](docs/samples/pile_cap_PC1_R0_bbs.xlsx) | [DXF](docs/samples/pile_cap_PC1_R0.dxf) |
| Retaining wall RW1 (4 m retained, a 10 m panel) | [PDF](docs/samples/retaining_wall_RW1_R0_report.pdf) | [Word](docs/samples/retaining_wall_RW1_R0_report.docx) | [Excel](docs/samples/retaining_wall_RW1_R0_bbs.xlsx) | [DXF](docs/samples/retaining_wall_RW1_R0.dxf) |
| Staircase ST1 (landings spanning with the flight) | [PDF](docs/samples/staircase_ST1_R0_report.pdf) | [Word](docs/samples/staircase_ST1_R0_report.docx) | [Excel](docs/samples/staircase_ST1_R0_bbs.xlsx) | [DXF](docs/samples/staircase_ST1_R0.dxf) |
| Pile cap for columns in a line CPC1 | [PDF](docs/samples/combined_pile_cap_CPC1_R0_report.pdf) | [Word](docs/samples/combined_pile_cap_CPC1_R0_report.docx) | [Excel](docs/samples/combined_pile_cap_CPC1_R0_bbs.xlsx) | [DXF](docs/samples/combined_pile_cap_CPC1_R0.dxf) |
| Dog-legged stair DL1 | [PDF](docs/samples/dog_legged_stair_DL1_R0_report.pdf) | [Word](docs/samples/dog_legged_stair_DL1_R0_report.docx) | [Excel](docs/samples/dog_legged_stair_DL1_R0_bbs.xlsx) | [DXF](docs/samples/dog_legged_stair_DL1_R0.dxf) |
| Open-well stair OW1 | [PDF](docs/samples/open_well_stair_OW1_R0_report.pdf) | [Word](docs/samples/open_well_stair_OW1_R0_report.docx) | [Excel](docs/samples/open_well_stair_OW1_R0_bbs.xlsx) | [DXF](docs/samples/open_well_stair_OW1_R0.dxf) |
| Stair spanning across ST1 | [PDF](docs/samples/stair_across_ST1_R0_report.pdf) | [Word](docs/samples/stair_across_ST1_R0_report.docx) | [Excel](docs/samples/stair_across_ST1_R0_bbs.xlsx) | [DXF](docs/samples/stair_across_ST1_R0.dxf) |
| Rectangular water tank, Sahyadri Nagar MBR (its plan from the service reservoir) | [PDF](docs/samples/rectangular_tank_Sahyadri_Nagar_MBR_R0_report.pdf) | [Word](docs/samples/rectangular_tank_Sahyadri_Nagar_MBR_R0_report.docx) | [Excel](docs/samples/rectangular_tank_Sahyadri_Nagar_MBR_R0_bbs.xlsx) | [DXF](docs/samples/rectangular_tank_Sahyadri_Nagar_MBR_R0.dxf) |
| Circular water tank, Sahyadri Nagar MBR | [PDF](docs/samples/circular_tank_Sahyadri_Nagar_MBR_R0_report.pdf) | [Word](docs/samples/circular_tank_Sahyadri_Nagar_MBR_R0_report.docx) | [Excel](docs/samples/circular_tank_Sahyadri_Nagar_MBR_R0_bbs.xlsx) | [DXF](docs/samples/circular_tank_Sahyadri_Nagar_MBR_R0.dxf) |

The water supply scheme of the walkthrough, Sahyadri Nagar, each design a calculation with no bar schedule or drawing:

| Calculation | Report | Word |
|---|---|---|
| Population forecast | [PDF](docs/samples/population_forecast_Sahyadri_Nagar_R0_report.pdf) | [Word](docs/samples/population_forecast_Sahyadri_Nagar_R0_report.docx) |
| Water demand (its populations from the forecast) | [PDF](docs/samples/water_demand_Sahyadri_Nagar_R0_report.pdf) | [Word](docs/samples/water_demand_Sahyadri_Nagar_R0_report.docx) |
| Transmission main, the rising main | [PDF](docs/samples/transmission_main_Sahyadri_Nagar_rising_main_R0_report.pdf) | [Word](docs/samples/transmission_main_Sahyadri_Nagar_rising_main_R0_report.docx) |
| Service reservoir, the master balancing reservoir | [PDF](docs/samples/service_reservoir_Sahyadri_Nagar_MBR_R0_report.pdf) | [Word](docs/samples/service_reservoir_Sahyadri_Nagar_MBR_R0_report.docx) |
| Intake well | [PDF](docs/samples/intake_well_Sahyadri_Nagar_intake_R0_report.pdf) | [Word](docs/samples/intake_well_Sahyadri_Nagar_intake_R0_report.docx) |
| Distribution network, zone 1 | [PDF](docs/samples/distribution_network_Sahyadri_Nagar_zone_1_R0_report.pdf) | [Word](docs/samples/distribution_network_Sahyadri_Nagar_zone_1_R0_report.docx) |
| Extended period simulation, zone 1 | [PDF](docs/samples/network_simulation_Sahyadri_Nagar_zone_1_R0_report.pdf) | [Word](docs/samples/network_simulation_Sahyadri_Nagar_zone_1_R0_report.docx) |
| Pump selection, the clear water pumps | [PDF](docs/samples/pump_selection_Sahyadri_Nagar_clear_water_pumps_R0_report.pdf) | [Word](docs/samples/pump_selection_Sahyadri_Nagar_clear_water_pumps_R0_report.docx) |
| Water treatment plant | [PDF](docs/samples/treatment_plant_Sahyadri_Nagar_treatment_plant_R0_report.pdf) | [Word](docs/samples/treatment_plant_Sahyadri_Nagar_treatment_plant_R0_report.docx) |

Estimation, from the walkthrough's made-up schedule of rates ([CSV](docs/samples/illustrative_schedule_of_rates.csv), the import's format; not an official schedule): the estimate as first saved ([PDF](docs/samples/estimate_Foundations_R0.pdf), [Excel](docs/samples/estimate_Foundations_R0.xlsx)), its [measurement book](docs/samples/measurement_book_Foundations.pdf), the [first running account bill](docs/samples/RA_bill_1_Foundations.pdf), and the [comparative statement of R0 and R1](docs/samples/comparison_Foundations_R0_R1.pdf).

## Install

The desktop app runs the whole platform on one computer, offline. Download the latest installer from the repository's [Releases page](https://github.com/penpaper0878/offline-toolkit/releases):

* **Windows 10 or 11:** `CivilLabPro-OS-<version>-win-x64.exe`. It is not code-signed: at SmartScreen's warning choose More info, then Run anyway.
* **Linux:** `CivilLabPro-OS-<version>-linux-x86_64.AppImage`. Make it executable (`chmod +x`) and run it.

Each release's notes say how to start, back up and upgrade; see also [desktop/README.md](desktop/README.md).

**An office server** for several people runs the application and PostgreSQL in containers: copy `deploy/.env.example` to `deploy/.env` and set its two secrets, then `docker compose -f deploy/docker-compose.yml --env-file deploy/.env up -d --build` (port 8000, with a TLS proxy in front). [docs/OPERATIONS.md](docs/OPERATIONS.md) says how to back it up, restore it and read its logs.

## Run it

Needs Python 3.11 or later and Node 22.

```bash
# API
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload            # http://127.0.0.1:8000/api/docs

# web client (second terminal)
cd frontend
npm ci
npm run dev                              # http://127.0.0.1:5173
```

Create an organisation on the sign-in screen, add a project, then choose **New RCC beam**, **New RCC continuous beam**, **New RCC column**, **New RCC circular column**, **New RCC slab**, **New RCC slab panels**, **New RCC isolated footing**, **New RCC combined footing**, **New RCC trapezoidal footing**, **New RCC strap footing**, **New RCC pile cap**, **New RCC pile cap for columns in a line**, **New RCC retaining wall**, **New RCC staircase**, **New RCC dog-legged stair**, **New RCC quarter-turn or open-well stair**, **New RCC stair spanning across**, **New RCC rectangular water tank** or **New RCC circular water tank**. **Water engineering** in the sidebar lists the water supply designs, from **New population forecast** to **New extended period simulation**. **Project settings** on the project page edits its details or deletes it. A saved design's **Revisions** tab lists its revisions, reissues any of them and compares them with the screen or with each other. **Print** (Ctrl P) prints the calculation on screen from the browser, a trial marked as such. **Quantity estimation** (Alt 4) imports a schedule of rates and prices estimates; **Standards library** (Alt 5) loads the built-in register.

**Desktop:** `desktop/` holds the Electron app (Windows and Linux installers, the data in a SQLite file in the user's folder); see [desktop/README.md](desktop/README.md). SQLite is the default database and needs nothing installed. For PostgreSQL set `CLP_DATABASE_URL` (see `backend/.env.example`). To run the API and the built client as one process: `npm run build` in `frontend`, then start the API with `CLP_STATIC_DIR=../frontend/dist`. Containers: see `deploy/docker-compose.yml`.

## Check it

```bash
cd backend  && ruff check app tests alembic && pytest     # pytest runs every hand check in tests/handcheck/ too
for f in tests/handcheck/check_*.py; do python "$f"; done   # the same hand checks, with their reports
cd frontend && npm run typecheck && npm run lint && npm test && npm run build   # once: npm run lint:install
node e2e/walkthrough.js <folder for screenshots>      # both servers running; CI runs it too (npm ci in e2e/ for its Playwright)
```

## Documents

| Document | Read it for |
|---|---|
| [docs/PROJECT_MEMORY.md](docs/PROJECT_MEMORY.md) | current status, next steps, decisions, conventions. Start here. |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | the whole system: layers, modules, runtime, security, client |
| [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) | tables built and tables planned |
| [docs/ROADMAP.md](docs/ROADMAP.md) | phases and what closes each |
| [docs/BACKLOG.md](docs/BACKLOG.md) | work items in order, and the definition of done |
| [docs/CODE_REGISTER.md](docs/CODE_REGISTER.md) | codes used, clauses taken, interpretations, items to cross-check |
| [docs/modules/01-platform-core-and-beam.md](docs/modules/01-platform-core-and-beam.md) | 0.1.0: platform core and beam: endpoints, engineering logic, validation, tests, deployment |
| [docs/modules/02-rcc-column.md](docs/modules/02-rcc-column.md) | 0.2.0: column: engineering logic, validation, tests |
| [docs/modules/03-slab-and-footing.md](docs/modules/03-slab-and-footing.md) | 0.3.0: slab and isolated footing: engineering logic, validation, tests |
| [docs/modules/04-beam-extensions.md](docs/modules/04-beam-extensions.md) | 0.4.0: T and L beams, continuous beams, curtailment and stirrup zones, anchorage at supports |
| [docs/modules/05-anchorage-spans-desktop.md](docs/modules/05-anchorage-spans-desktop.md) | 0.5.0: U-hooks, anchorage in the continuous beam's bar selection, continuous beams of any spans and point loads by elastic analysis, the desktop shell |
| [docs/modules/06-faces-cantilevers-backup-combined-footing.md](docs/modules/06-faces-cantilevers-backup-combined-footing.md) | 0.6.0: face moments and cantilever ends of continuous beams, backup and restore, the combined footing |
| [docs/modules/07-footing-moments-strap-spans.md](docs/modules/07-footing-moments-strap-spans.md) | 0.7.0: column moments on combined footings, strap footings, supports of their own widths |
| [docs/modules/08-estimation.md](docs/modules/08-estimation.md) | 0.8.0: quantity estimation: schedules of rates, rate analysis, estimates, measurement book, bills, footing earthwork, revision history with a reason against each change (EST-001 to EST-012) |
| [docs/modules/09-standards-library.md](docs/modules/09-standards-library.md) | 0.8.0: standards library: register, clause index, the designs citing a clause, notes and bookmarks (STD-001 to STD-003); 0.9.0: Ctrl K search, amendments imported and exported, reminders of status checks (STD-004, STD-006, STD-007) |
| [docs/modules/10-continuous-beam-sections.md](docs/modules/10-continuous-beam-sections.md) | 0.9.0: spans of a continuous beam with sections of their own (STR-048) |
| [docs/modules/11-continuous-beam-one-pipeline.md](docs/modules/11-continuous-beam-one-pipeline.md) | 0.9.0: the coefficient method on the per-span pipeline, continuous beam 2.0.0 (STR-043) |
| [docs/modules/12-combined-footing-moments-across.md](docs/modules/12-combined-footing-moments-across.md) | 0.9.0: moments across a combined footing, horizontal shears, sliding and overturning (STR-046) |
| [docs/modules/13-trapezoidal-footing.md](docs/modules/13-trapezoidal-footing.md) | 0.9.0: the trapezoidal combined footing (STR-047) |
| [docs/modules/14-project-settings.md](docs/modules/14-project-settings.md) | 0.9.0: the project settings page (UI-010) |
| [docs/modules/15-design-revision-history.md](docs/modules/15-design-revision-history.md) | 0.9.0: the revision history in the design workspace (UI-011) |
| [docs/modules/16-print-view.md](docs/modules/16-print-view.md) | 0.9.0: printing a calculation from the browser (UI-012) |
| [docs/modules/17-lint.md](docs/modules/17-lint.md) | 0.9.0: ESLint with the React hooks rules (UI-013) |
| [docs/modules/18-walkthrough-in-ci.md](docs/modules/18-walkthrough-in-ci.md) | 0.9.0: the browser walkthrough in CI (UI-014) |
| [docs/modules/19-word-report.md](docs/modules/19-word-report.md) | 0.9.0: the calculation report in Word (PLAT-016) |
| [docs/modules/20-letterhead.md](docs/modules/20-letterhead.md) | 0.9.0: the organisation's letterhead on reports (PLAT-017) |
| [docs/modules/21-request-logging-metrics.md](docs/modules/21-request-logging-metrics.md) | 0.9.0: request logging, metrics and error references (PLAT-019) |
| [docs/modules/22-project-access.md](docs/modules/22-project-access.md) | 0.9.0: projects restricted to their members (IDN-010) |
| [docs/modules/23-session-cookie.md](docs/modules/23-session-cookie.md) | 0.9.0: the refresh token in an httpOnly cookie (IDN-012) |
| [docs/modules/24-invitations.md](docs/modules/24-invitations.md) | 0.9.0: invitations and password resets by link (IDN-014) |
| [docs/modules/25-punching-with-moments.md](docs/modules/25-punching-with-moments.md) | 0.10.0: punching with the moment carried by eccentric shear on the perimeter: isolated footing 1.3.0, combined footing 1.4.0, trapezoidal footing 1.1.0 (STR-049) |
| [docs/modules/26-revision-comparison.md](docs/modules/26-revision-comparison.md) | 0.11.0: two revisions of a design side by side, in the panel and as a PDF (STR-027) |
| [docs/modules/27-sign-in-limits.md](docs/modules/27-sign-in-limits.md) | 0.11.0: limits per address on failed sign-ins, reset requests and registrations (IDN-016) |
| [docs/modules/28-footing-pressure-under-moments.md](docs/modules/28-footing-pressure-under-moments.md) | 0.11.0: the isolated footing's bending and shear from the linear pressure under moments, footing 1.4.0 (STR-035) |
| [docs/modules/29-design-groups.md](docs/modules/29-design-groups.md) | 0.11.0: one design for several members, the schedule and quantities for all of them (STR-028) |
| [docs/modules/30-project-files.md](docs/modules/30-project-files.md) | 0.11.0: a project's files in a folder or an S3-compatible bucket, in the archive and the backup (PLAT-012) |
| [docs/modules/31-circular-columns.md](docs/modules/31-circular-columns.md) | 0.11.0: circular columns with a helix or circular ties (STR-029) |
| [docs/modules/32-sloped-stepped-footings.md](docs/modules/32-sloped-stepped-footings.md) | 0.11.0: sloped and stepped isolated footings, every section checked (STR-034) |
| [docs/modules/33-slab-panels.md](docs/modules/33-slab-panels.md) | 0.11.0: a floor of slab panels, the support moments of adjacent panels made equal (STR-033) |
| [docs/modules/34-pile-cap.md](docs/modules/34-pile-cap.md) | 0.12.0: a pile cap on 2 to 16 piles, by bending and the truss (STR-021); top and side-face bars (STR-051); three piles in a triangle (STR-050) |
| [docs/modules/35-retaining-wall.md](docs/modules/35-retaining-wall.md) | 0.12.0: a cantilever retaining wall (STR-023); since, the passive pressure in front and a shear key (STR-053), a water table behind the wall (STR-054), the earthquake (STR-061), layered or cohesive soils (STR-062), a thinner, wider base where it costs less (STR-060), the counterfort wall (STR-052), the earthquake with a water table (STR-063), layers and cohesion under a slope with layers in the earthquake (STR-064), the counterfort wall in the earthquake (STR-066), and a cohesive soil in the earthquake (STR-067) |
| [docs/modules/36-staircase.md](docs/modules/36-staircase.md) | 0.12.0: one flight of a waist-slab staircase (STR-022) |
| [docs/modules/37-dog-legged-stair.md](docs/modules/37-dog-legged-stair.md) | 0.13.0: a whole dog-legged stair, both flights and the mid landing (STR-057) |
| [docs/modules/38-open-well-stair.md](docs/modules/38-open-well-stair.md) | 0.13.0: quarter-turn and open-well stairs, two, three or four flights turning at quarter landings (STR-058, STR-059) |
| [docs/modules/39-stair-across.md](docs/modules/39-stair-across.md) | 0.13.0: a stair whose steps span across, between walls or stringer beams, or cantilevered (STR-055) |
| [docs/modules/40-two-factor.md](docs/modules/40-two-factor.md) | 0.13.0: two-factor sign-in with an authenticator app, recovery codes, and Your account (IDN-015); the organisation's rule that everyone signs in with two factors (IDN-018) |
| [docs/modules/41-beam-serviceability.md](docs/modules/41-beam-serviceability.md) | 0.13.0: the beam's deflection (Annex C) and crack width (Annex F) by calculation (STR-018) |
| [docs/modules/42-continuous-beam-serviceability.md](docs/modules/42-continuous-beam-serviceability.md) | 0.13.0: the continuous beam's deflection (Annex C-2, Table 25) and crack width (Annex F) by calculation (STR-068) |
| [docs/modules/43-slab-serviceability.md](docs/modules/43-slab-serviceability.md) | 0.13.0: the slab's deflection (Annex C, on a metre strip) and crack width (Annex F) by calculation (STR-069) |
| [docs/modules/44-slab-panels-serviceability.md](docs/modules/44-slab-panels-serviceability.md) | 0.13.0: the slab panels' deflection (each panel's middle strip on its moments after Cl. 24.4.1) and crack widths by calculation (STR-070) |
| [docs/modules/45-combined-pile-cap.md](docs/modules/45-combined-pile-cap.md) | 0.13.0: a pile cap for two columns: the group on the resultant, a beam along and bands across, shear and punching with two columns (STR-065) |
| [docs/modules/46-document-control.md](docs/modules/46-document-control.md) | 0.13.0: the document register and transmittals: numbers, revisions and their files, what went out to whom and its receipt (PLAT-013) |
| [docs/modules/47-custom-roles.md](docs/modules/47-custom-roles.md) | 0.13.0: an organisation's own roles: named sets of the permissions, what each needs, and no one giving what they do not hold (IDN-011) |
| [docs/modules/48-single-sign-on.md](docs/modules/48-single-sign-on.md) | 0.13.0: single sign-on with an organisation's OpenID Connect provider: setting it up, the flow, the token's checks, how accounts are found or made (IDN-013) |
| [docs/modules/49-population-forecast.md](docs/modules/49-population-forecast.md) | 0.13.0: the population forecast to the CPHEEO manual, and the design registry serving every discipline (WAT-001, D93) |
| [docs/modules/50-water-demand.md](docs/modules/50-water-demand.md) | 0.13.0: the water demand to the CPHEEO manual, and tables filled from another design saved in the project (WAT-002, D94) |
| [docs/modules/51-transmission-main.md](docs/modules/51-transmission-main.md) | 0.13.0: the transmission main, pumped or by gravity: the economical diameter, the gradient and the surge (WAT-010) |
| [docs/modules/52-service-reservoir.md](docs/modules/52-service-reservoir.md) | 0.13.0: the service reservoir and sump: the mass curve, the reserves, the compartments and the levels (WAT-020) |
| [docs/modules/53-intake-well.md](docs/modules/53-intake-well.md) | 0.13.0: the intake well: the ports and screens, the well's diameter and the levels (WAT-021) |
| [docs/modules/54-distribution-network.md](docs/modules/54-distribution-network.md) | 0.13.0: the distribution network: the gradient method, the residual heads, velocities and sizes, the route to the critical junction, and the sheet's tables of results (WAT-030, D95) |
| [docs/modules/55-epanet-files.md](docs/modules/55-epanet-files.md) | 0.13.0: EPANET files read and written: the draws at the period of greatest demand, tanks, what is refused and left out, the registry's file formats, networks of up to 3,000 junctions (WAT-040, D96) |
| [docs/modules/56-pump-selection.md](docs/modules/56-pump-selection.md) | 0.13.0: pump selection: the system's curve, pumps in parallel or series, the preferred region, NPSH, the motor and the energy, and a form's fields taken from saved designs (WAT-050, D97) |
| [docs/modules/57-rectangular-tank.md](docs/modules/57-rectangular-tank.md) | 0.13.0: the rectangular water tank to IS 3370: the walls as plates, flexure with direct tension, crack widths, the floor and flotation, its plan taken only from a rectangular reservoir on the ground (STR-024, D98) |
| [docs/modules/58-circular-tank.md](docs/modules/58-circular-tank.md) | 0.13.0: the circular water tank to IS 3370: the wall as a cylindrical shell solved exactly, the hoops in bands, a dome and its ring beam, the floor's thrust, a reservoir's compartments as the members of one design (STR-073, D99) |
| [docs/modules/59-treatment-plant.md](docs/modules/59-treatment-plant.md) | 0.13.0: the water treatment plant: a cascade aerator, the alum, flash mixers, clariflocculators, rapid gravity filters, the backwash and chlorination for one design flow, the capacity and the extension, one element for the whole plant (WAT-060, D100) |
| [docs/modules/60-network-simulation.md](docs/modules/60-network-simulation.md) | 0.13.0: the extended period simulation: tanks, pumps, valves and controls through the day by EPANET's method, the checks at every time, the energy, its own EPANET file format (WAT-041, D101) |
| [docs/modules/61-sewerage-scope.md](docs/modules/61-sewerage-scope.md) | phase 4, sewerage engineering: its scope, the items in their order, the code set, how the elements pass a scheme's figures on |
| [docs/modules/62-sewer-network.md](docs/modules/62-sewer-network.md) | the sewer network: flows, bores and slopes part full, self-cleansing and flushing, levels, drops, manholes and the main sewer's section (SEW-001, D103) |
| [docs/modules/63-sewer-manholes.md](docs/modules/63-sewer-manholes.md) | the manhole schedule: chambers by depth and benching, steps and shafts, drop connections, trenches by stages of depth, and a design's own quantity lines priced in an estimate (SEW-002, D104) |
| [docs/modules/64-sewage-pumping-station.md](docs/modules/64-sewage-pumping-station.md) | the sewage pumping station: the pumps for 15 years and the wet well for 30, the levels, the operating points on the rising main, the wet well by the lead pump's cycle, the detention, the surge and the energy (SEW-020) |
| [docs/modules/65-sewage-treatment-plant.md](docs/modules/65-sewage-treatment-plant.md) | the sewage treatment plant: screens, grit channels and proportional weirs, primary settling, the aeration tanks by the sludge age, the return and waste sludge, the oxygen and air, the secondary tanks, the effluent against the notified standards, the capacity (SEW-010) |
| [docs/OPERATIONS.md](docs/OPERATIONS.md) | Backup, restore and moving projects between installations; logs, metrics, mail, sign-in limits, two-factor sign-in and single sign-on |

## A note on engineering use

The engines implement the clauses listed in the code register and are checked by independent hand calculations, but they are design aids. The register lists the table values that were not compared with a printed, fully amended copy of the code. Results must be reviewed by a qualified engineer before they are built from.

Report fonts: DejaVu Sans, bundled under its own licence (`backend/app/assets/fonts/LICENSE-DejaVu.txt`).
