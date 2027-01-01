# Module note: distribution network (WAT-030)

Built 30 December 2026; engine 1.1.0 on 31 December 2026 (WAT-040, note 55: text IDs, draws entered and a C for any pipe, up to 20 reservoirs, 3,000 junctions and 4,000 pipes, read from an EPANET file and written as one); both released in 0.13.0 on 1 January 2027. The sixth element of water engineering (phase 3), the **Distribution network** (`distribution_network`, engine 1.0.0). It is the network of pipes that carries the water from the service reservoirs to the junctions of a zone, looped or branched. It works out:
* the draw at each junction at the peak of the design year, its population's share of the network's peak flow;
* the heads at the junctions and the flows in the pipes, by the gradient method (Todini and Pilati), each pipe's loss by Hazen-Williams;
* the residual head at every junction, checked against the least for the storeys served;
* the velocity in every pipe, and the least bore against the least size for the town;
* the hydraulic gradient and the energy line along the route the most water takes from a reservoir to the critical junction.

It follows the CPHEEO Manual on Water Supply and Treatment (third edition, 1999), cited "as commonly published" (D53):
* the design period from Table 2.1, the line for the distribution system;
* the peak factor, the residual heads and the least sizes, cited to the manual as a whole, since their clause numbers are not confirmed.

Interpretations 276 to 280 and the items to cross-check are in the code register.

**It is an element of the design registry (D93), and the network is held as the design's inputs (D95).** The reservoirs, the junctions and the pipes are three tables of the property grid: at most 4 reservoirs, 100 junctions and 150 pipes. The network is solved in the request, as every other calculation is: the largest takes about 10 ms. The job queue (PLAT-014) and the progress channel (PLAT-015) wait, per D11, for the first work that takes seconds, the EPANET import of larger networks (WAT-040). It is a calculation, not a member:
* it is saved, revised, approved, reported, compared and archived as any design is;
* it has no bar schedule, take-off or drawing.

| Item | State |
|---|---|
| WAT-030 distribution network | done |
| The calculation sheet's table of results | new: a sheet item of kind `table`, written by the trace and read by the PDF and Word reports and the screen |
| A large network's input data in the PDF report | fixed: a table of more than twelve rows splits across pages, the rows that follow carrying no title |
| The Word report of a large network | fixed: the rows of a table are written as they are walked (27 s to 1.9 s for 150 pipes) |

## What it does

* **Inputs.**
  * **Scheme**:
    * the network's name;
    * the first year of the scheme and the design year (default 2028 and 2058);
    * the town's population in the design year, for the least size (default 1,87,926, the population forecast's figure for 2058).
  * **Demand**: the demand per head, the losses included (default 161.9 lpcd, the water demand's figure for 2058), and the peak factor, blank for the network's population.
  * **Limits**: the storeys served (default 2) or a residual head entered, and the most velocity (default 3.0 m/s).
  * **Network**:
    * the pipes' material (default ductile iron, cement mortar lined), or a Hazen-Williams C entered for every pipe;
    * the reservoirs, one to four: the node each feeds and its lowest water level (default node 1 at 605.5 m, the master balancing reservoir's, WAT-020);
    * the junctions, one to a hundred: each node's ground level and the population it serves (ten by default, illustrative);
    * the pipes, one to a hundred and fifty: the two nodes each joins, its length, its nominal diameter and its internal diameter, blank for the nominal (fourteen by default).
  * **Refused**, with a message that names the fault:
    * a design year not after the first year;
    * a node numbered twice;
    * a pipe from a node to itself, or to a node that is neither a reservoir nor a junction;
    * nodes no pipe joins to a reservoir;
    * a network with no population.
* **Scheme.**
  * The years, the component of Table 2.1 (the distribution system), and the design period checked against its 30 years (interpretation 276).
  * The reservoirs, junctions and pipes, and the loops, n_l = n_p - n_n + 1: none in a branched network.
* **Demand.** The population served, the demand per head, and the peak factor for the population. Then the average flow, Q_a = P r / 86 400, and the peak flow, the network's draw, Q_p = k Q_a.
* **Solution** (interpretation 277).
  * The material and C.
  * The heads and flows by the gradient method, each reservoir at its lowest water level: the iterations, and the greatest error of continuity and of energy left.
  * What each reservoir supplies, or takes in.
  * The loss of the fastest pipe worked in full by Hazen-Williams.
* **Junctions** (interpretation 278).
  * A table of every junction at the peak: its ground, population, draw, head and residual head.
  * The least residual head for the storeys, and the check of the least residual head, at the critical junction.
  * The greatest residual head at the peak, and the greatest head with nothing drawn.
* **Pipes** (interpretation 279).
  * A table of every pipe at the peak, from the node the water leaves to the node it reaches: its nominal and internal diameters, length, flow, velocity, loss and loss a kilometre.
  * The check of the greatest velocity, in the fastest pipe.
  * The least size for the town, and the check of the least bore.
* **Gradient to the critical junction** (interpretation 280). A table of the route the most water takes, from the reservoir to the critical junction: each node's distance, ground, hydraulic gradient, energy line and residual head. Then the head lost on the way.
* **Notes.**
  * the illustrative ground levels and populations of the worked example;
  * every junction short of the residual head, and, where the gradient falls below the ground, that the network cannot deliver the peak there;
  * every pipe faster than the limit, and every pipe smaller than the least size;
  * a branched network, cut off beyond a break.
* **Key results.** The peak flow, the least residual head (naming its junction), the greatest residual head, the greatest velocity (naming its pipe), and the head lost to the critical junction.
* **Chart.** "Gradient to the critical junction, <network>": the distance from the reservoir along the route against the level. It draws the ground, the hydraulic gradient, and the least head needed (the ground plus the least residual head, dashed). The note names the route's nodes. The energy line runs a few centimetres above the gradient, too close to draw apart, so the table gives it.
* **Outputs.** The calculation sheet with its three tables, the checks, the chart, the PDF and Word reports. No bar schedule, take-off or drawing: asking for them answers 409, for example "A distribution network has no bar schedule: it is a calculation, not a member."

## Worked example (the defaults)

Zone 1 of Sahyadri Nagar is fed from the master balancing reservoir at its lowest water level, 605.5 m (WAT-020). A main of DN 300, 1.5 km long, brings the water into four loops of ductile iron pipes (C 140) of DN 150 to 250. The ten junctions serve 10,000 persons in 2058, 30 years after 2028; their ground levels and populations are illustrative.

* **Demand:** at 161.9 lpcd the average flow is 18.74 L/s. The peak factor for 10,000 persons is 3.0, so the network draws **56.22 L/s** at the peak. Junction 6, of 1,400 persons, draws 7.87 L/s.
* **Solution:** the gradient method settles in 4 iterations, with no error of continuity or energy left to six decimals. The reservoir supplies the 56.22 L/s.
* **Heads:**
  * junction 2, at the end of the main, stands at 602.61 m, 13.61 m above its ground;
  * junction 10, the lowest, has the greatest residual head, **21.07 m**;
  * junction 11, the far end on higher ground (588.5 m), has the least, **12.38 m**, against 12 m for two storeys: OK.

  With nothing drawn the head would be 25.5 m over the lowest junction.
* **Pipes:**
  * the main carries the 56.22 L/s at **0.80 m/s**, the fastest, and loses 2.895 m (1.93 m a kilometre);
  * the two pipes leaving junction 2 carry 26.56 and 26.29 L/s;
  * the slowest, pipe 14 to junction 11, carries 3.37 L/s at 0.19 m/s.

  The least bore is 150 mm, the least for a town of 1,87,926: OK.
* **Route:** the most water reaches junction 11 from the reservoir through junctions 2, 3, 4, 7 and 10, by pipes 1, 2, 3, 6, 11 and 14, 3.68 km in all. **4.62 m** of head is lost on the way. The energy line runs at most 0.032 m above the gradient, in the main.

OK, 4 of 4 checks.

Changes to the example:
* Three storeys need 17 m, and junctions 2, 3, 4, 5, 6 and 11 fall short: Not OK.
* A DN 100 last pipe is smaller than the least size, and junction 11 then has only 11.24 m: two checks fail.
* A C of 100 for an old network leaves junctions 2, 3 and 11 short.
* Removing the four cross pipes leaves a branched network: junction 11 then has 9.71 m, and a note says the network is branched.

## How it extends the platform

* **A network kernel, `app/engineering/network.py`.** It is pure Python, so the purity test covers it.
  * The gradient method of Todini and Pilati, for any links with a loss law, any number of sources at fixed heads, and the nodes' demands.
  * The equations are solved by Cholesky's factorisation within their envelope, the nodes in the reverse Cuthill-McKee order.
  * The heads are worked from the highest source's level. The iterations stop on the energy left in every link, below 10^-9 m.
  * The Hazen-Williams law, its gradient bounded at rest as EPANET bounds it.
  * The reach of the sources, so a part of a network that no reservoir reaches is refused by name.
  * The route the most water takes to a node.

  The kernel's first version stopped on the change of the flows, with the heads worked from the levels themselves. A sweep of random networks stalled at the round-off in one of six:
  * networks high above the datum (8,000 m);
  * networks with a short, wide pipe at rest.

  Working the heads from the top level and stopping on the energy left cured all 1,500 tried, in 7 iterations as a rule and never more than 14.
* **The calculation sheet's table of results.** A sheet item of kind `table` carries a title, a reference, columns (each with a title, a unit and its decimals) and rows. It is read in four places:
  * the trace writes it (`CalcSheet.table`, which refuses a row of the wrong length);
  * the PDF report draws it at the page's width, keeping its title with it;
  * the Word report writes it as a table;
  * the screen shows it, scrolling across when it is wider than the panel.

  Node and pipe numbers go in as words, so node 1000 does not read "1,000". The clause index reads its reference like any other.
* **Large inputs in the reports.**
  * In the PDF, a group of the input data longer than twelve lines splits across pages, the rows that follow carrying no title. Shorter groups are still kept together.
  * The Word report walks a table's rows rather than looking each cell up, which took 27 s for 150 pipes.
* **The water screen.** "Distribution network" joins the list ("New distribution network"). The next calculations start at the EPANET import.
* **D95.** The network is the design's inputs, at most 4 reservoirs, 100 junctions and 150 pipes. It is solved in the request (the largest in about 10 ms), with no job queue yet (D11).

## Limits

* One steady state: the peak of the design year, the reservoirs at their lowest water levels. Not modelled:
  * an extended period over the day;
  * pumps, valves and tanks filling and emptying (an extended period simulation, WAT-041; the pumps on a main are the pump selection, WAT-050);
  * the fire flow at a hydrant.
* One material and C for every pipe. Minor losses and velocity heads are neglected in the solution (interpretation 277).
* The demand is by population, at one rate per head for the whole network. A bulk draw is entered as an equivalent population (interpretation 276).
* At most 4 reservoirs, 100 junctions and 150 pipes. Larger networks, and EPANET files, are for WAT-040.
* No least velocity is checked, and no upper limit on the residual head (interpretations 278, 279).
* The values commonly taken are inputs. The manual is cited as a whole, its clause numbers not confirmed: the code register lists them to cross-check.

## Tests

* Hand check `tests/handcheck/check_distribution.py`: nineteen networks (6,962 values), by independent routes:
  * each junction's draw as its population's share times the rate per head and the peak factor, the factor from its own bands;
  * the flows by Hardy Cross's corrections round the loops:
    * a spanning forest grown from the reservoirs, the tree's pipes carrying the demand beyond them;
    * a loop for each pipe off the tree, a pseudo-loop where that pipe joins two reservoirs' trees, corrected in turn until nothing is left;
    * each pipe's loss by Hazen-Williams in its flow form, h = K L Q^1.852 / (C^1.852 D^4.87);
  * the heads walked down the forest from the reservoirs;
  * continuity at every junction, and the sum round every loop, of the engine's own flows;
  * the residual heads, the critical junction, the fastest pipe, the least bore, the least size and the residual head for the storeys from its own tables;
  * the route walked back from the critical junction, its distances, gradient and energy line, the chart's points, and the distance axis's ticks (from nought past the route's end, the least round step giving at most eight intervals);
  * the three tables row by row, the checks, the status, the key results and the notes.

  The cases cover:
  * the worked example;
  * a second reservoir at the far end, and a lower reservoir filled through the network;
  * a branched network, and a main laid twice;
  * three storeys short of head, a lower velocity limit, and a DN 100 pipe in a large town and in a small one;
  * a peak factor and a residual head entered, plastic pipes with their internal diameters, and an old network's C;
  * pipes entered against the flow, and junctions numbered out of order;
  * a design year too soon;
  * the far junction's gradient just below its ground;
  * large populations (peak factors 2.5 and 2.0);
  * a junction at rest on high ground.

  Twenty faults were planted in the engine and the kernel. Nineteen were caught by a value:
  * the peak factor by the town, a draw off by a person, a residual head a centimetre low;
  * the velocity on the nominal diameter, an entered C ignored;
  * the route by the least inflow, the velocity head doubled, the route's distances short;
  * the least size's town band, a pipe's direction reversed, a reservoir's supply signed wrong;
  * the loops miscounted;
  * a source's head misread in the matrix, the Hazen-Williams exponent rounded to 1.852;
  * the energy test loosened to a millimetre, the straight line at rest run to a litre a second;
  * the junctions short of head miscounted, the static head from the lowest reservoir, a gradient below the ground misjudged.

  The twentieth shifted every head by 0.6 µm, below the check's tolerance of about 60 µm on a 600 m head. The same fault at 0.6 mm is caught.
* `tests/unit/test_network.py` (13 tests), the kernel:
  * one pipe against Hazen-Williams, and one entered against the flow;
  * two reservoirs feeding a node, against a bisection;
  * a loop's continuity and energy;
  * nodes out of reach named;
  * a network at rest;
  * a short, wide pipe at rest off a main at 8,000 m;
  * the envelope's Cholesky against a dense elimination, and a matrix not positive definite refused;
  * the node order's bandwidth on a grid;
  * the route: backing out of a dead end at rest, round-off at rest not choosing the way, a pipe carrying water away taken only where nothing else reaches a reservoir;
  * a 545-pipe grid settling within 15 iterations;
  * the sheet's table item.
* `tests/unit/test_distribution.py` (30 tests, seventeen of them refusals):
  * the least size by the town, and the worked example;
  * the three tables, and node numbers of four figures;
  * each check failing with its note, and a gradient below the ground;
  * a design period too short, and a branched network;
  * entered values cited as inputs;
  * a second reservoir, and one filled through the network;
  * a solution that does not settle, which stops;
  * a sweep of 120 random networks (1 to 4 reservoirs, up to 40 junctions, pipes laid beside others): continuity, every pipe's loss at its flow, the route along pipes with the water, the checks and the status;
  * a network at the limits (4, 100, 150) solved within 2 s (about 10 ms here).
* `tests/api/test_water.py`:
  * the element in the registry, with its three tables' limits and the internal diameter's blank;
  * a network saved with its three tables;
  * a revision for three storeys, not OK;
  * an unjoined node and an unknown node refused by name;
  * PDF and Word, and the bar schedule answering 409 "A distribution network has no bar schedule: it is a calculation, not a member.";
  * another organisation's network not found;
  * the library's Table 2.1 page now naming the network too.
* The walkthrough, after the intake well:
  1. starts a distribution network and checks it offers no bar schedule;
  2. enters DN 100 for the last pipe (Not OK) and DN 150 again (4 of 4 checks OK);
  3. waits for the gradient chart, and checks the first pipe's row in the calculation's table;
  4. saves, and downloads the PDF (screenshot `21-distribution-network`).
