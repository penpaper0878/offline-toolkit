"""Slab panels engine (STR-033): the grid, Cl. 24.4.1 at every common edge, each panel's checks, stops, the schedule and a sweep."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.engineering import is456_slabs as sl
from app.modules.structural.domain import slab_panels as sp
from app.modules.structural.domain.slab import SlabInput, design_slab
from app.modules.structural.domain.slab_panels import SlabPanelsInput, design_slab_panels


def bays(*spans):
    return [{"clear_span_mm": s} for s in spans]


def checks(res):
    return {i["id"]: i for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"}


def test_the_grid_numbers_the_panels_from_the_south_west_and_finds_the_common_edges():
    panels, commons = sp.grid(SlabPanelsInput())
    assert [p.mark for p in panels] == ["P1", "P2", "P3", "P4", "P5", "P6"]
    assert [(p.i, p.j, p.a, p.b) for p in panels][:2] == [(0, 0, 3600, 4800), (1, 0, 4200, 4800)]
    assert [(c.id, c.along, c.length) for c in commons] == [("P1-P2", "x", 4800), ("P1-P4", "y", 3600), ("P2-P3", "x", 4800),
                                                            ("P2-P5", "y", 4200), ("P3-P6", "y", 3600), ("P4-P5", "x", 3600), ("P5-P6", "x", 3600)]
    p2, p5 = panels[1], panels[4]
    assert p2.shared == {"W", "E", "N"} and p2.edges["S"] == "discontinuous"
    assert (p2.short, p2.long_edges, p2.long_disc, p2.short_disc) == ("x", ("W", "E"), 0, 1)
    assert (p5.short, p5.long_edges, p5.long_disc, p5.short_disc) == ("y", ("S", "N"), 1, 0)  # 4200 x 3600: the short span runs along y


def test_the_worked_example_passes_with_the_moments_of_adjacent_panels_made_equal():
    r = design_slab_panels(SlabPanelsInput())
    d = r["data"]
    assert r["status"] == "ok" and r["checks_passed"] == r["checks_total"] == 116
    assert (d["dia"], d["d_out"], d["d_in"], d["primary"]) == (8, 116.0, 108.0, "x")
    assert [d["panels"][m]["case"] for m in ("P1", "P2", "P3", "P4", "P5", "P6")] == [4, 2, 4, 4, 3, 4]
    e = d["edges"]["P1-P2"]
    assert e["m_a"] == pytest.approx(d["panels"]["P1"]["table"]["neg_x"]) and e["m_b"] == pytest.approx(d["panels"]["P2"]["table"]["neg_x"])
    assert e["k_a"] == pytest.approx(0.75 / 3716) and e["k_b"] == pytest.approx(1 / 4316)  # P1's far (west) edge is discontinuous
    assert e["moment"] == pytest.approx(e["m_a"] - e["k_a"] / (e["k_a"] + e["k_b"]) * (e["m_a"] - e["m_b"]), rel=1e-6)
    assert d["panels"]["P1"]["final"]["E"] == d["panels"]["P2"]["final"]["W"] == e["moment"]
    assert [k["value"] for k in r["key_results"][:1]] == ["6 (3 x 2)"] and r["key_results"][4]["value"] == "T8"


def test_each_panel_keeps_its_span_moment_plus_the_average_of_its_support_moments():
    d = design_slab_panels(SlabPanelsInput())["data"]
    for p in d["panels"].values():
        long_e, short_e = (("W", "E"), ("S", "N")) if p["short"] == "x" else (("S", "N"), ("W", "E"))
        for span, s, edges in ((p["span_short"], p["s_short"], long_e), (p["span_long"], p["s_long"], short_e)):
            assert span + sum(p["final"][k] for k in edges) / 2 == pytest.approx(s, rel=1e-6)
            assert s == pytest.approx((p["table"]["pos_x"] if edges == long_e else p["table"]["pos_y"]) + sum(p["supports"][k] for k in edges) / 2,
                                      rel=1e-6)


def test_the_larger_of_the_two_keeps_the_spans_of_table_26():
    d = design_slab_panels(SlabPanelsInput(support_moments="larger"))["data"]
    for e in d["edges"].values():
        assert e["moment"] == max(e["m_a"], e["m_b"])
        assert all(x["contraflexure"] is None for x in e["extents"].values())
    for p in d["panels"].values():
        assert (p["span_short"], p["span_long"]) == (p["table"]["pos_x"], p["table"]["pos_y"])


def test_mirrored_panels_leave_their_common_edge_alone_and_match_one_slab_panel():
    """Two equal panels side by side: their common moment is unchanged, and each is the slab element's own panel."""
    floor = design_slab_panels(SlabPanelsInput(bays_x=bays(3300, 3300), bays_y=bays(4500)))
    e = floor["data"]["edges"]["P1-P2"]
    assert e["m_a"] == pytest.approx(e["m_b"]) == pytest.approx(e["moment"])
    one = design_slab(SlabInput(span_x_mm=3300, span_y_mm=4500, long_edge_1="discontinuous", long_edge_2="continuous",
                                short_edge_1="discontinuous", short_edge_2="discontinuous"))
    p1 = floor["data"]["panels"]["P1"]
    assert p1["case"] == one["data"]["case"] == 7 and p1["lx"] == one["data"]["lx"]
    assert p1["span_short"] == pytest.approx(one["data"]["moments"]["bottom_x"]) and e["moment"] == pytest.approx(one["data"]["moments"]["top_x_cont"])
    assert floor["data"]["as_flex"]["P1_bottom_x"] == pytest.approx(one["data"]["as_flex"]["bottom_x"])
    assert p1["tau_v"] == pytest.approx(one["data"]["tau_v"]) and p1["defl_allow"] == pytest.approx(one["data"]["defl_allow"])


def test_a_raised_support_moment_runs_the_top_bars_past_the_point_of_contraflexure():
    inp = SlabPanelsInput(bays_x=bays(2400, 4800), bays_y=bays(4800), thickness_mm=170)
    r = design_slab_panels(inp)
    e = r["data"]["edges"]["P1-P2"]
    into_p1, into_p2 = e["extents"]["P1"], e["extents"]["P2"]
    assert e["moment"] > e["m_a"] and into_p2["contraflexure"] is None  # P1's moment rose, P2's fell
    p1 = r["data"]["panels"]["P1"]
    _, t1, _ = sl.parabolic_span(e["moment"], 0.0, p1["span_short"])
    assert into_p1["contraflexure"] == pytest.approx(t1 * p1["lx"], rel=1e-6)
    assert into_p1["extent"] == pytest.approx(into_p1["contraflexure"] + max(e["d"], 12 * 8)) and into_p1["extent"] > 0.3 * p1["lx"]
    top = next(i for i in r["bbs"]["items"] if i["mark"] == "T1")
    assert top["cutting_length_mm"] == math.ceil((into_p1["extent"] + 230 + into_p2["extent"]) / 5 - 1e-9) * 5
    assert any(i["ref"].endswith("Cl. 24.4.1 (3), (4)") for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step")


def test_the_top_layer_runs_the_way_most_panels_span_short():
    r = design_slab_panels(SlabPanelsInput(bays_x=bays(4500, 4500), bays_y=bays(3000, 3200)))
    d = r["data"]
    assert d["primary"] == "y" and all(p["short"] == "y" for p in d["panels"].values())
    assert d["edges"]["P1-P3"]["d"] == d["d_out"] and d["edges"]["P1-P2"]["d"] == d["d_in"]


def test_one_bay_is_refused_and_one_way_bays_and_thin_floors_stop():
    with pytest.raises(ValidationError, match="two bays or more"):
        SlabPanelsInput(bays_x=bays(4000), bays_y=bays(4000))
    with pytest.raises(ValidationError):
        SlabPanelsInput(bays_x=bays(*([3000] * 7)))
    r = design_slab_panels(SlabPanelsInput(bays_x=bays(2000, 4500), bays_y=bays(5000)))
    assert r["status"] == "stopped" and r["stop_message"].startswith("Panel P1") and "spans one way" in r["stop_message"]
    r = design_slab_panels(SlabPanelsInput(bays_x=bays(6000, 7000), bays_y=bays(7000), thickness_mm=100))
    assert r["status"] == "stopped" and r["stop_message"].startswith("No bar size")


def test_a_span_left_hogging_by_its_neighbours_stops(monkeypatch):
    monkeypatch.setattr(sl, "distributed_support_moment", lambda m_a, k_a, m_b, k_b: 10 * max(m_a, m_b))
    r = design_slab_panels(SlabPanelsInput())
    assert r["status"] == "stopped" and "leave no sagging moment" in r["stop_message"]


def test_the_schedule_quantities_and_drawing_cover_the_floor():
    r = design_slab_panels(SlabPanelsInput())
    marks = [i["mark"] for i in r["bbs"]["items"]]
    assert len(marks) == len(set(marks)) and marks[:2] == ["P1a", "P1b"] and {"T1", "T7", "T7d"} <= set(marks)
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in r["bbs"]["items"]), abs=0.05)
    q = r["quantities"]
    assert q["concrete_m3"] == pytest.approx((3600 + 4200 + 3600) * (4800 + 3600) * 150 * 1e-9, abs=5e-4)
    assert q["formwork_m2"] == pytest.approx(11.4 * 8.4, abs=5e-4) and q["length_m"] == pytest.approx(11.86)
    views = {v["id"]: v for v in r["drawing"]["views"]}
    assert list(views) == ["plan", "section_x", "section_y"]
    texts = {i["text"] for i in views["plan"]["items"] if i["t"] == "text"}
    assert {"P1", "P6", "West: discontinuous"} <= texts and any(t.endswith(" T") for t in texts)
    assert sum(1 for i in views["section_x"]["items"] if i["t"] == "line" and i["layer"] == "stirrup") >= 2  # top bars over P1-P2, P2-P3
    json.dumps(r)


def test_checks_name_their_panel_or_edge():
    ids = set(checks(design_slab_panels(SlabPanelsInput())))
    assert {"as_P1_bottom_x", "s_P2_bottom_y", "as_P1-P2_top", "shear_P5", "deflection_P6", "grade", "cover", "s_min", "dia_max"} <= ids


def test_a_continuous_side_of_the_floor_gets_top_bars_for_its_table_26_moment():
    """STR-071: the slab beyond a side entered as continuous is designed separately; this floor still carries the support moment there."""
    r = design_slab_panels(SlabPanelsInput(bays_x=bays(3600, 4200), bays_y=bays(4000, 3600), west_edge="continuous", south_edge="continuous"))
    d, ids = r["data"], set(checks(r))
    p1 = d["panels"]["P1"]  # 3600 x 4000: short along x, the west edge long, the south edge short
    assert r["engine_version"] == "1.1.0" and r["status"] == "ok"
    assert d["moments"]["P1_top_x_cont"] == pytest.approx(p1["supports"]["W"]) == pytest.approx(p1["final"]["W"])  # not distributed
    assert d["moments"]["P1_top_y_cont"] == pytest.approx(p1["supports"]["S"])
    assert {"as_P1_top_x_cont", "s_P1_top_y_cont", "as_P2_top_x_cont", "as_P3_top_x_cont"} <= ids and "as_P4_top_x_cont" not in ids
    area = 1000 * math.pi * d["dia"] ** 2 / 4
    assert area / d["spacing"]["P1_top_x_cont"] >= d["as_flex"]["P1_top_x_cont"] > 0
    rows = {i["description"].split(", T")[0]: i for i in r["bbs"]["items"]}
    top = rows["P1: top bars over continuous long edges of the floor"]
    assert top["cutting_length_mm"] == math.ceil((0.6 * p1["lx"] + 230) / 5) * 5 and top["count"] == math.floor(4000 / d["spacing"]["P1_top_x_cont"]) + 1
    assert "P4: top bars over continuous long edges of the floor" not in rows
    assert any("leave them out of the schedule of the slab beyond" in n for n in r["bbs"]["notes"])
    sec = next(s for s in r["sheet"]["sections"] if s["title"].startswith("5."))
    assert any("designed separately" in it["title"] for it in sec["items"])
    texts = [x for v in r["drawing"]["views"] for x in v["items"] if x["t"] == "text"]
    assert sum(1 for t in texts if t["text"] == f"T{d['dia']} @ {d['spacing']['P1_top_x_cont']:.0f} T") >= 1
    plain = design_slab_panels(SlabPanelsInput(bays_x=bays(3600, 4200), bays_y=bays(4000, 3600)))
    assert not any("_cont" in k for k in plain["data"]["moments"])


@pytest.mark.parametrize("xs, ys, sides, option, fy, D", list(itertools.product(
    [(3000, 4000), (3600, 4200, 3600), (5000,)], [(4500,), (3600, 4800)], [("discontinuous",) * 4, ("continuous", "discontinuous") * 2],
    ["distributed", "larger"], [415, 500], [150, 180])))
def test_sweep(xs, ys, sides, option, fy, D):
    if len(xs) * len(ys) < 2:
        return
    inp = SlabPanelsInput(bays_x=bays(*xs), bays_y=bays(*ys), west_edge=sides[0], east_edge=sides[1], south_edge=sides[2], north_edge=sides[3],
                          support_moments=option, fy=fy, thickness_mm=D)
    r = design_slab_panels(inp)
    assert r["status"] in ("ok", "not_ok", "stopped")
    if r["status"] == "stopped":
        return
    d = r["data"]
    for e in d["edges"].values():
        lo, hi = sorted((e["m_a"], e["m_b"]))
        assert lo - 1e-9 <= e["moment"] <= hi + 1e-9
        for x in e["extents"].values():
            assert x["extent"] >= 0.3 * x["span"] - 1e-6
    for p in d["panels"].values():
        assert p["span_short"] > 0 and p["span_long"] > 0 and p["ratio"] <= 2.0
    area = 1000 * math.pi * d["dia"] ** 2 / 4
    for key, s in d["spacing"].items():
        assert area / s >= d["as_req"][key] - 1e-6
