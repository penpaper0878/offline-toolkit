"""Earthwork and levelling course of a footing, for its take-off (interpretation 121).

The levelling course is plain concrete 75 mm thick, 150 mm wider all round than each pad it carries. Given the founding depth
(from the ground to the underside of the footing, the top of the levelling course), the excavation is the plan of each
levelling course taken down to its underside, with vertical sides and no working space; a trench dug only for a member
that has no levelling course of its own (a strap between its pads) is that member's width down to the founding level. The
backfill is the excavation less what is built in it: the levelling course, the footing, and each column from the top of the
concrete under it up to the ground. Volumes in m3; lengths in mm.
"""

from __future__ import annotations

from dataclasses import dataclass

PCC_THICKNESS_MM = 75.0
PCC_MARGIN_MM = 150.0  # all round each pad


@dataclass(frozen=True)
class Earthwork:
    pcc_m3: float
    excavation_m3: float | None  # None without a founding depth
    backfill_m3: float | None

    def quantities(self) -> dict[str, float]:
        """The figures for the take-off, to 0.001 m3; excavation and backfill only when measured."""
        out = {"pcc_m3": round(self.pcc_m3, 3)}
        if self.excavation_m3 is not None and self.backfill_m3 is not None:
            out |= {"excavation_m3": round(self.excavation_m3, 3), "backfill_m3": round(self.backfill_m3, 3)}
        return out


def earthwork(pads: list[tuple[float, float]], trenches: list[tuple[float, float]], concrete_m3: float,
              columns: list[tuple[float, float, float]], founding_mm: float | None, plans: tuple[float, ...] = ()) -> Earthwork:
    """pads: (length, width) of each pad on a levelling course; trenches: (width, length) of each trench dug to the founding
    level without one; concrete_m3: the footing's concrete, all below the ground; columns: (width, depth, height of the
    concrete under it above the founding level); plans: the areas (mm2) of levelling courses of other shapes, each already
    PCC_MARGIN_MM wider all round than what it carries."""
    plan = sum((L + 2 * PCC_MARGIN_MM) * (B + 2 * PCC_MARGIN_MM) for L, B in pads) + sum(plans)
    pcc = plan * PCC_THICKNESS_MM * 1e-9
    if founding_mm is None:
        return Earthwork(pcc, None, None)
    excavation = (plan * (founding_mm + PCC_THICKNESS_MM) + sum(w * ln for w, ln in trenches) * founding_mm) * 1e-9
    stubs = sum(b * d * max(founding_mm - top, 0.0) for b, d, top in columns) * 1e-9
    return Earthwork(pcc, excavation, excavation - pcc - concrete_m3 - stubs)


def basis(e: Earthwork, founding_mm: float | None, what: str = "the footing", columns: str = "the column", concrete: str = "") -> list[str]:
    """The lines of the take-off's basis that describe the earthwork."""
    lines = [f"Levelling course of plain concrete under {what}, {PCC_THICKNESS_MM:.0f} mm thick and {PCC_MARGIN_MM:.0f} mm wider all round."]
    if e.excavation_m3 is None:
        lines.append("Excavation and backfill: enter the founding depth to measure them.")
    else:
        lines.append(f"Excavation from the ground to the underside of the levelling course, {founding_mm + PCC_THICKNESS_MM:.0f} mm deep, to its plan "
                     "with vertical sides and no working space; backfill: the excavation less the levelling course, the concrete of "
                     f"{concrete or what} and {columns} below the ground.")
    return lines
