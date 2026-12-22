"""Convex polygons held as half-planes, for plans that are not rectangles (the pile cap on three piles, interpretation 206).

A polygon is a tuple of edges (n_x, n_y, d): the points p with n_x p_x + n_y p_y <= d. The normals are unit vectors pointing
outward, in counter-clockwise order of their angle round the polygon, and every edge is a side of it. Lengths in mm.

Pure Python, no framework imports.
"""

from __future__ import annotations

import math

Edge = tuple[float, float, float]
Polygon = tuple[Edge, ...]
Point = tuple[float, float]

TOL = 1e-9


def rectangle(half_x: float, half_y: float) -> Polygon:
    """A rectangle centred on the origin."""
    return ((1.0, 0.0, half_x), (0.0, 1.0, half_y), (-1.0, 0.0, half_x), (0.0, -1.0, half_y))


def regular(angles_deg: tuple[float, ...], distances: tuple[float, ...]) -> Polygon:
    """Edges at the given distances from the origin, their outward normals at the given angles (counter-clockwise)."""
    out = []
    for a, d in zip(angles_deg, distances, strict=True):
        r = math.radians(a)
        out.append((math.cos(r), math.sin(r), d))
    return tuple(out)


def inset(poly: Polygon, by: float) -> Polygon:
    """Every edge moved inward by ``by`` (outward where negative); the corners stay mitred."""
    return tuple((nx, ny, d - by) for nx, ny, d in poly)


def _meet(a: Edge, b: Edge) -> Point:
    det = a[0] * b[1] - a[1] * b[0]
    return ((a[2] * b[1] - a[1] * b[2]) / det, (a[0] * b[2] - a[2] * b[0]) / det)


def vertices(poly: Polygon) -> list[Point]:
    """The corners in order: corner i is where edge i meets edge i + 1."""
    return [_meet(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]


def edge_lengths(poly: Polygon) -> list[float]:
    """The length of each edge, edge i running from corner i - 1 to corner i."""
    vs = vertices(poly)
    return [math.dist(vs[i - 1], vs[i]) for i in range(len(vs))]


def area(poly: Polygon) -> float:
    """By the shoelace formula over the corners, mm2."""
    vs = vertices(poly)
    return abs(sum(vs[i - 1][0] * vs[i][1] - vs[i][0] * vs[i - 1][1] for i in range(len(vs)))) / 2.0


def perimeter(poly: Polygon) -> float:
    return sum(edge_lengths(poly))


def extent(poly: Polygon) -> tuple[float, float, float, float]:
    """(x_min, x_max, y_min, y_max) of the corners."""
    vs = vertices(poly)
    return min(v[0] for v in vs), max(v[0] for v in vs), min(v[1] for v in vs), max(v[1] for v in vs)


def contains(poly: Polygon, x: float, y: float, tol: float = TOL) -> bool:
    return all(nx * x + ny * y <= d + tol for nx, ny, d in poly)


def span(poly: Polygon, qx: float, qy: float, ex: float, ey: float) -> tuple[float, float] | None:
    """Where the line q + lambda e lies within the polygon: (lambda_lo, lambda_hi), or None where it misses it."""
    lo, hi = -math.inf, math.inf
    for nx, ny, d in poly:
        a = nx * ex + ny * ey
        b = d - (nx * qx + ny * qy)
        if abs(a) <= 1e-12:
            if b < -TOL:
                return None
            continue
        if a > 0:
            hi = min(hi, b / a)
        else:
            lo = max(lo, b / a)
    if hi - lo <= TOL:
        return None
    return lo, hi


def chord(poly: Polygon, ux: float, uy: float, c: float) -> float:
    """The length within the polygon of the line u . p = c (u a unit vector); nought where it misses it."""
    got = span(poly, c * ux, c * uy, -uy, ux)
    return 0.0 if got is None else got[1] - got[0]


def clip(poly: Polygon, a: Point, b: Point) -> tuple[Point, Point] | None:
    """The part of the segment a-b within the polygon, or None."""
    got = span(poly, a[0], a[1], b[0] - a[0], b[1] - a[1])
    if got is None:
        return None
    lo, hi = max(got[0], 0.0), min(got[1], 1.0)
    if hi - lo <= TOL:
        return None
    return ((a[0] + lo * (b[0] - a[0]), a[1] + lo * (b[1] - a[1])), (a[0] + hi * (b[0] - a[0]), a[1] + hi * (b[1] - a[1])))


def arc_within(poly: Polygon, cx: float, cy: float, r: float) -> float:
    """The length of the circle of radius r about (cx, cy) that lies within the polygon, mm: the angles where it crosses each
    edge's line, the arcs between them kept where their middle is inside."""
    cuts = [0.0, 2.0 * math.pi]
    for nx, ny, d in poly:
        k = (d - (nx * cx + ny * cy)) / r
        if -1.0 < k < 1.0:
            phi, a = math.atan2(ny, nx), math.acos(k)
            cuts += [(phi + a) % (2.0 * math.pi), (phi - a) % (2.0 * math.pi)]
    cuts.sort()
    total = 0.0
    for t0, t1 in zip(cuts, cuts[1:], strict=False):
        if t1 - t0 <= 1e-12:
            continue
        tm = (t0 + t1) / 2.0
        if contains(poly, cx + r * math.cos(tm), cy + r * math.sin(tm)):
            total += (t1 - t0) * r
    return total


def fit(poly: Polygon, half_x: float, half_y: float) -> float:
    """The largest scale k at which the centred rectangle 2 k half_x by 2 k half_y lies within the polygon."""
    return min(d / (abs(nx) * half_x + abs(ny) * half_y) for nx, ny, d in poly)
