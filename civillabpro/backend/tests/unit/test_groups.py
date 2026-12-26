"""Design groups (STR-028): the members a design is for, their marks, and where the group shows. The arithmetic of the schedule and
quantities is in the hand check (tests/handcheck/check_groups.py)."""

import pytest
from pydantic import ValidationError

from app.core.errors import Invalid
from app.modules.structural.domain import groups
from app.modules.structural.domain.compare import compare_inputs, input_rows
from app.modules.structural.domain.registry import ELEMENTS
from app.modules.structural.service import calculate


def test_marks_are_trimmed_and_one_is_given_for_each_member():
    g = groups.GroupInput.model_validate({"members": 3, "member_marks": " A1 ,B2,, c3 , "})
    assert g.marks() == ["A1", "B2", "c3"] and g.member_marks == "A1, B2, c3"
    assert groups.GroupInput.model_validate({"members": 2, "member_marks": "  "}).member_marks is None
    assert groups.GroupInput.model_validate({}).members == 1


@pytest.mark.parametrize(("data", "message"), [
    ({"members": 3, "member_marks": "A1, A2"}, "2 marks for 3 members: give one mark for each member, or none."),
    ({"members": 2, "member_marks": "A1, a1"}, "Mark a1 is given twice."),
    ({"members": 1, "member_marks": "X" * 21}, "is longer than 20 characters"),
    ({"members": 0}, "greater than or equal to 1"),
    ({"members": 501}, "less than or equal to 500"),
    ({"members": 2.5}, "valid integer"),
])
def test_a_group_out_of_bounds_is_refused(data, message):
    with pytest.raises(ValidationError) as exc:
        groups.GroupInput.model_validate(data)
    assert message in str(exc.value)


def test_the_service_names_the_field_at_fault_and_checks_the_members_first():
    with pytest.raises(Invalid) as exc:
        calculate("beam", {"members": 2, "member_marks": "B1", "span_mm": -1})
    assert exc.value.details[0]["field"] == "member_marks" and exc.value.message.startswith("member_marks: 1 marks for 2 members")
    with pytest.raises(Invalid) as exc:
        calculate("beam", {"members": 2, "span_mm": -1})
    assert exc.value.details[0]["field"] == "span_mm"


MEMBERS = sorted(et for et, spec in ELEMENTS.items() if spec.member)


@pytest.mark.parametrize("element_type", MEMBERS)
def test_every_member_takes_the_members_after_its_mark(element_type):
    spec = ELEMENTS[element_type]
    props = spec.input_schema()["properties"]
    assert list(props)[:3] == ["mark", "members", "member_marks"]
    assert all(props[k]["group"] == "Member" and props[k]["quiet_default"] for k in groups.GROUP_FIELDS)
    assert spec.defaults() == {**spec.input_model().model_dump(mode="json"), "members": 1, "member_marks": None}
    inputs, result = calculate(element_type, {})
    assert inputs == spec.defaults() and result == spec.design(spec.input_model())  # one member: the engine's own result


@pytest.mark.parametrize("element_type", sorted(set(ELEMENTS) - set(MEMBERS)))
def test_an_element_that_is_not_a_member_takes_no_members(element_type):
    spec = ELEMENTS[element_type]
    assert not set(groups.GROUP_FIELDS) & set(spec.input_schema()["properties"]) and spec.defaults() == spec.input_model().model_dump(mode="json")
    inputs, result = calculate(element_type, {})
    assert inputs == spec.defaults() and result == spec.design(spec.input_model())
    with pytest.raises(Invalid) as exc:
        calculate(element_type, {"members": 2})
    assert exc.value.details[0]["field"] == "members"


def test_a_group_leaves_the_engine_alone_and_writes_the_schedule_for_all():
    one = ELEMENTS["footing"].design(ELEMENTS["footing"].input_model())
    inputs, r = calculate("footing", {"members": 4, "member_marks": "A1, A2, B1, B2"})
    assert inputs["members"] == 4 and inputs["member_marks"] == "A1, A2, B1, B2" and "members" not in one["data"]
    assert one["bbs"]["members"] == 1 and "total_count" not in one["bbs"]["items"][0]  # the argument was not changed
    first = r["bbs"]["items"][0]
    assert (first["count"], first["total_count"]) == (one["bbs"]["items"][0]["count"], 4 * one["bbs"]["items"][0]["count"])
    assert r["bbs"]["notes"][0].startswith("For 4 members: the number of each bar is for one member")
    assert r["quantities"]["basis"][0].startswith("For 4 members: each quantity is for all of them")
    assert [k["label"] for k in r["key_results"]][0] == "Members" and r["sheet"]["flags"][-1]["message"] == (
        "The design is for 4 members (A1, A2, B1, B2): the calculation is for each of them, the bar schedule and the quantities for all of them.")


def test_one_member_with_its_mark_keeps_the_schedule_as_it_is():
    _, r = calculate("column", {"member_marks": "C7"})
    one = ELEMENTS["column"].design(ELEMENTS["column"].input_model())
    assert r["bbs"]["member_marks"] == ["C7"] and r["key_results"] == one["key_results"]
    assert r["bbs"]["items"] == [{**it, "total_count": it["count"]} for it in one["bbs"]["items"]] and r["bbs"]["notes"] == one["bbs"]["notes"]
    assert r["quantities"]["steel_kg"] == one["quantities"]["steel_kg"] and r["sheet"]["flags"] == one["sheet"]["flags"]


def test_a_stopped_calculation_still_takes_its_group():
    stopped = {"status": "stopped", "key_results": [], "sheet": {"sections": [], "flags": []}, "bbs": None, "quantities": None}
    r = groups.apply(stopped, groups.GroupInput(members=3))
    assert r["bbs"] is None and r["quantities"] is None and r["key_results"][0]["value"] == 3 and stopped["key_results"] == []


def test_the_sheet_names_a_dozen_marks_and_counts_the_rest():
    marks = ", ".join(f"F{i}" for i in range(1, 31))
    _, r = calculate("footing", {"members": 30, "member_marks": marks})
    assert "(F1, F2, F3, F4, F5, F6, F7, F8, F9, F10 and 20 more)" in r["sheet"]["flags"][-1]["message"]
    assert len(r["bbs"]["member_marks"]) == 30


def test_the_report_prints_the_group_only_away_from_its_default():
    schema = ELEMENTS["slab"].input_schema()
    titles = lambda inputs: [row.title for row in input_rows(schema, inputs) if row.group == "Member"]  # noqa: E731
    defaults = ELEMENTS["slab"].defaults()
    assert titles(defaults) == titles({k: v for k, v in defaults.items() if k not in groups.GROUP_FIELDS}) == ["Panel mark"]
    assert titles({**defaults, "members": 6}) == ["Panel mark", "Number of members"]
    rows = [r for r in input_rows(schema, {**defaults, "members": 2, "member_marks": "S1, S2"}) if r.key in groups.GROUP_FIELDS]
    assert [(r.lines, r.unit) for r in rows] == [(["2"], "Nos"), (["S1, S2"], "")]


def test_a_revision_saved_before_groups_reads_as_one_member():
    schema = ELEMENTS["beam"].input_schema()
    before = {k: v for k, v in ELEMENTS["beam"].defaults().items() if k not in groups.GROUP_FIELDS}
    assert compare_inputs(schema, before, ELEMENTS["beam"].defaults()) == []
    changes = compare_inputs(schema, before, {**before, "members": 3, "member_marks": "B1, B2, B3"})
    assert [(c.title, c.a, c.b) for c in changes] == [("Number of members", ["1"], ["3"]), ("Marks of the members", ["none"], ["B1, B2, B3"])]
