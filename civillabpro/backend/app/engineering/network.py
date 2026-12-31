"""Steady flow in a network of pipes, looped or branched, fed by one or more sources of fixed head: the gradient method of Todini and
Pilati (1988), the method EPANET uses.

Unknowns: the flow in each link and the head at each node that is not a source. Each iteration linearises every link's head loss at
its present flow, h(Q + dQ) = h(Q) + g dQ, and solves the nodes' continuity for the new heads:

    A H = F,  A_ii = sum of p over the links at i,  A_ij = -(sum of p over the links between i and j),
    F_i = sum over links into i of (Q - y) - sum over links out of i of (Q - y) - d_i + sum over links to a source s of p H_s,

with p = 1 / g and y = p h for each link. The new flows follow from the new heads, Q' = Q - y + p (H_a - H_b). A is symmetric and
positive definite when every part of the network reaches a source; it is solved by Cholesky's factorisation within its envelope, the
unknown nodes taken in the reverse Cuthill-McKee order that keeps the envelope narrow.

The factorisation's work grows as the square of each row's envelope: a network laid out as a town is (its pipes join near
neighbours, so its loops are short) keeps the envelope narrow, but many long loops widen it towards the whole matrix.
``envelope_work`` counts the work before any is done, so a caller can refuse a network that would take too long.

The new flows meet continuity at every node at every iteration; the iterations stop when they also meet energy, every link's loss
at its flow the fall of head along it within a tolerance in metres. The heads are worked from the highest source's level, so their
round-off is that of the falls of head, not of the levels: worked from the levels themselves, a network high above the datum or with
a pipe at rest (whose p is great) can stall at its round-off short of a tight tolerance.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from operator import mul

# A link's head loss from its first node to its second at a flow q (m3/s, signed: positive from the first to the second), and the
# loss's rate of change with the flow, which must be positive: (h, dh/dq).
LossLaw = Callable[[float], tuple[float, float]]


@dataclass(frozen=True)
class Link:
    a: int  # the node it runs from (an index into the nodes)
    b: int  # the node it runs to
    loss: LossLaw


@dataclass(frozen=True)
class Solution:
    flows: list[float]  # m3/s in each link, positive from a to b
    heads: list[float]  # m at each node, the sources' as given
    iterations: int
    converged: bool
    residual: float  # the largest error of energy left in a link, |h(Q) - (H_a - H_b)|, m
    imbalance: float  # the largest error of continuity at a node, m3/s


class Unconnected(ValueError):
    """Some nodes reach no source: their heads are undetermined."""

    def __init__(self, nodes: list[int]):
        super().__init__(f"Nodes {nodes} reach no source.")
        self.nodes = nodes


def unconnected(n: int, links: Sequence[tuple[int, int]], sources: set[int]) -> list[int]:
    """The nodes from which no path of links leads to a source, in order."""
    adj: list[list[int]] = [[] for _ in range(n)]
    for a, b in links:
        adj[a].append(b)
        adj[b].append(a)
    seen = set(sources)
    stack = list(sources)
    while stack:
        i = stack.pop()
        for j in adj[i]:
            if j not in seen:
                seen.add(j)
                stack.append(j)
    return [i for i in range(n) if i not in seen]


def rcm_order(nodes: list[int], adj: dict[int, set[int]]) -> list[int]:
    """The reverse Cuthill-McKee order of the nodes: breadth first from a node of least degree in each part, neighbours by
    increasing degree, then reversed."""
    order: list[int] = []
    seen: set[int] = set()
    for start in sorted(nodes, key=lambda i: (len(adj[i]), i)):
        if start in seen:
            continue
        seen.add(start)
        queue = [start]
        head = 0
        while head < len(queue):
            i = queue[head]
            head += 1
            for j in sorted(adj[i] - seen, key=lambda k: (len(adj[k]), k)):
                seen.add(j)
                queue.append(j)
        order.extend(queue)
    order.reverse()
    return order


def envelope(n: int, links: Sequence[tuple[int, int]], sources: set[int]) -> tuple[list[int], list[int]]:
    """The order in which the nodes that are not sources are taken (reverse Cuthill-McKee) and the first column of each row's
    envelope in that order."""
    free = [i for i in range(n) if i not in sources]
    adj: dict[int, set[int]] = {i: set() for i in free}
    for a, b in links:
        if a in adj and b in adj and a != b:
            adj[a].add(b)
            adj[b].add(a)
    order = rcm_order(free, adj)
    pos = {node: k for k, node in enumerate(order)}
    return order, [min([k] + [pos[j] for j in adj[node]]) for k, node in enumerate(order)]


def envelope_work(n: int, links: Sequence[tuple[int, int]], sources: set[int]) -> int:
    """About how many multiplications factorising the network's matrix takes: half the sum of the squares of the rows' envelopes."""
    _, first = envelope(n, links, sources)
    return sum((k - f) ** 2 for k, f in enumerate(first)) // 2


class Envelope:
    """A symmetric positive definite matrix held by rows within its envelope, factorised by Cholesky in place."""

    def __init__(self, first: list[int]):
        self.first = first  # the first column of each row's envelope
        self.rows = [[0.0] * (i - f + 1) for i, f in enumerate(first)]

    def zero(self) -> None:
        for r in self.rows:
            for k in range(len(r)):
                r[k] = 0.0

    def add(self, i: int, j: int, v: float) -> None:
        """Add v to A_ij (and so to A_ji), i and j in either order."""
        if j > i:
            i, j = j, i
        self.rows[i][j - self.first[i]] += v

    def factorise(self) -> None:
        """L L^T = A, L kept in place of A's lower triangle. Raises ValueError if A is not positive definite."""
        first, rows = self.first, self.rows
        for i, row in enumerate(rows):
            fi = first[i]
            for j in range(fi, i):
                fj = first[j]
                k0 = max(fi, fj)
                rj = rows[j]
                s = row[j - fi] - sum(map(mul, row[k0 - fi:j - fi], rj[k0 - fj:j - fj]))
                row[j - fi] = s / rj[j - fj]
            d = row[i - fi] - sum(map(mul, row[:i - fi], row[:i - fi]))
            if not d > 0:
                raise ValueError("The network's matrix is not positive definite.")
            row[i - fi] = math.sqrt(d)

    def solve(self, b: list[float]) -> list[float]:
        """x with L L^T x = b, after factorise."""
        first, rows = self.first, self.rows
        n = len(rows)
        y = [0.0] * n
        for i in range(n):  # L y = b
            fi = first[i]
            row = rows[i]
            y[i] = (b[i] - sum(map(mul, row[:i - fi], y[fi:i]))) / row[i - fi]
        x = y
        for i in range(n - 1, -1, -1):  # L^T x = y
            fi = first[i]
            row = rows[i]
            x[i] /= row[i - fi]
            xi = x[i]
            for k in range(fi, i):
                x[k] -= row[k - fi] * xi
        return x


def solve(n: int, links: Sequence[Link], sources: dict[int, float], demands: Sequence[float], start: Sequence[float],
          tol: float = 1e-9, max_iter: int = 100) -> Solution:
    """The flows and heads of a network of n nodes: the links, the sources' heads (node index: head, m), each node's demand drawn
    off (m3/s; a source's is ignored) and a first guess of each link's flow (m3/s).

    Iterates until every link's loss at its flow is the fall of head along it within tol (m), or for max_iter iterations. Raises
    Unconnected if some nodes reach no source."""
    ends = [(lk.a, lk.b) for lk in links]
    lost = unconnected(n, ends, set(sources))
    if lost:
        raise Unconnected(lost)
    order, first = envelope(n, ends, set(sources))
    pos = {node: k for k, node in enumerate(order)}
    mat = Envelope(first)

    top = max(sources.values())
    fixed = {i: h - top for i, h in sources.items()}  # the sources' heads below the highest
    q = list(start)
    heads = [fixed.get(i, 0.0) for i in range(n)]
    residual = math.inf
    it = 0
    converged = False
    while True:
        law = [lk.loss(qk) for lk, qk in zip(links, q, strict=True)]
        if it:
            residual = max(abs(h - (heads[lk.a] - heads[lk.b])) for (h, _), lk in zip(law, links, strict=True))
            if residual < tol:
                converged = True
                break
        if it == max_iter:
            break
        it += 1
        mat.zero()
        f = [-demands[node] for node in order]
        p = [0.0] * len(links)
        y = [0.0] * len(links)
        for k, lk in enumerate(links):
            h, g = law[k]
            p[k] = 1.0 / g
            y[k] = p[k] * h
            net = q[k] - y[k]
            ia, ib = pos.get(lk.a), pos.get(lk.b)
            if ia is not None:
                f[ia] -= net
                mat.add(ia, ia, p[k])
            if ib is not None:
                f[ib] += net
                mat.add(ib, ib, p[k])
            if ia is not None and ib is not None:
                if ia != ib:
                    mat.add(ia, ib, -p[k])
            elif ia is not None:
                f[ia] += p[k] * fixed[lk.b]
            elif ib is not None:
                f[ib] += p[k] * fixed[lk.a]
        mat.factorise()
        x = mat.solve(f)
        for k, node in enumerate(order):
            heads[node] = x[k]
        for k, lk in enumerate(links):
            q[k] = q[k] - y[k] + p[k] * (heads[lk.a] - heads[lk.b])
    heads = [h + top for h in heads]
    for i, h in sources.items():
        heads[i] = h  # as given, to the last digit
    # the error of continuity left at each node that is not a source
    net_in = [0.0] * n
    for k, lk in enumerate(links):
        net_in[lk.a] -= q[k]
        net_in[lk.b] += q[k]
    imbalance = max((abs(net_in[i] - demands[i]) for i in order), default=0.0)
    return Solution(q, heads, it, converged, residual, imbalance)


def hazen_williams_law(length: float, d: float, c: float, q_linear: float = 1e-6, g_min: float = 1e-6) -> LossLaw:
    """The head loss of a pipe by Hazen-Williams, h = r Q |Q|^0.852 with r from the velocity form V = 0.849 C R^0.63 S^0.54 (the
    same law as ``hydraulics.hazen_williams_slope``), taken straight through nought at small flows so the gradient method has a slope
    to work with in a pipe at rest: below q_linear (m3/s), or below the flow at which that straight line's slope would fall under
    g_min (m per m3/s), as EPANET bounds the gradient. The bound keeps a short, wide pipe at rest from making the equations so stiff
    that the round-off of the heads becomes a flow; the loss it changes is under g_min times that flow, far below a millimetre."""
    a = math.pi * d * d / 4.0
    n = 1.0 / 0.54
    r = length / (0.849 * c * (d / 4.0) ** 0.63 * a) ** n  # h = r |Q|^1.852
    q0 = max(q_linear, (g_min / r) ** (1.0 / (n - 1.0)))
    g0 = r * q0 ** (n - 1.0)

    def law(q: float) -> tuple[float, float]:
        aq = abs(q)
        if aq < q0:
            return g0 * q, g0
        h = r * aq ** n
        return math.copysign(h, q), n * h / aq

    return law


def supply_route(links: Sequence[tuple[int, int]], flows: Sequence[float], sources: set[int], end: int,
                 rest: float = 1e-6) -> tuple[list[int], list[int]]:
    """The route the most water takes from a source to the node end: from end, the link bringing the most water into each node in
    turn, back to a source. A link carrying less than rest (m3/s) either way is taken to be at rest, bringing nothing, so the round-off
    of its flow does not choose the way; equals go to the lower link. The search is depth first, so a dead end at rest is backed out
    of, and it takes a link carrying water away only where nothing else reaches a source, so it finds a route from any node a source
    reaches. Where water arrives, the head never falls along the route towards the source. Returns the nodes from the source to end
    and the links between them, in order; raises ValueError if no source reaches end."""
    at: dict[int, list[tuple[float, int, int]]] = {}
    for k, (a, b) in enumerate(links):
        inflow = -flows[k] if abs(flows[k]) >= rest else 0.0  # the water the link brings into a: its flow from b to a
        at.setdefault(a, []).append((inflow, k, b))
        at.setdefault(b, []).append((-inflow, k, a))
    nodes, used = [end], []
    seen = {end}
    stack = [iter(sorted(at.get(end, []), key=lambda w: (-w[0], w[1])))] if end not in sources else []
    while stack:
        step = next((w for w in stack[-1] if w[2] not in seen), None)
        if step is None:  # every way on from here is tried: back out
            stack.pop()
            nodes.pop()
            if used:
                used.pop()
            continue
        _, k, j = step
        seen.add(j)
        nodes.append(j)
        used.append(k)
        if j in sources:
            return nodes[::-1], used[::-1]
        stack.append(iter(sorted(at.get(j, []), key=lambda w: (-w[0], w[1]))))
    if end in sources:
        return [end], []
    raise ValueError(f"No source reaches node index {end}.")
