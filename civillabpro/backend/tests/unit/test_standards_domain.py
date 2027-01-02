"""The citation parser, the built-in register, the amendments' cells and the status check's reminder (STD-001, 002, 006, 007)."""

from __future__ import annotations

from datetime import date

import pytest

from app.modules.standards.domain.catalogue import BUILT_IN, KINDS, STATUSES, status_check_due
from app.modules.standards.domain.citation import (
    Citation,
    amendment_no,
    clause_list,
    clause_sort_key,
    normalise_clause,
    normalise_designation,
    parse_ref,
    split_standard,
)
from app.modules.standards.domain.cited import CITED

IS456 = ("IS 456", 2000)


@pytest.mark.parametrize("ref, expected", [
    ("IS 456:2000, Cl. 26.5.1.1(b)", [("Cl. 26.5.1.1", "(b)")]),
    ("IS 456:2000, Cl. 26.5.3.2(c)(1)", [("Cl. 26.5.3.2", "(c)(1)")]),
    ("IS 456:2000, Cl. 22.2(b) and (a)", [("Cl. 22.2", "(b) and (a)")]),
    ("IS 456:2000, Cl. 39.7.1, Note 1", [("Cl. 39.7.1", "Note 1")]),
    ("IS 456:2000, Cl. 24.1, note 2", [("Cl. 24.1", "Note 2")]),
    ("IS 456:2000, Cl. 23.1.2, note", [("Cl. 23.1.2", "Note")]),
    ("IS 456:2000, Cl. 26.2.3.1, 26.2.1", [("Cl. 26.2.3.1", ""), ("Cl. 26.2.1", "")]),
    ("IS 456:2000, Cl. 22.6.2.1 and 40.1", [("Cl. 22.6.2.1", ""), ("Cl. 40.1", "")]),
    ("IS 456:2000, Table 16 and Cl. 26.4.2.1", [("Table 16", ""), ("Cl. 26.4.2.1", "")]),
    ("IS 456:2000, Tables 12 and 13", [("Table 12", ""), ("Table 13", "")]),
    ("IS 456:2000, Cl. 23.2.1, Fig. 4", [("Cl. 23.2.1", ""), ("Fig. 4", "")]),
    ("IS 456:2000, Annex D-1.2, D-1.7", [("Annex D-1.2", ""), ("Annex D-1.7", "")]),
    ("IS 456:2000, Annex G-1.1(b), Cl. 26.5.1.1(a)", [("Annex G-1.1", "(b)"), ("Cl. 26.5.1.1", "(a)")]),
    ("IS 456:2000, Cl. 24.4, Annex D", [("Cl. 24.4", ""), ("Annex D", "")]),
    ("IS 456:2000, Section 34", [("Section 34", "")]),
    ("is456:2000, cl 26.5", [("Cl. 26.5", "")]),
    ("IS 456:2000", [("", "")]),
])
def test_references_split_into_the_clauses_they_cite(ref, expected):
    cits = parse_ref(ref)
    assert cits is not None
    assert [(c.designation, c.year) for c in cits] == [IS456] * len(expected)
    assert [(c.clause, c.detail) for c in cits] == expected


def test_other_standards_parts_and_editions():
    assert parse_ref("IS 875 (Part 1):1987") == [Citation("IS 875 (Part 1)", 1987)]
    assert parse_ref("SP 16:1980, Cl. 2.3.2") == [Citation("SP 16", 1980, "Cl. 2.3.2")]
    assert parse_ref("IS 1893 (Part 1/Sec 2):2016, Cl. 7.2")[0].standard == "IS 1893 (Part 1/Sec 2):2016"
    assert parse_ref("IS 1200 (Part 2)") == [Citation("IS 1200 (Part 2)", None)]
    assert parse_ref("IS 456:2000, Cl. 26.2.1, 26.2.1") == [Citation("IS 456", 2000, "Cl. 26.2.1")]


@pytest.mark.parametrize("label", ["Input", "Selected", "Geometry", "Statics", "Soil", "Practice", "Interpretation 96", "", "IS 2502 practice",
                                   "ISO 9001:2015", "IS 456:2000, foo", "IS 456:2000 Cl. 26.5", "IS 456:2000, Note 1", "IS 456:2000, (a)"])
def test_labels_that_cite_no_clause_are_not_citations(label):
    assert parse_ref(label) is None


def test_the_cpheeo_manuals_are_cited_as_standards():
    assert parse_ref("CPHEEO Water Supply Manual:1999, Table 2.1") == [Citation("CPHEEO Water Supply Manual", 1999, "Table 2.1")]
    cits = parse_ref("CPHEEO Water Supply Manual:1999, Cl. 2.2.7.4, 2.2.7.3")
    assert [(c.standard, c.clause) for c in cits] == [("CPHEEO Water Supply Manual:1999", "Cl. 2.2.7.4"), ("CPHEEO Water Supply Manual:1999", "Cl. 2.2.7.3")]
    assert [normalise_designation(x) for x in ["cpheeo water supply manual", "CPHEEO  Sewerage Manual"]] == [
        "CPHEEO Water Supply Manual", "CPHEEO Sewerage Manual"]
    assert split_standard("CPHEEO Water Supply Manual:1999") == ("CPHEEO Water Supply Manual", 1999)
    assert normalise_clause("table 2.1") == "Table 2.1" and normalise_clause("Table 5.3A") == "Table 5.3A"
    assert parse_ref("CPHEEO") is None  # the body alone names no manual


def test_the_standards_notified_for_sewage_treatment_plants_are_cited_as_a_standard():
    assert parse_ref("MoEFCC STP Standards:2017") == [Citation("MoEFCC STP Standards", 2017)]
    assert split_standard("MoEFCC STP Standards:2017") == ("MoEFCC STP Standards", 2017)
    assert normalise_designation("moefcc  stp standards") == "MoEFCC STP Standards"
    assert parse_ref("MoEFCC") is None and parse_ref("MoEFCC notification") is None  # the ministry alone names no standard


def test_clauses_and_designations_as_typed():
    assert [normalise_clause(x) for x in ["cl 26.5.1.1", "26.5.1.1(a)", "Clause 5", "table 19", "Fig 4", "figure 4", "annex g-1.1", "Annex D",
                                          "Section 34", "xyz", "Cl.", ""]] == [
        "Cl. 26.5.1.1", "Cl. 26.5.1.1", "Cl. 5", "Table 19", "Fig. 4", "Fig. 4", "Annex G-1.1", "Annex D", "Section 34", None, None, None]
    assert [normalise_designation(x) for x in ["is456", "IS 875 part 1", "IS 875 (PART-1)", "IRC:112", "  NBC   2016 "]] == [
        "IS 456", "IS 875 (Part 1)", "IS 875 (Part 1)", "IRC:112", "NBC 2016"]
    assert split_standard("IS 456:2000") == ("IS 456", 2000) and split_standard("IS 875 (Part 1):1987") == ("IS 875 (Part 1)", 1987)
    assert split_standard("IS 1200 (Part 2)") == ("IS 1200 (Part 2)", None) and split_standard("IRC:112-2020") == ("IRC:112-2020", None)


def test_clauses_sort_in_the_order_of_the_code():
    keys = ["Section 34", "Annex D-1.10", "Table 7A", "Fig. 4", "Annex D", "Cl. 26.10", "Table 7", "Annex D-1.2", "Cl. 5", "Cl. 26.2", "Odd"]
    assert sorted(keys, key=clause_sort_key) == ["Cl. 5", "Cl. 26.2", "Cl. 26.10", "Table 7", "Table 7A", "Fig. 4", "Annex D", "Annex D-1.2",
                                                 "Annex D-1.10", "Section 34", "Odd"]


def test_the_built_in_register_holds_every_standard_the_engines_cite():
    keys = [b.key for b in BUILT_IN]
    assert len(keys) == len(set(keys))
    assert set(CITED) <= set(keys), set(CITED) - set(keys)
    for b in BUILT_IN:
        assert b.status in STATUSES and b.kind in KINDS and b.title and b.used_for
        assert normalise_designation(b.designation) == b.designation
        for a in b.amendments:
            assert all(normalise_clause(c) == c for c in a.clauses)
    is456 = next(b for b in BUILT_IN if b.key == "IS 456:2000")
    assert is456.status == "current" and is456.reaffirmed == 2021 and [a.no for a in is456.amendments] == ["1", "2", "3", "4", "5", "6"]


def test_the_clause_index_files_each_clause_once_in_the_library_form():
    for std, clauses in CITED.items():
        for clause, (elements, uses) in clauses.items():
            assert clause == "" or normalise_clause(clause) == clause, (std, clause)
            assert elements, (std, clause)
            assert len(uses) == len(set(uses))
        assert list(clauses) == sorted(clauses, key=lambda c: clause_sort_key(c) if c else (-1, ()))


@pytest.mark.parametrize(("text", "no"), [
    ("6", "6"), (" No. 6 ", "6"), ("no 12", "12"), ("Amd 3", "3"), ("Amd. No. 3", "3"), ("Amdt No 4", "4"), ("Amendment No. 6", "6"),
    ("amendment 1", "1"), ("#2", "2"), ("7a", "7A"), ("", None), ("Nov 2001", None), ("six", None), ("No.", None), ("12345", None),
])
def test_an_amendment_number_as_a_register_writes_it(text, no):
    assert amendment_no(text) == no


def test_the_clauses_an_amendment_cell_lists():
    assert clause_list("Cl. 5.1; Cl. 17.5, 17.6") == ["Cl. 5.1", "Cl. 17.5", "Cl. 17.6"]
    assert clause_list("table 19; Annex D-1.2;; cl 5.1, Cl. 5.1") == ["Table 19", "Annex D-1.2", "Cl. 5.1"]
    assert clause_list("  ") == []
    with pytest.raises(ValueError, match="^the cement clause$"):
        clause_list("Cl. 5.1; the cement clause")


@pytest.mark.parametrize(("status", "checked_on", "today", "due"), [
    ("current", date(2025, 12, 7), date(2026, 12, 7), False),  # a year to the day: not yet
    ("current", date(2025, 12, 7), date(2026, 12, 8), True),
    ("under_revision", date(2025, 1, 1), date(2026, 12, 7), True),
    ("current", None, date(2026, 12, 7), True),  # relied on, and no date of the check
    ("current", date(2024, 2, 29), date(2025, 2, 28), False),  # 29 February: a year runs to 28 February
    ("current", date(2024, 2, 29), date(2025, 3, 1), True),
    ("not_checked", None, date(2026, 12, 7), False),  # says so itself
    ("superseded", date(2020, 1, 1), date(2026, 12, 7), False),  # stays superseded
    ("withdrawn", None, date(2026, 12, 7), False),
])
def test_a_status_wants_checking_again_a_year_after_its_check(status, checked_on, today, due):
    assert status_check_due(status, checked_on, today) is due


def test_the_built_in_register_dates_the_one_status_it_confirmed():
    dated = {b.key: b.checked_on for b in BUILT_IN if b.checked_on}
    assert dated == {"IS 456:2000": date(2026, 11, 16)}
    assert all(b.status == "not_checked" for b in BUILT_IN if b.key != "IS 456:2000")
