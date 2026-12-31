"""EPANET 2.2's own results for the import and export tests (WAT-040), written beside this script: not run by the tests.

The fixtures are EPANET's answers, worked by the EPANET 2.2 toolkit that the wntr package bundles (pip install wntr). To write them
again, from civillabpro/backend:

    PYTHONPATH=. python tests/fixtures/epanet/generate.py

* grid.inp: a looped network of 144 junctions and 266 pipes fed by two reservoirs, with draws by population and entered, an inflow,
  pipes of their own C and bores not whole millimetres, as the INP writer writes it; grid.json: EPANET's heads (m) and flows (L/s).
* us_patterns.inp: written by hand in US units, with patterns, a tank, demands by category, closed pipes and what the import leaves
  out; us_patterns.json: EPANET's demands (L/s) at each time of its 48-hour simulation (its emitter taken out, whose flow EPANET
  counts in the junction's demand), and its heads and flows for the network as the import takes it, written by the INP writer.
"""

from __future__ import annotations

import json
import os
import pathlib
import random
import tempfile

from wntr.epanet.toolkit import ENepanet  # type: ignore[import-not-found]

from app.modules.water.domain import distribution as dn
from app.modules.water.domain import epanet as ep

HERE = pathlib.Path(__file__).resolve().parent
EN_DEMAND, EN_HEAD, EN_FLOW = 9, 10, 8
EN_NODECOUNT, EN_JUNCTION = 0, 0


def _open(text: str) -> tuple[ENepanet, str]:
    d = tempfile.mkdtemp()
    path = os.path.join(d, "n.inp")
    pathlib.Path(path).write_text(text)
    en = ENepanet()
    en.ENopen(path, os.path.join(d, "n.rpt"), os.path.join(d, "n.bin"))
    return en, d


def steady(text: str, links: list[str]) -> dict[str, dict[str, float]]:
    """EPANET's heads and flows for a file of one period."""
    en, _ = _open(text)
    en.ENsolveH()
    heads = {en.ENgetnodeid(i): round(en.ENgetnodevalue(i, EN_HEAD), 5) for i in range(1, en.ENgetcount(EN_NODECOUNT) + 1)}
    flows = {k: round(en.ENgetlinkvalue(en.ENgetlinkindex(k), EN_FLOW), 6) for k in links}
    en.ENclose()
    return {"heads": heads, "flows": flows}


def demands(text: str, to_lps: float) -> list[dict[str, object]]:
    """EPANET's demand at each junction at each time of its simulation, L/s."""
    en, _ = _open(text)
    en.ENopenH()
    en.ENinitH(0)
    out = []
    junctions = [i for i in range(1, en.ENgetcount(EN_NODECOUNT) + 1) if en.ENgetnodetype(i) == EN_JUNCTION]
    while True:
        t = en.ENrunH()
        out.append({"time": t, "demands": {en.ENgetnodeid(i): round(en.ENgetnodevalue(i, EN_DEMAND) * to_lps, 6) for i in junctions}})
        if en.ENnextH() <= 0:
            break
    en.ENcloseH()
    en.ENclose()
    return out


def grid() -> dn.NetworkInput:
    """A 12 by 12 grid of junctions, 200 m apart, fed from two corners: sizes falling away from the reservoirs, some pipes of their
    own C or with a bore not a whole millimetre, a few draws entered and one inflow."""
    rnd = random.Random(40)
    n = 12
    junctions, pipes = [], []
    for i in range(n):
        for j in range(n):
            draw = None
            if (i, j) in ((3, 8), (9, 2)):
                draw = round(rnd.uniform(2.0, 6.0), 3)
            elif (i, j) == (6, 6):
                draw = -4.0  # a well pumping in
            junctions.append(dn.JunctionRow(node=f"J{i:02d}-{j:02d}", ground_m=round(rnd.uniform(560.0, 590.0), 2),
                                            population=rnd.randrange(200, 1500), draw_lps=draw))
    sizes = (400, 300, 250, 200, 150, 150, 100)

    def size(i: int, j: int) -> int:
        return sizes[min(len(sizes) - 1, min(i + j, (n - 1 - i) + (n - 1 - j)) // 3)]

    k = 0
    for i in range(n):
        for j in range(n):
            for di, dj in ((0, 1), (1, 0)):
                a, b = i + di, j + dj
                if a >= n or b >= n:
                    continue
                k += 1
                d = size(i, j)
                pipes.append(dn.PipeRow(pipe_id=f"P{k}", from_node=f"J{i:02d}-{j:02d}", to_node=f"J{a:02d}-{b:02d}",
                                        length_m=round(rnd.uniform(150.0, 250.0), 1), nominal_mm=d,
                                        internal_mm=round(d * 0.94, 1) if k % 7 == 0 else None,
                                        c=rnd.choice((100.0, 110.0, 120.0)) if k % 5 == 0 else None))
    pipes.append(dn.PipeRow(pipe_id="R-A", from_node="RA", to_node="J00-00", length_m=900.0, nominal_mm=500))
    pipes.append(dn.PipeRow(pipe_id="R-B", from_node="RB", to_node=f"J{n - 1:02d}-{n - 1:02d}", length_m=1200.0, nominal_mm=450))
    return dn.NetworkInput(
        mark="Grid", town_population=150_000, rate_lpcd=135, sources=[dn.SourceRow(node="RA", level_m=620.0),
                                                                     dn.SourceRow(node="RB", level_m=615.0)],
        junctions=junctions, pipes=pipes, coordinates=[dn.CoordRow(node="RA", x=-300.0, y=0.0)])


def main() -> None:
    inp = grid()
    text = ep.write_inp(inp, "Grid of 144 junctions fed from two corners")
    (HERE / "grid.inp").write_text(text)
    (HERE / "grid.json").write_text(json.dumps(steady(text, dn.pipe_labels(inp.pipes)), indent=1, sort_keys=True) + "\n")

    us = (HERE / "us_patterns.inp").read_text()
    without_emitter = us.replace(" J-9             \t0.5\n", "")
    assert without_emitter != us
    imported = ep.read_inp(us, "us_patterns.inp")
    net = dn.NetworkInput.model_validate({**dn.NetworkInput().model_dump(mode="json"), **imported["values"]})
    out = {"demands": demands(without_emitter, ep.FLOW_UNITS["GPM"]),
           "export": steady(ep.write_inp(net), dn.pipe_labels(net.pipes))}
    (HERE / "us_patterns.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print("grid:", len(inp.junctions), "junctions,", len(inp.pipes), "pipes; us_patterns:", len(out["demands"]), "times")


if __name__ == "__main__":
    main()
