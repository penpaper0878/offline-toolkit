"""Earthwork and levelling course of footings (EST-007, interpretation 121; EST-011, interpretation 214)."""

import math
from itertools import combinations

import pytest

from app.engineering import polygon as pg
from app.modules.structural.domain.combined_footing import CombinedFootingInput, design_combined_footing
from app.modules.structural.domain.earthwork import Dig, basis, box, dig_of, dug_volume, earthwork
from app.modules.structural.domain.footing import FootingInput, design_footing
from app.modules.structural.domain.pile_cap import PileCapInput, design_pile_cap
from app.modules.structural.domain.retaining_wall import RetainingWallInput, design_retaining_wall
from app.modules.structural.domain.strap_footing import StrapFootingInput, design_strap_footing
from app.modules.structural.domain.trapezoidal_footing import TrapezoidalFootingInput, design_trapezoidal_footing


def test_without_a_founding_depth_only_the_levelling_course_is_measured():
    e = earthwork([box(0, 2000, 0, 1500)], [], 1.35, [(300, 300, 450)], None)
    assert e.pcc_m3 == pytest.approx(2.3 * 1.8 * 0.075) and e.excavation_m3 is None and e.backfill_m3 is None
    assert set(e.quantities()) == {"pcc_m3"}
    assert "enter the founding depth" in basis(e, None)[1]


def test_excavation_and_backfill_by_hand():
    # a 2000 x 1500 x 450 pad founded at 1200 under a 300 x 400 column; a trench 300 wide and 1000 long beside it
    e = earthwork([box(0, 2000, 0, 1500)], [box(3000, 4000, 0, 300)], 2.0 * 1.5 * 0.45, [(300, 400, 450)], 1200)
    plan = 2.3 * 1.8
    assert e.excavation_m3 == pytest.approx(plan * 1.275 + 0.3 * 1.0 * 1.2)
    assert e.backfill_m3 == pytest.approx(plan * 1.2 + 0.36 - 1.35 - 0.3 * 0.4 * 0.75)
    assert e.quantities() == {"pcc_m3": round(plan * 0.075, 3), "excavation_m3": round(e.excavation_m3, 3), "backfill_m3": round(e.backfill_m3, 3)}
    assert "1275 mm deep" in basis(e, 1200)[1]


def test_a_column_whose_base_is_at_the_ground_takes_nothing_from_the_backfill():
    e = earthwork([box(0, 1000, 0, 1000)], [], 0.5, [(300, 300, 500)], 500)
    assert e.backfill_m3 == pytest.approx(1.3 * 1.3 * 0.5 - 0.5)


def test_isolated_footing_with_a_founding_depth():
    r = design_footing(FootingInput(founding_depth_mm=1500))
    assert r["status"] == "ok"
    assert {k: r["quantities"][k] for k in ("pcc_m3", "excavation_m3", "backfill_m3")} == {"pcc_m3": 0.441, "excavation_m3": 9.253, "backfill_m3": 6.641}
    assert any("1575 mm deep" in b for b in r["quantities"]["basis"])
    assert design_footing(FootingInput())["quantities"]["pcc_m3"] == 0.441 and "excavation_m3" not in design_footing(FootingInput())["quantities"]


@pytest.mark.parametrize("design, inp, depth", [
    (design_footing, FootingInput, 449),
    (design_combined_footing, CombinedFootingInput, 899),
    (design_strap_footing, StrapFootingInput, 799),
])
def test_a_founding_depth_above_the_footings_top_is_flagged_and_not_measured(design, inp, depth):
    r = design(inp(founding_depth_mm=depth))
    q = r["quantities"]
    assert "excavation_m3" not in q and "pcc_m3" in q
    assert any(f["level"] == "warning" and "founding depth" in f["message"] for f in r["sheet"]["flags"])
    ok = design(inp(founding_depth_mm=depth + 1))  # at the top of the footing: measured, nothing of it above the ground
    assert "excavation_m3" in ok["quantities"] and not any("founding depth" in f["message"] for f in ok["sheet"]["flags"])


def test_combined_and_strap_footings():
    c = design_combined_footing(CombinedFootingInput(founding_depth_mm=1500))["quantities"]
    assert (c["pcc_m3"], c["excavation_m3"], c["backfill_m3"]) == (1.08, 22.68, 10.677)
    s = design_strap_footing(StrapFootingInput(founding_depth_mm=1500))["quantities"]
    assert (s["pcc_m3"], s["excavation_m3"], s["backfill_m3"]) == (1.066, 23.33, 14.518)
    assert any("strap's trench" in b for b in s["basis"])
    assert not any("strap's trench" in b for b in design_strap_footing(StrapFootingInput())["quantities"]["basis"])


def test_founding_depth_is_validated():
    with pytest.raises(ValueError):
        FootingInput(founding_depth_mm=200)
    with pytest.raises(ValueError):
        StrapFootingInput(founding_depth_mm=20000)


# ----------------------------------------------------------------------------- EST-011: the levelling course, working space and slopes


def _prismoid(a: float, b: float, h: float, s: float) -> float:
    """A rectangular pit a x b at the bottom, h deep, its four sides sloping s to 1: h a b + s h^2 (a + b) + 4/3 s^2 h^3."""
    return h * a * b + s * h * h * (a + b) + 4.0 / 3.0 * s * s * h ** 3


def test_a_pit_with_a_working_space_and_sloping_sides_by_the_prismoid():
    # a 2000 x 1500 pad, a 100 mm levelling course 200 mm beyond it, founded at 1200: the pit 2400 x 1900 + 2 x 300 at 1300 deep, sides 1 in 2
    dig = Dig(100, 200, 300, 0.5)
    e = earthwork([box(0, 2000, 0, 1500)], [], 1.35, [(300, 400, 450)], 1200, dig)
    assert e.pcc_m3 == pytest.approx(2.4 * 1.9 * 0.1)
    v = _prismoid(3000, 2500, 1300, 0.5) * 1e-9
    assert e.excavation_m3 == pytest.approx(v, rel=1e-12)
    assert e.backfill_m3 == pytest.approx(v - 0.456 - 1.35 - 0.3 * 0.4 * 0.75, rel=1e-12)
    b = basis(e, 1200, dig=dig)
    assert b[0] == "Levelling course of plain concrete under the footing, 100 mm thick and 200 mm wider all round."
    assert "1300 mm deep, to its plan with a working space of 300 mm all round and its sides sloping 0.5 horizontal to 1 vertical" in b[1]
    # the defaults are interpretation 121's
    assert earthwork([box(0, 2000, 0, 1500)], [], 1.35, [], 1200).excavation_m3 == pytest.approx(2.3 * 1.8 * 1.275)


def test_without_a_levelling_course_the_pit_is_the_pads_plan():
    dig = Dig(0, 150, 0, 0)
    e = earthwork([box(0, 2000, 0, 1500)], [], 1.35, [(300, 400, 450)], 1200, dig)
    assert e.pcc_m3 == 0 and e.excavation_m3 == pytest.approx(2.0 * 1.5 * 1.2)
    assert e.backfill_m3 == pytest.approx(3.6 - 1.35 - 0.3 * 0.4 * 0.75)
    b = basis(e, 1200, dig=dig)
    assert b[0] == "No levelling course under the footing."
    assert "to the founding level, 1200 mm deep, to the plan of the footing with no working space and with vertical sides" in b[1]
    assert "less the concrete" in b[1] and "levelling course," not in b[1]


def test_a_convex_plan_widened_with_mitred_corners():
    # a hexagon (a triangle with its corners cut): its area at a widening d is A + P d + K d^2, K the sum of tan(half the turn) at each corner
    angles = (30.0, 90.0, 150.0, 210.0, 270.0, 330.0)  # counter-clockwise; the triangle's sides at 600, its corners cut at 900
    poly = pg.regular(angles, (600.0, 900.0, 600.0, 900.0, 600.0, 900.0))
    k = sum(math.tan(math.radians((b - a) % 360.0) / 2.0) for a, b in zip(angles, angles[1:] + angles[:1], strict=True))
    a0, p0 = pg.area(poly), pg.perimeter(poly)
    w, s, h = 250.0, 0.75, 1600.0

    def area(d: float) -> float:
        return a0 + p0 * d + k * d * d

    exact = h * area(w) + p0 * s * h * h / 2.0 + k * (2.0 * w * s * h * h / 2.0 + s * s * h ** 3 / 3.0)
    assert dug_volume([(poly, h)], w, s) == pytest.approx(exact, rel=1e-12)
    assert pg.area(pg.inset(poly, -400.0)) == pytest.approx(area(400.0), rel=1e-12)


def _union_by_parts(parts, w, s, depth, reach):
    """The union's area at a depth by inclusion and exclusion over the rectangles that reach below ``reach``, each widened by
    w + s (bottom - depth)."""
    rects = [(x0 - (d := w + s * (b - depth)), x1 + d, y0 - d, y1 + d) for (x0, x1, y0, y1), b in parts if b >= reach]
    total = 0.0
    for k in range(1, len(rects) + 1):
        for group in combinations(rects, k):
            x0, x1 = max(r[0] for r in group), min(r[1] for r in group)
            y0, y1 = max(r[2] for r in group), min(r[3] for r in group)
            if x1 > x0 and y1 > y0:
                total += (-1) ** (k + 1) * (x1 - x0) * (y1 - y0)
    return total


@pytest.mark.parametrize("w, s, gap", [(0, 0, 1200), (300, 0, 1200), (0, 0.5, 1200), (450, 1.0, 600), (200, 0.25, 4000), (600, 1.5, 0)])
def test_pits_and_a_trench_that_meet_are_dug_once(w, s, gap):
    # two pads' levelling courses (founded at 1500, 75 thick) and the strap's trench between them, at the founding level
    p1, p2 = (0.0, 1900.0, -1000.0, 1000.0), (1900.0 + gap, 1900.0 + gap + 2600.0, -1300.0, 1300.0)
    trench = (1900.0, 1900.0 + gap, -250.0, 250.0)
    parts = [(p1, 1575.0), (p2, 1575.0)] + ([(trench, 1500.0)] if gap else [])
    got = dug_volume([(box(*r), b) for r, b in parts], w, s)
    total = 0.0
    for lo, hi in ((0.0, 1500.0), (1500.0, 1575.0)):  # Simpson's rule, finely, on each side of the trench's bottom
        n = 3000
        step = (hi - lo) / n
        total += step / 3.0 * sum((1 if i in (0, n) else 4 if i % 2 else 2) * _union_by_parts(parts, w, s, lo + i * step, hi) for i in range(n + 1))
    assert got == pytest.approx(total, rel=1e-7)
    if s == 0 and w == 0:  # vertical sides, no working space: the sum of the parts, as interpretation 121 measured them
        assert got == pytest.approx(sum((r[1] - r[0]) * (r[3] - r[2]) * b for r, b in parts), rel=1e-12)


def test_pits_that_meet_must_be_rectangles_along_the_axes():
    tilted = pg.regular((45.0, 135.0, 225.0, 315.0), (500.0, 500.0, 500.0, 500.0))
    with pytest.raises(ValueError):
        dug_volume([(tilted, 1000.0), (box(2000, 3000, 0, 1000), 1000.0)], 0, 0)


def test_the_inputs_read_and_checked():
    f = FootingInput(founding_depth_mm=1500, pcc_thickness_mm=100, pcc_margin_mm=100, working_space_mm=300, side_slope=0.5)
    assert dig_of(f) == Dig(100, 100, 300, 0.5) and dig_of(FootingInput()) == Dig()
    for bad in ({"pcc_thickness_mm": 301}, {"pcc_margin_mm": -1}, {"working_space_mm": 3001}, {"side_slope": 3.5}):
        with pytest.raises(ValueError):
            FootingInput(**bad)


def test_isolated_footing_with_a_working_space_and_slopes_by_hand():
    # the base footing founded at 1500: its levelling course 2500 x 2350; the pit 3100 x 2950 at 1575 deep, sides 1 in 2:
    # 1.575 x 3.1 x 2.95 + 0.5 x 1.575^2 x 6.05 + 4/3 x 0.25 x 1.575^3 = 14.403 + 7.504 + 1.302 = 23.210 m3;
    # backfill 23.210 - 0.441 - 2.030 - 0.3 x 0.45 x 1.05 = 20.598 m3
    q = design_footing(FootingInput(founding_depth_mm=1500, working_space_mm=300, side_slope=0.5))["quantities"]
    assert (q["pcc_m3"], q["excavation_m3"], q["backfill_m3"]) == (0.441, 23.21, 20.598)
    assert any("working space of 300 mm all round and its sides sloping 0.5 horizontal to 1 vertical" in b for b in q["basis"])
    thin = design_footing(FootingInput(founding_depth_mm=1500, pcc_thickness_mm=100, pcc_margin_mm=100))["quantities"]
    assert (thin["pcc_m3"], thin["excavation_m3"]) == (round(2.4 * 2.25 * 0.1, 3), round(2.4 * 2.25 * 1.6, 3))


def _three(q):
    return q["pcc_m3"], q["excavation_m3"], q["backfill_m3"]


def test_every_element_takes_the_inputs():
    # by hand in the hand checks: the combined footing and the pile cap with a 300 mm working space and sides at 1 in 2; the strap's
    # pits with a 300 mm working space, its trench between them only where it is beyond them
    ws = dict(founding_depth_mm=1500, working_space_mm=300, side_slope=0.5)
    assert _three(design_combined_footing(CombinedFootingInput(**ws))["quantities"]) == (1.08, 44.941, 32.938)
    assert _three(design_pile_cap(PileCapInput(**ws))["quantities"]) == (0.507, 25.368, 20.454)
    assert _three(design_strap_footing(StrapFootingInput(founding_depth_mm=1500, working_space_mm=300))["quantities"]) == (1.066, 35.282, 26.47)
    # the defaults change nothing (interpretation 121's figures)
    assert _three(design_strap_footing(StrapFootingInput(founding_depth_mm=1500))["quantities"]) == (1.066, 23.33, 14.518)
    trap = design_trapezoidal_footing(TrapezoidalFootingInput(founding_depth_mm=1800, pcc_thickness_mm=0))["quantities"]
    assert trap["pcc_m3"] == 0 and any("No levelling course" in b for b in trap["basis"])
    tri = design_pile_cap(PileCapInput(layout="triangle", p_service_kn=2500, founding_depth_mm=1500, side_slope=1.0))["quantities"]
    flat = design_pile_cap(PileCapInput(layout="triangle", p_service_kn=2500, founding_depth_mm=1500))["quantities"]
    assert tri["pcc_m3"] == flat["pcc_m3"] and tri["excavation_m3"] > flat["excavation_m3"] and tri["backfill_m3"] - flat["backfill_m3"] == pytest.approx(
        tri["excavation_m3"] - flat["excavation_m3"], abs=0.0015)


def test_a_shear_key_and_the_levelling_course():
    # the key cut through the course: below a 75 mm course its trench is the rest of its depth; within a 300 mm course, none
    deep = design_retaining_wall(RetainingWallInput(sliding_resistance="key", key_depth_mm=400))
    within = design_retaining_wall(RetainingWallInput(sliding_resistance="key", key_depth_mm=300, pcc_thickness_mm=300))
    bare = design_retaining_wall(RetainingWallInput(sliding_resistance="key", key_depth_mm=400, pcc_thickness_mm=0))
    for r in (deep, within, bare):
        assert r["status"] == "ok" and r["engine_version"] == "1.11.0"
    say = {k: next(b for b in r["quantities"]["basis"] if b.startswith("The shear key")) for k, r in (("deep", deep), ("within", within), ("bare", bare))}
    assert "325 mm deep below the levelling course" in say["deep"] and "left out where the key passes" in say["deep"]
    assert say["within"].startswith("The shear key, 300 mm deep, lies within the levelling course, no trench below it")
    assert "400 mm deep below the base" in say["bare"] and "levelling course" not in say["bare"]
    d, ky = within["data"], within["reinforcement"]["key"]
    plan = (d["B"] + 300) * (10000 + 300)
    assert within["quantities"]["pcc_m3"] == round((plan * 300 - ky["w"] * 300 * 10000) / 1e9, 3)
    assert bare["quantities"]["pcc_m3"] == 0 and not any("levelling course" in n for n in bare["drawing"]["notes"])
    assert "Cast the base on a 300 mm levelling course." in within["drawing"]["notes"]


def _texts(drawing):
    return [it.get("text", "") for v in drawing["views"] for it in v["items"]]


def test_the_drawings_follow_the_levelling_course():
    thick = design_footing(FootingInput(pcc_thickness_mm=150, pcc_margin_mm=300))["drawing"]
    none = design_footing(FootingInput(pcc_thickness_mm=0))["drawing"]
    assert any("150 mm levelling course" in t for t in _texts(thick)) and not any("levelling course" in t for t in _texts(none))
    for cap in (PileCapInput(pcc_thickness_mm=0), PileCapInput(layout="triangle", p_service_kn=2500, pcc_thickness_mm=0)):
        assert not any("levelling course" in n for n in design_pile_cap(cap)["drawing"]["notes"])
    assert "Cast the cap on a 100 mm levelling course." in design_pile_cap(PileCapInput(pcc_thickness_mm=100))["drawing"]["notes"]
    combined = design_combined_footing(CombinedFootingInput(pcc_thickness_mm=0))["drawing"]
    assert any(t.startswith("The ticks below mark the bands") for t in _texts(combined))
