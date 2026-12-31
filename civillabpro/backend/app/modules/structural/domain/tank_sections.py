"""The sections of concrete tanks retaining a liquid, shared by the rectangular and the circular water tanks (STR-024, STR-073).

* A face's bars (``design_face``, ``verify``): against every point of the analysis that can govern, a moment with the direct
  tension beside it in service, the steel at collapse, the moment about the bars within the limiting moment, the width of the
  cracks, the stress in the bars in service, the least steel of the surface zone and the spacing (``engineering/is3370.py``;
  interpretations 297 to 299, 302).
* Shear without shear reinforcement on a face's bars in tension (IS 456 Cl. 40.2 with Cl. 40.2.1.1's k for a slab).
* A floor's mesh of the least steel (``mesh``) and the extra bars at its edge where a wall's base moment needs them, as far as the
  moment, spreading into the floor as into a beam on an elastic foundation, needs them (``edge_bars``; interpretation 303).
* The pressures on a wall: the liquid's, and the earth's at rest with its surcharge and the groundwater (interpretation 300).
* The sheet's part for the materials and durability, and for a face's bars.

A point is a moment and the direct tension with it in service (kN m/m, kN/m) and where it is: the case, the wall (a tank's own
numbering), the distance along the wall and the height. Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.engineering import is456, is3370
from app.engineering.is456_slabs import shear_factor_k
from app.engineering.rebar import bar_area
from app.engineering.trace import CalcSheet

REF = is456.CODE
GAMMA_F = 1.5  # IS 456 Table 18 for the dead and imposed loads; the water and the earth alike (interpretation 300)
NU = 0.2  # Poisson's ratio of concrete, as commonly taken
GAMMA_GW = 9.81  # kN/m3, the groundwater, whatever the liquid held
FLOTATION = 1.2  # the least factor against flotation, as commonly taken
DIAS = (10, 12, 16, 20, 25)
LEAST_SPACING = 100.0  # mm, between bars' centres
LONGEST_SPACING = 300.0  # mm: IS 456 Cl. 26.3.3(b)(1), not more than 3 d nor 300 mm
CRACK_LABELS = {"normal": "0.2 mm", "tight": "0.1 mm: an aggressive liquid or exposure"}
CRACK_WIDTH = {"normal": 0.2, "tight": 0.1}
FACE_WORDS = {"inner": "inner face", "outer": "outer face", "each": "each face", "top": "top face", "bottom": "bottom face"}
DIRECTION_WORDS = {"vertical": "vertical bars", "horizontal": "horizontal bars", "hoop": "hoop bars"}

Pressure = tuple[tuple[float, float], ...]  # (height above the floor m, pressure kN/m2), linear between the points


@dataclass(frozen=True)
class Point:
    """A moment and the direct tension with it, in service (kN m/m, kN/m), and where: the case, the wall, x along it and y up it (m)."""

    m: float
    n: float
    case: int
    plate: int
    x: float
    y: float


def pareto(points: list[Point]) -> list[Point]:
    """The points not exceeded in both the moment and the tension by another: the steel each face needs rises with both."""
    out: list[Point] = []
    best = -math.inf
    for p in sorted(points, key=lambda q: (-q.m, -q.n)):
        if p.n > best + 1e-9:
            out.append(p)
            best = p.n
    return out


def governing(points: list[Point]) -> list[Point]:
    """The points that can govern a face: the Pareto front (``pareto``), for the steel, the width of the cracks and the stress, which
    rise with both the moment and the tension; and the points not exceeded in the moment by another with no more tension, for the
    moment about the bars, M - N (d - h/2), which falls as the tension rises."""
    out = pareto(points)
    lowest = math.inf
    for p in sorted(points, key=lambda q: (-q.m, q.n)):
        if p.n < lowest - 1e-9:
            if p not in out:
                out.append(p)
            lowest = p.n
    return out


def water_pressure(gamma: float, hw: float) -> Pressure:
    """The liquid's pressure on a wall, from gamma h_w at the floor to nought at the full supply level."""
    return ((0.0, gamma * hw), (hw, 0.0))


def earth_at_rest(phi_deg: float, gs: float, gsat: float, q: float, he: float, hg: float | None) -> tuple[Pressure, float]:
    """The pressure on an outer wall of the empty tank, inward (negative), at rest: K_0 = 1 - sin phi' (Jaky, as commonly taken for a
    wall held from yielding), on the effective stress, the surcharge's K_0 q to the ground, and the groundwater's own pressure below
    its level (interpretation 300). he: the earth above the floor's top; hg: the groundwater above it (None or negative below).
    Returns the pressure and K_0."""
    k0 = 1.0 - math.sin(math.radians(phi_deg))
    if he <= 0:
        return (), k0
    hw = min(max(hg, 0.0), he) if hg is not None else 0.0

    def p(y: float) -> float:
        above = gs * (he - max(y, hw)) if y < he else 0.0
        below = (gsat - GAMMA_GW) * (hw - y) if y < hw else 0.0
        water = GAMMA_GW * (hw - y) if y < hw else 0.0
        return -(k0 * (above + below + q) + water)

    pts: list[tuple[float, float]] = [(0.0, p(0.0))]
    if 0 < hw < he:
        pts.append((hw, p(hw)))
    pts.append((he, -k0 * q))
    if q > 0:
        pts.append((he, 0.0))
    return tuple(pts), k0


@dataclass(frozen=True)
class Bars:
    dia: int
    spacing: float

    @property
    def area(self) -> float:
        return 1000.0 * bar_area(self.dia) / self.spacing

    @property
    def label(self) -> str:
        return f"T{self.dia} @ {self.spacing:.0f}"


@dataclass(frozen=True)
class Context:
    fck: float
    fy: float
    m: float  # the long-term modular ratio
    limit: float  # mm
    cover: float  # mm
    small: bool  # no dimension above 15 m


@dataclass(frozen=True)
class Verdict:
    """A face's bars against its points: the greatest steel needed at collapse (and where), the greatest moment about the bars there
    against the limiting moment, the widest crack (and where, its kind), the greatest stress in service."""

    req: float
    req_point: Point | None
    m_s: float  # kN m/m
    m_lim: float
    width: float
    width_point: Point | None
    kind: str
    fs: float


def verdict(ctx: Context, t: float, area: float, depth: float, acr: float, c_min: float, far: is3370.Layer, points: list[Point]) -> Verdict:
    near = is3370.Layer(area, depth)
    m_lim = is456.limiting_moment(ctx.fck, ctx.fy, 1000.0, depth)
    req, req_p, ms = 0.0, None, -math.inf
    width, width_p, kind, fs = 0.0, None, "compression", 0.0
    for p in points:
        st = is3370.tension_steel(1000.0, t, depth, far.depth, ctx.fck, ctx.fy, GAMMA_F * p.m * 1e6, GAMMA_F * p.n * 1e3)
        ms = max(ms, st.m_s)
        a = st.area
        if not math.isfinite(a):  # beyond the limiting moment: the steel at it, the check of the moment failing
            a = is3370.tension_steel(1000.0, t, depth, far.depth, ctx.fck, ctx.fy, m_lim + GAMMA_F * p.n * 1e3 * (depth - t / 2.0),
                                     GAMMA_F * p.n * 1e3).area
        if a > req or req_p is None:
            req, req_p = a, p
        w = is3370.crack_width(1000.0, t, near, far, ctx.m, p.m * 1e6, p.n * 1e3, acr, c_min, ctx.limit)
        if w.width > width or width_p is None:
            width, width_p, kind = w.width, p, w.kind
        fs = max(fs, w.fs)
    return Verdict(req, req_p, max(ms, 0.0) / 1e6, m_lim / 1e6, width, width_p, kind, fs)


def passes(ctx: Context, v: Verdict, area: float, least: float, spacing: float, s_max: float) -> bool:
    return (area >= least - 1e-6 and spacing <= s_max + 1e-9 and v.req <= area + 1e-6 and v.m_s <= v.m_lim + 1e-9
            and v.width <= ctx.limit + 1e-9 and v.fs <= is3370.STEEL_STRESS * ctx.fy + 1e-9)


@dataclass(frozen=True)
class Shear:
    """Shear without shear reinforcement (IS 456 Cl. 40.2 with Cl. 40.2.1.1's k for a slab) on a face's bars in tension: at the base
    on the vertical bars, at the joints on the horizontal (interpretation 302)."""

    where: str  # "base" or "joints"
    face: str
    vu: float  # kN/m
    d: float
    pt: float
    k: float
    tc: float
    tau: float
    point: Point

    @property
    def ok(self) -> bool:
        return self.tau <= self.k * self.tc + 1e-9


def shear_of(ctx: Context, t: float, where: str, face: str, p: Point, area: float, depth: float) -> Shear:
    vu = GAMMA_F * p.m
    pt = min(100.0 * area / (1000.0 * depth), 3.0)
    return Shear(where, face, vu, depth, pt, shear_factor_k(t), is456.tau_c(ctx.fck, pt), vu * 1e3 / (1000.0 * depth), p)


@dataclass(frozen=True)
class FaceDesign:
    """One face's bars in one direction of a wall or a group of walls, or of the floor's edge, and what governs them."""

    group: str
    direction: str
    face: str
    t: float  # mm
    bars: Bars
    area: float  # mm2/m, with any extra bars
    depth: float  # mm, the bars' centre from the far face
    cover: float  # mm, to the bars' surface
    least: float  # mm2/m
    s_max: float
    v: Verdict
    ok: bool
    shear: Shear | None = None  # the shear on these bars in tension, where they carry one


def sizes_for(t: float) -> list[int]:
    """The bar sizes a section t mm thick takes: IS 456 Cl. 26.5.2.2, not more than an eighth of the thickness."""
    return [d for d in DIAS if d <= t / 8.0] or [DIAS[0]]


def design_face(ctx: Context, group: str, direction_: str, face: str, t: float, points: list[Point], least: float,
                depth_of: Any, cover_of: Any, far: is3370.Layer, shear: tuple[str, Point] | None = None) -> FaceDesign:
    """The bars of one face (interpretation 302): of each size the widest spacing, in 10 mm steps from 100 mm to the most allowed,
    that passes every point and the shear on them, and of those the least steel; the largest size at 100 mm where none passes."""

    def trial(bars: Bars) -> FaceDesign:
        depth, cover = depth_of(bars.dia), cover_of(bars.dia)
        s_max = min(LONGEST_SPACING, 3.0 * depth)
        v = verdict(ctx, t, bars.area, depth, is3370.a_cr(bars.spacing, cover, bars.dia), cover, far, points)
        sh = shear_of(ctx, t, shear[0], face, shear[1], bars.area, depth) if shear is not None else None
        return FaceDesign(group, direction_, face, t, bars, bars.area, depth, cover, least, s_max, v,
                          passes(ctx, v, bars.area, least, bars.spacing, s_max) and (sh is None or sh.ok), sh)

    best: FaceDesign | None = None
    sizes = sizes_for(t)
    for dia in sizes:
        s_max = min(LONGEST_SPACING, 3.0 * depth_of(dia))
        steps = [LEAST_SPACING + 10.0 * q for q in range(int((s_max - LEAST_SPACING) / 10.0 + 1e-9) + 1)]
        if not steps or not trial(Bars(dia, steps[0])).ok:
            continue
        lo, hi = 0, len(steps) - 1
        while lo < hi:  # the widest that passes: passing is monotone in the spacing
            mid = (lo + hi + 1) // 2
            lo, hi = (mid, hi) if trial(Bars(dia, steps[mid])).ok else (lo, mid - 1)
        fd = trial(Bars(dia, steps[lo]))
        if best is None or fd.area < best.area * (1.0 - 1e-6):
            best = fd
    return best if best is not None else trial(Bars(sizes[-1], LEAST_SPACING))


def verify(ctx: Context, fd: FaceDesign, points: list[Point], far: is3370.Layer) -> FaceDesign:
    """The face again with the far face's bars as provided."""
    v = verdict(ctx, fd.t, fd.area, fd.depth, is3370.a_cr(fd.bars.spacing, fd.cover, fd.bars.dia), fd.cover, far, points)
    return FaceDesign(fd.group, fd.direction, fd.face, fd.t, fd.bars, fd.area, fd.depth, fd.cover, fd.least, fd.s_max, v,
                      passes(ctx, v, fd.area, fd.least, fd.bars.spacing, fd.s_max) and (fd.shear is None or fd.shear.ok), fd.shear)


def mesh(least: float, depth_of: Any, t: float) -> Bars:
    """The least steel of a mesh: of each size the widest spacing in 10 mm steps that gives the area and is within 3 d and 300 mm,
    and of those the least steel."""
    best: Bars | None = None
    for dia in sizes_for(t):
        s_max = min(LONGEST_SPACING, 3.0 * depth_of(dia))
        s = math.floor(min(1000.0 * bar_area(dia) / least, s_max) / 10.0 + 1e-9) * 10.0
        if s < LEAST_SPACING:
            continue
        b = Bars(dia, s)
        if best is None or b.area < best.area * (1.0 - 1e-6):
            best = b
    return best or Bars(DIAS[-1], LEAST_SPACING)


def floor_lambda(fck: float, t: float, subgrade: float) -> float:
    """lambda = [k_s / (4 E_c I)]^(1/4), 1/m: the floor on the ground as a beam on an elastic foundation, E_c short-term (IS 456
    Cl. 6.2.3.1), t in mm, k_s in kN/m3 (interpretation 303)."""
    ec = 5000.0 * math.sqrt(fck) * 1000.0  # kN/m2
    return (subgrade / (4.0 * ec * (t / 1000.0) ** 3 / 12.0)) ** 0.25


def edge_bars(ctx: Context, t: float, face: str, mesh_: Bars, other: Bars, dpt: float, other_d: float, zl: float, pts: list[Point],
              lam: float) -> tuple[FaceDesign, Bars | None, float, float]:
    """A floor's face at a wall's foot (interpretation 303): the mesh alone, or with extra bars of one size between its bars where
    it does not pass; the extra bars run to where the mesh carries the moment by its share of the steel, the moment spreading into
    the floor as M = M_0 e^-lx (cos lx + sin lx), on by d or 12 phi, and not less than L_d. Returns the section's design, the extra
    bars (None), their reach from the wall's face (mm) and their L_d."""
    c = ctx.cover
    far = is3370.Layer(other.area, t - other_d)
    s_max = min(LONGEST_SPACING, 3.0 * dpt)
    cover_to = c + mesh_.dia

    def trial(add: Bars | None) -> FaceDesign:
        area = mesh_.area + (add.area if add is not None else 0.0)
        spacing, dia = (mesh_.spacing, mesh_.dia) if add is None else (mesh_.spacing / 2.0, min(mesh_.dia, add.dia))
        v = verdict(ctx, t, area, dpt, is3370.a_cr(spacing, cover_to, dia), cover_to, far, pts)
        return FaceDesign("floor", "edge", face, t, mesh_, area, dpt, cover_to, zl, s_max, v, passes(ctx, v, area, zl, mesh_.spacing, s_max))

    fd = trial(None)
    add: Bars | None = None
    if not fd.ok:
        for dia in sizes_for(t):
            add = Bars(dia, mesh_.spacing)
            fd = trial(add)
            if fd.ok:
                break
    if add is None:
        return fd, None, 0.0, 0.0
    share = mesh_.area / fd.area
    lo, hi = 0.0, 3.0 * math.pi / (4.0 * lam)
    for _ in range(80):
        mid = (lo + hi) / 2.0
        lo, hi = (mid, hi) if math.exp(-lam * mid) * (math.cos(lam * mid) + math.sin(lam * mid)) > share else (lo, mid)
    ld = is456.development_length(add.dia, ctx.fck, ctx.fy)
    return fd, add, max(hi * 1000.0 + max(dpt, 12.0 * add.dia), ld), ld


# ---------------------------------------------------------------------------------------------------------------- the sheet


def materials(sheet: CalcSheet, fck_grade: int, fy_grade: int, cover: float, crack: str, m: float, limit: float) -> None:
    """The sheet's first section: the grade and the cover against IS 3370's least, the long-term modular ratio, the cracks' limit."""
    fck = float(fck_grade)
    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade and steel", "f_ck, f_y", "", f"M{fck_grade}, Fe {fy_grade}", "")
    sheet.check("grade", f"{is3370.PART1}", "The leanest reinforced concrete retaining a liquid, as commonly published", "f_ck", fck, ">=",
                "f_ck,min", float(is3370.LEAST_GRADE), "N/mm2", 0, ratio=False)
    sheet.check("cover", f"{is3370.PART2}", "Cover to every bar, as commonly published", "c", cover, ">=", "c_min",
                is3370.LEAST_COVER, "mm", 0, ratio=False)
    sheet.step(f"{REF}, Cl. 6.2.3.1", "Modular ratio for the crack widths, the concrete's modulus halved for creep (interpretation 298)",
               "m = E_s / (E_c / 2), E_c = 5000 sqrt(f_ck)", f"E_c = {5000.0 * math.sqrt(fck):.0f} N/mm2", m, "", 2)
    sheet.step(f"{is3370.PART2}", "Width of the cracks allowed", "W_lim", CRACK_LABELS[crack], limit, "mm", 1)


def face_sheet(sheet: CalcSheet, ctx: Context, fd: FaceDesign, key: str, where: Callable[[Point | None], str],
               what: str | None = None) -> None:
    """A face's bars on the sheet: the governing point, the steel at collapse, the least steel, the bars provided, and the checks of
    the steel, the limiting moment, the cracks, the stress, the least steel, the spacing and any shear."""
    v = fd.v
    what = what or f"{DIRECTION_WORDS[fd.direction].capitalize()}, {FACE_WORDS[fd.face]}"
    rp, wp = v.req_point, v.width_point
    if rp is not None:
        sheet.step("Analysis", f"{what}: the moment and the direct tension needing most steel ({where(rp)})", "M, N",
                   "in service", f"{rp.m:.2f} kN m/m, {rp.n:.2f} kN/m", "")
    sheet.step(f"{REF}, Annex G-1.1(b)", f"{what}: steel at collapse, {fd.bars.dia} mm bars at d = {fd.depth:.0f} mm (interpretation 297)",
               "A_req = A_1(M_u - N_u (d - h/2)) + N_u / 0.87 f_y", f"M_u, N_u = {GAMMA_F} M, {GAMMA_F} N", v.req, "mm2/m", 0)
    zone = min(fd.t / 2.0, is3370.DEEPEST_ZONE)
    sheet.step(is3370.PART2, f"{what}: the least steel, {100.0 * fd.least / (1000.0 * zone):.2f} % of the surface zone (interpretation 299)",
               "A_min = rho_min z b", f"z = {zone:.0f} mm", fd.least, "mm2/m", 0)
    sheet.step("Provided", f"{what}: {fd.bars.label}", "A_s", "", fd.area, "mm2/m", 0)
    sheet.check(f"{key}_collapse", f"{REF}, Annex G-1.1(b)", f"{what}: steel at collapse (interpretation 297)", "A_s", fd.area, ">=", "A_req",
                v.req, "mm2/m", 0)
    sheet.check(f"{key}_mlim", f"{REF}, Annex G-1.1(c)", f"{what}: the moment about the bars within the limiting moment", "M_s", v.m_s, "<=",
                "M_u,lim", v.m_lim, "kN m/m", 1)
    if wp is not None:
        sheet.step(f"{REF}, Annex F",
                   f"{what}: the widest crack ({where(wp)}; {'the whole section in tension' if v.kind == 'tension' else 'in flexure'}; "
                   "interpretation 298)",
                   "W = 3 a_cr eps_m / [1 + 2 (a_cr - c_min)/(h - x)]" if v.kind != "tension" else "W = 3 a_cr eps_m",
                   f"M = {wp.m:.2f} kN m/m, N = {wp.n:.2f} kN/m, a_cr = {is3370.a_cr(fd.bars.spacing, fd.cover, fd.bars.dia):.1f} mm",
                   v.width, "mm", 3)
    sheet.check(f"{key}_crack", is3370.PART2, f"{what}: width of the cracks (interpretation 298)", "W", v.width, "<=", "W_lim",
                ctx.limit, "mm", 3)
    sheet.check(f"{key}_stress", is3370.PART2, f"{what}: stress in the bars in service, not above 0.8 f_y (interpretation 298)", "f_s",
                v.fs, "<=", "0.8 f_y", is3370.STEEL_STRESS * ctx.fy, "N/mm2", 0)
    sheet.check(f"{key}_least", is3370.PART2, f"{what}: the least steel of the surface zone (interpretation 299)", "A_s", fd.area, ">=",
                "A_min", fd.least, "mm2/m", 0)
    sheet.check(f"{key}_spacing", f"{REF}, Cl. 26.3.3(b)(1)", f"{what}: spacing, not more than 3 d nor 300 mm", "s", fd.bars.spacing, "<=",
                "s_max", fd.s_max, "mm", 0)
    sh = fd.shear
    if sh is not None:
        place = "at the base" if sh.where == "base" else "at the joints"
        sheet.step("Analysis", f"Shear {place} on the {FACE_WORDS[fd.face]} in tension ({where(sh.point)})", "V_u = 1.5 V",
                   f"V = {sh.point.m:.2f} kN/m", sh.vu, "kN/m", 2)
        sheet.step(f"{REF}, Table 19 and Cl. 40.2.1.1", f"Shear strength {place}, p_t = {sh.pt:.3f} %", "k tau_c", f"k = {sh.k:.2f}",
                   sh.k * sh.tc, "N/mm2", 3)
        sheet.check(f"{key}_shear", f"{REF}, Cl. 40.2.1.1", f"Shear {place} without shear reinforcement (interpretation 302)", "tau_v", sh.tau,
                    "<=", "k tau_c", sh.k * sh.tc, "N/mm2", 3)


def fd_data(fd: FaceDesign) -> dict[str, Any]:
    """A face's design as the result's data."""
    v = fd.v

    def where(p: Point | None) -> dict[str, Any] | None:
        return None if p is None else {"m": round(p.m, 6), "n": round(p.n, 6), "case": p.case, "plate": p.plate, "x": round(p.x, 6),
                                       "y": round(p.y, 6)}

    sh = fd.shear
    return {"dia": fd.bars.dia, "spacing": fd.bars.spacing, "area": round(fd.area, 4), "depth": round(fd.depth, 3), "cover": fd.cover,
            "least": round(fd.least, 4), "s_max": round(fd.s_max, 3), "req": round(v.req, 4), "req_at": where(v.req_point),
            "m_s": round(v.m_s, 6), "m_lim": round(v.m_lim, 6), "width": round(v.width, 6), "width_at": where(v.width_point), "kind": v.kind,
            "fs": round(v.fs, 4), "ok": fd.ok,
            "shear": None if sh is None else {"where": sh.where, "vu": round(sh.vu, 6), "d": round(sh.d, 3), "pt": round(sh.pt, 6),
                                              "k": round(sh.k, 6), "tc": round(sh.tc, 6), "tau": round(sh.tau, 6)}}


def points_data(pts: list[Point]) -> list[list[float]]:
    return [[round(p.m, 6), round(p.n, 6)] for p in pts]
