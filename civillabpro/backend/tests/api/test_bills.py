"""Running account and final bills (EST-005): prepared from the checked entries of the measurement book, passed by a second
person, the last bill's figures carried into the next, and the book closed by the final bill. Figures worked by hand."""

from datetime import date, timedelta

from tests.conftest import register

DOC = {"items": [
    {"id": "a", "description": "Cement concrete M20 in footings", "unit": "cum", "rate": 6544.15, "quantity_mode": "direct", "quantity": 10.0},
    {"id": "b", "description": "Brick masonry in foundations", "unit": "cum", "rate": 5210.4, "quantity_mode": "direct", "quantity": 4.5},
]}
TODAY = date.today()
DEDUCTIONS = [{"label": "Security deposit", "pct": 5.0}, {"label": "Income tax", "pct": 2.0}]


def _day(n: int) -> str:
    return (TODAY - timedelta(days=n)).isoformat()


def _issued(client, team, project, doc=DOC):
    est = client.post(f"/api/v1/projects/{project['id']}/estimates", headers=team["engineer"], json={"title": "Foundations"}).json()
    assert client.put(f"/api/v1/estimates/{est['id']}", headers=team["engineer"], json={"title": "Foundations", "doc": doc}).status_code == 200
    assert client.post(f"/api/v1/estimates/{est['id']}/issue", headers=team["reviewer"]).status_code == 200
    return est


def _measure(client, team, est, item_id, lines, on, check=True):
    m = client.post(f"/api/v1/estimates/{est['id']}/measurement-book", headers=team["engineer"],
                    json={"item_id": item_id, "measured_on": on, "location": "Footings", "lines": lines})
    assert m.status_code == 201, m.text
    if check:
        assert client.post(f"/api/v1/mb-entries/{m.json()['id']}/check", headers=team["reviewer"]).status_code == 200
    return m.json()


def _bill(kind="running", upto=None, premium=5.0, deductions=DEDUCTIONS, notes=""):
    return {"kind": kind, "upto": upto or TODAY.isoformat(), "premium_pct": premium, "deductions": deductions, "notes": notes}


def test_a_running_bill_then_a_final_bill_worked_by_hand(client, team, project):
    est = _issued(client, team, project)
    bills = f"/api/v1/estimates/{est['id']}/bills"
    _measure(client, team, est, "a", [{"description": "F1 to F4", "nos": 4, "length": 1.8, "breadth": 1.8, "depth": 0.45}], _day(10))  # 5.83
    _measure(client, team, est, "b", [{"description": "Walls", "nos": 1, "length": 12.0, "breadth": 0.23, "depth": 0.9}], _day(5))  # 2.48
    e3 = _measure(client, team, est, "a", [{"description": "F9", "nos": 1, "length": 2.4, "breadth": 2.4, "depth": 0.6}], _day(0), check=False)

    assert client.post(bills, headers=team["viewer"], json=_bill()).status_code == 403
    assert client.post(bills, headers=team["engineer"], json=_bill(upto=(TODAY + timedelta(days=3)).isoformat())).status_code == 422
    r = client.post(bills, headers=team["engineer"], json=_bill(premium=0.0, deductions=[]))
    assert r.status_code == 201, r.text
    b1 = r.json()
    assert client.post(bills, headers=team["engineer"], json=_bill()).status_code == 409  # one draft at a time

    # the draft pays the checked entries up to its date; entry 3 is not checked yet
    assert (b1["number"], b1["status"], b1["entries"], b1["left_out"]) == (1, "draft", [1, 2], 1)
    # 5.83 x 6544.15 = 38152.39; 2.48 x 5210.4 = 12921.79; 51074.18
    f = b1["figures"]
    assert [(ln["no"], ln["qty_upto"], ln["qty_prev"], ln["qty_this"], ln["amount_upto"]) for ln in f["lines"]] == [
        ("1", 5.83, 0.0, 5.83, 38152.39), ("2", 2.48, 0.0, 2.48, 12921.79)]
    assert (f["value_upto"], f["this_bill"], f["net_rounded"]) == (51074.18, 51074.18, 51074.0)

    # a draft is changed; tender premium 5 % = 2553.71 (2553.709); total 53627.89; security deposit 5 % = 2681.39 (2681.3945),
    # income tax 2 % = 1072.56 (1072.5578); net 53627.89 - 3753.95 = 49873.94, paid as Rs 49,874
    b1 = client.put(f"/api/v1/bills/{b1['id']}", headers=team["engineer"], json=_bill(notes="First running account bill")).json()
    f = b1["figures"]
    assert (f["premium_upto"], f["total_upto"], f["total_prev"], f["previous_bill"], f["this_bill"]) == (2553.71, 53627.89, 0.0, None, 53627.89)
    assert [(d["label"], d["amount"]) for d in f["deductions"]] == [("Security deposit", 2681.39), ("Income tax", 1072.56)]
    assert (f["deducted"], f["net"], f["net_rounded"], b1["net"]) == (3753.95, 49873.94, 49874.0, 49874.0)
    assert f["words"] == "Rupees forty-nine thousand eight hundred seventy-four only"

    # passed by someone other than the one who prepared it; then frozen, and its entries billed
    assert client.post(f"/api/v1/bills/{b1['id']}/pass", headers=team["engineer"]).status_code == 403  # engineers do not pass
    passed = client.post(f"/api/v1/bills/{b1['id']}/pass", headers=team["reviewer"])
    assert passed.status_code == 200, passed.text
    passed = passed.json()
    assert (passed["status"], passed["passed_by_name"], passed["entries"], passed["figures"]) == ("passed", "Reviewer User", [1, 2], f)
    assert client.put(f"/api/v1/bills/{b1['id']}", headers=team["engineer"], json=_bill()).status_code == 409
    assert client.delete(f"/api/v1/bills/{b1['id']}", headers=team["engineer"]).status_code == 409
    assert client.post(f"/api/v1/bills/{b1['id']}/pass", headers=team["reviewer"]).status_code == 409
    book = client.get(f"/api/v1/estimates/{est['id']}/measurement-book", headers=team["viewer"]).json()
    assert [(m["billed"], m["bill_no"]) for m in book["entries"]] == [(True, 1), (True, 1), (False, None)]

    # nothing new checked: nothing to pay
    nothing = client.post(bills, headers=team["engineer"], json=_bill()).json()
    assert nothing["number"] == 2 and nothing["entries"] == [] and nothing["figures"]["this_bill"] == 0.0
    assert client.post(f"/api/v1/bills/{nothing['id']}/pass", headers=team["reviewer"]).status_code == 409
    assert client.put(f"/api/v1/bills/{nothing['id']}", headers=team["engineer"], json=_bill(upto=_day(20))).status_code == 422  # before bill 1
    assert client.delete(f"/api/v1/bills/{nothing['id']}", headers=team["engineer"]).status_code == 204

    # a revision raises the rate of item b to 5300; no bill while it is being revised
    client.post(f"/api/v1/estimates/{est['id']}/revise", headers=team["engineer"])
    assert client.post(bills, headers=team["engineer"], json=_bill()).status_code == 409
    doc = {"items": [DOC["items"][0], {**DOC["items"][1], "rate": 5300.0}]}
    client.put(f"/api/v1/estimates/{est['id']}", headers=team["engineer"], json={"title": "Foundations", "doc": doc})
    assert client.post(f"/api/v1/estimates/{est['id']}/issue", headers=team["reviewer"]).status_code == 200

    # a deduction found on checking, and the final bill: entry 3 not yet checked leaves it unpaid, so it is not passed
    _measure(client, team, est, "a", [{"description": "Pipe sleeve", "nos": 1, "length": 0.5, "breadth": 0.5, "depth": 0.6, "deduct": True}], _day(0))
    final = client.post(bills, headers=team["owner"], json=_bill("final")).json()
    assert (final["number"], final["entries"], final["left_out"]) == (2, [4], 1)
    assert client.post(f"/api/v1/bills/{final['id']}/pass", headers=team["reviewer"]).status_code == 409
    assert client.post(f"/api/v1/mb-entries/{e3['id']}/check", headers=team["reviewer"]).status_code == 200
    assert client.post(f"/api/v1/bills/{final['id']}/pass", headers=team["owner"]).status_code == 409  # prepared by the owner

    # a: 5.83 + 3.46 - 0.15 = 9.14, x 6544.15 = 59813.53, less 38152.39 paid = 21661.14
    # b: 2.48 at the new rate 5300 = 13144.00, less 12921.79 paid = 222.21: the change of rate settled in this bill
    # value 72957.53; premium 5 % 3647.88 (3647.8765); total 76605.41, less 53627.89 = 22977.52; deductions 1148.88 and
    # 459.55 (459.5504); net 21369.09, paid as Rs 21,369
    final = client.post(f"/api/v1/bills/{final['id']}/pass", headers=team["reviewer"]).json()
    f = final["figures"]
    assert (final["status"], final["entries"], final["left_out"]) == ("passed", [3, 4], 0)
    assert [(ln["qty_upto"], ln["qty_prev"], ln["qty_this"], ln["rate"], ln["amount_upto"], ln["amount_prev"], ln["amount_this"]) for ln in f["lines"]] == [
        (9.14, 5.83, 3.31, 6544.15, 59813.53, 38152.39, 21661.14), (2.48, 2.48, 0.0, 5300.0, 13144.0, 12921.79, 222.21)]
    assert (f["value_upto"], f["premium_upto"], f["total_upto"], f["total_prev"], f["previous_bill"]) == (72957.53, 3647.88, 76605.41, 53627.89, 1)
    assert (f["this_bill"], [d["amount"] for d in f["deductions"]], f["net"], f["net_rounded"]) == (22977.52, [1148.88, 459.55], 21369.09, 21369.0)

    # the final bill closes the book
    listed = client.get(bills, headers=team["viewer"]).json()
    assert [(b["number"], b["kind"], b["status"], b["net"]) for b in listed] == [(1, "running", "passed", 49874.0), (2, "final", "passed", 21369.0)]
    book = client.get(f"/api/v1/estimates/{est['id']}/measurement-book", headers=team["viewer"]).json()
    assert (book["open"], book["closed"], [m["bill_no"] for m in book["entries"]]) == (False, True, [1, 1, 2, 2])
    more = {"item_id": "a", "measured_on": TODAY.isoformat(), "location": "x", "lines": [{"description": "x", "nos": 1, "length": 1.0}]}
    assert client.post(f"/api/v1/estimates/{est['id']}/measurement-book", headers=team["engineer"], json=more).status_code == 409
    assert client.post(bills, headers=team["engineer"], json=_bill()).status_code == 409
    assert client.delete(f"/api/v1/estimates/{est['id']}", headers=team["engineer"]).status_code == 409

    pdf = client.get(f"/api/v1/bills/{final['id']}/bill.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    assert 'filename="final_bill_2_Foundations.pdf"' in pdf.headers["content-disposition"]
    pdf = client.get(f"/api/v1/bills/{b1['id']}/bill.pdf", headers=team["viewer"])
    assert 'filename="RA_bill_1_Foundations.pdf"' in pdf.headers["content-disposition"]
    log = [x["action"] for x in client.get("/api/v1/users/audit", headers=team["owner"]).json()]
    assert {"bill.prepared", "bill.changed", "bill.passed", "bill.deleted"} <= set(log)


def test_a_bill_waits_for_an_issued_estimate_and_pays_only_up_to_its_date(client, team, project):
    est = client.post(f"/api/v1/projects/{project['id']}/estimates", headers=team["engineer"], json={"title": "Draft"}).json()
    assert client.post(f"/api/v1/estimates/{est['id']}/bills", headers=team["engineer"], json=_bill()).status_code == 409

    est = _issued(client, team, project)
    _measure(client, team, est, "a", [{"description": "F1", "nos": 1, "length": 2.0, "breadth": 1.0, "depth": 0.5}], _day(10))  # 1.00
    _measure(client, team, est, "b", [{"description": "W1", "nos": 1, "length": 5.0, "breadth": 0.23, "depth": 1.0}], _day(2))  # 1.15
    b = client.post(f"/api/v1/estimates/{est['id']}/bills", headers=team["engineer"], json=_bill(upto=_day(5), premium=-3.5, deductions=[])).json()
    # only entry 1: 1.00 x 6544.15 = 6544.15; a tender 3.5 % below: -229.05 (229.04525); 6315.10, paid as Rs 6,315
    f = b["figures"]
    assert (b["entries"], b["left_out"], [ln["item_id"] for ln in f["lines"]]) == ([1], 0, ["a"])
    assert (f["value_upto"], f["premium_upto"], f["this_bill"], f["net_rounded"]) == (6544.15, -229.05, 6315.1, 6315.0)
    assert f["words"] == "Rupees six thousand three hundred fifteen only"
    # a final bill dated before entry 2 would leave it unpaid
    final = client.put(f"/api/v1/bills/{b['id']}", headers=team["engineer"], json=_bill("final", upto=_day(5))).json()
    assert final["left_out"] == 1
    assert client.post(f"/api/v1/bills/{b['id']}/pass", headers=team["reviewer"]).status_code == 409

    # bad input
    for bad in ({**_bill(), "premium_pct": 150}, {**_bill(), "deductions": [{"label": "", "pct": 5}]},
                {**_bill(), "deductions": [{"label": "x", "pct": -1}]}, {**_bill(), "kind": "advance"}, {**_bill(), "extra": 1}):
        assert client.put(f"/api/v1/bills/{b['id']}", headers=team["engineer"], json=bad).status_code == 422, bad


def test_bills_belong_to_their_organisation(client, team, project):
    est = _issued(client, team, project)
    _measure(client, team, est, "a", [{"description": "F1", "nos": 1, "length": 2.0, "breadth": 1.0, "depth": 0.5}], _day(1))
    b = client.post(f"/api/v1/estimates/{est['id']}/bills", headers=team["engineer"], json=_bill()).json()
    other = register(client, "o@other.example", "Other", "Other Owner")
    assert client.get(f"/api/v1/estimates/{est['id']}/bills", headers=other).status_code == 404
    assert client.post(f"/api/v1/estimates/{est['id']}/bills", headers=other, json=_bill()).status_code == 404
    assert client.get(f"/api/v1/bills/{b['id']}", headers=other).status_code == 404
    assert client.put(f"/api/v1/bills/{b['id']}", headers=other, json=_bill()).status_code == 404
    assert client.post(f"/api/v1/bills/{b['id']}/pass", headers=other).status_code == 404
    assert client.get(f"/api/v1/bills/{b['id']}/bill.pdf", headers=other).status_code == 404
    assert client.delete(f"/api/v1/bills/{b['id']}", headers=other).status_code == 404
    assert client.get(f"/api/v1/bills/{b['id']}", headers=team["viewer"]).status_code == 200


def test_deleting_the_project_removes_its_estimates_measurements_and_bills(client, team, project):
    """The project settings page says so; the foreign keys cascade on SQLite and PostgreSQL alike."""
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    from app.core.database import get_engine
    from app.modules.estimation.models import Bill, Estimate, EstimateRevision, MbEntry

    est = _issued(client, team, project)
    _measure(client, team, est, "a", [{"description": "F1", "nos": 1, "length": 1.8, "breadth": 1.8, "depth": 0.45}], _day(2))
    bill = client.post(f"/api/v1/estimates/{est['id']}/bills", headers=team["engineer"], json=_bill()).json()

    def rows():
        with Session(get_engine()) as db:
            return [db.scalar(select(func.count()).select_from(m)) for m in (Estimate, EstimateRevision, MbEntry, Bill)]

    assert all(n >= 1 for n in rows())
    assert client.delete(f"/api/v1/projects/{project['id']}", headers=team["owner"]).status_code == 204
    assert client.get(f"/api/v1/estimates/{est['id']}", headers=team["owner"]).status_code == 404
    assert client.get(f"/api/v1/bills/{bill['id']}", headers=team["owner"]).status_code == 404
    assert rows() == [0, 0, 0, 0]
