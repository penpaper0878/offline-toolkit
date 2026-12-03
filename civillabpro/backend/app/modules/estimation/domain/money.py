"""Decimal arithmetic with the half-up rounding estimates use, so that totals are the same on every machine."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

TWO = Decimal("0.01")
ONE = Decimal("1")


def dec(x: float | int | str | Decimal | None) -> Decimal:
    """A Decimal from a float the way it was written (its shortest repr), not from its binary value."""
    if x is None:
        return Decimal(0)
    if isinstance(x, Decimal):
        return x
    return Decimal(repr(x)) if isinstance(x, float) else Decimal(x)


def r2(x: Decimal) -> Decimal:
    """To two decimals, half up: rupees and paise, and quantities measured to 0.01."""
    return x.quantize(TWO, rounding=ROUND_HALF_UP)


def r0(x: Decimal) -> Decimal:
    """To the whole rupee, half up."""
    return x.quantize(ONE, rounding=ROUND_HALF_UP)


_ONES = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
         "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def _below_hundred(n: int) -> str:
    return _ONES[n] if n < 20 else _TENS[n // 10] + ("-" + _ONES[n % 10] if n % 10 else "")


def _below_thousand(n: int) -> str:
    h, rest = divmod(n, 100)
    return " ".join(p for p in ((_ONES[h] + " hundred") if h else "", _below_hundred(rest) if rest else "") if p)


def rupees_in_words(rupees: int) -> str:
    """A whole number of rupees in words, by the Indian grouping (crore, lakh, thousand): 1234567 is "Rupees twelve lakh
    thirty-four thousand five hundred sixty-seven only". A negative amount is "minus"."""
    n = abs(int(rupees))
    if n == 0:
        words = "zero"
    else:
        crore, n = divmod(n, 10_000_000)
        lakh, n = divmod(n, 100_000)
        thousand, n = divmod(n, 1000)
        parts = []
        if crore:
            parts.append(rupees_in_words(crore)[len("Rupees "):-len(" only")] + " crore")
        if lakh:
            parts.append(_below_hundred(lakh) + " lakh")
        if thousand:
            parts.append(_below_hundred(thousand) + " thousand")
        if n:
            parts.append(_below_thousand(n))
        words = " ".join(parts)
    return f"Rupees {'minus ' if rupees < 0 else ''}{words} only"
