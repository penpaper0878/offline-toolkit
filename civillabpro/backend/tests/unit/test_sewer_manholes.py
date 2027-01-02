"""The manhole schedule (SEW-002): the worked example and its quantities, the defaults as the sewer network lays them and its rows
taken in (D97), the refusals, the chambers at the edges of the sizes and the benching, the steps and shafts, the trenches against
closed forms, the checks that fail, the lines an estimate takes (D104), the chart and a network at the limits. The arithmetic of
every case is in the hand check (tests/handcheck/check_sewer_manholes.py); the kernel's own tests are in test_is4111.py."""

import re
import time

import pytest
from pydantic import ValidationError

from app.modules.estimation.domain.abstract import design_lines
from app.modules.sewerage.domain import manholes as mh
from app.modules.sewerage.domain.manholes import Level, SewerManholesInput, design_sewer_manholes, fit_chamber
from app.modules.sewerage.domain.network import SewerNetworkInput, design_sewer_network


def _lines(result):
    return {ln["key"]: ln for ln in result["quantities"]["lines"]}


def _checks(result):
    return {c["id"]: c for s in result["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}


def _table(result, start):
    return next(it for s in result["sheet"]["sections"] for it in s["items"] if it["kind"] == "table" and it["title"].startswith(start))


def _two(ground=(100.0, 100.0), inverts=(98.5, 98.5), bore=200.0, **changes):
    """Two manholes and the reach between them."""
    return SewerManholesInput.model_validate({
        **SewerManholesInput().model_dump(), "manholes": [{"manhole": "A", "ground_m": ground[0]}, {"manhole": "B", "ground_m": ground[1]}],
        "reaches": [{"from_mh": "A", "to_mh": "B", "length_m": 30.0, "bore_mm": bore, "invert_up_m": inverts[0], "invert_down_m": inverts[1]}],
        **changes})


def test_the_worked_example():
    r = design_sewer_manholes(SewerManholesInput())
    assert r["status"] == "ok" and (r["checks_passed"], r["checks_total"]) == (9, 9)
    sched = {row[0]: row for row in _table(r, "Schedule of manholes")["rows"]}
    assert {m for m, row in sched.items() if row[4] == "1200 mm dia"} == {"MH8", "MH9"}  # 1.87 and 1.66 m deep
    assert all(row[4] == "900 mm dia" for m, row in sched.items() if m not in ("MH8", "MH9"))
    assert sched["MH8"][1] == "drop" and sched["MH8"][9] == pytest.approx(0.66) and sched["MH10"][1] == "junction"
    assert (sched["MH1"][5], sched["MH1"][8]) == (pytest.approx(1.0), 2)  # the benching at the 200 mm crown; steps at 0.45, 0.75 m
    q = _lines(r)
    assert list(q) == ["pipe_200", "pipe_250", "trench_0_1500", "trench_1500_3000", "trench", "bedding", "backfill", "manholes_c900",
                       "manhole_depth_c900", "manholes_c1200", "manhole_depth_c1200", "drops_200", "drop_height_200", "drop_concrete",
                       "covers", "steps"]
    # 14 reaches of 200 mm between two 900 mm chambers, 30 - 0.45 - 0.45; reaches 7 and 18 end in MH8's 1200 mm chamber
    assert q["pipe_200"]["value"] == pytest.approx(14 * 29.1 + 2 * 28.95) and q["pipe_250"]["value"] == pytest.approx(115.95)
    assert q["pipe_200"]["label"] == "RCC pipes of 200 mm bore" and q["pipe_200"]["unit"] == "m"
    # bedding 0.86 m wide under the 200 mm pipes (0.26 + 2 x 0.3), 0.92 m under the 250 mm, 150 mm thick
    assert q["bedding"]["value"] == pytest.approx(0.86 * 0.15 * 465.3 + 0.92 * 0.15 * 115.95, abs=1e-3)
    assert q["trench"]["value"] == pytest.approx(q["trench_0_1500"]["value"] + q["trench_1500_3000"]["value"], abs=1e-3)
    assert (q["trench"]["value"], q["trench_0_1500"]["value"], q["backfill"]["value"]) == (763.432, 725.627, 653.377)
    assert [q[k]["value"] for k in ("manholes_c900", "manholes_c1200", "drops_200", "covers", "steps")] == [19, 2, 1, 21, 53]
    assert q["drop_height_200"]["value"] == 0.66 and q["drop_concrete"]["value"] == pytest.approx((0.56 ** 2 - 3.14159265 * 0.26 ** 2 / 4) * 0.66, abs=1e-3)
    assert q["covers"]["label"] == "Manhole covers and frames, HD-20, 560 mm clear"
    keys = {k["label"]: k["value"] for k in r["key_results"]}
    assert keys["Manholes"] == "19 circular 900 mm dia, 2 circular 1200 mm dia" and keys["Deepest manhole, MH8"] == 1.87
    assert keys["Drop connections"] == 1 and keys["Pipes laid"] == 581.25
    flags = [f["message"] for f in r["sheet"]["flags"]]
    assert any("as commonly published" in f for f in flags) and any("walls of the pipes are illustrative" in f for f in flags)
    assert "Drop connection: reach 18 into MH8 (0.66 m)." in flags
    assert r["quantities"]["basis"] and r["bbs"] is None and r["drawing"] is None


def test_the_defaults_are_the_network_as_the_sewer_network_lays_it():
    data = design_sewer_network(SewerNetworkInput())["data"]
    d = SewerManholesInput()
    assert d.material == data["material"] == "rcc"
    assert [m.model_dump() for m in d.manholes] == data["manhole_rows"]
    assert [r.model_dump() for r in d.reaches] == data["reach_rows"]


def test_a_saved_networks_rows_fill_the_tables():
    fields = mh.IMPORT_NETWORK["fields"]
    assert fields == {"material": "material", "manholes": "manhole_rows", "reaches": "reach_rows"}
    net = SewerNetworkInput.model_validate({**SewerNetworkInput().model_dump(), "material": "plastic", "match": "inverts", "fall_mm": 30.0})
    data = design_sewer_network(net)["data"]
    inp = SewerManholesInput.model_validate({**SewerManholesInput().model_dump(), **{f: data[src] for f, src in fields.items()}})
    r = design_sewer_manholes(inp)
    assert r["status"] == "ok" and _lines(r)["pipe_200"]["label"] == "Plastic pipes of 200 mm bore"
    depths = {m["manhole"]: m["depth"] for m in data["manholes"]}
    for row in _table(r, "Manholes")["rows"]:
        assert row[3] == pytest.approx(depths[row[0]], abs=1e-3)  # the network's depths, its inverts taken to the millimetre
    schema = SewerManholesInput.model_json_schema()["properties"]["network_source"]
    assert schema["import_from"]["element_type"] == "sewer_network"


def test_refusals():
    base = SewerManholesInput().model_dump()
    with pytest.raises(ValueError, match="entered more than once"):
        design_sewer_manholes(SewerManholesInput.model_validate({**base, "manholes": base["manholes"] + [base["manholes"][0]]}))
    bad = [dict(r) for r in base["reaches"]]
    bad[0]["to_mh"] = "MH77"
    with pytest.raises(ValueError, match="MH77, which is not a manhole entered"):
        design_sewer_manholes(SewerManholesInput.model_validate({**base, "reaches": bad}))
    twice = [dict(r) for r in base["reaches"]] + [{**base["reaches"][0], "to_mh": "MH3"}]
    with pytest.raises(ValueError, match="Two reaches leave manhole MH1"):
        design_sewer_manholes(SewerManholesInput.model_validate({**base, "reaches": twice}))
    walls = [w for w in base["walls"] if w["bore_mm"] != 250.0]
    with pytest.raises(ValueError, match="Enter the wall of the 250 mm pipes"):
        design_sewer_manholes(SewerManholesInput.model_validate({**base, "walls": walls}))
    with pytest.raises(ValidationError, match="entered more than once"):
        SewerManholesInput.model_validate({**base, "walls": base["walls"] + [base["walls"][0]]})
    short = [dict(r) for r in base["reaches"]]
    short[0]["length_m"] = 0.9  # MH1 to MH2, two 900 mm chambers: no room for a pipe
    with pytest.raises(ValueError, match="Reach 1 is no longer than the manholes at its ends are wide"):
        design_sewer_manholes(SewerManholesInput.model_validate({**base, "reaches": short}))
    with pytest.raises(ValidationError):
        SewerManholesInput.model_validate({**base, "reaches": [{**base["reaches"][0], "bore_mm": 50}]})


def _fit(depth, largest, shape="circular", bench_bore=None, **changes):
    inp = SewerManholesInput.model_validate({**SewerManholesInput().model_dump(), "shape": shape, **changes})
    return fit_chamber(inp, Level(100.0, depth, largest, bench_bore or largest, "through"))


@pytest.mark.parametrize("depth, largest, shape, chamber, listed", [
    (1.65, 250.0, "circular", "900 mm dia", True), (1.651, 250.0, "circular", "1200 mm dia", True),
    (1.5, 300.0, "circular", "900 mm dia", True),  # 900 - 300 = 2 x 300: just room for the benching
    (1.5, 350.0, "circular", "1200 mm dia", True),  # 275 mm each side in a 900: the next size up
    (1.5, 350.0, "rectangular", "1200 mm dia", True),  # past the 900 mm width of the rectangular chambers
    (0.8, 200.0, "rectangular", "900 x 800 mm", True), (0.8, 250.0, "rectangular", "1200 x 900 mm", True),
    (2.6, 200.0, "rectangular", "1500 mm dia", True),  # deeper than 2.5 m: circular
    (3.0, 1400.0, "circular", "2000 mm dia", False),  # 1400 + 600 beyond the 1800 mm chamber
    (15.0, 200.0, "circular", "1800 mm dia", False),  # deeper than the sizes serve
])
def test_chambers_by_the_depth_and_the_benching(depth, largest, shape, chamber, listed):
    f = _fit(depth, largest, shape)
    assert (f.chamber.name(), f.listed) == (chamber, listed)


def test_steps_and_the_shaft():
    assert _fit(0.65, 200.0).steps == 1  # the benching 0.45 m down: the top step on it
    assert _fit(0.649, 200.0).steps == 0
    assert _fit(1.25, 200.0).steps == 3  # 0.45, 0.75, 1.05 m to a benching at 1.05 m
    f = _fit(2.2, 200.0)
    assert (f.shaft, f.chamber_height) == (0.0, 2.0)  # the benching 2.0 m down: the working chamber reaches the cover
    f = _fit(3.2, 200.0)
    assert f.shaft == pytest.approx(1.0) and f.chamber_height == 2.0 and f.chamber.name() == "1500 mm dia"
    assert _fit(3.2, 200.0, working_height_m=2.5).shaft == pytest.approx(0.5)


def test_a_trench_of_one_depth():
    r = design_sewer_manholes(_two())  # 1.5 m to the invert, 0.03 m wall and 0.15 m bed below it: 1.68 m deep
    q = _lines(r)
    pipe, width, depth = 30.0 - 0.9, 0.86, 1.68
    assert q["pipe_200"]["value"] == pytest.approx(pipe)
    assert q["trench_0_1500"]["value"] == pytest.approx(width * 1.5 * pipe, abs=1e-3)
    assert q["trench_1500_3000"]["value"] == pytest.approx(width * 0.18 * pipe, abs=1e-3)
    assert q["trench"]["value"] == pytest.approx(width * depth * pipe, abs=1e-3)
    assert q["backfill"]["value"] == pytest.approx((width * depth - width * 0.15 - 3.14159265359 * 0.26 ** 2 / 4) * pipe, abs=1e-3)
    sloped = _lines(design_sewer_manholes(_two(side_slope=0.5)))
    assert sloped["trench"]["value"] == pytest.approx((width + 0.5 * depth) * depth * pipe, abs=1e-3)
    assert sloped["trench_0_1500"]["value"] == pytest.approx((width * 1.5 + 0.5 * (depth ** 2 - 0.18 ** 2)) * pipe, abs=1e-3)
    assert sloped["trench_1500_3000"]["value"] == pytest.approx((width * 0.18 + 0.5 * 0.18 ** 2) * pipe, abs=1e-3)
    wide = _lines(design_sewer_manholes(_two(least_width_mm=1000.0, working_space_mm=200.0)))
    assert wide["trench"]["value"] == pytest.approx(1.0 * depth * pipe, abs=1e-3)  # the least width governs


def test_a_trench_deepening_along_its_reach():
    r = design_sewer_manholes(_two(inverts=(98.6, 98.0)))  # 1.4 m deep at A, 2.0 m at B (a 1200 mm chamber)
    q = _lines(r)
    x0, x1 = 0.45, 30.0 - 0.6
    h0, h1 = 1.58 + 0.02 * x0, 1.58 + 0.02 * x1
    assert q["pipe_200"]["value"] == pytest.approx(x1 - x0)
    assert q["trench"]["value"] == pytest.approx(0.86 * (h0 + h1) / 2 * (x1 - x0), abs=1e-3)
    assert q["trench_0_1500"]["value"] == pytest.approx(0.86 * 1.5 * (x1 - x0), abs=1e-3)  # deeper than 1.5 m all along
    trench = _table(r, "Trenches")["rows"][0]
    assert (trench[4], trench[5]) == (pytest.approx(h0), pytest.approx(h1))
    # a trench crossing 1.5 m part way (B 1.8 m deep, a 1200 mm chamber): the stage below it only beyond the crossing
    q = _lines(design_sewer_manholes(_two(inverts=(98.8, 98.2))))
    x0, x1 = 0.45, 30.0 - 0.6
    h = lambda x: 1.38 + 0.02 * x  # noqa: E731
    xc = (1.5 - 1.38) / 0.02
    assert q["trench_1500_3000"]["value"] == pytest.approx(0.86 * (h(x1) - 1.5) / 2 * (x1 - xc), abs=1e-3)
    assert q["trench"]["value"] == pytest.approx(0.86 * (h(x0) + h(x1)) / 2 * (x1 - x0), abs=1e-3)


def test_checks_that_fail():
    def failed(inp):
        r = design_sewer_manholes(inp)
        return r["status"], sorted(cid for cid, c in _checks(r).items() if not c["ok"])

    base = SewerManholesInput().model_dump()
    assert failed(SewerManholesInput.model_validate({**base, "opening_mm": 500.0})) == ("not_ok", ["opening"])
    assert failed(SewerManholesInput.model_validate({**base, "step_spacing_mm": 350.0})) == ("not_ok", ["step_spacing"])
    rising = [dict(r) for r in base["reaches"]]
    rising[4]["invert_down_m"] = rising[4]["invert_up_m"] + 0.02
    assert failed(SewerManholesInput.model_validate({**base, "reaches": rising})) == ("not_ok", ["falls"])
    low = [dict(r) for r in base["reaches"]]
    low[19]["invert_down_m"] = 583.2  # into MH10, below the sewer leaving it at 583.324
    assert failed(SewerManholesInput.model_validate({**base, "reaches": low})) == ("not_ok", ["no_rise"])
    deep = design_sewer_manholes(_two(ground=(100.0, 100.0), inverts=(96.5, 96.5), working_height_m=1.5, shaft_mm=500.0))
    assert deep["status"] == "not_ok" and sorted(c for c, v in _checks(deep).items() if not v["ok"]) == ["shaft", "working_height"]
    assert _lines(deep)["shafts"]["value"] == pytest.approx(2 * (3.5 - 0.2 - 1.5))
    assert failed(_two(inverts=(85.5, 85.5))) == ("not_ok", ["depth_listed"])  # 14.5 m deep


def test_the_lines_an_estimate_takes():
    r = design_sewer_manholes(SewerManholesInput())
    lines = r["quantities"]["lines"]
    assert design_lines(r["quantities"]) == lines  # every line in a unit an item can take
    assert len({ln["key"] for ln in lines}) == len(lines)
    assert all(re.fullmatch(r"[a-z][a-z0-9_]*", ln["key"]) for ln in lines)
    assert all(isinstance(ln["value"], int) for ln in lines if ln["unit"] == "no")
    rect = _lines(design_sewer_manholes(SewerManholesInput(shape="rectangular", bed_mm=0.0, encasement_mm=0.0)))
    assert "manholes_r1200x900" in rect and rect["manholes_r1200x900"]["label"] == "Manholes, rectangular 1200 x 900 mm"
    assert "bedding" not in rect and "drop_concrete" not in rect and "shafts" not in rect


def test_the_chart():
    r = design_sewer_manholes(SewerManholesInput())
    (chart,) = r["charts"]
    size, pts = chart["series"]
    assert size["points"] == [[0.0, 900.0], [1.65, 900.0], [1.65, 1200.0], [2.3, 1200.0]]  # to the size of the deepest manhole
    assert len(pts["points"]) == 21 and [lab for lab in pts["labels"] if lab] == ["MH8"]
    rect = design_sewer_manholes(SewerManholesInput(shape="rectangular"))["charts"][0]["series"][0]["points"]
    assert rect == [[0.0, 800.0], [0.9, 800.0], [0.9, 900.0], [2.5, 900.0]]


def test_a_network_at_the_limits_is_quick():
    n = 500
    manholes = [{"manhole": f"M{i}", "ground_m": 500.0 - 0.15 * i} for i in range(n + 1)]
    reaches = [{"from_mh": f"M{i}", "to_mh": f"M{i + 1}", "length_m": 30.0, "bore_mm": 300.0 if i > 250 else 200.0,
                "invert_up_m": 498.8 - 0.15 * i, "invert_down_m": 498.8 - 0.15 * (i + 1)} for i in range(n)]
    inp = SewerManholesInput.model_validate({**SewerManholesInput().model_dump(), "manholes": manholes, "reaches": reaches})
    t = time.perf_counter()
    r = design_sewer_manholes(inp)
    assert time.perf_counter() - t < 1.0
    assert r["status"] == "ok" and _lines(r)["covers"]["value"] == n + 1
    assert len(_table(r, "Schedule of manholes")["rows"]) == n + 1
