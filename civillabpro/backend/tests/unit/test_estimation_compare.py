"""The comparative statement of two revisions (EST-008, interpretation 122; the reasons, EST-012, interpretation 215)."""

from decimal import Decimal as D

from app.modules.estimation.domain.compare import RevFigures, RevItem, compare, reasons_for


def item(i, qty, rate, amount, unit="cum", desc=None, no=None):
    return RevItem(i, no or i, desc or f"Item {i}", unit, D(qty), D(rate), D(amount))


def figures(items, adds=(), rounded=None):
    sub = sum((it.amount for it in items), D(0))
    total = sub + sum((a[2] for a in adds), D(0))
    return RevFigures(list(items), list(adds), sub, total, D(rounded) if rounded is not None else total.quantize(D(1)))


def test_items_matched_by_identifier_in_the_later_order():
    a = figures([item("x", "2", "100", "200"), item("y", "1", "50", "50"), item("z", "3", "10", "30")])
    b = figures([item("z", "3", "10", "30"), item("w", "1", "5", "5"), item("x", "2.5", "100", "250")])
    c = compare(a, b)
    assert [(ln.item_id, ln.kind) for ln in c.lines] == [("z", "unchanged"), ("w", "added"), ("x", "changed"), ("y", "omitted")]
    assert c.counts == {"added": 1, "omitted": 1, "changed": 1, "unchanged": 1}
    assert (c.excess, c.saving) == (D("55"), D("50"))
    assert c.lines[2].quantity_change == D("0.5") and c.lines[2].rate_change == 0


def test_a_change_of_unit_is_shown_without_a_difference():
    a = figures([item("s", "527.9", "96.75", "51074.33", unit="kg")])
    b = figures([item("s", "0.528", "98350", "51928.80", unit="t")])
    ln = compare(a, b).lines[0]
    assert ln.kind == "changed" and ln.quantity_change is None and ln.rate_change is None and ln.excess == D("854.47")
    same = compare(figures([item("s", "1", "2", "2", unit="cum")]), figures([item("s", "1", "3", "3", unit="m3")])).lines[0]
    assert same.quantity_change == 0 and same.rate_change == 1  # cum and m3 are one unit


def test_a_description_alone_changed_is_a_change_with_no_money():
    ln = compare(figures([item("a", "1", "1", "1", desc="Old")]), figures([item("a", "1", "1", "1", desc="New")])).lines[0]
    assert ln.kind == "changed" and ln.change == 0 and ln.excess == ln.saving == 0


def test_additions_matched_by_label():
    a = figures([item("a", "1", "1000", "1000")], [("Contingencies", 3.0, D("30")), ("GST", 18.0, D("180"))])
    b = figures([item("a", "1", "1000", "1000")], [("WCE", 2.0, D("20")), ("contingencies ", 5.0, D("50"))])
    rows = compare(a, b).abstract
    assert [(r.label, r.a, r.b, r.pct_a, r.pct_b) for r in rows[1:-2]] == [
        ("WCE", None, D("20"), None, 2.0), ("contingencies ", D("30"), D("50"), 3.0, 5.0), ("GST", D("180"), None, 18.0, None)]
    assert rows[0].label == "Sub-total" and rows[-1].label == "Say (rounded to the rupee)"
    assert sum((r.excess - r.saving for r in rows[1:-2]), D(0)) == rows[-2].change  # with the sub-total unchanged


def test_percentage_change_of_the_figure_carried():
    c = compare(figures([item("a", "1", "96927", "96927")]), figures([item("a", "1", "120434", "120434")]))
    assert c.change == 23507 and c.change_pct == D("24.25")
    assert compare(figures([], rounded=0), figures([item("a", "1", "5", "5")])).change_pct is None  # from nothing
    assert compare(figures([item("a", "3", "1", "3")]), figures([item("a", "2", "1", "2")])).change_pct == D("-33.33")


def test_the_reasons_shown_against_each_deviation():
    a = figures([item("x", "2", "100", "200"), item("y", "1", "50", "50"), item("z", "3", "10", "30")])
    b = figures([item("z", "3", "10", "30"), item("w", "1", "5", "5"), item("x", "2.5", "100", "250")])
    lines = compare(a, b).lines
    given = {1: {"x": "More footings.", "z": "Not changed after all.", "y": "  "}, 2: {"w": " Owner's change. ", "y": "Done by others."}}
    # over one revision, the reason alone; a line that did not change shows none, and a blank reason is none
    assert reasons_for(lines, 0, 1, given) == {"x": "More footings."}
    # over two, each named by its revision; a revision not held (not kept) gives nothing
    assert reasons_for(lines, 0, 2, given) == {"x": "R1: More footings.", "w": "R2: Owner's change.", "y": "R2: Done by others."}
    assert reasons_for(lines, 0, 2, {2: given[2]}) == {"w": "R2: Owner's change.", "y": "R2: Done by others."}
    both = {1: {"x": "More footings."}, 2: {"x": "And a deeper one."}}
    assert reasons_for(lines, 0, 2, both) == {"x": "R1: More footings.; R2: And a deeper one."}
