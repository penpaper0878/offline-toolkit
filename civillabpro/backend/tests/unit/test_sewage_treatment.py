"""The sewage treatment plant (SEW-010): the manual's and the notification's values, the kernels' physics, the worked example, the
refusals and the stops, the plant's year, the sewage's strength, the screens, the grit channels and their weirs, primary settling, the
activated sludge, the air, the secondary tanks, the effluent against the standards, the capacity, the figures it takes from a saved
sewer network, and a sweep. The arithmetic of every case is in the hand check (tests/handcheck/check_sewage_treatment.py)."""

import json
import math
import random

import pytest
from pydantic import ValidationError

from app.engineering import activated_sludge as asp
from app.engineering import cpheeo_sewerage as cps
from app.engineering import discharge
from app.engineering import unit_processes as up
from app.modules.sewerage.domain import network
from app.modules.sewerage.domain import sewage_treatment as st
from app.modules.sewerage.domain.sewage_treatment import IMPORT_NETWORK, TreatmentInput, design_sewage_treatment_plant
from app.modules.structural.domain.registry import ELEMENTS

CONVENTIONAL = {"process": "conventional", "mlss_mgl": 2800.0, "srt_d": 6.0, "nitrified_mgl": 0.0}


def _checks(r):
    return {c["id"]: c for s in r["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}


def _failed(r):
    return sorted(cid for cid, c in _checks(r).items() if not c["ok"])


def _flags(r):
    return " ".join(f["message"] for f in r["sheet"]["flags"])


def _steps(r):
    return {i["title"]: i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"}


def test_the_manuals_and_the_notifications_values():
    assert cps.DESIGN_PERIOD_TREATMENT == 15 and (cps.SCREEN_VELOCITY_MAX, cps.SCREEN_APPROACH_MIN) == (1.2, 0.3)
    assert cps.GRIT_VELOCITY == (0.15, 0.3) and cps.PRIMARY_SOR == (50.0, 120.0) and cps.PRIMARY_DETENTION_H == (1.5, 2.5)
    assert (cps.PRIMARY_WEIR, cps.SECONDARY_WEIR) == (125.0, 185.0)
    conv, ext = cps.PROCESSES["conventional"], cps.PROCESSES["extended"]
    assert (conv.mlss, conv.fm, conv.hrt, conv.srt, conv.return_max) == ((1500.0, 3000.0), (0.3, 0.4), (4.0, 6.0), (5.0, 8.0), 0.5)
    assert (ext.mlss, ext.fm, ext.hrt, ext.srt, ext.return_max) == ((3000.0, 5000.0), (0.1, 0.18), (12.0, 24.0), (20.0, 30.0), 1.5)
    assert (conv.sor, conv.solids, ext.sor, ext.solids) == ((35.0, 50.0), (140.0, 210.0), (15.0, 35.0), (120.0, 170.0))
    assert discharge.CODE == "MoEFCC STP Standards:2017" == st.DISCHARGE and st.CODE_BASIS == (cps.CODE, discharge.CODE)
    assert discharge.AREAS["metro"][1:] == (20.0, 50.0) and discharge.AREAS["other"][1:] == (30.0, 100.0)
    assert discharge.FAECAL_COLIFORMS == 1000.0 and discharge.PH == (6.5, 9.0)


def test_a_grains_settling_velocity_by_its_drag():
    nu = 1.0034e-6
    v, re, cd = up.settling_velocity(0.2e-3, 2.65, nu)
    assert 0.02 < v < 0.03 and 1 < re < 10 and cd == pytest.approx(24 / re + 3 / math.sqrt(re) + 0.34)  # transitional, a few cm/s
    assert v * v == pytest.approx(4 * 9.81 * 1.65 * 0.2e-3 / (3 * cd))
    fine, re_f, _ = up.settling_velocity(0.01e-3, 2.65, nu)  # a silt: Stokes' law
    assert re_f < 0.01 and fine == pytest.approx(9.81 * 1.65 * 1e-10 / (18 * nu), rel=0.01)
    assert up.settling_velocity(0.15e-3, 2.65, nu)[0] < v


def test_a_screens_head_loss_and_the_proportional_weir():
    assert up.kirschmer_loss(2.42, 0.01, 0.02, 0.6, 90) == pytest.approx(2.42 * 0.5 ** (4 / 3) * 0.36 / 19.62)
    assert up.kirschmer_loss(2.42, 0.01, 0.02, 0.6, 30) == pytest.approx(up.kirschmer_loss(2.42, 0.01, 0.02, 0.6, 90) / 2)
    assert up.screen_loss(1.2, 0.6) == pytest.approx((1.44 - 0.36) / (19.62 * 0.6)) and up.screen_loss(1.2, 0.6, 0.7) < up.screen_loss(1.2, 0.6)
    b = up.sutro_base(0.4, 0.3, 0.05)
    for depth in (0.05, 0.2, 0.6):  # the channel's velocity is the same at every depth
        assert up.sutro_flow(b, 0.05, depth + 0.05 / 3) == pytest.approx(0.4 * 0.3 * depth)
    assert up.sutro_width(b, 0.05, 0.0) == b and up.sutro_width(b, 0.05, 0.05) == pytest.approx(b / 2)
    assert up.sutro_width(b, 0.05, 5.0) < 0.07 * b


def test_the_activated_sludges_kinetics_oxygen_and_air():
    assert asp.oxygen_saturation(20.0) == pytest.approx(9.09, abs=0.01) and asp.oxygen_saturation(30.0) == pytest.approx(7.56, abs=0.01)
    assert asp.oxygen_saturation(10.0) == pytest.approx(11.29, abs=0.01)  # as tabulated in Standard Methods
    s = asp.effluent_bod(60, 5, 0.6, 0.06, 25)
    assert s == pytest.approx(60 * 2.5 / 72.5) and 1 / 25 == pytest.approx(0.6 * 5 * s / (60 + s) - 0.06)  # the growth balance
    assert asp.washout_srt(60, 5, 0.6, 0.06, 250) == pytest.approx(1 / (0.6 * 5 * 250 / 310 - 0.06))
    assert asp.washout_srt(60, 0.1, 0.6, 0.06, 5) == math.inf  # cells that cannot grow on so weak a sewage
    v = asp.aeration_volume(1000, 250, 2, 2800, 0.6, 0.06, 25)
    assert 2800 * v / 25 / 1000 == pytest.approx(asp.cells_grown(1000, 250, 2, 0.6, 0.06, 25))  # the cells wasted are those grown
    carbon, nitrogen = asp.oxygen_demand(1000, 250, 2, 50, 25)
    assert carbon == pytest.approx(248 / 0.68 - 71) and nitrogen == pytest.approx(114.25)
    assert asp.standard_oxygen(100, 9.09, 9.09, 0, 1, 1, 20) == pytest.approx(100)
    assert asp.air_for_oxygen(1.0, 1.0) == pytest.approx(1 / 0.2793, rel=1e-3)
    assert asp.blower_power(1.0, 20, 1.0, 0.7) == 0 and asp.blower_power(1.0, 20, 1.5, 0.7) == pytest.approx(
        0.287 * 293.15 * (1.5 ** 0.283 - 1) / (0.283 * 0.7))
    assert asp.at_temperature(5, 20) == 5 and asp.at_temperature(5, 10) == pytest.approx(5 / 1.04 ** 10)



def test_the_sheet_prints_the_constants_the_kernels_compute_with():
    """A constant written into an equation's text must be the kernel's: the blower's exponent once read 0.2857 while the kernel took
    0.283."""
    steps = _steps(design_sewage_treatment_plant(TreatmentInput(temperature_c=15.0)))
    blower = steps["Power of a blower, the air compressed adiabatically"]
    assert f"n = {asp.AIR_EXPONENT:g}" in blower["eq"] and f"^{asp.AIR_EXPONENT:g} - 1) / ({asp.AIR_EXPONENT:g} x" in blower["sub"]
    assert f"R = {asp.AIR_GAS:g}" in blower["eq"]
    assert f"{asp.THETA_KINETICS:g}^(T - 20)" in steps["Greatest rate of use at 15 °C"]["eq"]
    assert f"{asp.THETA_KINETICS:g}^(T - 20)" in steps["Endogenous decay at 15 °C"]["eq"]
    assert f"{asp.THETA_TRANSFER:g}^(T_w - 20)" in steps["Oxygen to transfer at the standard conditions, the average"]["eq"]
    assert f"x {asp.AIR_DENSITY:g} x {asp.AIR_OXYGEN:g})" in steps["Air at the standard conditions, the average"]["eq"]
    assert f"(1000 x {asp.BOD_ULTIMATE:g}) - {asp.O2_PER_CELLS:g} P_x" in steps["Oxygen for the BOD removed, less the cells grown's"]["eq"]
    assert f"O_n = {asp.O2_PER_N:g} Q N" in steps["Oxygen for the nitrification"]["eq"]
    effluent = steps["BOD of the effluent's suspended solids, 65 per cent of them biodegradable cells"]["eq"]
    assert f"{asp.SOLIDS_BIODEGRADABLE:g} x {asp.O2_PER_CELLS:g} x {asp.BOD_ULTIMATE:g} X_e" in effluent
    assert f"C_d = {up.SUTRO_CD:g}" in steps["Base width of the weir, holding the channel's velocity at every flow"]["eq"]
    assert f"x {up.SCREEN_CLOGGED:g})" in steps["Head lost half clogged, the openings as an orifice"]["sub"]
    assert f"x {up.SCREEN_CLOGGED:g} h_max" in steps["Width for the head loss allowed half clogged, the velocity through the openings doubled"]["eq"]

def test_the_worked_example():
    r = design_sewage_treatment_plant(TreatmentInput())
    assert r["status"] == "ok" and (r["checks_passed"], r["checks_total"]) == (30, 30) and r["max_utilisation"] is None
    assert r["element_type"] == "sewage_treatment_plant" and r["engine_version"] == "1.0.0"
    assert r["code_basis"] == ["CPHEEO Sewerage Manual:2013", "MoEFCC STP Standards:2017"]
    keys = {k["label"]: k["value"] for k in r["key_results"]}
    assert keys == {"Design flow, 2043": 0.789, "Aeration tanks": "2 of 10.8 x 5.4 x 4 m", "Secondary tanks": "2 of 6.6 m dia",
                    "Air at the peak": 1144, "Effluent BOD": 14.6, "Capacity": 0.793}
    d = r["data"]
    assert d["plant_year"] == 2043 and d["average_flow"] == pytest.approx(788.832) and d["population"] == 7276.5
    assert (round(d["bod"], 1), round(d["tss"], 1)) == (276.7, 369.0) and d["primary"] is None
    assert (d["screens"]["width"], d["screens"]["approach"]) == (0.3, 0.35) and round(d["screens"]["loss_clogged"], 3) == 0.06
    g = d["grit"]
    assert (g["width"], g["length"], round(g["depth"], 3), round(g["settling"] * 1000, 1)) == (0.35, 7.2, 0.26, 16.4)
    assert (round(d["weir"]["base"], 3), round(d["weir"]["crest"], 3)) == (0.171, 0.017)
    a = d["aeration"]
    assert (a["length"], a["width"], round(a["volume"], 1), round(a["hrt"], 1), round(a["fm"], 3), round(a["s"], 2)) == (
        10.8, 5.4, 466.6, 14.2, 0.134, 2.07)
    assert round(d["sludge"]["ratio"], 2) == 0.54 and round(a["sludge"], 1) == 65.0 and round(d["sludge"]["waste_flow"], 2) == 4.93
    assert round(d["air"]["aor"]) == 335 and round(d["air"]["power"], 1) == 18.7 and d["air"]["motor"] == 22.0
    assert d["secondary"]["diameter"] == 6.6 and round(d["secondary"]["sor_peak"], 1) == 34.5
    assert round(d["effluent"]["bod"], 1) == 14.6 and (d["effluent"]["bod_limit"], d["effluent"]["tss_limit"]) == (30.0, 100.0)
    cap = d["capacity"]
    assert cap["governing"] == "aeration tanks' volume" and round(cap["flow"], 3) == 0.793 and round(cap["year"], 1) == 2043.3
    assert round(cap["extension"], 3) == 0.166
    titles = [s["title"] for s in r["sheet"]["sections"]]
    assert titles == ["Inflow", "Sewage", "Screens", "Grit chambers", "Proportional weir", "Aeration tanks", "Return and waste sludge",
                      "Oxygen and air", "Secondary settling", "Effluent", "Capacity"]
    checks = _checks(r)
    assert checks["design_period"]["ref"] == cps.CODE and checks["effluent_bod"]["ref"] == discharge.CODE
    assert checks["grit_velocity_high"]["util"] is None and checks["grit_length"]["util"] is not None
    flags = _flags(r)
    assert "loads a head a day and the kinetic coefficients are illustrative" in flags and "disinfected after the secondary tanks" in flags
    assert _steps(r)["Coefficients at the sewage's coldest, 20 °C, as entered"]["value"] == "no correction"
    charts = {c["id"]: c for c in r["charts"]}
    assert list(charts) == ["capacity", "weir"]
    inflow, capacity, year = charts["capacity"]["series"]
    assert inflow["points"] == [[2028, pytest.approx(0.618883)], [2058, pytest.approx(0.958781)]] and year["points"] == [[2043, 0.788832]]
    assert capacity["points"][0][1] == pytest.approx(cap["flow"], abs=1e-6) and "set by the aeration tanks' volume" in charts["capacity"]["note"]
    edge = charts["weir"]["series"][0]["points"]
    assert edge[0][0] == pytest.approx(-edge[-1][0]) and min(p[1] for p in edge) == 0.0 and charts["weir"]["x"]["from_zero"] is False
    json.dumps(r, allow_nan=False)


@pytest.mark.parametrize(("inputs", "message"), [
    ({"design_year": 2028}, "design year must come after the first"),
    ({"plant_year": 2060}, "must lie within the first and design years, 2028 to 2058"),
    ({"present_peak_lps": 7.0}, "A peak flow cannot be less than the average"),
    ({"svi": 300.0}, "must be thicker than the MLSS"),
    ({"srt_d": 0.3}, "too short for the cells to grow at 20 °C: enter more than 0.34 days"),
    ({"do_mgl": 4.0, "air_temperature_c": 45.0, "site_level_m": 3000.0}, "must be below its saturation"),
    ({"diffuser_height_m": 2.0, "aeration_depth_m": 2.0}, "must lie below the water"),
])
def test_inputs_out_of_bounds_are_refused(inputs, message):
    with pytest.raises(ValidationError, match=message):
        TreatmentInput(**inputs)


def test_the_stops():
    waste = design_sewage_treatment_plant(TreatmentInput(effluent_tss_mgl=100.0))
    assert waste["status"] == "stopped" and "no sludge is left to waste" in waste["stop_message"] and waste["charts"] == []
    weak = design_sewage_treatment_plant(TreatmentInput(strength="measured", bod_mgl=1.0, tss_mgl=5.0))
    assert weak["status"] == "stopped" and "2.1 mg/L of soluble BOD, no less than the 1.0 mg/L" in weak["stop_message"]
    assert all(json.dumps(x, allow_nan=False) for x in (waste, weak))  # the washout's infinite age is never written


def test_the_plant_is_for_fifteen_years_on_unless_entered_and_then_checked():
    blank = design_sewage_treatment_plant(TreatmentInput())
    assert _steps(blank)["Year the plant is for, the manual's design period of a treatment plant on"]["value"] == "2043"
    soon = design_sewage_treatment_plant(TreatmentInput(plant_year=2035))
    assert soon["data"]["plant_year"] == 2035 and _failed(soon) == ["design_period"] and soon["status"] == "not_ok"
    assert soon["data"]["average_flow"] < blank["data"]["average_flow"]
    short = design_sewage_treatment_plant(TreatmentInput(design_year=2040))  # fewer than 15 years: the plant is for the design year
    assert short["data"]["plant_year"] == 2040 and "design_period" in _failed(short)


def test_the_sewages_strength_per_head_or_measured_and_the_temperature():
    per_head = design_sewage_treatment_plant(TreatmentInput())["data"]
    assert per_head["bod_load"] == pytest.approx(30 * 7276.5 / 1000) and per_head["bod"] == pytest.approx(1000 * per_head["bod_load"] / 788.832)
    measured = design_sewage_treatment_plant(TreatmentInput(strength="measured", bod_mgl=220.0, tss_mgl=260.0, temperature_c=15.0))
    d = measured["data"]
    assert d["population"] is None and d["bod"] == 220.0 and d["tss_load"] == pytest.approx(260 * 788.832 / 1000)
    steps = _steps(measured)
    assert steps["Greatest rate of use at 15 °C"]["value"] == pytest.approx(5 / 1.04 ** 5)
    assert steps["Endogenous decay at 15 °C"]["value"] == pytest.approx(0.06 / 1.04 ** 5, abs=1e-6)
    assert d["grit"]["settling"] < per_head["grit"]["settling"]  # colder, more viscous
    assert "The kinetic coefficients are illustrative" in _flags(measured) and "loads a head a day" not in _flags(measured)


def test_the_screens_are_sized_for_the_velocity_and_the_loss_half_clogged():
    small = design_sewage_treatment_plant(TreatmentInput())["data"]["screens"]
    assert small["width"] == 0.3 and max(small["width_velocity"], small["width_loss"]) < 0.3  # the least width of a channel
    big = design_sewage_treatment_plant(TreatmentInput(present_average_lps=80.0, present_peak_lps=200.0, design_average_lps=130.0,
                                                       design_peak_lps=310.0, population_first=60000, population_design=95000, screens=2,
                                                       grit_channels=2, depth_max_m=0.6))
    s = big["data"]["screens"]
    assert s["width_loss"] > 0.3 > s["width_velocity"] and s["width"] == 0.45 and s["loss_clogged"] <= 0.15
    narrow = design_sewage_treatment_plant(TreatmentInput(screen_width_m=0.15))
    assert _failed(narrow) == ["screen_loss"] and narrow["data"]["screens"]["width"] == 0.15
    standby = design_sewage_treatment_plant(TreatmentInput(screens_standby=0, grit_standby=0, blowers_standby=0))
    assert _failed(standby) == ["blowers_standby", "grit_standby", "screens_standby"]


def test_the_grit_channels_velocity_is_held_by_their_weirs():
    r = design_sewage_treatment_plant(TreatmentInput())
    d = r["data"]
    assert d["screens"]["approach"] == pytest.approx(0.3 * 0.35 / 0.3)  # the same at every flow: the weir holds the depth
    profile = d["weir"]["profile"]
    assert len(profile) == 14 and all(x2 < x1 for (_, x1), (_, x2) in zip(profile[1:], profile[2:], strict=False))
    assert up.sutro_flow(d["weir"]["base"], 0.05, d["weir"]["head_peak"]) == pytest.approx(d["peak_flow"])
    fast = design_sewage_treatment_plant(TreatmentInput(grit_velocity=0.4))
    assert _failed(fast) == ["grit_velocity_high"] and fast["data"]["grit"]["width"] < d["grit"]["width"]
    slow = design_sewage_treatment_plant(TreatmentInput(grit_velocity=0.12))
    assert "grit_velocity_low" in _failed(slow)
    high = design_sewage_treatment_plant(TreatmentInput(weir_base_m=0.15))
    assert _failed(high) == ["weir_base"]
    short = design_sewage_treatment_plant(TreatmentInput(grit_length_m=5.0, grit_width_m=0.25))
    assert set(_failed(short)) >= {"grit_depth", "grit_length"}


def test_the_conventional_process_with_primary_settling():
    r = design_sewage_treatment_plant(TreatmentInput(**CONVENTIONAL, standard="metro"))
    assert r["status"] == "ok" and r["checks_total"] == 35 and "Primary settling" in [s["title"] for s in r["sheet"]["sections"]]
    p = r["data"]["primary"]
    assert p["diameter"] == 3.6 and p["bod"] == pytest.approx(r["data"]["bod"] * 0.7) and r["data"]["aeration"]["s0"] == p["bod"]
    keys = {k["label"]: k["value"] for k in r["key_results"]}
    assert keys["Primary tanks"] == "2 of 3.6 m dia" and r["data"]["effluent"]["bod_limit"] == 20.0
    table = [i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "table" and i["title"] == "Sludge to the sludge works"][0]
    assert [row[0] for row in table["rows"]] == ["Primary sludge", "Waste activated sludge"]
    small = design_sewage_treatment_plant(TreatmentInput(**CONVENTIONAL, primary_diameter_m=3.0, primary_depth_m=2.0))
    assert _failed(small) == ["primary_detention_low", "primary_sor", "primary_sor_peak"]
    long_age = design_sewage_treatment_plant(TreatmentInput(process="conventional", mlss_mgl=2500.0, srt_d=8.0))
    assert _failed(long_age) == ["fm_low", "hrt_high"]
    extended_inputs = design_sewage_treatment_plant(TreatmentInput(process="conventional"))  # the worked example's MLSS and age
    assert {"mlss_high", "srt_high"} <= set(_failed(extended_inputs))


def test_the_return_ratio_the_effluent_and_the_standards():
    bad = design_sewage_treatment_plant(TreatmentInput(svi=250.0))
    assert _failed(bad) == ["return_ratio"] and bad["data"]["sludge"]["ratio"] == pytest.approx(3500 / 500)
    strict = design_sewage_treatment_plant(TreatmentInput(standard="consent", bod_limit_mgl=10.0, tss_limit_mgl=10.0))
    assert _failed(strict) == ["effluent_bod", "effluent_tss"] and _checks(strict)["effluent_bod"]["ref"] == "Input"
    metro = design_sewage_treatment_plant(TreatmentInput(standard="metro"))
    assert metro["status"] == "ok" and _checks(metro)["effluent_bod"]["rhs"] == 20.0
    thick = design_sewage_treatment_plant(TreatmentInput(mlss_mgl=5000.0, srt_d=20.0))
    assert _failed(thick) == ["hrt_low"] and thick["data"]["capacity"]["governing"] == "aeration tanks' detention"
    d = design_sewage_treatment_plant(TreatmentInput())["data"]
    assert d["effluent"]["bod"] == pytest.approx(d["aeration"]["s"] + 0.65 * 1.42 * 0.68 * 20)


def test_the_capacity_is_the_first_check_bound_by_the_flow():
    sized = design_sewage_treatment_plant(TreatmentInput())["data"]["capacity"]
    assert sized["governing"] == "aeration tanks' volume" and 1 < sized["factor"] < 1.01  # the tanks sized for the flow, to 0.1 m
    small_tanks = design_sewage_treatment_plant(TreatmentInput(plant_year=2058, secondary_diameter_m=5.0))
    cap = small_tanks["data"]["capacity"]
    assert cap["governing"] == "secondary tanks' surface loading at the peak" and cap["factor"] < 1 and cap["extension"] > 0
    existing = design_sewage_treatment_plant(TreatmentInput(aeration_width_m=6.0, aeration_length_m=11.5, secondary_diameter_m=7.5,
                                                            grit_length_m=9.0))
    c = existing["data"]["capacity"]
    assert existing["status"] == "ok" and c["factor"] > 1.1 and c["governing"] == "grit channels' depth"
    steps = _steps(existing)
    assert steps["Width of a tank"]["ref"] == "Input" and steps["Length of a tank"]["value"] == 11.5
    assert existing["data"]["aeration"]["volume"] == pytest.approx(2 * 6 * 11.5 * 4)
    too_small = design_sewage_treatment_plant(TreatmentInput(aeration_width_m=5.0, aeration_length_m=10.0))
    assert _failed(too_small) == ["aeration_volume"] and too_small["data"]["capacity"]["governing"] == "aeration tanks' volume"
    ample = design_sewage_treatment_plant(TreatmentInput(plant_year=2058, grit_width_m=0.5, grit_length_m=16.0, depth_max_m=0.5,
                                                         aeration_width_m=8.0, aeration_length_m=16.0, secondary_tanks=3,
                                                         secondary_diameter_m=8.0))
    a = ample["data"]["capacity"]
    assert a["flow"] > 0.0864 * 11.097 and a["year"] is None and a["extension"] == 0.0
    assert "the inflow does not reach it by 2058" in ample["charts"][0]["note"]


def test_the_figures_it_takes_from_a_saved_sewer_network():
    schema = TreatmentInput.model_json_schema()["properties"]
    assert schema["inflow_source"]["import_from"] == IMPORT_NETWORK and IMPORT_NETWORK["element_type"] == network.ELEMENT_TYPE
    assert schema["plant_year"]["blank"] == "15 years on" and schema["primary_tanks"]["show_if"] == {"process": "conventional"}
    assert schema["bod_mgl"]["show_if"] == {"strength": "measured"} and schema["bod_limit_mgl"]["show_if"] == {"standard": "consent"}
    data = network.design_sewer_network(network.SewerNetworkInput())["data"]
    taken = {field: data[key] for field, key in IMPORT_NETWORK["fields"].items()}
    assert set(IMPORT_NETWORK["fields"]) <= set(TreatmentInput.model_fields)
    defaults = TreatmentInput()
    assert all(getattr(defaults, field) == value for field, value in taken.items())  # the worked example is the network's outfall
    assert taken["population_first"] == round(0.6444 * taken["population_design"])
    r = design_sewage_treatment_plant(TreatmentInput(inflow_source=""))
    assert _steps(r)["Source of the inflow"]["value"] == "Entered"


def test_the_registry_entry():
    spec = ELEMENTS["sewage_treatment_plant"]
    assert spec.discipline == "sewerage" and spec.member is False and spec.input_model is TreatmentInput
    assert spec.engine_version == st.ENGINE_VERSION and spec.code_basis == st.CODE_BASIS and len(spec.limitations) == 5


def test_a_sweep_of_plants_never_fails_and_holds_what_it_must():
    rnd = random.Random(2010)
    for _ in range(150):
        a0 = rnd.uniform(2, 400)
        conv = rnd.random() < 0.5
        inp = TreatmentInput(
            process="conventional" if conv else "extended", present_average_lps=a0, present_peak_lps=a0 * rnd.uniform(1.5, 3.5),
            design_average_lps=a0 * rnd.uniform(1, 2), design_peak_lps=a0 * rnd.uniform(2, 5), strength=rnd.choice(["per_head", "measured"]),
            population_first=rnd.randint(1000, 200000), population_design=rnd.randint(200000, 400000), bod_mgl=rnd.uniform(80, 400),
            tss_mgl=rnd.uniform(100, 500), temperature_c=rnd.uniform(12, 28), air_temperature_c=rnd.uniform(25, 35),
            site_level_m=rnd.uniform(0, 2000), screens=rnd.randint(1, 3), grit_channels=rnd.randint(1, 3), bar_shape=rnd.choice(list(up.BAR_FACTORS)),
            screen_angle_deg=rnd.uniform(45, 90), depth_max_m=rnd.uniform(0.3, 1.2), grit_velocity=rnd.uniform(0.15, 0.3),
            mlss_mgl=rnd.uniform(1500, 3000) if conv else rnd.uniform(3000, 5000), srt_d=rnd.uniform(5, 8) if conv else rnd.uniform(20, 30),
            aeration_tanks=rnd.randint(1, 6), secondary_tanks=rnd.randint(1, 6), primary_tanks=rnd.randint(1, 6), svi=rnd.uniform(60, 150),
            blowers=rnd.randint(1, 4), effluent_tss_mgl=rnd.uniform(5, 30), nitrified_mgl=rnd.uniform(0, 35),
        )
        r = design_sewage_treatment_plant(inp)
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            continue
        assert r["status"] == ("ok" if r["checks_passed"] == r["checks_total"] else "not_ok")
        d = r["data"]
        assert d["aeration"]["volume"] >= d["aeration"]["need"] - 1e-9 and d["aeration"]["s"] < d["aeration"]["s0"]
        assert d["screens"]["loss_clogged"] <= inp.screen_loss_max_m + 1e-9 and d["grit"]["depth"] <= inp.depth_max_m + 1e-9
        assert d["grit"]["length"] >= d["grit"]["length_need"] - 1e-9 and d["secondary"]["diameter"] >= d["secondary"]["d_need"] - 1e-9
        assert d["capacity"]["factor"] > 0 and d["capacity"]["governing"]
        assert d["weir"]["profile"][0][1] == pytest.approx(d["weir"]["base"])
