"""Rules of the CPHEEO Manual on Sewerage and Sewage Treatment Systems (2013, Part A: Engineering), as commonly published.

The Central Public Health and Environmental Engineering Organisation's manual is the reference for sewerage schemes in India, as its
water supply manual is for water (``app.engineering.cpheeo``). This module holds what the sewerage engines take from it: the design
period of the sewers, the sewage as a share of the water supplied, the peak factor for the population a sewer serves, the
self-cleansing and the greatest velocities, the depth a sewer runs at its peak, the spacing of manholes and the drop that calls for a
drop manhole, Manning's n for design, and for a pumping station the design periods of its civil works and its machinery and the
longest the sewage may stand in its wet well. The manual's clause and table numbers have not been confirmed against a printed copy, so
its values are cited to the manual as a whole (D53); docs/CODE_REGISTER.md lists them to be cross-checked.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

CODE = "CPHEEO Sewerage Manual:2013"

DESIGN_PERIOD_SEWERS = 30  # years: the collection system, the sewers laid once for the town they will serve
DESIGN_PERIOD_PUMPING_CIVIL = 30  # years: a pumping station's civil works, its wet well among them
DESIGN_PERIOD_PUMPING_MACHINERY = 15  # years: its pumps and their motors, replaced or added to for the later flows
WET_WELL_DETENTION_MIN = 30.0  # minutes: the most the sewage may stand in a wet well at the average flow, before it turns septic
RETURN_PCT = 80.0  # per cent of the water supplied that reaches the sewers as sewage

# The peak factor for the population a sewer serves (its contributory population): 3.0 up to 20,000; 2.5 above that up to 50,000;
# 2.25 above that up to 7,50,000; 2.0 above 7,50,000
PEAK_FACTORS: tuple[tuple[float, float], ...] = ((20_000, 3.0), (50_000, 2.5), (750_000, 2.25))
PEAK_FACTOR_ABOVE = 2.0

V_SELF_PRESENT = 0.6  # m/s, the least velocity at the present peak flow, for the sewer to clean itself
V_SELF_DESIGN = 0.8  # m/s, the least velocity at the design peak flow
V_MAX = 3.0  # m/s, the greatest velocity, against the scour of the pipe
DEPTH_RATIO = 0.8  # the greatest depth of flow at the design peak, as a fraction of the bore
DROP_M = 0.6  # m: an arriving sewer whose invert is more than this above the outgoing sewer's enters by a drop connection

# The greatest spacing of manholes on a straight run, by the bore: up to 300 mm, 30 m; to 600 mm, 75 m; to 900 mm, 90 m; to
# 1,200 mm, 120 m; to 1,500 mm, 250 m; larger, 300 m
MANHOLE_SPACING: tuple[tuple[float, float], ...] = ((300, 30.0), (600, 75.0), (900, 90.0), (1200, 120.0), (1500, 250.0))
MANHOLE_SPACING_ABOVE = 300.0

# Manning's n for design by the material of the pipe: (label, n)
MATERIALS: dict[str, tuple[str, float]] = {
    "rcc": ("Reinforced cement concrete (IS 458)", 0.013),
    "vitrified_clay": ("Vitrified clay, salt glazed stoneware", 0.013),
    "plastic": ("Plastic: structured-wall polyethylene or polypropylene, or unplasticised PVC", 0.011),
}

# The internal diameters of reinforced concrete pipes commonly made to IS 458, mm: the bores a design is offered by default
RCC_BORES: tuple[int, ...] = (150, 200, 250, 300, 350, 400, 450, 500, 600, 700, 800, 900, 1000, 1100, 1200, 1400, 1600, 1800)


def peak_factor(population: float) -> float:
    """The peak factor for the population a sewer serves, as commonly published from the manual: 3.0 up to 20,000; 2.5 above 20,000
    up to 50,000; 2.25 above 50,000 up to 7,50,000; 2.0 above."""
    for upto, factor in PEAK_FACTORS:
        if population <= upto:
            return factor
    return PEAK_FACTOR_ABOVE


def manhole_spacing(bore_mm: float) -> float:
    """The greatest spacing of manholes on a straight sewer of this bore, m, as commonly published from the manual."""
    for upto, spacing in MANHOLE_SPACING:
        if bore_mm <= upto:
            return spacing
    return MANHOLE_SPACING_ABOVE
