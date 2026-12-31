"""Thin plates in bending by Kirchhoff's theory: the walls of a tank, rectangles standing on a base and joined along vertical lines.

A plate is a wall: x along its length from its start, y up from its base, w its deflection along its normal n, and a pressure p(y)
on it along n, uniform along its length. Where walls meet, a vertical line of each does not deflect, the walls meeting there holding
it in their planes, and every wall meeting at the joint turns through the joint's rotation phi about the vertical: the wall's slope
along the line, w_x, is s phi, s = +1 where n lies a quarter turn anticlockwise (seen from above) from the wall's direction x and
-1 where it lies a quarter turn clockwise. A joint of one wall is a hinge; a joint may be held from turning.

    D nabla^4 w = p,  D = E t^3 / [12 (1 - nu^2)],
    M_x = -D (w_xx + nu w_yy),  M_y = -D (w_yy + nu w_xx),  M_xy = -D (1 - nu) w_xy:

a positive moment puts the face on the side of n in tension. M_x bends the wall about the vertical (its horizontal bars), M_y about
the horizontal (its vertical bars).

The plates are divided into the rectangles of Bogner, Fox and Schmit (1965): w, w_x, w_y and w_xy at each corner, the deflection a
product of Hermite's cubics in x and in y, so that w and both its slopes are continuous between elements (a conforming element). The
stiffness, D times the integral of w_xx^2 + w_yy^2 + 2 nu w_xx w_yy + 2 (1 - nu) w_xy^2 over each element, and the loads are
integrated exactly. The elements are square, of a side H / n_y, at the joints, and grow away from them (``mesh_lines``). The joints
share the rotation phi and its rate up the line, d phi/dy; the base is fixed or hinged, the top free, hinged or fixed. The matrix is
factorised by Cholesky within its envelope, the unknowns in the reverse Cuthill-McKee order (``envelope``), once for every case.

The results at the nodes. Within a plate the moments are averaged over the elements meeting at a node. On a fixed base or top and
along a line they are taken by equilibrium: the elements' forces on the slope across the edge, spread along it (``edge_values``),
which converges faster than the curvatures do there; and w being nought along such an edge, M_x = nu M_y on the base and
M_y = nu M_x on a line, both nought where a line meets the base or a held top. The forces on the base, the top and the joints are
spread likewise from the reactions at the constrained deflections: the shear at each edge and the force a wall puts on its joints.

Units: metres, kN/m2 for the pressure, kN m for D; moments in kN m/m, forces on an edge in kN/m.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from app.engineering.envelope import Envelope, first_columns, rcm_order

Base = Literal["fixed", "hinged"]
Top = Literal["free", "hinged", "fixed"]
Pressure = tuple[tuple[float, float], ...]  # (y, p) in order of y: p linear between the points, nought outside them; two at one y a step

_G5 = ((0.0, 0.5688888888888889), (0.5384693101056831, 0.4786286704993665), (0.9061798459386640, 0.2369268850561891))
GAUSS5 = tuple(sorted({((1 + s * t) / 2, w / 2) for t, w in _G5 for s in (-1, 1)}))  # on [0, 1]: exact to the ninth degree
GAUSS3 = ((0.5 - math.sqrt(0.15), 5 / 18), (0.5, 8 / 18), (0.5 + math.sqrt(0.15), 5 / 18))  # on [0, 1]: to the fifth degree

_XI = (0, 1, 1, 0)  # the element's corners (0, 0), (a, 0), (a, b), (0, b)
_ETA = (0, 0, 1, 1)
# For each of the 16 unknowns (corner c, then w, w_x, w_y, w_xy), its cubic in x and its cubic in y (0: the value at the start,
# 1: the slope at the start, 2: the value at the end, 3: the slope at the end).
_PAIR = tuple((2 * _XI[c] + (t in (1, 3)), 2 * _ETA[c] + (t in (2, 3))) for c in range(4) for t in range(4))


@dataclass(frozen=True)
class Line:
    """A vertical line of a plate that does not deflect: at its ends, and where another wall meets it."""

    x: float  # m from the plate's start
    joint: int  # the joint's index
    sign: int  # s: the plate's slope w_x along the line is s times the joint's rotation


@dataclass(frozen=True)
class Plate:
    length: float  # m
    rigidity: float  # D, kN m
    lines: tuple[Line, ...]  # in order of x, the first at 0 and the last at the length


@dataclass(frozen=True)
class Model:
    plates: tuple[Plate, ...]
    height: float  # m, every plate's
    nu: float
    base: Base
    top: Top
    held: frozenset[int] = frozenset()  # joints held from turning
    ny: int = 8  # elements up the height
    grow: float = 1.5  # the ratio of neighbouring elements' lengths away from a joint
    longest: float = 0.5  # the longest element along a plate, times the height
    most: int = 24  # the most elements across a span between two lines


@dataclass(frozen=True)
class PlateResult:
    xs: tuple[float, ...]  # the nodes along the plate, m
    ys: tuple[float, ...]  # and up it, m
    w: list[list[float]]  # [i][j], m
    mx: list[list[float]]  # kN m/m: within the plate averaged over the elements at a node; on a fixed edge or a line, by equilibrium
    my: list[list[float]]
    mxy: list[list[float]]
    base: list[float]  # at each x, the force of the plate on its base along n, kN/m: the shear at the base
    top: list[float]  # likewise on the top where it is held, else nought
    before: list[list[float]]  # for each line, at each y, the force on the joint along n of the part of the plate before it, kN/m
    after: list[list[float]]  # and of the part after it: their sum the plate's force on the joint, each the shear on its side
    mx_before: list[list[float]]  # for each line, at each y, M_x at the line in the part before it, by equilibrium
    mx_after: list[list[float]]  # and in the part after it
    load: float  # kN, the pressure on the plate
    reaction: float  # kN, the forces on its base, top and lines: the load, in equilibrium


def hermite(xi: float, a: float) -> tuple[tuple[float, ...], tuple[float, ...], tuple[float, ...]]:
    """Hermite's cubics on an element of length a at xi = x / a: their values, first and second derivatives in x."""
    x2 = xi * xi
    x3 = x2 * xi
    v = (1 - 3 * x2 + 2 * x3, a * (xi - 2 * x2 + x3), 3 * x2 - 2 * x3, a * (x3 - x2))
    d1 = ((6 * x2 - 6 * xi) / a, 1 - 4 * xi + 3 * x2, (6 * xi - 6 * x2) / a, 3 * x2 - 2 * xi)
    d2 = ((12 * xi - 6) / a ** 2, (6 * xi - 4) / a, (6 - 12 * xi) / a ** 2, (6 * xi - 2) / a)
    return v, d1, d2


@functools.lru_cache(maxsize=256)
def matrices_1d(a: float) -> tuple[tuple[tuple[float, ...], ...], ...]:
    """The integrals over an element of length a of the cubics' products: (h h, h' h', h'' h'', h'' h), each 4 x 4."""
    m = [[0.0] * 4 for _ in range(4)]
    g = [[0.0] * 4 for _ in range(4)]
    k = [[0.0] * 4 for _ in range(4)]
    c = [[0.0] * 4 for _ in range(4)]
    for t, wt in GAUSS5:
        v, d1, d2 = hermite(t, a)
        for p in range(4):
            for r in range(4):
                m[p][r] += wt * a * v[p] * v[r]
                g[p][r] += wt * a * d1[p] * d1[r]
                k[p][r] += wt * a * d2[p] * d2[r]
                c[p][r] += wt * a * d2[p] * v[r]
    return tuple(tuple(tuple(row) for row in mat) for mat in (m, g, k, c))


@functools.lru_cache(maxsize=256)
def element_stiffness(a: float, b: float, nu: float) -> tuple[tuple[float, ...], ...]:
    """The stiffness of an element a by b for D = 1: the integral of w_xx^2 + w_yy^2 + 2 nu w_xx w_yy + 2 (1 - nu) w_xy^2, its
    terms products of the integrals in x and in y."""
    mx, gx, kx, cx = matrices_1d(a)
    my, gy, ky, cy = matrices_1d(b)
    out = []
    for p1, q1 in _PAIR:
        out.append(tuple(kx[p1][p2] * my[q1][q2] + mx[p1][p2] * ky[q1][q2] + nu * (cx[p1][p2] * cy[q2][q1] + cx[p2][p1] * cy[q1][q2])
                         + 2 * (1 - nu) * gx[p1][p2] * gy[q1][q2] for p2, q2 in _PAIR))
    return tuple(out)


@functools.lru_cache(maxsize=256)
def corner_curvatures(a: float, b: float) -> tuple[tuple[tuple[float, ...], tuple[float, ...], tuple[float, ...]], ...]:
    """For each corner of an element a by b, the coefficients giving w_xx, w_yy and w_xy there from its 16 unknowns."""
    out = []
    for c in range(4):
        vx, dx, ddx = hermite(float(_XI[c]), a)
        vy, dy, ddy = hermite(float(_ETA[c]), b)
        out.append((tuple(ddx[p] * vy[q] for p, q in _PAIR), tuple(vx[p] * ddy[q] for p, q in _PAIR),
                    tuple(dx[p] * dy[q] for p, q in _PAIR)))
    return tuple(out)


def pressure_at(points: Pressure, y: float) -> float:
    """The pressure at y, between two of its points (y not at a step); nought outside them."""
    for (y1, p1), (y2, p2) in zip(points, points[1:], strict=False):
        if y1 < y2 and y1 <= y <= y2:
            return p1 + (p2 - p1) * (y - y1) / (y2 - y1)
    return 0.0


def element_load(a: float, b: float, y0: float, points: Pressure) -> list[float]:
    """The loads on the 16 unknowns of an element a by b, its base at y0, from the pressure: the integral of each unknown's
    function times p, taken exactly in pieces between the pressure's points."""
    ix = (a / 2, a * a / 12, a / 2, -a * a / 12)  # the integrals of the cubics along x
    cuts = sorted({y0, y0 + b} | {y for y, _ in points if y0 < y < y0 + b})
    jy = [0.0] * 4
    for lo, hi in zip(cuts, cuts[1:], strict=False):
        for t, wt in GAUSS3:
            y = lo + (hi - lo) * t
            v, _, _ = hermite((y - y0) / b, b)
            pv = pressure_at(points, y)
            for q in range(4):
                jy[q] += wt * (hi - lo) * v[q] * pv
    return [ix[p] * jy[q] for p, q in _PAIR]


def segment(span: float, first: float, grow: float, longest: float, most: int = 24) -> list[float]:
    """The elements' lengths across a span between two lines: from `first` at each end, each the last times `grow` but not above
    `longest`, the whole scaled to the span. Where that would take more than `most` elements, the longest is lengthened until it
    does not, and where even growing without a limit would, `most` elements grow from `first` by the ratio that fills the span (the
    middle of a long, low wall bends as a cantilever, the same at every x, so long elements there lose nothing)."""
    while True:
        half: list[float] = []
        total, size = 0.0, first
        while 2.0 * total < span * (1.0 - 1e-9):
            half.append(size)
            total += size
            size = min(size * grow, longest)
        if 2 * len(half) <= most:
            scale = span / (2.0 * total)
            return [s * scale for s in half + half[::-1]]
        if longest >= span:
            break
        longest *= 1.25
    k = max(1, most // 2)
    lo, hi = 1.0, max(grow, 2.0)
    while first * sum(hi ** q for q in range(k)) * 2 < span:
        hi *= 2.0
    for _ in range(200):  # the ratio by bisection
        g = (lo + hi) / 2
        lo, hi = (g, hi) if first * sum(g ** q for q in range(k)) * 2 < span else (lo, g)
    half = [first * hi ** q for q in range(k)]
    scale = span / (2.0 * sum(half))
    return [s * scale for s in half + half[::-1]]


def mesh_lines(plate: Plate, height: float, ny: int, grow: float, longest: float, most: int = 24) -> list[float]:
    """The x of the nodes along a plate: its lines, and between them elements square at the lines growing towards the middle."""
    xs = [0.0]
    for ln, nxt in zip(plate.lines, plate.lines[1:], strict=False):
        for s in segment(nxt.x - ln.x, height / ny, grow, longest * height, most):
            xs.append(xs[-1] + s)
        xs[-1] = nxt.x
    return xs


def _check(model: Model) -> None:
    joints = {ln.joint for p in model.plates for ln in p.lines}
    for k, p in enumerate(model.plates):
        xs = [ln.x for ln in p.lines]
        if len(xs) < 2 or abs(xs[0]) > 1e-9 or abs(xs[-1] - p.length) > 1e-9 or any(b <= a for a, b in zip(xs, xs[1:], strict=False)):
            raise ValueError(f"Plate {k}: its lines must run in order from 0 to its length.")
        if any(ln.sign not in (1, -1) for ln in p.lines):
            raise ValueError(f"Plate {k}: a line's sign must be +1 or -1.")
        if not p.rigidity > 0:
            raise ValueError(f"Plate {k}: its rigidity must be positive.")
    if not model.height > 0 or model.ny < 1:
        raise ValueError("The plates need a height and at least one element up it.")
    if model.held - joints:
        raise ValueError("A joint held from turning is not a joint of any plate.")


def edge_values(forces: list[float], gaps: list[float], known: dict[int, float]) -> list[float]:
    """The values per metre along an edge of a quantity whose forces at the nodes are given (the shear on the nodes' w, or the
    moment on their slopes): a node's force is the integral of the quantity m(s) times the node's cubic,

        R = m (h_1 + h_2)/2 + m' 3 (h_2^2 - h_1^2)/20 + m'' (h_1^3 + h_2^3)/30 + ...,

    h_1 and h_2 the elements before and after the node, m' and m'' those of the parabola through the node and its neighbours (one
    side's at an end). The equations, one a node and banded, are solved directly; a node whose value is known keeps it. Spread
    over the node's share alone, R / [(h_1 + h_2)/2], the value would be in error by about h^2 m''/15."""
    n = len(forces)
    pos = [0.0]
    for g in gaps:
        pos.append(pos[-1] + g)
    if n < 3:
        return [known[i] if i in known else forces[i] / ((gaps[0] if gaps else 1.0) / 2) for i in range(n)]
    rows: list[dict[int, float]] = []
    rhs: list[float] = []
    for i in range(n):
        if i in known:
            rows.append({i: 1.0})
            rhs.append(known[i])
            continue
        h1 = gaps[i - 1] if i else 0.0
        h2 = gaps[i] if i < n - 1 else 0.0
        lo = max(0, min(i - 1, n - 3))
        nodes = (lo, lo + 1, lo + 2)
        row: dict[int, float] = {i: (h1 + h2) / 2}
        c1, c2 = 3.0 * (h2 * h2 - h1 * h1) / 20.0, (h1 ** 3 + h2 ** 3) / 30.0
        for q in nodes:  # Lagrange's parabola through the three nodes, at the node: its slope and second derivative
            others = [pos[r] - pos[i] for r in nodes if r != q]
            den = (pos[q] - pos[i] - others[0]) * (pos[q] - pos[i] - others[1])
            row[q] = row.get(q, 0.0) + c1 * (-(others[0] + others[1])) / den + c2 * 2.0 / den
        rows.append(row)
        rhs.append(forces[i])
    for piv in range(n):  # Gauss's elimination within the band, which no pivoting widens
        d = rows[piv][piv]
        for r in range(piv + 1, min(n, piv + 3)):
            fac = rows[r].get(piv, 0.0) / d
            if fac:
                for c, v in rows[piv].items():
                    rows[r][c] = rows[r].get(c, 0.0) - fac * v
                rhs[r] -= fac * rhs[piv]
    vals = [0.0] * n
    for i in range(n - 1, -1, -1):
        vals[i] = (rhs[i] - sum(v * vals[c] for c, v in rows[i].items() if c > i)) / rows[i][i]
    return vals


class Analysis:
    """The plates assembled and their matrix factorised; ``case`` solves for the pressures of one case of loads."""

    def __init__(self, model: Model):
        _check(model)
        self.model = model
        ny, h = model.ny, model.height
        self.ys = tuple(h * j / ny for j in range(ny + 1))
        self.xs = [tuple(mesh_lines(p, h, ny, model.grow, model.longest, model.most)) for p in model.plates]
        top_held, top_fixed, base_fixed = model.top != "free", model.top == "fixed", model.base == "fixed"
        index: dict[tuple[object, ...], int] = {}

        def dof(key: tuple[object, ...]) -> int:
            return index.setdefault(key, len(index))

        def joint_dof(joint: int, j: int, kind: int) -> int:
            """The joint's rotation (kind 0) or its rate up the line (kind 1) at height j, or -1 where it is held at nought."""
            if joint in model.held:
                return -1
            if kind == 0 and (j == 0 or (top_held and j == ny)):  # w = 0 along the base, and along a held top
                return -1
            if kind == 1 and ((base_fixed and j == 0) or (top_fixed and j == ny)):  # w_y = 0 along a fixed edge
                return -1
            return dof(("joint", joint, j, kind))

        # For each plate, node (i, j) and unknown t (w, w_x, w_y, w_xy): (global index or -1, sign).
        self.maps: list[list[list[tuple[tuple[int, int], ...]]]] = []
        self.on_line: list[dict[int, int]] = []  # for each plate, the node i on each line: i -> the line's position in plate.lines
        self.part: list[list[int]] = []  # for each plate, the part each element from node i lies in: 0 between its first two lines
        for k, p in enumerate(model.plates):
            xs = self.xs[k]
            at = {}
            for m, ln in enumerate(p.lines):
                i = min(range(len(xs)), key=lambda q, x=ln.x: abs(xs[q] - x))
                at[i] = m
            self.on_line.append(at)
            self.part.append([max(m for q, m in at.items() if q <= i) for i in range(len(xs) - 1)])
            plate_map = []
            for i in range(len(xs)):
                col = []
                ln = p.lines[at[i]] if i in at else None
                for j in range(ny + 1):
                    held_w = j == 0 or (top_held and j == ny)
                    edge_fixed = (base_fixed and j == 0) or (top_fixed and j == ny)
                    w = (-1, 1) if ln is not None or held_w else (dof(("plate", k, i, j, 0)), 1)
                    if held_w:
                        wx = (-1, 1)
                    elif ln is not None:
                        wx = (joint_dof(ln.joint, j, 0), ln.sign)
                    else:
                        wx = (dof(("plate", k, i, j, 1)), 1)
                    wy = (-1, 1) if ln is not None or edge_fixed else (dof(("plate", k, i, j, 2)), 1)
                    if edge_fixed:
                        wxy = (-1, 1)
                    elif ln is not None:
                        wxy = (joint_dof(ln.joint, j, 1), ln.sign)
                    else:
                        wxy = (dof(("plate", k, i, j, 3)), 1)
                    col.append((w, wx, wy, wxy))
                plate_map.append(col)
            self.maps.append(plate_map)
        n = len(index)
        self.n = n
        # The elements: plate, i, j, a, b, and the 16 (global, sign) of their unknowns.
        self.elements: list[tuple[int, int, int, float, float, tuple[tuple[int, int], ...]]] = []
        adj: dict[int, set[int]] = {g: set() for g in range(n)}
        for k in range(len(model.plates)):
            xs, mp = self.xs[k], self.maps[k]
            for i in range(len(xs) - 1):
                for j in range(ny):
                    corners = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                    emap = tuple(mp[ci][cj][t] for ci, cj in corners for t in range(4))
                    self.elements.append((k, i, j, xs[i + 1] - xs[i], h / ny, emap))
                    gs = [g for g, _ in emap if g >= 0]
                    for g in gs:
                        adj[g].update(gs)
        for g in range(n):
            adj[g].discard(g)
        order = rcm_order(list(range(n)), adj)
        self.pos = [0] * n
        for q, g in enumerate(order):
            self.pos[g] = q
        self.matrix = Envelope(first_columns(order, adj), "The plates' matrix")
        self.work = sum((q - f) ** 2 for q, f in enumerate(self.matrix.first)) // 2
        for k, _i, _j, a, b, emap in self.elements:
            ke = element_stiffness(a, b, model.nu)
            dd = model.plates[k].rigidity
            for r in range(16):
                gr, sr = emap[r]
                if gr < 0:
                    continue
                row = ke[r]
                for c in range(r + 1):
                    gc, sc = emap[c]
                    if gc < 0:
                        continue
                    v = dd * sr * sc * row[c]
                    self.matrix.add(self.pos[gr], self.pos[gc], 2.0 * v if gc == gr and c != r else v)
        self.matrix.factorise()

    def case(self, loads: Mapping[int | tuple[int, int], Pressure]) -> list[PlateResult]:
        """The deflections, moments and forces on the edges of every plate under the pressures given: a plate's (the key its index)
        or a part's between two of its lines (the key (plate, part), part 0 between its first two lines), a part's in place of its
        plate's; a plate or part not given carries none.

        On a fixed base or top and along a line the moment is taken by equilibrium, from the elements' forces on the unknown it does
        work on (w_y across the base, w_x across a line) spread over the node's share of the edge; where two edges meet (a line on the
        base or a held top) both moments are nought, w being nought along both."""
        model, ny = self.model, self.model.ny
        top_held, top_fixed, base_fixed = model.top != "free", model.top == "fixed", model.base == "fixed"
        f = [0.0] * self.n
        loads_e: list[list[float] | None] = []
        for k, i, j, a, b, emap in self.elements:
            pts = loads.get((k, self.part[k][i]), loads.get(k))
            if not pts:
                loads_e.append(None)
                continue
            fe = element_load(a, b, self.ys[j], pts)
            loads_e.append(fe)
            for r in range(16):
                g, s = emap[r]
                if g >= 0:
                    f[self.pos[g]] += s * fe[r]
        u = self.matrix.solve(f)
        plates = model.plates
        sums = [[[[0.0] * 5 for _ in range(ny + 1)] for _ in self.xs[k]] for k in range(len(plates))]  # w_xx, w_yy, w_xy, count, w
        thrust = [[[0.0] * (ny + 1) for _ in self.xs[k]] for k in range(len(plates))]  # the force on a constrained w, along n, kN
        edge_m = [[[0.0] * (ny + 1) for _ in self.xs[k]] for k in range(len(plates))]  # the forces on w_y at a fixed base or top
        sides: list[dict[tuple[int, int], list[float]]] = [{} for _ in plates]  # (line, j): [thrust before, after, w_x before, after]
        for (k, i, j, a, b, emap), fe in zip(self.elements, loads_e, strict=True):
            ue = [s * u[self.pos[g]] if g >= 0 else 0.0 for g, s in emap]
            curv = corner_curvatures(a, b)
            ke = element_stiffness(a, b, model.nu)
            dd = plates[k].rigidity
            at = self.on_line[k]
            mp = self.maps[k]

            def force(r: int, ke: tuple[tuple[float, ...], ...] = ke, ue: list[float] = ue, dd: float = dd,
                      fe: list[float] | None = fe) -> float:
                """The element's force on its unknown r: its stiffness times the deflections, less the load."""
                return dd * sum(x * y for x, y in zip(ke[r], ue, strict=True)) - (fe[r] if fe is not None else 0.0)

            for c, (ci, cj) in enumerate(((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                cxx, cyy, cxy = curv[c]
                acc = sums[k][ci][cj]
                acc[0] += sum(x * y for x, y in zip(cxx, ue, strict=True))
                acc[1] += sum(x * y for x, y in zip(cyy, ue, strict=True))
                acc[2] += sum(x * y for x, y in zip(cxy, ue, strict=True))
                acc[3] += 1.0
                acc[4] = ue[4 * c]
                if mp[ci][cj][0][0] < 0:
                    tw = -force(4 * c)
                    thrust[k][ci][cj] += tw
                else:
                    tw = 0.0
                if ci not in at and ((base_fixed and cj == 0) or (top_fixed and cj == ny)):
                    edge_m[k][ci][cj] += force(4 * c + 2)
                if ci in at:
                    side = sides[k].setdefault((at[ci], cj), [0.0, 0.0, 0.0, 0.0])
                    later = c in (0, 3)  # the line at the element's start: the element lies after it
                    side[1 if later else 0] += tw
                    side[3 if later else 2] += force(4 * c + 1)
        out = []
        hy = model.height / ny
        ty = [hy / 2 if j in (0, ny) else hy for j in range(ny + 1)]
        for k, p in enumerate(plates):
            xs, dd, nu, at = self.xs[k], p.rigidity, model.nu, self.on_line[k]
            nx1 = len(xs)
            w = [[0.0] * (ny + 1) for _ in range(nx1)]
            mx = [[0.0] * (ny + 1) for _ in range(nx1)]
            my = [[0.0] * (ny + 1) for _ in range(nx1)]
            mxy = [[0.0] * (ny + 1) for _ in range(nx1)]
            for i in range(nx1):
                for j in range(ny + 1):
                    sxx, syy, sxy, cnt, wv = sums[k][i][j]
                    wxx, wyy, wxy = sxx / cnt, syy / cnt, sxy / cnt
                    w[i][j] = wv
                    mx[i][j] = -dd * (wxx + nu * wyy)
                    my[i][j] = -dd * (wyy + nu * wxx)
                    mxy[i][j] = -dd * (1 - nu) * wxy
            tx = [((xs[i] - xs[i - 1]) if i else 0.0) / 2 + ((xs[i + 1] - xs[i]) if i < nx1 - 1 else 0.0) / 2 for i in range(nx1)]
            gaps_x = [xs[i + 1] - xs[i] for i in range(nx1 - 1)]
            gaps_y = [hy] * ny
            cuts = sorted(at)  # the nodes on lines, the ends of the base's segments
            base, top = [0.0] * nx1, [0.0] * nx1
            if not top_held:  # a free top carries no moment
                for i in range(nx1):
                    my[i][ny] = 0.0
            for j, row in ((0, base), (ny, top)):
                if j == ny and not top_held:
                    continue
                corner = {i: thrust[k][i][j] / (tx[i] + ty[j]) for i in at}  # a node at a line shares its force with the line
                row[:] = edge_values([thrust[k][i][j] for i in range(nx1)], gaps_x, corner)
                fixed = base_fixed if j == 0 else top_fixed
                for i in at:
                    mx[i][j] = my[i][j] = 0.0
                if not fixed:  # a hinge carries no moment
                    for i in range(nx1):
                        my[i][j] = 0.0
                if fixed:
                    sign = 1.0 if j == 0 else -1.0  # the elements lie above the base and below the top
                    for c0, c1 in zip(cuts, cuts[1:], strict=False):
                        part = edge_values([edge_m[k][i][j] for i in range(c0, c1 + 1)], gaps_x[c0:c1], {0: 0.0, c1 - c0: 0.0})
                        for q, v in enumerate(part):
                            my[c0 + q][j] = sign * v
                            mx[c0 + q][j] = nu * sign * v  # w_xx = 0 along the edge
            before = [[0.0] * (ny + 1) for _ in p.lines]
            after = [[0.0] * (ny + 1) for _ in p.lines]
            mx_before = [[0.0] * (ny + 1) for _ in p.lines]
            mx_after = [[0.0] * (ny + 1) for _ in p.lines]
            ends = [0, ny] if top_held else [0]  # where a line meets the base or a held top
            for m in range(len(p.lines)):
                i = next(q for q, mm in at.items() if mm == m)
                col = [sides[k].get((m, j), [0.0, 0.0, 0.0, 0.0]) for j in range(ny + 1)]
                for q, out_t, out_m, sign in ((0, before, mx_before, -1.0), (1, after, mx_after, 1.0)):
                    known_t = {j: col[j][q] / (ty[j] + tx[i]) for j in ends}
                    out_t[m][:] = edge_values([c[q] for c in col], gaps_y, known_t)
                    vals = edge_values([c[q + 2] for c in col], gaps_y, {j: 0.0 for j in ends})
                    out_m[m][:] = [sign * v for v in vals]
                parts = (m > 0) + (m < len(p.lines) - 1)
                for j in range(ny + 1):
                    mx[i][j] = (mx_before[m][j] + mx_after[m][j]) / parts
                    my[i][j] = nu * mx[i][j]  # w_yy = 0 along the line
            load = sum(sum(fe[4 * c] for c in range(4)) for (kk, *_), fe in zip(self.elements, loads_e, strict=True) if kk == k and fe)
            # the w unknowns' functions sum to one over an element, so their loads sum to the pressure's integral
            reaction = sum(sum(col) for col in thrust[k])
            out.append(PlateResult(xs, self.ys, w, mx, my, mxy, base, top, before, after, mx_before, mx_after, load, reaction))
        return out
