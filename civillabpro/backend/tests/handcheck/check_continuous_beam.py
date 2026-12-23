#!/usr/bin/env python3
"""Independent hand check of the continuous beam's coefficient method (STR-015, STR-043).

From the clauses of IS 456:2000 and SP 16, by a different route wherever one exists:

  * Tables 12 and 13 typed again here (double entry), applied to the effective spans of Cl. 22.2(b) with the greatest
    effective depth of one layer of bars (interpretation 124); a support's moment from the mean of the squares of the spans
    on its two sides (Cl. 22.5.1); the shear of Table 13 at each face from the span's total load;
  * the shape of the envelopes by Hardy Cross moment distribution of every load arrangement of Cl. 22.4.1 (the Hand of
    check_continuous_elastic.py), fitted to the tables by interpretation 125: the sagging of each span scaled so that its peak
    is the Table 12 moment, the hogging of each half so that at the support's centre line it is the Table 12 moment, the
    shear of each half moved so that at the face it is that of Table 13, never below nothing (engine: three-moment equation,
    the same rule on its own stations);
  * from those envelopes the sections, bars, shear, extents, cut-offs, anchorage and deflection, as the elastic method's hand
    check reads them: the stress block by bisection, SP 16 Table A, tau_c by the SP 16 closed form, k_t of Fig. 4 by its
    closed form, every cut-off moved back by the greater of d and 12 phi, every stirrup gap within the spacing the shear asks.

Run:  python tests/handcheck/check_continuous_beam.py
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from check_continuous_elastic import Hand  # noqa: E402  (Hardy Cross and statics by hand)
from check_continuous_elastic import compare as compare_beam  # noqa: E402

from app.modules.structural.domain.continuous_beam import ContinuousBeamInput, design_continuous_beam  # noqa: E402

BASE = dict(
    mark="CB1", spans=4, clear_span_mm=5000, support_width_mm=300, support_table=[], section="rectangular", width_mm=300, depth_mm=500,
    flange_thickness_mm=120, flange_width_mm=3000, isolated_flange=False, l0_mm=None, fck=25, fy=500, fy_stirrup=500,
    exposure="moderate", clear_cover_mm=None, max_aggregate_mm=20, dead_load_kn_m=25, live_load_kn_m=15, include_self_weight=True,
    unit_weight_kn_m3=25, load_factor=1.5, main_bar_dia_mm=None, hanger_bar_dia_mm=12, stirrup_dia_mm=8, stirrup_legs=2,
    # the elastic method's inputs (check_continuous_elastic.py), unused by the coefficients
    analysis="coefficients", redistribution_pct=15.0, support_moments_at="centre", section_table=[],
    cantilever_left_mm=0.0, cantilever_left_dead_kn_m=20.0, cantilever_left_live_kn_m=10.0, cantilever_left_tip_kn=0.0,
    cantilever_right_mm=0.0, cantilever_right_dead_kn_m=20.0, cantilever_right_live_kn_m=10.0, cantilever_right_tip_kn=0.0,
    span_table=[dict(clear_span_mm=c, dead_load_kn_m=25.0, live_load_kn_m=15.0) for c in (5000.0, 6500.0, 4500.0)],
    point_loads=[dict(span=2, distance_mm=3000.0, dead_kn=40.0, live_kn=30.0)],
    serviceability="span_depth", sustained_live_share=0.3, age_at_loading_days=28, shrinkage_microstrain=300, cracks_harmful=False,
)

# By hand for BASE: w_d = 1.5 (25 + 25 x 0.3 x 0.5) = 43.125, w_l = 22.5 kN/m; d_max = 500 - 30 - 8 - 12/2 = 456; supports
# 300 < 5000/12, so l = min(5000 + 456, 5000 + 300) = 5300 for every span; M_1 = (43.125/12 + 22.5/10) 5.3^2 = 164.15 kN m,
# M_B = (43.125/10 + 22.5/9) 5.3^2 = 191.36 kN m, V_A = (0.4 x 43.125 + 0.45 x 22.5) 5.3 = 145.09 kN.
BASE_EXPECTED = {"tables.wd": 43.125, "tables.wl": 22.5, "l_eff.0": 5300.0, "l_eff.1": 5300.0, "tables.m_span.0": 164.1509,
                 "tables.m_sup.1": 191.3631, "tables.v_face.0.0": 145.0913}

CASES: list[tuple[str, dict]] = [
    ("three spans", dict(spans=3)),
    ("five spans", dict(spans=5)),
    ("twelve spans", dict(spans=12, clear_span_mm=4000)),
    ("wide supports (Cl. 22.2(b))", dict(spans=6, support_width_mm=600, clear_span_mm=6000)),
    ("heavy imposed load, compression steel", dict(live_load_kn_m=40)),
    ("Fe 415 M20 mild", dict(fy=415, fy_stirrup=415, fck=20, exposure="mild")),
    ("T-beam floor", dict(section="t_beam", width_mm=300, depth_mm=500, flange_thickness_mm=125, flange_width_mm=3000, dead_load_kn_m=35,
                          live_load_kn_m=20, clear_span_mm=6000)),
    ("L-beam, l_0 entered", dict(section="l_beam", width_mm=250, depth_mm=450, flange_thickness_mm=120, flange_width_mm=1200, l0_mm=3500,
                                 dead_load_kn_m=20, live_load_kn_m=10)),
    ("no self-weight", dict(include_self_weight=False, dead_load_kn_m=30)),
    ("deep, side face bars, four legs", dict(width_mm=400, depth_mm=900, clear_span_mm=9000, dead_load_kn_m=60, live_load_kn_m=30, fck=30,
                                             support_width_mm=450, stirrup_legs=4, stirrup_dia_mm=10)),
    ("fixed bar size", dict(main_bar_dia_mm=20)),
    ("light load", dict(dead_load_kn_m=6, live_load_kn_m=3)),
    ("narrow supports, T32: anchorage picks four bars", dict(support_width_mm=150, clear_span_mm=3000, depth_mm=450, dead_load_kn_m=60,
                                                             live_load_kn_m=40, main_bar_dia_mm=32)),
    ("shallow: doubly reinforced supports keep their compression bars", dict(depth_mm=400, width_mm=230, dead_load_kn_m=20, live_load_kn_m=15)),
    ("narrow supports, T20: U-hooks at the ends", dict(support_width_mm=150, clear_span_mm=2500, depth_mm=450, dead_load_kn_m=80,
                                                       live_load_kn_m=48, main_bar_dia_mm=20)),
]

STOPS: list[tuple[str, dict, str]] = [
    ("continuous deep beam", dict(clear_span_mm=1000, depth_mm=600), "An effective span is less than 2.5 times"),
    ("section too small", dict(depth_mm=300, width_mm=200, dead_load_kn_m=80, live_load_kn_m=60, clear_span_mm=7000), "No arrangement"),
    ("T32 cannot be anchored", dict(support_width_mm=150, clear_span_mm=4500, depth_mm=450, dead_load_kn_m=60, live_load_kn_m=40, main_bar_dia_mm=32),
     "The bottom bars that carry the moment of span 1 are too large to be anchored"),
]

# Tables 12 and 13 of IS 456, typed again: (dead load, imposed load).
T12 = {"end_span": (1 / 12, 1 / 10), "next_to_end_support": (1 / 10, 1 / 9), "interior_span": (1 / 16, 1 / 12), "interior_support": (1 / 12, 1 / 9)}
T13 = {"end": (0.40, 0.45), "next_outer": (0.60, 0.60), "next_inner": (0.55, 0.60), "interior": (0.50, 0.60)}


def tables_view(s: dict) -> dict:
    """The beam the coefficient method designs: s["spans"] spans of the one clear span and loads on supports of the one width,
    one section, no point loads, cantilevers or redistribution."""
    row = dict(clear_span_mm=s["clear_span_mm"], dead_load_kn_m=s["dead_load_kn_m"], live_load_kn_m=s["live_load_kn_m"])
    return dict(s, span_table=[row] * s["spans"], support_table=[], section_table=[], point_loads=[], redistribution_pct=0.0,
                support_moments_at="centre", cantilever_left_mm=0.0, cantilever_right_mm=0.0)


class TablesHand(Hand):
    """The Hardy Cross envelopes of the tables' beam, fitted to Tables 12 and 13 (interpretation 125)."""

    def __init__(self, s: dict, fr: list[float]) -> None:
        super().__init__(s, fr)
        n, wd, wl = self.n, self.dead[0][0], self.live[0][0]
        L = [x / 1000 for x in self.l]

        def m12(key: str, span: float) -> float:
            return (T12[key][0] * wd + T12[key][1] * wl) * span * span

        def v13(key: str, span: float) -> float:
            return (T13[key][0] * wd + T13[key][1] * wl) * span

        def position(i: int, left: bool) -> str:  # Table 13 at one end of span i
            j = i if left else i + 1  # the support there
            if j in (0, n):
                return "end"
            if j in (1, n - 1):  # next to an end support: the outer side faces the end span
                return "next_outer" if i in (0, n - 1) else "next_inner"
            return "interior"

        self.t_span = [m12("end_span" if i in (0, n - 1) else "interior_span", L[i]) for i in range(n)]
        self.t_sup = [0.0] + [(m12(key, L[j - 1]) + m12(key, L[j])) / 2
                              for j in range(1, n) for key in ["next_to_end_support" if j in (1, n - 1) else "interior_support"]] + [0.0]
        self.t_v = [(v13(position(i, True), L[i]), v13(position(i, False), L[i])) for i in range(n)]
        self.ks, self.kh, self.dv = [], [], []
        for i in range(n):
            lc, off = self.lc[i], self.off[i]
            self.ks.append(self.t_span[i] / max(Hand.sag(self, i, x) for x in self.xs(i)))
            ends = (Hand.hog(self, i, -off), Hand.hog(self, i, lc + off))  # at the centre lines of the supports
            self.kh.append(tuple(t / e if t > 0 and e > 1e-9 else 1.0 for t, e in zip(self.t_sup[i:i + 2], ends, strict=True)))
            self.dv.append((self.t_v[i][0] - Hand.shear(self, i, 0.0), self.t_v[i][1] - Hand.shear(self, i, lc)))
        self.m_sup = self.me_design = list(self.t_sup)  # the design moments are the tables'; none redistributed

    def _half(self, i: int, xf: float, pair: tuple[float, float]) -> float:
        return pair[0] if xf <= self.lc[i] / 2 else pair[1]

    def sag(self, i: int, xf: float) -> float:
        return self.ks[i] * super().sag(i, xf)

    def hog(self, i: int, xf: float) -> float:
        return self._half(i, xf, self.kh[i]) * super().hog(i, xf)

    def shear(self, i: int, xf: float) -> float:
        return max(super().shear(i, xf) + self._half(i, xf, self.dv[i]), 0.0)

    sag_e, hog_e = sag, hog  # no redistribution: the moments Cl. 37.1.1 compares are the design ones


def get(eng: dict, key: str) -> float:
    cur: object = eng
    for part in key.split("."):
        cur = cur[int(part)] if part.isdigit() else cur[part]  # type: ignore[index]
    return float(cur)  # type: ignore[arg-type]


def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    eng = res["data"]
    st = tables_view(s)
    h = TablesHand(st, eng["redistribution_applied"])
    k, bad = compare_beam(name, st, res, h)
    t = eng["tables"]

    def near(label: str, e: float, hv: float, tol: float = 2e-3, abs_tol: float = 1e-3) -> None:
        nonlocal k
        k += 1
        if abs(e - hv) > tol * max(abs(hv), 1.0) + abs_tol:
            bad.append(f"{name}: {label} engine {e:.4f} hand {hv:.4f}")

    k += 2
    if eng["method"] != "coefficients" or any(eng["redistribution_applied"]):
        bad.append(f"{name}: method {eng['method']}, redistribution {eng['redistribution_applied']}: the tables allow none (Cl. 22.5.1)")
    near("w_d", t["wd"], h.dead[0][0], 1e-6, 1e-4)
    near("w_l", t["wl"], h.live[0][0], 1e-6, 1e-4)
    for i in range(h.n):
        near(f"span {i + 1}: Table 12", t["m_span"][i], h.t_span[i], 1e-6)
        near(f"span {i + 1}: Table 13 at the left face", t["v_face"][i][0], h.t_v[i][0], 1e-6)
        near(f"span {i + 1}: Table 13 at the right face", t["v_face"][i][1], h.t_v[i][1], 1e-6)
        near(f"span {i + 1}: k for the sagging", t["k_sag"][i], h.ks[i], 3e-3, 1e-5)
        for side in (0, 1):
            near(f"span {i + 1}: k for the hogging, {'left' if side == 0 else 'right'} half", t["k_hog"][i][side], h.kh[i][side], 2e-3, 1e-5)
            near(f"span {i + 1}: dV, {'left' if side == 0 else 'right'} half", t["dv"][i][side], h.dv[i][side], 2e-3, 0.05)
    for j in range(h.n + 1):
        near(f"support {j + 1}: Table 12", t["m_sup"][j], h.t_sup[j], 1e-6)
    return k, bad


def sabotage() -> dict[str, bool]:
    """Run faulty engines on the base case; the comparison must report each."""
    from app.modules.structural.domain import continuous_elastic as ce

    out = {}
    real_forces, real_fit = ce.table_forces, ce.fit_to_tables
    try:  # the tables applied to the clear spans
        ce.table_forces = lambda n, l_eff, wd, wl: real_forces(n, [BASE["clear_span_mm"]] * n, wd, wl)
        _, bad = compare("clear spans", BASE, design_continuous_beam(ContinuousBeamInput(**BASE)))
        out["Tables 12 and 13 on the clear spans"] = any(": Table 12 engine" in b for b in bad)
    finally:
        ce.table_forces = real_forces
    try:  # the shear left as the elastic analysis gives it, the fit reported as made
        def shear_unfitted(beam, m_span, m_sup, v_face):  # noqa: ANN001, ANN202
            elastic = [list(v) for v in beam.cols["shear"]]
            fit = real_fit(beam, m_span, m_sup, v_face)
            beam.cols["shear"] = elastic
            return fit
        ce.fit_to_tables = shear_unfitted
        _, bad = compare("shear unfitted", BASE, design_continuous_beam(ContinuousBeamInput(**BASE)))
        out["the shear not moved to Table 13"] = any("shear at the first end support" in b for b in bad)
    finally:
        ce.fit_to_tables = real_fit
    return out


def main() -> int:
    bad: list[str] = []
    defaults = ContinuousBeamInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    base = design_continuous_beam(ContinuousBeamInput(**BASE))
    n_base = 0
    if base["status"] == "stopped":
        bad.append(f"base: stopped: {base['stop_message']}")
    else:
        for key, want in BASE_EXPECTED.items():
            if abs(get(base["data"], key) - want) > 1e-4 * max(1, abs(want)):
                bad.append(f"base: {key} engine {get(base['data'], key)} expected {want}")
        n_base, b0 = compare("base", BASE, base)
        bad += b0
        if base["status"] != "ok":
            bad.append("base: engine reports Not OK")
    n_cases = 0
    for name, ov in CASES:
        s = dict(BASE, **ov)
        res = design_continuous_beam(ContinuousBeamInput(**s))
        if res["status"] == "stopped":
            bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
            continue
        n, b1 = compare(name, s, res)
        n_cases += n
        bad += b1
        if res["status"] != "ok":
            failed = [i["title"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]]
            bad.append(f"{name}: engine reports Not OK: {failed}")
    for name, ov, want in STOPS:
        res = design_continuous_beam(ContinuousBeamInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    caught = sabotage()
    bad += [f"sabotage '{what}' was not caught" for what, found in caught.items() if not found]
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + len(BASE_EXPECTED)} results agree with the independent hand check; "
          f"{n_cases} values of {len(CASES)} alternative-input cases and {len(STOPS)} stop states correct; "
          f"{len(caught)} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
