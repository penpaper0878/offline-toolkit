"""The water demand (WAT-002): the CPHEEO kernel's tables, the engine's branches, notes and checks, and a sweep. The arithmetic of each
stage is in the hand check (tests/handcheck/check_demand.py)."""

import random

import pytest
from pydantic import ValidationError

from app.engineering import cpheeo
from app.modules.water.domain.demand import IMPORT_POPULATIONS, DemandInput, design_water_demand


def _stages(*rows):
    return [{"year": y, "population": p, "floating": f} for y, p, f in rows]


def _checks(r):
    return {c["id"]: c for s in r["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}


def _flags(r):
    return " ".join(f["message"] for f in r["sheet"]["flags"])


def test_tables_2_2_and_2_3_fire_and_the_peak_factors():
    assert [cpheeo.per_capita(k) for k in ("stand_posts", "piped_no_sewers", "piped_sewers", "metro_sewers")] == [40, 70, 135, 150]
    assert cpheeo.FLOATING["bathing"][1] == 45 and cpheeo.INSTITUTIONS["hospital_large"][1:] == (450, "bed")
    assert cpheeo.fire_demand(100_000) == pytest.approx(1000) and cpheeo.fire_demand(1000) == pytest.approx(100)
    assert [cpheeo.peak_factor(p) for p in (1, 50_000, 50_001, 200_000, 200_001)] == [3.0, 3.0, 2.5, 2.5, 2.0]


def test_the_worked_example():
    r = design_water_demand(DemandInput())
    assert r["status"] == "ok" and (r["checks_passed"], r["checks_total"]) == (1, 1) and r["max_utilisation"] is None
    last = r["data"]["stages"][-1]
    assert last["net"] == pytest.approx(26_455_010) and last["average"] == pytest.approx(30_423_261.5)
    assert last["peak_lps"] == pytest.approx(2.5 * 30_423_261.5 / 86_400) and last["fire_kld"] == pytest.approx(1370.861, abs=1e-3)
    keys = {k["label"]: k["value"] for k in r["key_results"]}
    assert keys == {"Average daily demand in 2058": 30.423, "Peak flow in 2058": 880.3, "Fire demand in 2058": 1370.9,
                    "Average daily demand in 2028": 20.018, "Supply per head with losses": 161.9, "Peak factor in 2058": 2.5}
    assert r["bbs"] is None and r["drawing"] is None and r["quantities"] is None


@pytest.mark.parametrize(("inputs", "message"), [
    ({"stages": []}, "at least 1"),
    ({"stages": _stages(*((2020 + i, 1000, 0) for i in range(7)))}, "at most 6"),
    ({"stages": _stages((2040, 1000, 0), (2030, 1200, 0))}, "in order of their years"),
    ({"stages": _stages((2040, 1000, 0), (2040, 1200, 0))}, "in order of their years"),
    ({"losses_pct": 60}, "less than or equal to 50"),
    ({"supply_hours": 0}, "greater than or equal to 1"),
    ({"institutions": [{"kind": "zoo", "number": 1}]}, "Input should be"),
])
def test_inputs_out_of_bounds_are_refused(inputs, message):
    with pytest.raises(ValidationError) as exc:
        DemandInput.model_validate(inputs)
    assert message in str(exc.value)


def test_a_per_capita_supply_below_table_2_2_is_not_ok_and_above_is_used():
    low = design_water_demand(DemandInput(per_capita_lpcd=120))
    assert (_checks(low)["per_capita"]["lhs"], _checks(low)["per_capita"]["ok"], low["status"]) == (120, False, "not_ok")
    high = design_water_demand(DemandInput(per_capita_lpcd=150))
    assert high["status"] == "ok" and high["data"]["stages"][0]["domestic"] == pytest.approx(121091 * 150)


def test_an_entered_peak_factor_is_checked_against_the_largest_of_the_stages():
    stages = _stages((2030, 45_000, 0), (2055, 90_000, 0))
    r = design_water_demand(DemandInput(stages=stages, peak_factor=2.7))
    c = _checks(r)["peak_factor"]
    assert (c["lhs"], c["rhs"], c["ok"], r["status"]) == (2.7, 3.0, False, "not_ok")
    assert [s["factor"] for s in r["data"]["stages"]] == [2.7, 2.7]
    ok = design_water_demand(DemandInput(stages=stages, peak_factor=3.0))
    assert ok["status"] == "ok" and "peak_factor" not in _checks(design_water_demand(DemandInput(stages=stages)))


def test_intermittent_supply_takes_the_larger_factor_and_says_so():
    r = design_water_demand(DemandInput(supply_hours=8))
    assert [s["factor"] for s in r["data"]["stages"]] == [3.0, 3.0, 3.0] and "supplied for 8 hours" in _flags(r)
    r = design_water_demand(DemandInput(supply_hours=12))
    assert [s["factor"] for s in r["data"]["stages"]] == [2.5, 2.5, 2.5]
    assert "supplied for" not in _flags(design_water_demand(DemandInput()))


def test_fire_entered_or_none_and_the_note_for_a_small_town():
    entered = design_water_demand(DemandInput(fire="entered", fire_kld=750))
    assert entered["data"]["fire_kld"] == [750, 750, 750]
    none = design_water_demand(DemandInput(fire="none"))
    assert none["data"]["fire_kld"] == [0, 0, 0] and not any(k["label"].startswith("Fire") for k in none["key_results"])
    assert [s["name"] for s in none["charts"][0]["series"]] == ["Average daily demand", "Peak flow, as a daily volume"]
    small = design_water_demand(DemandInput(stages=_stages((2030, 20_000, 0)), institutions=[], bulk_kld=0))
    assert "communities larger than 50,000" in _flags(small) and small["charts"] == []
    assert "communities larger than 50,000" not in _flags(design_water_demand(DemandInput()))


def test_losses_other_than_15_per_cent_are_noted():
    assert "more than the 15 per cent" in _flags(design_water_demand(DemandInput(losses_pct=20)))
    assert "less than the 15 per cent" in _flags(design_water_demand(DemandInput(losses_pct=10)))
    zero = design_water_demand(DemandInput(losses_pct=0))
    assert all(s["losses"] == 0 and s["average"] == s["net"] for s in zero["data"]["stages"])


def test_institutions_at_rates_entered_and_no_floating_population():
    r = design_water_demand(DemandInput(institutions=[{"kind": "factory", "number": 200, "rate": 30}, {"kind": "cinema", "number": 400}],
                                        stages=_stages((2030, 80_000, 0), (2045, 95_000, 0)), bulk_kld=0))
    assert r["data"]["institutions"][0]["rate"] == 30 and r["data"]["institutions"][1]["rate"] == 15
    assert r["data"]["stages"][0]["institutional"] == 200 * 30 + 400 * 15
    assert all(s["floating_demand"] == 0 for s in r["data"]["stages"])
    titles = [i["title"] for s in r["sheet"]["sections"] for i in s["items"]]
    assert not any("Floating population" in t for t in titles)


def test_the_chart_and_the_source_of_the_populations():
    r = design_water_demand(DemandInput(population_source=""))
    chart = r["charts"][0]
    assert chart["x"]["year"] is True and [p[0] for p in chart["series"][0]["points"]] == [2028, 2043, 2058]
    assert chart["series"][0]["ink"] == "strong" and chart["series"][1]["dashed"] is True
    source = next(i for s in r["sheet"]["sections"] for i in s["items"] if i["title"] == "Source of the populations")
    assert source["value"] == "Entered"
    assert IMPORT_POPULATIONS["columns"] == {"year": "years", "population": "adopted"}
    schema = DemandInput.model_json_schema()
    assert schema["properties"]["stages"]["import_from"]["element_type"] == "population_forecast"


def test_a_sweep_of_towns_never_fails_and_the_peak_exceeds_the_average():
    rnd = random.Random(2058)
    kinds = list(cpheeo.PER_CAPITA)
    for _ in range(300):
        n = rnd.randint(1, 6)
        year, pop, stages = 2025, rnd.randint(500, 5_000_000), []
        for _ in range(n):
            stages.append({"year": year, "population": pop, "floating": rnd.choice([0, rnd.randint(0, pop // 10)])})
            year += rnd.randint(1, 15)
            pop = int(pop * rnd.uniform(1.0, 1.5)) + 1
        inp = DemandInput(stages=stages, town_kind=rnd.choice(kinds), losses_pct=rnd.uniform(0, 30), supply_hours=rnd.choice([24, 12, 6, 2]),
                          fire=rnd.choice(["cpheeo", "entered", "none"]), bulk_kld=rnd.uniform(0, 5000),
                          institutions=[{"kind": rnd.choice(list(cpheeo.INSTITUTIONS)), "number": rnd.randint(1, 5000)}
                                        for _ in range(rnd.randint(0, 4))])
        r = design_water_demand(inp)
        assert r["status"] == "ok"
        for s in r["data"]["stages"]:
            assert s["peak_lps"] > s["average_lps"] > 0 and s["with_fire"] >= s["average"] >= s["net"]


def test_the_lists_offered_to_other_designs_are_whole():
    """The years and figures another design takes (D94) are lists of one length, one per stage: a main takes `average_mld`, a
    reservoir `average_mld` and `fire_kld`."""
    r = design_water_demand(DemandInput())
    data = r["data"]
    lists = {k: data[k] for k in ("years", "average_mld", "peak_lps", "fire_kld")}
    assert {len(v) for v in lists.values()} == {3} and lists["years"] == [2028, 2043, 2058]
    assert lists["average_mld"] == [20.018, 24.803, 30.423] and lists["peak_lps"][2] == pytest.approx(880.3, abs=0.05)
