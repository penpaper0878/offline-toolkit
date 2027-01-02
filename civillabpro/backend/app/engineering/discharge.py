"""The standards for the discharge of treated sewage from sewage treatment plants, as commonly published from the Environment
(Protection) Amendment Rules, 2017 of the Ministry of Environment, Forest and Climate Change (G.S.R. 1265(E), 13 October 2017).

The notification sets the limits by the place a plant serves: the metro cities and the state capitals it names, and all other areas.
A state's pollution control board applies them through its consent to establish and operate a plant, and may set stricter limits: a
design then takes the consent's. The notification's text has not been read (D53): its values are cited to it as a whole, and
docs/CODE_REGISTER.md lists them to be cross-checked.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

CODE = "MoEFCC STP Standards:2017"

# The limits by the area served: (label, BOD in mg/L, not more than; total suspended solids in mg/L, less than)
AREAS: dict[str, tuple[str, float, float]] = {
    "metro": ("Metro cities and the state capitals named", 20.0, 50.0),
    "other": ("Other areas", 30.0, 100.0),
}
FAECAL_COLIFORMS = 1000.0  # MPN per 100 mL, less than, in both areas
PH = (6.5, 9.0)  # in both areas
