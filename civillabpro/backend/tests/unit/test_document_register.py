"""The document register's rules (PLAT-013): numbers, revision codes, and what a revision and a transmittal must be to go out."""

import pytest

from app.modules.documents.domain import register as rules
from app.modules.documents.domain.register import Item


@pytest.mark.parametrize(("last", "nxt"), [
    (None, "R0"), ("", "R0"), ("R0", "R1"), ("R9", "R10"), ("P01", "P02"), ("P09", "P10"), ("C99", "C100"), ("0", "1"), ("C1.2", "C1.3"),
    ("A", "B"), ("Z", "AA"), ("AZ", "BA"), ("ZZ", "AAA"), ("REV-A", "REV-B"), ("R0-A", "R0-B"), ("A.", ""), ("-", ""),
])
def test_the_next_revision_code_follows_the_habit_of_the_last(last, nxt):
    assert rules.next_code(last) == nxt


def test_codes_are_kept_in_capitals_and_refused_when_they_cannot_be_read():
    assert rules.clean_code("  r1 ") == "R1" and rules.clean_code("p1.2") == "P1.2" and rules.clean_code("C-02") == "C-02"
    for bad in ("", "   ", "R 1", "-R1", "R1/2", "R" * 13, "रेव1"):
        with pytest.raises(ValueError):
            rules.clean_code(bad)


def test_numbers_are_cleaned_and_refused_when_they_cannot_be_read():
    assert rules.clean_number("  SC-14 / STR /  DWG-001 ") == "SC-14 / STR / DWG-001"
    assert rules.clean_number("P-101(A)_v.2") == "P-101(A)_v.2"
    for bad in ("", "  ", "-DWG-1", "DWG#1", "DWG:1", "<b>1</b>", "D" * 61):
        with pytest.raises(ValueError):
            rules.clean_number(bad)


def test_a_suggested_number_is_the_next_of_its_kind_in_the_project():
    assert rules.suggest_number("SC-2026-014", "drawing", []) == "SC-2026-014-DWG-001"
    numbers = ["SC-2026-014-DWG-001", "sc-2026-014-dwg-007", "SC-2026-014-DWG-7A", "SC-2026-014-CAL-012", "Architect A-101"]
    assert rules.suggest_number("SC-2026-014", "drawing", numbers) == "SC-2026-014-DWG-008"
    assert rules.suggest_number("SC-2026-014", "calculation", numbers) == "SC-2026-014-CAL-013"
    assert rules.suggest_number("SC-2026-014", "report", numbers) == "SC-2026-014-RPT-001"
    assert rules.suggest_number("SC-2026-014", "drawing", ["SC-2026-014-DWG-999"]) == "SC-2026-014-DWG-1000"
    # a project code a number may not hold is cleaned to one it may
    assert rules.suggest_number("Job #12: Hall", "other", []) == "Job-12-Hall-DOC-001"
    assert rules.suggest_number("###", "schedule", []) == "DOC-SCH-001"
    for kind in rules.KINDS:  # every suggestion is a number the register accepts
        assert rules.clean_number(rules.suggest_number("SC/2026 (14)", kind, [])) == rules.suggest_number("SC/2026 (14)", kind, [])


def test_numbers_sort_as_people_read_them():
    numbers = ["DWG-10", "DWG-2", "dwg-1", "CAL-1", "DWG-2A"]
    assert sorted(numbers, key=rules.natural_key) == ["CAL-1", "dwg-1", "DWG-2", "DWG-2A", "DWG-10"]


def test_a_transmittal_reference():
    assert rules.reference("SC-2026-014", 1) == "SC-2026-014-TR-001" and rules.reference(" P1 ", 1234) == "P1-TR-1234"


def test_a_calculation_issued_for_construction_is_an_approved_one():
    assert rules.revision_problems("for_approval", True) == []
    assert rules.revision_problems("for_construction", False) == []
    for status in rules.RELEASED:
        assert rules.revision_problems(status, True) and "approved" in rules.revision_problems(status, True)[0]
    assert "Choose the revision's status" in rules.revision_problems("final", False)[0]


def _ok(purpose="for_approval", items=(Item("DWG-1", "R0", "for_approval"),), to=("A. Rao", "")):
    return rules.issue_problems(purpose, list(items), *to)


def test_a_transmittal_goes_to_someone_with_documents():
    assert _ok() == []
    assert _ok(to=("", "Municipal Corporation")) == []
    assert "to whom" in _ok(to=(" ", " "))[0]
    assert "at least one document" in _ok(items=())[0]
    assert "Choose the purpose" in _ok(purpose="for_fun")[0]
    assert "listed twice" in _ok(items=(Item("DWG-1", "R0", "for_approval"), Item("dwg-1", "R0", "for_approval")))[0]
    assert "no revision" in _ok(items=(Item("DWG-1", None, None),))[0]


def test_a_transmittal_for_construction_sends_only_what_is_good_for_construction():
    gfc, appr = Item("DWG-1", "R2", "for_construction"), Item("DWG-2", "R1", "for_approval")
    assert _ok("for_construction", (gfc,)) == []
    problems = _ok("for_construction", (gfc, appr))
    assert problems == ["DWG-2 R1 is for approval; a transmittal for construction sends only revisions issued good for construction."]
    assert _ok("as_built", (Item("DWG-1", "R5", "as_built"),)) == [] and len(_ok("as_built", (gfc,))) == 1
    # for any other purpose, any revision may go: a set of drawings good for construction sent for information, say
    assert _ok("for_information", (gfc, appr)) == []
    # a calculation not approved does not go out as released, whatever the purpose
    assert "not approved" in _ok("for_information", (Item("CAL-1", "R0", "for_construction", True),))[0]
