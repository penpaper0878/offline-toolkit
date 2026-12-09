"""Punching outlines by hand, for the independent hand checks of the combined and trapezoidal footings (STR-049).

The engines sweep the union of the columns' rectangles at d/2 into strips between its breakpoints, take the strips' long
sides and the steps between them as pieces, and sum J_c piece by piece in closed form (app/engineering/punching.py).
Here the outline is found another way: every side of every rectangle, less the parts within another rectangle, on the
footing's ends or on its edges, a side shared with an earlier rectangle counted once. b_0, the centroid and J_c come from
their definitions by Simpson's rule over each face (exact: the integrands are at most quadratic along a face):

    J_c = sum over the faces of d int u^2 ds,  plus l d^3/12 for each face in the plane of the moment (ACI 318).

The area within and its centroid are found by inclusion and exclusion: the rectangles share the long axis, so their
overlap is a rectangle too. Cl. 31.3.3 gives alpha from the outline's extents; Cl. 31.6.2.2 the share 1 - alpha by shear.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

EPS = 1e-6

Rect = tuple[float, float, float]  # x0, x1 (mm from the left end), h (mm across, centred on the long axis)
Face = tuple[float, float, float, float]  # x1, y1, x2, y2


def _less(spans: list[tuple[float, float]], a: float, b: float) -> list[tuple[float, float]]:
    """The spans less the open interval (a, b)."""
    out = []
    for lo, hi in spans:
        if b <= lo + EPS or a >= hi - EPS:
            out.append((lo, hi))
            continue
        if a > lo + EPS:
            out.append((lo, a))
        if b < hi - EPS:
            out.append((b, hi))
    return out


def faces(rects: list[Rect], L: float, on_edge: Callable[[Rect], bool]) -> list[Face]:
    """The faces of the outline of the union of the rectangles. ``on_edge(r)`` says whether the long sides of r lie on the
    footing's edges."""
    out: list[Face] = []
    for k, (x0, x1, h) in enumerate(rects):
        others = [(j, r) for j, r in enumerate(rects) if j != k]
        if not on_edge(rects[k]):
            for y in (-h / 2, h / 2):
                spans = [(x0, x1)]
                for j, (r0, r1, rh) in others:
                    if abs(y) < rh / 2 - EPS or (abs(abs(y) - rh / 2) <= EPS and j < k):
                        spans = _less(spans, r0, r1)
                out += [(a, y, b, y) for a, b in spans if b - a > EPS]
        for x in (x0, x1):
            if x <= EPS or x >= L - EPS:
                continue  # an end of the footing: no face
            spans = [(-h / 2, h / 2)]
            for j, (r0, r1, rh) in others:
                if r0 + EPS < x < r1 - EPS or ((abs(x - r0) <= EPS or abs(x - r1) <= EPS) and j < k):
                    spans = _less(spans, -rh / 2, rh / 2)
            out += [(x, a, x, b) for a, b in spans if b - a > EPS]
    return out


def _simpson(f: Callable[[float], float], a: float, b: float) -> float:
    return (b - a) / 6 * (f(a) + 4 * f((a + b) / 2) + f(b))


@dataclass
class Outline:
    faces: list[Face]
    d: float

    @property
    def b0(self) -> float:
        return sum(abs(x2 - x1) + abs(y2 - y1) for x1, y1, x2, y2 in self.faces)

    def _along(self, f: Face, axis: str) -> tuple[float, float, bool]:
        """The face's ends along the axis, and whether it lies in the plane of a moment along that axis."""
        x1, y1, x2, y2 = f
        if axis == "x":
            return min(x1, x2), max(x1, x2), abs(y1 - y2) <= EPS
        return min(y1, y2), max(y1, y2), abs(x1 - x2) <= EPS

    def centroid(self, axis: str) -> float:
        total = 0.0
        for f in self.faces:
            a, b, along = self._along(f, axis)
            length = abs(f[2] - f[0]) + abs(f[3] - f[1])
            total += _simpson(lambda u: u, a, b) if along else length * a
        return total / self.b0

    def extent(self, axis: str) -> float:
        vs = [v for f in self.faces for v in ((f[0], f[2]) if axis == "x" else (f[1], f[3]))]
        return max(vs) - min(vs)

    def j(self, axis: str) -> float:
        c, d, total = self.centroid(axis), self.d, 0.0
        for f in self.faces:
            a, b, along = self._along(f, axis)
            length = abs(f[2] - f[0]) + abs(f[3] - f[1])
            if along:
                total += d * _simpson(lambda u: (u - c) ** 2, a, b) + length * d ** 3 / 12
            else:
                total += d * length * (a - c) ** 2
        return total

    def reach(self, axis: str, sign: float) -> float:
        c = self.centroid(axis)
        vs = [v for f in self.faces for v in ((f[0], f[2]) if axis == "x" else (f[1], f[3]))]
        return max(((v - c) if sign >= 0 else (c - v)) for v in vs)


def area_and_centroid(rects: list[Rect]) -> tuple[float, float]:
    """The area within the union of one or two rectangles on the long axis (mm2) and its centroid along (mm)."""
    parts = [(x1 - x0) * h for x0, x1, h in rects]
    firsts = [(x1 - x0) * h * (x0 + x1) / 2 for x0, x1, h in rects]
    if len(rects) == 2:
        (a0, a1, ha), (b0, b1, hb) = rects
        lo, hi = max(a0, b0), min(a1, b1)
        if hi > lo:
            parts.append(-(hi - lo) * min(ha, hb))
            firsts.append(-(hi - lo) * min(ha, hb) * (lo + hi) / 2)
    return sum(parts), sum(firsts) / sum(parts)


def share(o: Outline, axis: str, m_knm: float) -> dict[str, float]:
    """The share of a moment carried by shear on the outline (Cl. 31.3.3, 31.6.2.2) and the stress it adds."""
    a1, a2 = o.extent(axis), o.extent("y" if axis == "x" else "x")
    gamma = 1 - 1 / (1 + 2 / 3 * math.sqrt(a1 / a2))
    j, c = o.j(axis), o.reach(axis, m_knm)
    return {"m": m_knm, "a1": a1, "a2": a2, "gamma": gamma, "j": j, "c": c, "tau": gamma * abs(m_knm) * 1e6 * c / j}


def moments_by_hand(name: str, p: dict, cols: tuple[int, ...], vp: float, rr: list[Rect], dp: float, L: float, on_edge: Callable[[Rect], bool],
                    x: list[float], pu: list[float], mu: list[float], mb: list[float], same: Callable[[str, float, float], None],
                    bad: list[str]) -> float:
    """The moment about the outline's centroid and the shares carried by eccentric shear (interpretation 133), against the engine's;
    returns the punching stress with them."""
    o = Outline(faces(rr, L, on_edge), dp)
    same(f"b0 {cols} by its faces", o.b0, p["b0"])
    tau = vp * 1e3 / (o.b0 * dp)
    same(f"tau_V {cols}", p["tau_v"], tau)
    carries = not any(on_edge(r) for r in rr) and not (min(r[0] for r in rr) <= 1e-9 and max(r[1] for r in rr) >= L - 1e-9)
    if p["carries"] != carries:
        bad.append(f"{name}: punching {cols} carries moments: engine {p['carries']}, hand {carries}")
        return tau
    if not carries:
        if p["moments"]:
            bad.append(f"{name}: punching {cols} parts the footing yet carries {list(p['moments'])}")
        return tau
    xb = o.centroid("x")
    _, xa = area_and_centroid(rr)
    m_cols = sum(mu[c - 1] for c in cols)
    m_load = sum(pu[c - 1] * (x[c - 1] - xb) / 1000 for c in cols)
    m_p = (sum(pu[c - 1] for c in cols) - vp) * (xa - xb) / 1000
    for key, eng, hand in (("x_bar", p["x_bar"], xb), ("x_area", p["x_area"], xa), ("m_cols", p["m_cols"], m_cols), ("m_load", p["m_load"], m_load),
                           ("m_pressure", p["m_pressure"], m_p)):
        same(f"punching {cols} {key}", eng, hand)
    want = {}
    m_l, m_b = m_cols + m_load - m_p, sum(mb[c - 1] for c in cols)
    if abs(m_l) > 1e-6:
        want["L"] = share(o, "x", m_l)
    if abs(m_b) > 1e-6:
        want["B"] = share(o, "y", m_b)
    if set(want) != set(p["moments"]):
        bad.append(f"{name}: punching {cols} moments in the planes {list(p['moments'])} against {list(want)}")
        return tau
    for plane, w in want.items():
        for key, v in w.items():
            same(f"punching {cols} {plane} {key}", p["moments"][plane][key], v)
        tau += w["tau"]
    return tau
