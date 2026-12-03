"""Earthwork and levelling course of footings (EST-007, interpretation 121)."""

import pytest

from app.modules.structural.domain.combined_footing import CombinedFootingInput, design_combined_footing
from app.modules.structural.domain.earthwork import basis, earthwork
from app.modules.structural.domain.footing import FootingInput, design_footing
from app.modules.structural.domain.strap_footing import StrapFootingInput, design_strap_footing


def test_without_a_founding_depth_only_the_levelling_course_is_measured():
    e = earthwork([(2000, 1500)], [], 1.35, [(300, 300, 450)], None)
    assert e.pcc_m3 == pytest.approx(2.3 * 1.8 * 0.075) and e.excavation_m3 is None and e.backfill_m3 is None
    assert set(e.quantities()) == {"pcc_m3"}
    assert "enter the founding depth" in basis(e, None)[1]


def test_excavation_and_backfill_by_hand():
    # a 2000 x 1500 x 450 pad founded at 1200 under a 300 x 400 column; a trench 300 wide and 1000 long beside it
    e = earthwork([(2000, 1500)], [(300, 1000)], 2.0 * 1.5 * 0.45, [(300, 400, 450)], 1200)
    plan = 2.3 * 1.8
    assert e.excavation_m3 == pytest.approx(plan * 1.275 + 0.3 * 1.0 * 1.2)
    assert e.backfill_m3 == pytest.approx(plan * 1.2 + 0.36 - 1.35 - 0.3 * 0.4 * 0.75)
    assert e.quantities() == {"pcc_m3": round(plan * 0.075, 3), "excavation_m3": round(e.excavation_m3, 3), "backfill_m3": round(e.backfill_m3, 3)}
    assert "1275 mm deep" in basis(e, 1200)[1]


def test_a_column_whose_base_is_at_the_ground_takes_nothing_from_the_backfill():
    e = earthwork([(1000, 1000)], [], 0.5, [(300, 300, 500)], 500)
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
