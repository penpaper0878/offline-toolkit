"""Citations of Indian Standards, as the calculation sheets write them (STD-002, interpretation 123).

A reference names a standard and its edition, then the clauses taken: "IS 456:2000, Cl. 26.5.1.1(b)", "IS 456:2000, Cl. 26.2.3.1,
26.2.1", "IS 456:2000, Table 16 and Cl. 26.4.2.1", "IS 456:2000, Annex D-1.2, D-1.7", "IS 875 (Part 1):1987". The parser splits
one into the clauses it cites, each keyed as the library files it: "Cl. 26.5.1.1", "Table 16", "Fig. 4", "Annex D", "Annex D-1.2",
"Section 34". A sub-clause's letter or number ("(b)", "(c)(1)") and a note ("Note 1") belong to the clause they follow: they are
kept as the citation's detail and the clause is filed under its number. A label that names no standard ("Input", "Statics",
"Interpretation 96") is not a citation.

Of other publishers' documents the parser reads the CPHEEO manuals (STD-005, WAT-001): "CPHEEO Water Supply Manual:1999, Cl. 2.2.7.1",
"CPHEEO Water Supply Manual:1999, Table 2.1"; a table's number may have a chapter before it ("Table 2.1"); and the standards notified
for the discharge of sewage treatment plants (SEW-010): "MoEFCC STP Standards:2017". Pure: no framework imports.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# BIS codes, special publications, the CPHEEO manuals and the ministry's notified standards; the register takes any designation
PREFIXES = ("IS", "SP", "CPHEEO", "MoEFCC")

_STD = re.compile(r"^\s*(IS|SP)\s*[: ]?\s*(\d+)\s*(?:\(\s*part\s*-?\s*(\d+)\s*(?:/\s*sec(?:tion)?\s*-?\s*(\d+)\s*)?\)|part\s*-?\s*(\d+))?"
                  r"\s*(?::\s*(\d{4}))?\s*", re.I)
# The CPHEEO manuals, by the service they cover: "CPHEEO Water Supply Manual", "CPHEEO Sewerage Manual"
_MANUAL = re.compile(r"^\s*CPHEEO\s+(water\s+supply|sewerage)\s+manual\s*(?::\s*(\d{4}))?\s*", re.I)
_MANUALS = {"water supply": "CPHEEO Water Supply Manual", "sewerage": "CPHEEO Sewerage Manual"}
# The standards the Ministry of Environment, Forest and Climate Change notified for sewage treatment plants' effluent
_NOTIFIED = re.compile(r"^\s*MoEFCC\s+STP\s+standards\s*(?::\s*(\d{4}))?\s*", re.I)
NOTIFIED_STP = "MoEFCC STP Standards"
_SUB = r"((?:\s*\([a-z0-9]{1,4}\))*)"  # (b), (c)(1)
_NUM = r"(\d+(?:\.\d+)*)"
_ANNEX_CL = r"([A-H])(?:\s*-\s*(\d+(?:\.\d+)*))?"
_ITEM = [
    ("Cl.", re.compile(rf"^(?:cl(?:ause)?\.?|clauses)\s*{_NUM}{_SUB}$", re.I)),
    ("Table", re.compile(rf"^tables?\s*(\d+(?:\.\d+)?[A-Z]?){_SUB}$", re.I)),
    ("Fig.", re.compile(rf"^fig(?:ure)?s?\.?\s*(\d+[A-Z]?){_SUB}$", re.I)),
    ("Annex", re.compile(rf"^annex(?:ure)?\s*{_ANNEX_CL}{_SUB}$", re.I)),
    ("Section", re.compile(rf"^section\s*(\d+){_SUB}$", re.I)),
]
_BARE_NUM = re.compile(rf"^{_NUM}{_SUB}$")
_BARE_NO = re.compile(rf"^(\d+(?:\.\d+)?[A-Z]?){_SUB}$")  # a table's, figure's or section's number
_BARE_ANNEX = re.compile(rf"^{_ANNEX_CL}{_SUB}$")
_NOTE = re.compile(r"^notes?\s*\d*$", re.I)
_SUB_ONLY = re.compile(r"^(?:\([a-z0-9]{1,4}\)\s*)+$", re.I)
_KIND_ORDER = {"Cl.": 0, "Table": 1, "Fig.": 2, "Annex": 3, "Section": 4}


def designation_of(prefix: str, number: str, part: str | None = None, section: str | None = None) -> str:
    """The designation as the library files it: "IS 456", "IS 875 (Part 1)", "IS 1893 (Part 1/Sec 2)"."""
    d = f"{prefix.upper()} {int(number)}"
    if part:
        d += f" (Part {int(part)}" + (f"/Sec {int(section)}" if section else "") + ")"
    return d


def _standard(text: str) -> tuple[str, int | None, int] | None:
    """The standard a text starts with, in the library's form: its designation, its edition and where its name ends."""
    m = _STD.match(text)
    if m:
        return designation_of(m.group(1), m.group(2), m.group(3) or m.group(5), m.group(4)), int(m.group(6)) if m.group(6) else None, m.end()
    m = _MANUAL.match(text)
    if m:
        return _MANUALS[" ".join(m.group(1).lower().split())], int(m.group(2)) if m.group(2) else None, m.end()
    m = _NOTIFIED.match(text)
    if m:
        return NOTIFIED_STP, int(m.group(1)) if m.group(1) else None, m.end()
    return None


def normalise_designation(text: str) -> str:
    """A designation as typed ("is456", "IS 875 part 1", "IS 875 (PART-1)", "cpheeo water supply manual") in the library's form;
    one of another body is kept as typed with its spaces tidied. A year written with it is not part of the designation."""
    found = _standard(text)
    if found and found[2] == len(text) and found[1] is None:
        return found[0]
    return " ".join(text.split())


def split_standard(text: str) -> tuple[str, int | None]:
    """A standard as cited ("IS 456:2000", "IS 875 (Part 1):1987", "IS 1200 (Part 2)", "CPHEEO Water Supply Manual:1999") as its
    designation and edition; one of another body is kept whole with no edition."""
    found = _standard(text)
    if found and found[2] == len(text):
        return found[0], found[1]
    return " ".join(text.split()), None


@dataclass(frozen=True)
class Citation:
    designation: str  # "IS 456"
    year: int | None  # the edition; None where the reference gives none
    clause: str = ""  # "Cl. 26.5.1.1"; empty for the standard as a whole
    detail: str = ""  # "(b)", "(c)(1)", "Note 1"

    @property
    def standard(self) -> str:
        return f"{self.designation}:{self.year}" if self.year else self.designation


def _clause(kind: str, m: re.Match[str]) -> tuple[str, str]:
    if kind == "Annex":
        letter, num, sub = m.group(1).upper(), m.group(2), m.group(3)
        return (f"Annex {letter}-{num}" if num else f"Annex {letter}"), _tidy(sub)
    return f"{kind} {m.group(1).upper()}", _tidy(m.group(2))


def _tidy(sub: str | None) -> str:
    return "".join((sub or "").split()).lower()


def normalise_clause(text: str) -> str | None:
    """A clause as typed ("cl 26.5.1.1", "26.5.1.1", "table 19", "annex g-1.1", "Fig 4") in the library's form, without its
    sub-clause letter; None where it is not one."""
    t = " ".join(text.split())
    for kind, rx in _ITEM:
        m = rx.match(t)
        if m:
            return _clause(kind, m)[0]
    m = _BARE_NUM.match(t)
    return f"Cl. {m.group(1)}" if m else None


def parse_ref(ref: str) -> list[Citation] | None:
    """The citations in a reference, in its order and without repeats; None where it names no standard or a part of it cannot be
    read. A reference to a standard as a whole gives one citation with no clause."""
    found = _standard(ref)
    if not found:
        return None
    designation, year, end = found
    rest = ref[end:].strip()
    if not rest:
        return [Citation(designation, year)]
    if not rest.startswith(","):
        return None
    parts = [p.strip() for p in re.split(r",|\band\b", rest[1:]) if p.strip()]
    out: list[Citation] = []
    last_kind = ""
    for p in parts:
        if _NOTE.match(p) or _SUB_ONLY.match(p):
            if not out:
                return None
            prev = out[-1]
            extra = " ".join((p[0].upper() + p[1:]).split()) if _NOTE.match(p) else _tidy(p)
            out[-1] = Citation(prev.designation, prev.year, prev.clause, f"{prev.detail}{', ' if _NOTE.match(p) else ' and '}{extra}" if prev.detail else extra)
            continue
        found = None
        for kind, rx in _ITEM:
            mm = rx.match(p)
            if mm:
                found = (kind, _clause(kind, mm))
                break
        if found is None and last_kind == "Annex":
            mm = _BARE_ANNEX.match(p)
            if mm:
                found = ("Annex", _clause("Annex", mm))
        if found is None and last_kind not in ("", "Annex"):  # "Cl. 26.2.3.1, 26.2.1", "Tables 12 and 13": the number takes the kind before it
            mm = (_BARE_NUM if last_kind == "Cl." else _BARE_NO).match(p)
            if mm:
                found = (last_kind, (f"{last_kind} {mm.group(1).upper()}", _tidy(mm.group(2))))
        if found is None:
            return None
        last_kind = found[0]
        out.append(Citation(designation, year, *found[1]))
    seen: set[tuple[str, str]] = set()
    unique = []
    for c in out:
        if (c.clause, c.detail) not in seen:
            seen.add((c.clause, c.detail))
            unique.append(c)
    return unique


def clause_sort_key(clause: str) -> tuple[int, tuple[tuple[int, int, str], ...]]:
    """Clauses in the order of the code: clauses by number, then tables, figures, annexes and sections; a key the library does not
    know last, by its text."""
    kind, _, rest = clause.partition(" ")
    parts = tuple((0, int(n), suffix) if n else (1, 0, suffix)
                  for n, suffix in (re.fullmatch(r"(\d*)(.*)", tok).groups() for tok in re.split(r"[.\-]", rest)))  # type: ignore[union-attr]
    return _KIND_ORDER.get(kind, 9), parts


def standard_key(designation: str, year: int | None) -> str:
    """The text a standard is cited by: "IS 456:2000"."""
    return f"{designation}:{year}" if year else designation


_AMENDMENT = re.compile(r"^(?:amendment|amdt|amd)?\.?\s*(?:no\.?|number|#)?\s*(\d{1,4}[a-z]?)$", re.I)


def amendment_no(text: str) -> str | None:
    """An amendment's number as the register keeps it ("6"), from the forms a register writes it in: "6", "No. 6", "Amd 6",
    "Amdt. No. 6", "Amendment No. 6"; None where it is not a number (STD-006)."""
    m = _AMENDMENT.match(" ".join(text.split()))
    return m.group(1).upper() if m else None


def clause_list(text: str) -> list[str]:
    """The clauses a cell lists ("Cl. 5.1; Cl. 17.5, 17.6", "Table 19"), in the library's form, in order and once each. Raises
    ValueError with the first piece that is not a clause."""
    out: list[str] = []
    for piece in re.split(r"[;,]", text):
        if not piece.strip():
            continue
        key = normalise_clause(piece)
        if key is None:
            raise ValueError(piece.strip())
        if key not in out:
            out.append(key)
    return out
