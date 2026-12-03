"""Running account bills (interpretation 119) and amounts in words, worked by hand."""

from decimal import Decimal as D

from app.modules.estimation.domain.billing import BillItem, make_bill
from app.modules.estimation.domain.money import rupees_in_words


def test_a_first_bill_with_premium_and_deductions():
    # 5.83 x 6544.15 = 38152.39 (38152.3945); 2.48 x 5210.4 = 12921.79 (12921.792); value 51074.18
    # premium 5 % = 2553.71 (2553.709); total 53627.89; SD 5 % = 2681.39, IT 2 % = 1072.56; net 49873.94, paid 49874
    b = make_bill([BillItem("a", D("5.83"), 6544.15), BillItem("b", D("2.48"), 5210.4)], 5.0, 0, [("SD", 5.0), ("IT", 2.0)])
    assert [ln.amount_upto for ln in b.lines] == [D("38152.39"), D("12921.79")]
    assert (b.value_upto, b.premium_upto, b.total_upto, b.this_bill) == (D("51074.18"), D("2553.71"), D("53627.89"), D("53627.89"))
    assert [d for _, _, d in b.deductions] == [D("2681.39"), D("1072.56")]
    assert (b.deducted, b.net, b.net_rounded) == (D("3753.95"), D("49873.94"), D("49874"))


def test_a_later_bill_settles_what_was_paid_and_a_change_of_rate():
    # b paid 2.48 at 5210.4 = 12921.79; now 2.48 at 5300 = 13144.00: this bill pays 222.21 for no new work
    b = make_bill([BillItem("a", D("9.14"), 6544.15, D("5.83"), D("38152.39")), BillItem("b", D("2.48"), 5300, D("2.48"), D("12921.79"))],
                  5.0, D("53627.89"), [("SD", 5.0), ("IT", 2.0)])
    assert [(ln.qty_this, ln.amount_this) for ln in b.lines] == [(D("3.31"), D("21661.14")), (D("0.00"), D("222.21"))]
    # value 72957.53; premium 3647.88 (3647.8765); total 76605.41; this bill 22977.52; deductions 1148.88 + 459.55
    assert (b.value_upto, b.premium_upto, b.total_upto, b.this_bill) == (D("72957.53"), D("3647.88"), D("76605.41"), D("22977.52"))
    assert (b.deducted, b.net, b.net_rounded) == (D("1608.43"), D("21369.09"), D("21369"))


def test_a_tender_below_the_estimate_and_a_bill_with_nothing_new():
    b = make_bill([BillItem("a", D("1.00"), 6544.15)], -3.5, 0, [])
    assert (b.premium_upto, b.total_upto, b.net_rounded) == (D("-229.05"), D("6315.10"), D("6315"))  # 229.04525
    again = make_bill([BillItem("a", D("1.00"), 6544.15, D("1.00"), D("6544.15"))], -3.5, D("6315.10"), [("SD", 5.0)])
    assert (again.lines[0].qty_this, again.this_bill, again.deducted, again.net_rounded) == (D("0.00"), D("0.00"), D("0.00"), D("0"))


def test_amounts_in_words_by_the_indian_grouping():
    assert rupees_in_words(0) == "Rupees zero only"
    assert rupees_in_words(7) == "Rupees seven only"
    assert rupees_in_words(19) == "Rupees nineteen only"
    assert rupees_in_words(40) == "Rupees forty only"
    assert rupees_in_words(101) == "Rupees one hundred one only"
    assert rupees_in_words(49874) == "Rupees forty-nine thousand eight hundred seventy-four only"
    assert rupees_in_words(100000) == "Rupees one lakh only"
    assert rupees_in_words(1234567) == "Rupees twelve lakh thirty-four thousand five hundred sixty-seven only"
    assert rupees_in_words(10_00_00_000) == "Rupees ten crore only"
    assert rupees_in_words(1_23_45_67_890) == "Rupees one hundred twenty-three crore forty-five lakh sixty-seven thousand eight hundred ninety only"
    assert rupees_in_words(-2500) == "Rupees minus two thousand five hundred only"
