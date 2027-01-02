#!/usr/bin/env python3
"""Independent hand check of the sewage treatment plant (SEW-010), by other routes than the engine's:

  * the plant's flows and population as weighted means of the first and design years' (the engine adds the share of the increase);
  * the grit's settling velocity by bisection on the balance of the grain's weight in water and its drag, C_D = 24 / Re + 3 / sqrt(Re)
    + 0.34 (the engine iterates from Stokes' law), the viscosity by Vogel's equation written with the natural exponential;
  * the channels' widths and lengths, the tanks' plans and diameters found by stepping up until every criterion serves, the screens' head
    loss half clogged among them (the engine rounds up the greatest need);
  * the proportional weir from the flow over its opening integrated strip by strip, the rectangular base exactly and the curved part by
    Simpson's rule after a substitution that smooths it: its base width from the rate the flow grows with the head, its crest's drop
    below the channel's floor from the flows at two heads (the engine uses the weir's formula, Q = C_d b sqrt(2 g a) (h - a / 3)); its
    profile by the inverse of its curve;
  * the soluble BOD the cells leave and the sludge age at which they wash out by bisection on the cells' growth balance, 1 / theta_c =
    Y k S / (K_s + S) - k_d (the engine uses their closed forms); the aeration tanks' volume and the cells grown from the cells' mass
    balance, those grown net a day equal to those wasted;
  * the return ratio from the solids balance round the secondary tanks, the waste sludge from the solids leaving the plant;
  * the oxygen in grams a day; its saturation by Benson and Krause's equation evaluated by Horner's rule in 1 / T; the atmosphere through
    the temperature lapse of the standard atmosphere; the blower's power in watts from the air's mass flow;
  * the capacity by bisection on the multiple of the design flows at which a check bound by the flow is first reached (the engine takes
    the least ratio of the limits to the loads); the year the inflow reaches it by bisection;
  * the checks, the status, the key results and the notes.

Cases: the worked example; the conventional process in a metro city; its primary tanks entered too small; a measured sewage, colder and
warmer; two screens and two grit channels with no standby; channels entered too narrow and short; a grit channel entered too narrow
(its depth); the board's stricter consent; a sludge
that settles badly; a grit channel too fast; a plant for too short a period; secondary tanks entered too small; a larger town; a weir's
base too high; a conventional sludge age too long for its F/M; extended aeration too thick to detain long enough; an existing plant's
tanks, larger and too small; and two stops: the
effluent's solids more than the cells grow, and a sewage too weak for the cells.

Run:  python tests/handcheck/check_sewage_treatment.py
"""

from __future__ import annotations

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.sewerage.domain.sewage_treatment import TreatmentInput, design_sewage_treatment_plant  # noqa: E402

G, RHO, CD_WEIR = 9.81, 1000.0, 0.62
PERIOD = 15  # years, the manual's design period of a treatment plant
# The criteria, as commonly published from the manual, restated
SCREEN_V, SCREEN_U = 1.2, 0.3
GRIT_V = (0.15, 0.3)
PRIMARY_SOR, PRIMARY_DET, PRIMARY_WEIR, SECONDARY_WEIR = (50.0, 120.0), (1.5, 2.5), 125.0, 185.0
PROCESS = {  # MLSS, F/M, detention (h), sludge age (days), the most return, secondary SOR and solids (average, peak)
    "conventional": ((1500, 3000), (0.3, 0.4), (4, 6), (5, 8), 0.5, (35, 50), (140, 210)),
    "extended": ((3000, 5000), (0.1, 0.18), (12, 24), (20, 30), 1.5, (15, 35), (120, 170)),
}
LIMITS = {"metro": (20.0, 50.0), "other": (30.0, 100.0)}  # the notified BOD and suspended solids, mg/L
KIRSCHMER = {"rectangular": 2.42, "rounded_front": 1.83, "circular": 1.79, "rounded": 1.67, "teardrop": 0.76}
RATINGS = (0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3.7, 5.5, 7.5, 9.3, 11, 15, 18.5, 22, 30, 37, 45, 55, 75, 90, 110, 132, 160, 200, 250, 315,
           355, 400, 450, 500, 560, 630, 710, 800, 900, 1000)
WHISKER = 1e-9

LARGER = {"mark": "Larger town", "present_average_lps": 80.0, "present_peak_lps": 200.0, "design_average_lps": 130.0,
          "design_peak_lps": 310.0, "population_first": 60000, "population_design": 95000, "screens": 2, "grit_channels": 2,
          "depth_max_m": 0.6, "aeration_tanks": 4, "aeration_depth_m": 5.0, "blowers": 2, "secondary_tanks": 4,
          "secondary_depth_m": 4.0, "site_level_m": 20.0}

CASES = [
    ("worked example", {}, None),
    ("conventional in a metro city", {"process": "conventional", "mlss_mgl": 2800.0, "srt_d": 6.0, "nitrified_mgl": 0.0,
                                      "standard": "metro"}, None),
    ("primary tanks entered too small", {"process": "conventional", "mlss_mgl": 2800.0, "srt_d": 6.0, "primary_diameter_m": 3.0,
                                         "primary_depth_m": 2.0, "bar_shape": "rounded"}, None),
    ("a measured sewage, colder and warmer", {"strength": "measured", "bod_mgl": 220.0, "tss_mgl": 260.0, "temperature_c": 15.0,
                                              "air_temperature_c": 32.0, "grit_mm": 0.2, "sote_pct": 25.0}, None),
    ("two screens and grit channels, no standby", {"screens": 2, "screens_standby": 0, "grit_channels": 2, "grit_standby": 0,
                                                   "blowers_standby": 0, "bar_shape": "circular", "screen_angle_deg": 75.0}, None),
    ("channels entered too narrow and short", {"screen_width_m": 0.15, "grit_length_m": 5.0}, None),
    ("a grit channel entered too narrow", {"grit_width_m": 0.25}, None),
    ("the board's stricter consent", {"standard": "consent", "bod_limit_mgl": 10.0, "tss_limit_mgl": 10.0}, None),
    ("a sludge that settles badly", {"svi": 250.0}, None),
    ("a grit channel too fast", {"grit_velocity": 0.4}, None),
    ("a plant for too short a period", {"plant_year": 2035}, None),
    ("secondary tanks entered too small", {"plant_year": 2058, "secondary_diameter_m": 5.0}, None),
    ("a larger town", LARGER, None),
    ("a weir's base too high", {"weir_base_m": 0.15}, None),
    ("a conventional sludge age too long", {"process": "conventional", "mlss_mgl": 2500.0, "srt_d": 8.0}, None),
    ("extended aeration too thick", {"mlss_mgl": 5000.0, "srt_d": 20.0}, None),
    ("an existing plant's larger tanks", {"aeration_width_m": 6.0, "aeration_length_m": 11.5, "secondary_diameter_m": 7.5,
                                          "grit_length_m": 9.0}, None),
    ("an existing plant's aeration tanks too small", {"aeration_width_m": 5.0, "aeration_length_m": 10.0}, None),
    ("the effluent's solids more than the cells grow", {"effluent_tss_mgl": 100.0}, "no sludge is left to waste"),
    ("a sewage too weak for the cells", {"strength": "measured", "bod_mgl": 1.0, "tss_mgl": 5.0}, "of soluble BOD, no less than"),
]


def bisect(f, lo: float, hi: float, n: int = 200) -> float:
    """The root of f between lo and hi, f changing sign between them."""
    flo = f(lo)
    for _ in range(n):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def least(ok, step: float = 0.1) -> float:
    """The least multiple of the step that serves."""
    k = 1
    while not ok(k * step):
        k += 1
    return round(k * step, 9)


def simpson(f, lo: float, hi: float, m: int = 800) -> float:
    hs = (hi - lo) / m
    return (f(lo) + f(hi) + sum((4 if k % 2 else 2) * f(lo + k * hs) for k in range(1, m))) * hs / 3


def weir_flow(b: float, a: float, h: float) -> float:
    """The flow over a proportional weir with the water h over its crest, m3/s: the strips of its opening summed, the rectangular base
    exactly and the curved part, z = a + (h - a) cos^2(phi), by Simpson's rule."""
    rect = 2.0 * b / 3.0 * (h ** 1.5 - (h - a) ** 1.5)
    ua = math.sqrt(h - a)

    def strip(phi: float) -> float:
        width = b * (1 - 2 / math.pi * math.atan(ua * math.cos(phi) / math.sqrt(a)))
        return width * 2 * (ua * math.sin(phi)) ** 2 * ua * math.cos(phi)

    return CD_WEIR * math.sqrt(2 * G) * (rect + simpson(strip, 0.0, math.pi / 2))


def saturation(t: float) -> float:
    """Benson and Krause's oxygen saturation, mg/L, by Horner's rule in 1 / T."""
    x = 1.0 / (t + 273.15)
    return math.exp(-139.34411 + x * (1.575701e5 + x * (-6.642308e7 + x * (1.243800e10 + x * -8.621949e11))))


def check_case(name: str, given: dict, stop: str | None, near, equal) -> None:
    """One treatment plant, worked by hand and compared with the engine's."""
    inp = TreatmentInput.model_validate(given)
    res = design_sewage_treatment_plant(inp)
    data = res["data"]
    conv = inp.process == "conventional"
    mlss_r, fm_r, hrt_r, srt_r, r_max, sor_r, sl_r = PROCESS[inp.process]
    t0, td = inp.first_year, inp.design_year
    tp = inp.plant_year if inp.plant_year is not None else min(t0 + PERIOD, td)

    # the flows of the plant's year as weighted means of the two years'
    w0, w1 = (td - tp) / (td - t0), (tp - t0) / (td - t0)
    qa_lps = inp.present_average_lps * w0 + inp.design_average_lps * w1
    qp = (inp.present_peak_lps * w0 + inp.design_peak_lps * w1) / 1000.0  # m3/s
    q = qa_lps * 86400.0 / 1000.0  # m3/day
    pop = inp.population_first * w0 + inp.population_design * w1 if inp.strength == "per_head" else None
    bod = inp.bod_head_g * pop / q if pop is not None else inp.bod_mgl  # g a day over m3 a day
    tss = inp.tss_head_g * pop / q if pop is not None else inp.tss_mgl
    s0 = bod * (1 - inp.primary_bod_pct / 100.0) if conv else bod

    # the kinetics: the soluble BOD by bisection on the growth balance
    k = inp.rate_k * math.exp((inp.temperature_c - 20.0) * math.log(1.04))
    kd = inp.decay_kd * math.exp((inp.temperature_c - 20.0) * math.log(1.04))
    y, srt = inp.yield_y, inp.srt_d

    def growth(s: float, age: float = srt) -> float:
        return y * k * s / (inp.half_ks + s) - kd - 1.0 / age

    s = bisect(growth, 0.0, 1.0e7)
    if stop is not None:
        equal(f"{name}: status", res["status"], "stopped")
        equal(f"{name}: stop message", stop in (res["stop_message"] or ""), True)
        equal(f"{name}: no checks", res["checks_total"], 0)
        if "soluble BOD" in stop:
            equal(f"{name}: the cells leave more than reaches them", s >= s0, True)
        return
    equal(f"{name}: not stopped", res["status"] in ("ok", "not_ok"), True)
    equal(f"{name}: plant's year", data["plant_year"], tp)
    near(f"{name}: average flow", data["average_flow"], q)
    near(f"{name}: peak flow", data["peak_flow"], qp)
    near(f"{name}: peak factor", data["peak_factor"], qp * 1000.0 / qa_lps)
    if pop is None:
        equal(f"{name}: no population", data["population"], None)
    else:
        near(f"{name}: population", data["population"], pop)
    near(f"{name}: BOD", data["bod"], bod)
    near(f"{name}: suspended solids", data["tss"], tss)

    # grit: the settling velocity by bisection on the grain's weight in water against its drag
    nu = 2.414e-5 * math.exp(math.log(10.0) * 247.8 / (inp.temperature_c + 133.15)) / RHO
    d = inp.grit_mm / 1000.0

    def excess(v: float) -> float:
        re = v * d / nu
        drag = (24 / re + 3 / math.sqrt(re) + 0.34) * (math.pi * d * d / 4) * RHO * v * v / 2
        return (inp.grit_sg - 1) * RHO * G * math.pi * d ** 3 / 6 - drag

    vs = bisect(excess, 1e-9, 10.0)
    near(f"{name}: settling velocity", data["grit"]["settling"], vs)
    vh = inp.grit_velocity
    q_g = qp / inp.grit_channels
    if inp.grit_width_m is None:
        bg = least(lambda b: b >= inp.channel_least_m - WHISKER and q_g / (b * vh) <= inp.depth_max_m * (1 + WHISKER), 0.05)
    else:
        bg = inp.grit_width_m
    yp = q_g / (bg * vh)
    ls = inp.grit_allowance * yp * vh / vs  # the time to settle through the depth, at the channel's velocity
    lg = least(lambda L: L >= ls * (1 - WHISKER)) if inp.grit_length_m is None else inp.grit_length_m
    near(f"{name}: grit width", data["grit"]["width"], bg)
    near(f"{name}: grit depth", data["grit"]["depth"], yp)
    near(f"{name}: grit settling length", data["grit"]["length_need"], ls)
    near(f"{name}: grit length", data["grit"]["length"], lg)
    near(f"{name}: grit detention", data["grit"]["detention"], lg / vh)
    near(f"{name}: grit loading", data["grit"]["loading"], q_g * 86400 / (bg * lg))

    # the proportional weir from its opening's flow, integrated
    a = inp.weir_base_m
    h1, h2 = 1.5 * a, 4.0 * a
    f1, f2 = weir_flow(1.0, a, h1), weir_flow(1.0, a, h2)
    rate = (f2 - f1) / (h2 - h1)  # the flow over a weir of unit base width grows by this with each metre of head
    drop = h1 - f1 / rate  # the head at which the straight line of flow against head reaches no flow: the crest below the floor
    b_w = bg * vh / rate  # the flow's growth with the depth equals the channel's, B v
    near(f"{name}: weir's base", data["weir"]["base"], b_w)
    near(f"{name}: weir's crest", data["weir"]["crest"], drop)
    hp = yp + drop
    near(f"{name}: water over the crest at the peak", data["weir"]["head_peak"], hp)
    if hp > a:
        near(f"{name}: the weir passes the peak", weir_flow(b_w, a, hp), q_g)
    h0 = inp.present_average_lps / 1000.0 / inp.grit_channels / (bg * vh) + drop
    near(f"{name}: water over the crest, first year", data["weir"]["head_first"], h0)
    profile = data["weir"]["profile"]
    top = max(inp.depth_max_m, yp) + drop
    near(f"{name}: profile's top", profile[-1][0], top)
    equal(f"{name}: profile's points", len(profile), 14 if top > a else 2)
    near(f"{name}: profile's base width", profile[0][1], b_w)
    near(f"{name}: profile's base height", profile[1][0], a)
    for z, x in profile[2:]:
        near(f"{name}: profile at {z:.3f}", a * math.tan(math.pi / 2 * (1 - x / b_w)) ** 2 + a, z, 1e-6)

    # screens, at the grit channels' depth
    q_s = qp / inp.screens
    sb, st = inp.bar_spacing_mm / 1000.0, inp.bar_mm / 1000.0
    sin = math.sin(math.radians(inp.screen_angle_deg))

    def through(width: float) -> float:
        return q_s / (width * sb / (sb + st) * yp / sin)  # the openings' area along the inclined screen

    def clogged(width: float) -> float:  # half the openings clogged, the velocity through the rest doubled, C = 0.6
        return ((2 * through(width)) ** 2 - (q_s / (width * yp)) ** 2) / (2 * G * 0.6)

    if inp.screen_width_m is None:
        bs = least(lambda b: b >= inp.channel_least_m - WHISKER and through(b) <= SCREEN_V * (1 + WHISKER)
                   and clogged(b) <= inp.screen_loss_max_m * (1 + WHISKER), 0.05)
    else:
        bs = inp.screen_width_m
    u = q_s / (bs * yp)
    v = through(bs)
    near(f"{name}: screen width", data["screens"]["width"], bs)
    near(f"{name}: approach", data["screens"]["approach"], u)
    near(f"{name}: through the screen", data["screens"]["through"], v)
    near(f"{name}: clean loss", data["screens"]["loss_clean"],
         KIRSCHMER[inp.bar_shape] * math.exp(4 / 3 * math.log(st / sb)) * u * u / (2 * G) * sin)
    loss = clogged(bs)
    near(f"{name}: half-clogged loss", data["screens"]["loss_clogged"], loss)

    # primary settling
    prim = None
    if conv:
        n = inp.primary_tanks
        qq, qpk = q / n, qp * 86400 / n

        def primary_serves(dia: float) -> bool:
            area = math.pi * dia * dia / 4
            return (qq / area <= PRIMARY_SOR[0] * (1 + WHISKER) and qpk / area <= PRIMARY_SOR[1] * (1 + WHISKER)
                    and 24 * area * inp.primary_depth_m / qq >= PRIMARY_DET[0] * (1 - WHISKER) and qq / (math.pi * dia) <= PRIMARY_WEIR * (1 + WHISKER))

        dp = least(primary_serves) if inp.primary_diameter_m is None else inp.primary_diameter_m
        ap = math.pi * dp * dp / 4
        prim = (qq, qpk, dp, ap)
        near(f"{name}: primary diameter", data["primary"]["diameter"], dp)
        near(f"{name}: primary SOR", data["primary"]["sor"], qq / ap)
        near(f"{name}: primary peak SOR", data["primary"]["sor_peak"], qpk / ap)
        near(f"{name}: primary detention", data["primary"]["detention"], 24 * ap * inp.primary_depth_m / qq)
        near(f"{name}: primary weir", data["primary"]["weir"], qq / (math.pi * dp))
        near(f"{name}: BOD leaving", data["primary"]["bod"], s0)
        near(f"{name}: primary sludge", data["primary"]["sludge"], tss * q / 1000 * inp.primary_tss_pct / 100)
        near(f"{name}: primary sludge's volume", data["primary"]["sludge_m3"],
             tss * q / 1000 * inp.primary_tss_pct / 100 / (1020 * inp.primary_sludge_pct / 100))
    else:
        equal(f"{name}: no primary", data["primary"], None)

    # aeration: the cells' mass balance, those grown net a day (Y Q (S0 - S) - k_d X_v V) equal to those wasted (X_v V / theta_c)
    x_v = inp.vss_share * inp.mlss_mgl
    need = y * q * (s0 - s) / (x_v * (1 / srt + kd))
    na, ha = inp.aeration_tanks, inp.aeration_depth_m
    wa = least(lambda w: na * ha * inp.aeration_ratio * w * w >= need * (1 - 2 * WHISKER)) if inp.aeration_width_m is None else inp.aeration_width_m
    la = least(lambda L: na * ha * wa * L >= need * (1 - WHISKER)) if inp.aeration_length_m is None else inp.aeration_length_m
    va = na * ha * wa * la
    near(f"{name}: soluble BOD", data["aeration"]["s"], s)
    washout = bisect(lambda age: growth(s0, age), 1e-9, 1e6)
    near(f"{name}: washout age", data["aeration"]["srt_min"], washout)
    near(f"{name}: volume needed", data["aeration"]["need"], need)
    near(f"{name}: tank width", data["aeration"]["width"], wa)
    near(f"{name}: tank length", data["aeration"]["length"], la)
    near(f"{name}: volume", data["aeration"]["volume"], va)
    hrt = 24 * va / q
    fm = q * s0 / (va * inp.mlss_mgl)
    near(f"{name}: detention", data["aeration"]["hrt"], hrt)
    near(f"{name}: F/M", data["aeration"]["fm"], fm)
    cells = x_v * need / srt / 1000.0  # kg a day, the cells wasted
    near(f"{name}: cells grown", data["aeration"]["cells"], cells)
    wasted = cells / inp.vss_share

    # the return and waste sludge: the solids balance round the secondary tanks, Q_r X_r = (Q + Q_r) X
    x_r = 1.0e6 / inp.svi
    ratio = inp.mlss_mgl / (x_r - inp.mlss_mgl)
    near(f"{name}: return ratio", data["sludge"]["ratio"], ratio)
    q_w = (1000 * wasted - q * inp.effluent_tss_mgl) / (x_r - inp.effluent_tss_mgl)  # Q_w X_r + (Q - Q_w) X_e = the solids wasted
    near(f"{name}: waste sludge", data["sludge"]["waste_flow"], q_w)

    # oxygen and air, in grams a day
    grams = q * (s0 - s) / 0.68 - 1.42 * 1000 * cells + 4.57 * q * inp.nitrified_mgl
    aor = grams / 1000.0
    near(f"{name}: oxygen", data["air"]["aor"], aor)
    lapse = ((288.15 - 0.0065 * inp.site_level_m) / 288.15) ** 5.25588
    cs_f = saturation(inp.air_temperature_c) * lapse
    near(f"{name}: saturation at 20", data["air"]["cs_20"], saturation(20.0))
    near(f"{name}: saturation in the field", data["air"]["cs_field"], cs_f)
    sotr = aor * saturation(20.0) / (inp.alpha * (inp.beta * cs_f - inp.do_mgl) * 1.024 ** (inp.air_temperature_c - 20)) / 24
    air = sotr / (inp.sote_pct / 100 * 1.204 * 0.232)
    air_p = air * inp.oxygen_peak
    near(f"{name}: standard oxygen", data["air"]["sotr"], sotr)
    near(f"{name}: air", data["air"]["air"], air)
    near(f"{name}: air at the peak", data["air"]["air_peak"], air_p)
    p1 = 10.33 * lapse
    p2 = p1 + ha - inp.diffuser_height_m + inp.air_loss_m
    near(f"{name}: pressure ratio", data["air"]["ratio"], p2 / p1)
    mass = 1.204 * air_p / inp.blowers / 3600
    watts = mass * 287.0 * (inp.inlet_temperature_c + 273.15) * ((p2 / p1) ** 0.283 - 1) / (0.283 * inp.blower_efficiency_pct / 100)
    near(f"{name}: blower's power", data["air"]["power"], watts / 1000)
    motor = next((r for r in RATINGS if r >= watts / 1000), None)
    equal(f"{name}: motor", data["air"]["motor"], motor)

    # secondary settling
    nc = inp.secondary_tanks
    qc, qcp, qr = q / nc, qp * 86400 / nc, ratio * q / nc
    xk = inp.mlss_mgl / 1000

    def secondary_serves(dia: float) -> bool:
        area = math.pi * dia * dia / 4
        return (qc / area <= sor_r[0] * (1 + WHISKER) and qcp / area <= sor_r[1] * (1 + WHISKER)
                and (qc + qr) * xk / area <= sl_r[0] * (1 + WHISKER) and (qcp + qr) * xk / area <= sl_r[1] * (1 + WHISKER)
                and qc / (math.pi * dia) <= SECONDARY_WEIR * (1 + WHISKER))

    dc = least(secondary_serves) if inp.secondary_diameter_m is None else inp.secondary_diameter_m
    ac = math.pi * dc * dc / 4
    near(f"{name}: secondary diameter", data["secondary"]["diameter"], dc)
    near(f"{name}: secondary SOR", data["secondary"]["sor"], qc / ac)
    near(f"{name}: secondary peak SOR", data["secondary"]["sor_peak"], qcp / ac)
    near(f"{name}: secondary solids", data["secondary"]["solids"], (qc + qr) * xk / ac)
    near(f"{name}: secondary peak solids", data["secondary"]["solids_peak"], (qcp + qr) * xk / ac)
    near(f"{name}: secondary weir", data["secondary"]["weir"], qc / (math.pi * dc))

    # the effluent
    bod_lim, tss_lim = (inp.bod_limit_mgl, inp.tss_limit_mgl) if inp.standard == "consent" else LIMITS[inp.standard]
    s_e = s + 0.65 * 1.42 * 0.68 * inp.effluent_tss_mgl
    near(f"{name}: effluent BOD", data["effluent"]["bod"], s_e)

    # the capacity: the multiple of the design flows at which a check bound by the flow is first reached, the sizes held
    def serves(f: float) -> bool:
        ok = f * q_g / (bg * vh) <= inp.depth_max_m and lg >= inp.grit_allowance * f * q_g / (bg * vh) * vh / vs
        if prim is not None:
            qq, qpk, dp, ap = prim
            ok = ok and f * qq / ap <= PRIMARY_SOR[0] and f * qpk / ap <= PRIMARY_SOR[1] and 24 * ap * inp.primary_depth_m / (f * qq) >= \
                PRIMARY_DET[0] and f * qq / (math.pi * dp) <= PRIMARY_WEIR
        ok = ok and va >= f * need and f * q * s0 / (va * inp.mlss_mgl) <= fm_r[1] and 24 * va / (f * q) >= hrt_r[0]
        return (ok and f * qc / ac <= sor_r[0] and f * qcp / ac <= sor_r[1] and f * (qc + qr) * xk / ac <= sl_r[0]
                and f * (qcp + qr) * xk / ac <= sl_r[1] and f * qc / (math.pi * dc) <= SECONDARY_WEIR)

    lo, hi = 1e-6, 1000.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if serves(mid) else (lo, mid)
    capacity = lo * q / 1000
    near(f"{name}: capacity factor", data["capacity"]["factor"], lo)
    near(f"{name}: capacity", data["capacity"]["flow"], capacity)
    a0, ad = inp.present_average_lps * 0.0864, inp.design_average_lps * 0.0864
    if capacity <= a0:
        year: float | None = float(t0)
    elif capacity > ad:
        year = None
    else:
        year = bisect(lambda t: a0 + (ad - a0) * (t - t0) / (td - t0) - capacity, t0, td)
    if year is None:
        equal(f"{name}: not reached", data["capacity"]["year"], None)
    else:
        near(f"{name}: year reached", data["capacity"]["year"], year)
    near(f"{name}: extension", data["capacity"]["extension"], max(0.0, ad - capacity))

    # the checks: each one's verdict and both its sides
    checks = {c["id"]: c for sct in res["sheet"]["sections"] for c in sct["items"] if "lhs" in c}

    def at_most(lhs: float, rhs: float) -> tuple[bool, float, float]:
        return lhs <= rhs * (1 + WHISKER), lhs, rhs

    def at_least(lhs: float, rhs: float) -> tuple[bool, float, float]:
        return lhs >= rhs * (1 - WHISKER), lhs, rhs

    expect = {
        "design_period": at_least(tp - t0, PERIOD), "screens_standby": at_least(inp.screens_standby, 1),
        "grit_standby": at_least(inp.grit_standby, 1), "blowers_standby": at_least(inp.blowers_standby, 1),
        "screen_velocity": at_most(v, SCREEN_V), "screen_approach": at_least(u, SCREEN_U), "screen_loss": at_most(loss, inp.screen_loss_max_m),
        "grit_velocity_low": at_least(vh, GRIT_V[0]), "grit_velocity_high": at_most(vh, GRIT_V[1]), "grit_depth": at_most(yp, inp.depth_max_m),
        "grit_length": at_least(lg, ls), "weir_base": at_least(h0, a),
        "mlss_low": at_least(inp.mlss_mgl, mlss_r[0]), "mlss_high": at_most(inp.mlss_mgl, mlss_r[1]), "srt_low": at_least(srt, srt_r[0]),
        "srt_high": at_most(srt, srt_r[1]), "srt_washout": at_least(srt, 2 * washout), "aeration_volume": at_least(va, need),
        "hrt_low": at_least(hrt, hrt_r[0]), "hrt_high": at_most(hrt, hrt_r[1]), "fm_low": at_least(fm, fm_r[0]), "fm_high": at_most(fm, fm_r[1]),
        "return_ratio": at_most(ratio, r_max),
        "secondary_sor": at_most(qc / ac, sor_r[0]), "secondary_sor_peak": at_most(qcp / ac, sor_r[1]),
        "secondary_solids": at_most((qc + qr) * xk / ac, sl_r[0]), "secondary_solids_peak": at_most((qcp + qr) * xk / ac, sl_r[1]),
        "secondary_weir": at_most(qc / (math.pi * dc), SECONDARY_WEIR),
        "effluent_bod": at_most(s_e, bod_lim), "effluent_tss": at_most(inp.effluent_tss_mgl, tss_lim),
    }
    if prim is not None:
        qq, qpk, dp, ap = prim
        det = 24 * ap * inp.primary_depth_m / qq
        expect |= {"primary_sor": at_most(qq / ap, PRIMARY_SOR[0]), "primary_sor_peak": at_most(qpk / ap, PRIMARY_SOR[1]),
                   "primary_detention_low": at_least(det, PRIMARY_DET[0]), "primary_detention_high": at_most(det, PRIMARY_DET[1]),
                   "primary_weir": at_most(qq / (math.pi * dp), PRIMARY_WEIR)}
    equal(f"{name}: the checks", sorted(checks), sorted(expect))
    for cid, (ok, lhs, rhs) in expect.items():
        if cid in checks:
            equal(f"{name}: check {cid}", checks[cid]["ok"], ok)
            near(f"{name}: check {cid}'s demand", checks[cid]["lhs"], lhs)
            near(f"{name}: check {cid}'s limit", checks[cid]["rhs"], rhs)
    equal(f"{name}: status", res["status"], "ok" if all(ok for ok, _, _ in expect.values()) else "not_ok")

    # key results
    keys = {kr["label"]: kr["value"] for kr in res["key_results"]}
    near(f"{name}: key design flow", keys[f"Design flow, {tp}"], round(q / 1000, 3))
    equal(f"{name}: key aeration tanks", keys["Aeration tanks"], f"{na} of {la:.1f} x {wa:.1f} x {ha:g} m")
    equal(f"{name}: key secondary tanks", keys["Secondary tanks"], f"{nc} of {dc:.1f} m dia")
    equal(f"{name}: key primary tanks", keys.get("Primary tanks"), f"{inp.primary_tanks} of {prim[2]:.1f} m dia" if prim else None)
    near(f"{name}: key air", keys["Air at the peak"], round(air_p))
    near(f"{name}: key effluent BOD", keys["Effluent BOD"], round(s_e, 1))
    near(f"{name}: key capacity", keys["Capacity"], round(capacity, 3))

    # the notes
    text = " ".join(f["message"] for f in res["sheet"]["flags"])
    equal(f"{name}: note of the loads", "The loads a head a day and the kinetic coefficients are illustrative" in text, pop is not None)
    equal(f"{name}: note of disinfection", "calls for the effluent to be disinfected" in text, True)
    equal(f"{name}: note of the motor", "made to order" in text, motor is None)


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got: float, want: float, rel: float = 1e-7) -> None:
        nonlocal n_values
        n_values += 1
        if got is None or abs(got - want) > rel * max(abs(want), 1.0) + 1e-6:
            bad.append(f"{label}: {got} against {want}")

    def equal(label: str, got: object, want: object) -> None:
        nonlocal n_values
        n_values += 1
        if got != want:
            bad.append(f"{label}: {got!r} against {want!r}")

    for name, given, stop in CASES:
        check_case(name, given, stop, near, equal)

    for line in bad[:40]:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of {len(CASES)} sewage treatment plants (the flows, the screens, the grit channels and their weirs, the "
          "primary tanks, the aeration tanks and their sludge, the air, the secondary tanks, the effluent, the capacity) agree with the "
          "independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
