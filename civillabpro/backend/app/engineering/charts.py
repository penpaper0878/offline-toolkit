"""Helpers for the charts the engines draw: the ticks of an axis.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

import math


def distance_ticks(length: float) -> list[float]:
    """Ticks for a distance along a route, from nought: the first round step (1, 2, 2.5 or 5 times a power of ten metres) that gives
    no more than eight intervals, to the first tick at or past the route's end."""
    k = math.floor(math.log10(length / 8.0))
    step = next(m * 10.0**e for e in (k, k + 1) for m in (1, 2, 2.5, 5) if length / (m * 10.0**e) <= 8 + 1e-9)
    return [round(i * step, 3) for i in range(math.ceil(length / step - 1e-9) + 1)]
