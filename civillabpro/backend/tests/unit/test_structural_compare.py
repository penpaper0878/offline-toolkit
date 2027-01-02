"""Two revisions of a design compared (STR-027): the rules of the comparison, on made-up sheets and on the beam engine."""

import pytest

from app.modules.structural.domain.compare import (
    NOT_USED,
    Revision,
    compare,
    compare_checks,
    compare_inputs,
    compare_quantities,
    compare_results,
    compare_steel,
    input_rows,
)
from app.modules.structural.domain.registry import ELEMENTS
from app.modules.structural.exports.pdf_report import input_groups

SCHEMA = {"properties": {
    "kind": {"title": "Kind", "group": "Member", "labels": {"a": "Type A", "b": "Type B"}},
    "span_mm": {"title": "Span", "group": "Geometry", "unit": "mm"},
    "nib_mm": {"title": "Nib", "group": "Geometry", "unit": "mm", "show_if": {"kind": "b"}},
    "spans": {"title": "Spans", "group": "Geometry", "items": {"properties": {"l": {"title": "L", "unit": "mm"}}}},
    "note": {"title": "Note", "group": "Member", "description": "optional"},
}}


def check(id_, util=0.5, ok=True, lhs=1.0, rhs=2.0, op="<="):
    return {"kind": "check", "id": id_, "ref": f"Cl. {id_}", "title": f"Check {id_}", "lhs_label": "x", "lhs": lhs, "op": op, "rhs_label": "y",
            "rhs": rhs, "unit": "", "ok": ok, "util": util, "dp": 2}


def result(*checks, **extra):
    return {"status": "ok", "checks_passed": len(checks), "checks_total": len(checks), "max_utilisation": 0.5, "key_results": [],
            "sheet": {"sections": [{"title": "S", "items": list(checks)}], "flags": []}, **extra}


def test_inputs_are_printed_as_the_report_prints_them():
    inputs = {"kind": "b", "span_mm": 4500.0, "nib_mm": 150, "spans": [{"l": 3000.5}, {"l": 4000.0}], "note": None}
    rows = input_rows(SCHEMA, inputs)
    assert [(r.key, r.lines) for r in rows] == [("kind", ["Type B"]), ("span_mm", ["4,500"]), ("nib_mm", ["150"]),
                                                 ("spans", ["1. l 3,000.5 mm", "2. l 4,000 mm"]), ("note", ["- (optional)"])]
    assert input_groups(SCHEMA, inputs) == [("Member", [("Kind", ["Type B"], ""), ("Note", ["- (optional)"], "")]),
                                            ("Geometry", [("Span", ["4,500"], "mm"), ("Nib", ["150"], "mm"),
                                                          ("Spans", ["1. l 3,000.5 mm", "2. l 4,000 mm"], "")])]
    assert [r.key for r in input_rows(SCHEMA, {**inputs, "kind": "a"})] == ["kind", "span_mm", "spans", "note"]  # the nib is hidden


def test_inputs_that_differ_in_the_schemas_order():
    a = {"kind": "a", "span_mm": 4500.0, "nib_mm": 150, "spans": [{"l": 3000.0}], "note": None, "gone": 1}
    b = {"kind": "b", "span_mm": 4500.0, "nib_mm": 150, "spans": [{"l": 3000.0001}], "note": None, "gone": 2}
    d = compare_inputs(SCHEMA, a, b)
    # the nib shows for b only; the table prints alike although edited; a field the schema no longer has is left out
    assert [(x.key, x.a, x.b) for x in d] == [("kind", ["Type A"], ["Type B"]), ("nib_mm", [NOT_USED], ["150"]),
                                               ("spans", ["1. l 3,000 mm"], ["1. l 3,000 mm, edited"])]
    assert d[1].unit == "mm" and d[1].group == "Geometry"
    assert compare_inputs(SCHEMA, a, a) == []
    assert compare_inputs(SCHEMA, {**a, "nib_mm": 100}, a) == []  # a change in a field neither revision shows


def test_checks_are_matched_by_identifier_and_changed_as_printed():
    a = result(check("m", 0.931), check("v", 0.40), check("old", 0.2), check("cover", None, lhs=38, rhs=12, op=">="), check("r", 0.5), check("r", 0.6))
    b = result(check("new", 0.1), check("m", 0.934), check("v", 0.41), check("cover", None, lhs=38, rhs=16, op=">="), check("r", 0.5),
               check("r", 0.7, ok=False))
    assert [(c.id, c.state) for c in compare_checks(a, b)] == [("new", "added"), ("m", "same"), ("v", "changed"), ("cover", "changed"), ("r", "same"),
                                                               ("r", "changed"), ("old", "removed")]
    # m is the same: 0.931 and 0.934 both print 0.93
    cover = next(c for c in compare_checks(a, b) if c.id == "cover")
    assert (cover.a.shown, cover.b.shown) == ("38.00 >= 12.00", "38.00 >= 16.00")
    cmp = compare(SCHEMA, Revision(0, "1.0.0", {}, a), Revision(1, "1.1.0", {}, b))
    # worse: v's utilisation rose and the second r failed; the cover check has no utilisation
    assert cmp.counts == {"changed": 3, "added": 1, "removed": 1, "same": 2, "inputs": 0, "worse": 2}
    assert (cmp.rev_a, cmp.rev_b, cmp.engine_a, cmp.engine_b) == (0, 1, "1.0.0", "1.1.0")


def test_results_by_label_and_amounts_with_their_change():
    a = result(key_results=[{"label": "Depth", "value": 450, "unit": "mm", "dp": 0}, {"label": "Bars", "value": "4-T12", "unit": "", "dp": 0}],
               quantities={"concrete_m3": 0.5, "formwork_m2": 4.0, "steel_kg": 30.0, "steel_kg_per_m3": 60.0},
               bbs={"items": [{"dia": 12, "weight_kg": 20.0}, {"dia": 8, "weight_kg": 10.0}], "total_weight_kg": 30.0})
    b = result(key_results=[{"label": "Bars", "value": "2-T16", "unit": "", "dp": 0}, {"label": "Width", "value": 230.0, "unit": "mm", "dp": 1}],
               quantities={"concrete_m3": 0.55, "formwork_m2": 4.0, "steel_kg": 29.5, "steel_kg_per_m3": 53.6, "pcc_m3": 0.1},
               bbs={"items": [{"dia": 16, "weight_kg": 19.5}, {"dia": 8, "weight_kg": 6.0}, {"dia": 8, "weight_kg": 4.0}], "total_weight_kg": 29.5},
               max_utilisation=None, status="not_ok", checks_passed=0)
    r = {x.label: (x.a, x.b, x.changed) for x in compare_results(a, b)}
    assert r == {"Result": ("All checks OK", "Checks not met", True), "Checks met": ("0 of 0", "0 of 0", False), "Highest utilisation": ("0.50", "-", True),
                 "Bars": ("4-T12", "2-T16", True), "Width": ("-", "230.0", True), "Depth": ("450", "-", True)}
    assert [x.label for x in compare_results(a, b)][3:] == ["Bars", "Width", "Depth"]  # b's order, then a's alone
    q = {x.label: (x.a, x.b, x.change) for x in compare_quantities(a, b)}
    assert q["Concrete"] == (0.5, 0.55, 0.05) and q["Levelling course"] == (None, 0.1, None) and "Excavation" not in q
    s = [(x.label, x.a, x.b, x.change) for x in compare_steel(a, b)]
    assert s == [("T8", 10.0, 10.0, 0.0), ("T12", 20.0, 0.0, -20.0), ("T16", 0.0, 19.5, 19.5), ("Total", 30.0, 29.5, -0.5)]
    assert compare_steel(result(), result()) == [] and compare_quantities(result(), result()) == []


def test_a_designs_own_lines_compared_by_their_keys():
    pipes = {"key": "pipe_200", "label": "RCC pipes of 200 mm bore", "unit": "m"}
    a = result(quantities={"lines": [{**pipes, "value": 180.0}, {"key": "manholes_900", "label": "Manholes of 900 mm", "unit": "no", "value": 4}]})
    b = result(quantities={"lines": [{**pipes, "value": 211.2}, {"key": "manholes_1200", "label": "Manholes of 1200 mm", "unit": "no", "value": 3}]})
    rows = [(x.label, x.unit, x.a, x.b, x.change, x.dp) for x in compare_quantities(a, b)]
    assert rows == [("RCC pipes of 200 mm bore", "m", 180.0, 211.2, 31.2, 2), ("Manholes of 1200 mm", "Nos", None, 3, None, 0),
                    ("Manholes of 900 mm", "Nos", 4, None, None, 0)]  # the later revision's in its order, then the earlier's alone


@pytest.mark.parametrize("element_type, change", [("beam", {"depth_mm": 600}), ("footing", {"p_service_kn": 1200}), ("column", {"pu_kn": 1800})])
def test_two_designs_of_an_engine(element_type, change):
    spec = ELEMENTS[element_type]
    base = spec.input_model().model_dump(mode="json")
    assert set(change) <= set(base)
    ra = spec.design(spec.input_model.model_validate(base))
    rb = spec.design(spec.input_model.model_validate({**base, **change}))
    cmp = compare(spec.input_schema(), Revision(0, ra["engine_version"], base, ra), Revision(1, rb["engine_version"], {**base, **change}, rb))
    assert [d.key for d in cmp.inputs] == list(change)
    assert sum(cmp.counts[k] for k in ("changed", "added", "same")) == rb["checks_total"]
    assert sum(cmp.counts[k] for k in ("changed", "removed", "same")) == ra["checks_total"]
    assert cmp.counts["changed"] > 0 and cmp.steel[-1].a == ra["bbs"]["total_weight_kg"] and cmp.steel[-1].b == rb["bbs"]["total_weight_kg"]
    assert compare(spec.input_schema(), Revision(0, "", base, ra), Revision(1, "", base, ra)).counts == {
        "changed": 0, "added": 0, "removed": 0, "same": ra["checks_total"], "inputs": 0, "worse": 0}
