"""The built-in register: the standards CivilLabPro's engines and estimates rest on (STD-001, interpretation 123).

Each entry is what the code register (``docs/CODE_REGISTER.md``) records of the standard: its designation, edition, title, status,
amendments and what CivilLabPro takes from it. No text of a standard is shipped; an organisation adds its own notes, its clause titles
and any licensed text it holds. "Not checked" means the code register has not confirmed the status with the Bureau's catalogue.
Pure: no framework imports.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

STATUSES = ("current", "under_revision", "superseded", "withdrawn", "not_checked")
STATUS_LABELS = {"current": "Current", "under_revision": "Under revision", "superseded": "Superseded", "withdrawn": "Withdrawn",
                 "not_checked": "Not checked"}
KINDS = ("code_of_practice", "specification", "handbook", "method_of_measurement", "other")
KIND_LABELS = {"code_of_practice": "Code of practice", "specification": "Specification", "handbook": "Handbook",
               "method_of_measurement": "Method of measurement", "other": "Other"}
BIS = "Bureau of Indian Standards"


@dataclass(frozen=True)
class Amendment:
    no: str
    date: str = ""  # as printed: "April 2024"
    note: str = ""  # what it changes, in the organisation's words
    clauses: tuple[str, ...] = ()  # the clauses it touches, as the library files them

    def as_dict(self) -> dict[str, object]:
        return {"no": self.no, "date": self.date, "note": self.note, "clauses": list(self.clauses)}


@dataclass(frozen=True)
class BuiltIn:
    designation: str
    year: int | None
    title: str
    kind: str
    status: str
    body: str = BIS
    committee: str = ""
    reaffirmed: int | None = None
    amendments: tuple[Amendment, ...] = ()
    notes: str = ""
    used_for: str = ""
    checked_on: date | None = None  # when its status was last confirmed

    @property
    def key(self) -> str:
        return f"{self.designation}:{self.year}" if self.year else self.designation


BUILT_IN: tuple[BuiltIn, ...] = (
    BuiltIn(
        "IS 456", 2000, "Plain and reinforced concrete: code of practice (fourth revision)", "code_of_practice", "current",
        committee="CED 2", reaffirmed=2021, checked_on=date(2026, 11, 16),  # confirmed for the code register (D13)
        amendments=(
            *(Amendment(str(n)) for n in range(1, 6)),
            Amendment("6", "April 2024 (published August 2024)",
                      "Cement references revised, including composite cement to IS 16415 (Cl. 5.1); Cl. 17.5 deleted in favour of a "
                      "load test under Cl. 17.6. Per the excerpt the code register consulted; none of the clauses the engines take is "
                      "touched.", ("Cl. 5.1", "Cl. 17.5", "Cl. 17.6")),
        ),
        notes="A fifth revision (\"Structural concrete\") has been in draft; secondary sources report it circulated for comment in 2025 "
              "and still in process in early 2026. IS 456:2000 remains the enforceable standard: review this entry when the revision "
              "is published. Amendments 1 to 5 are not detailed here.",
        used_for="The design of every concrete element: beams, continuous beams, columns, slabs, isolated, combined and strap footings, pile caps.",
    ),
    BuiltIn(
        "SP 16", 1980, "Design aids for reinforced concrete to IS 456:1978", "handbook", "not_checked",
        notes="A handbook, not a code; its aids are still the standard reference for flexure and shear to IS 456:2000.",
        used_for="Doubly reinforced sections (Cl. 2.3.2); Table A (steel stress at a strain), Tables E and F and Cl. 4.1 in the tests "
                 "and hand checks.",
    ),
    BuiltIn(
        "SP 24", 1983, "Explanatory handbook on IS 456:1978", "handbook", "not_checked",
        used_for="The expressions behind Fig. 4 and Fig. 5 of IS 456:2000 (modification factors for the span to depth ratio).",
    ),
    BuiltIn(
        "IS 2502", 1963, "Code of practice for bending and fixing of bars for concrete reinforcement", "code_of_practice", "not_checked",
        used_for="Bar bending schedules: outside dimensions, bend deductions, bend and hook radii, the standard U-hook.",
    ),
    BuiltIn(
        "IS 2911 (Part 1/Sec 2)", 2010, "Design and construction of pile foundations: code of practice, Part 1 Concrete piles, Section 2 Bored "
        "cast in-situ concrete piles", "code_of_practice", "not_checked",
        notes="Cited as a whole: its clause numbers were not compared with a printed copy (see the code register). The other sections of Part 1 "
              "are commonly published with the same provisions for pile caps.",
        used_for="The pile cap: the least spacing of piles, the overhang beyond the outer piles, the cover to the cap's bars, the piles' "
                 "embedment in the cap, the levelling course, and a depth that anchors the column's and the piles' bars.",
    ),
    BuiltIn(
        "IS 1786", 2008, "High strength deformed steel bars and wires for concrete reinforcement", "specification", "not_checked",
        used_for="Nominal bar sizes and the unit mass of steel (7850 kg/m3).",
    ),
    BuiltIn(
        "IS 875 (Part 1)", 1987, "Design loads (other than earthquake) for buildings and structures, Part 1: Dead loads", "code_of_practice",
        "not_checked",
        used_for="The default unit weight of reinforced concrete, 25 kN/m3 (an input), for self-weight.",
    ),
    BuiltIn(
        "IS 875 (Part 2)", 1987, "Design loads (other than earthquake) for buildings and structures, Part 2: Imposed loads",
        "code_of_practice", "not_checked",
        notes="Cited as commonly published: its clause numbers were not compared with a printed copy (see the code register).",
        used_for="The circular water tank: the dome's imposed load not less than a curved roof's without access, (0.75 - 0.52 (h/l)^2) "
                 "kN/m2 and not less than 0.4. The imposed loads of the slabs, the stairs and the tanks' roofs are entered.",
    ),
    BuiltIn(
        "IS 1893 (Part 1)", 2016, "Criteria for earthquake resistant design of structures, Part 1: General provisions and buildings",
        "code_of_practice", "not_checked",
        notes="Cited as a whole: its clause numbers were not compared with a printed copy (see the code register).",
        used_for="The retaining wall in the earthquake: the vertical seismic coefficient two-thirds of the horizontal where it is not entered, "
                 "and the increase in the safe bearing pressure the designer enters.",
    ),
    BuiltIn(
        "IS 1893 (Part 3)", 2014, "Criteria for earthquake resistant design of structures, Part 3: Bridges and retaining walls",
        "code_of_practice", "not_checked",
        notes="Cited as a whole: its clause numbers were not compared with a printed copy (see the code register).",
        used_for="The retaining wall in the earthquake: Mononobe and Okabe's coefficients of active and passive pressure, the dynamic "
                 "increments and where they act, and the inertia of the wall.",
    ),
    BuiltIn(
        "IS 3370 (Part 1)", 2009, "Concrete structures for storage of liquids: code of practice, Part 1 General requirements (second "
        "revision)", "code_of_practice", "not_checked",
        notes="Cited as commonly published: its clause numbers were not compared with a printed copy (see the code register).",
        used_for="The rectangular and circular water tanks: the leanest concrete for a liquid-retaining structure, the unit weight of "
                 "the liquid, flotation of the empty tank, and the testing for watertightness.",
    ),
    BuiltIn(
        "IS 3370 (Part 2)", 2009, "Concrete structures for storage of liquids: code of practice, Part 2 Reinforced concrete structures "
        "(second revision)", "code_of_practice", "not_checked",
        notes="Cited as commonly published: its clause numbers were not compared with a printed copy (see the code register).",
        used_for="The rectangular and circular water tanks: the cover, the width of the cracks allowed in service, the stress in the "
                 "bars, and the least steel of the surface zones (less for a tank no dimension of which exceeds 15 m; the bottom zone of "
                 "a floor on the ground 100 mm).",
    ),
    BuiltIn(
        "IS 3370 (Part 4)", 1967, "Code of practice for concrete structures for the storage of liquids, Part 4 Design tables",
        "code_of_practice", "not_checked",
        notes="Cited as commonly published: its clause numbers were not compared with a printed copy (see the code register). The "
              "engines do not read its tables: the rectangular tank solves the same plate theory for all the walls together "
              "(interpretation 296), the circular tank the same shell theory exactly (interpretation 306).",
        used_for="The water tanks: the rectangular tank's walls as plates fixed or hinged at the base, their tops free or held, whose "
                 "moments the tables give one panel at a time; the circular tank's wall as a cylindrical shell fixed, hinged or "
                 "sliding at the base, whose ring tensions and moments the tables give by H^2 / (D t).",
    ),
    BuiltIn(
        "CPHEEO Water Supply Manual", 1999, "Manual on water supply and treatment (third edition, revised and updated)", "handbook",
        "not_checked", body="Central Public Health and Environmental Engineering Organisation, Ministry of Urban Development",
        notes="A manual of the Government of India, not a Bureau standard. Its clause numbers and Table 2.1 are as commonly published, "
              "not compared with a printed copy (see the code register). Secondary sources report a revised manual: confirm which edition "
              "the scheme's sanctioning authority follows.",
        used_for="The water supply designs: the design periods of Table 2.1; the population forecast by the arithmetical, incremental and "
                 "geometrical increase, decreasing rate of growth and logistic curve methods (Cl. 2.2.7); the water demand (Tables 2.2 and "
                 "2.3); the transmission main, service reservoir, intake well, distribution network and pump selection; and the treatment "
                 "plant's units, their criteria as commonly published.",
    ),
    BuiltIn(
        "CPHEEO Sewerage Manual", 2013, "Manual on sewerage and sewage treatment systems, Part A: Engineering", "handbook",
        "not_checked", body="Central Public Health and Environmental Engineering Organisation, Ministry of Urban Development",
        notes="A manual of the Government of India, not a Bureau standard. Its values are cited to the manual as a whole, as commonly "
              "published: its clause and table numbers were not compared with a printed copy (see the code register).",
        used_for="The sewerage designs: the sewer network's design period, the sewage as a share of the water supplied, the peak factors "
                 "for the population served, the self-cleansing and greatest velocities, the depth of flow at the peak, Manning's n, the "
                 "spacing of manholes and the drop connections, in the network and the manhole schedule; the sewage pumping "
                 "station's design periods for its pumps and its wet well, and the sewage's detention in the wet well; and the sewage "
                 "treatment plant's design period, the velocities through its screens and along its grit channels, the loadings and "
                 "detention of its primary and secondary settling tanks, and the ranges of the activated sludge processes.",
    ),
    BuiltIn(
        "MoEFCC STP Standards", 2017, "Environment (Protection) Amendment Rules, 2017: the standards for the discharge of effluents "
        "from sewage treatment plants (G.S.R. 1265(E), 13 October 2017)", "other", "not_checked",
        body="Ministry of Environment, Forest and Climate Change, Government of India",
        notes="A notification under the Environment (Protection) Act, 1986, not a Bureau standard: the limits by the area a plant "
              "serves, as commonly published; its text was not read (see the code register). A state's pollution control board "
              "applies them through its consent to a plant and may set stricter limits, which a design then takes.",
        used_for="The sewage treatment plant's effluent: its BOD and suspended solids against the limits for the metro cities and the "
                 "state capitals named, or for other areas; the faecal coliforms' limit, calling for disinfection, and the pH noted.",
    ),
    BuiltIn(
        "IS 4111 (Part 1)", 1986, "Code of practice for ancillary structures in sewerage system, Part 1: Manholes", "code_of_practice",
        "not_checked",
        notes="Cited as a whole, as commonly published: its clause numbers were not compared with a printed copy (see the code "
              "register).",
        used_for="The manhole schedule of a sewer network: the chambers' internal sizes by the depth, circular and rectangular, "
                 "the least clear opening of the covers, the spacing of the steps and the working chamber of a deep manhole.",
    ),
    BuiltIn(
        "IS 1200 (Part 1)", None, "Method of measurement of building and civil engineering works, Part 1: Earthwork",
        "method_of_measurement", "not_checked",
        notes="The edition was not checked: enter the year when you confirm it.",
        used_for="Measurement of the footings' excavation and backfill in estimates.",
    ),
    BuiltIn(
        "IS 1200 (Part 2)", None, "Method of measurement of building and civil engineering works, Part 2: Concrete work",
        "method_of_measurement", "not_checked",
        notes="The edition was not checked: enter the year when you confirm it.",
        used_for="Measurement of concrete and the levelling course in estimates.",
    ),
)


# A status the organisation relies on until it changes; superseded and withdrawn editions stay so, and "not checked" says so itself.
CHECKED_STATUSES = ("current", "under_revision")


def status_check_due(status: str, checked_on: date | None, today: date) -> bool:
    """Whether a standard's status wants checking again (STD-007): a status the organisation relies on (current, under revision)
    with no date of its check, or last checked more than a year ago. A year is to the same day of the next year (29 February to
    28 February)."""
    if status not in CHECKED_STATUSES:
        return False
    if checked_on is None:
        return True
    try:
        anniversary = checked_on.replace(year=checked_on.year + 1)
    except ValueError:  # 29 February
        anniversary = checked_on.replace(year=checked_on.year + 1, day=28)
    return today > anniversary
