"""A symmetric positive definite matrix held by rows within its envelope and factorised by Cholesky in place, and the reverse
Cuthill-McKee order that keeps the envelope narrow: the solver of the distribution network (WAT-030) and of the plates of a tank's
walls (STR-024).

A row's envelope runs from its first non-zero column to the diagonal. The factor fills only within it, so the work is about half the
sum of the squares of the rows' envelopes; each row's products are summed by ``sum(map(mul, ...))``.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

import math
from operator import mul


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


def first_columns(order: list[int], adj: dict[int, set[int]]) -> list[int]:
    """The first column of each row's envelope, the rows in the order given."""
    pos = {node: k for k, node in enumerate(order)}
    return [min([k] + [pos[j] for j in adj[node]]) for k, node in enumerate(order)]


class Envelope:
    """A symmetric positive definite matrix held by rows within its envelope, factorised by Cholesky in place."""

    def __init__(self, first: list[int], what: str = "The matrix"):
        self.first = first  # the first column of each row's envelope
        self.rows = [[0.0] * (i - f + 1) for i, f in enumerate(first)]
        self.what = what  # named in the error of a matrix that is not positive definite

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
                raise ValueError(f"{self.what} is not positive definite.")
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
