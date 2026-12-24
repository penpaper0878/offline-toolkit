"""Document control (PLAT-013): the rules of a project's document register and its transmittals, without the framework.

* **A document** is one drawing, calculation, report, specification or schedule of a project, under a number unique in the
  project. Its **revisions** follow one another; the latest is current and every earlier one is superseded. Each revision is a
  file kept with the project, issued with a status: what it may be used for.
* **A transmittal** sends documents to someone outside the office, for a purpose. While it is a draft it lists documents; when it
  is issued, each document's current revision is what is sent, and the transmittal is recorded as it went out.

The checks here are the register's rules of practice, not a code's clauses: interpretations 242 to 245 in CODE_REGISTER.md.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

# kind: (label, the code in a suggested number)
KINDS: dict[str, tuple[str, str]] = {
    "drawing": ("Drawing", "DWG"),
    "calculation": ("Calculation", "CAL"),
    "report": ("Report", "RPT"),
    "specification": ("Specification", "SPC"),
    "schedule": ("Schedule", "SCH"),
    "other": ("Document", "DOC"),
}

# What a revision is issued for, in the order a document usually goes through them.
STATUSES: dict[str, str] = {
    "preliminary": "Preliminary",
    "for_comments": "For comments",
    "for_approval": "For approval",
    "for_information": "For information",
    "for_tender": "For tender",
    "for_construction": "Good for construction",
    "as_built": "As built",
}
# A revision with one of these statuses is to be built from (or records what was built): a calculation in it must be approved.
RELEASED = frozenset({"for_construction", "as_built"})

# Why a transmittal is sent.
PURPOSES: dict[str, str] = {
    "for_approval": "For approval",
    "for_comments": "For comments",
    "for_information": "For information",
    "for_tender": "For tender",
    "for_construction": "For construction",
    "as_built": "As built record",
    "as_requested": "As requested",
}
# A transmittal for these purposes sends only revisions issued with the same status (interpretation 244).
PURPOSE_NEEDS: dict[str, str] = {"for_construction": "for_construction", "as_built": "as_built"}

FIRST_CODE = "R0"
MAX_NUMBER = 60
MAX_CODE = 12
_NUMBER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ./_()-]*$")
_CODE = re.compile(r"^[A-Z0-9][A-Z0-9.-]*$")


def clean_number(raw: str) -> str:
    """A document number as kept: white space collapsed; letters, digits, spaces and . / _ - ( ) only, starting with a letter or a
    digit, at most 60 characters. Raises ValueError with what to enter."""
    number = " ".join(raw.split())
    if not number:
        raise ValueError("Give the document a number.")
    if len(number) > MAX_NUMBER:
        raise ValueError(f"A document number has at most {MAX_NUMBER} characters.")
    if not _NUMBER.match(number):
        raise ValueError("A document number starts with a letter or a digit and holds only letters, digits, spaces and . / _ - ( ).")
    return number


def clean_code(raw: str) -> str:
    """A revision code as kept: upper case, letters, digits, dots and dashes, at most 12 characters (R0, P1, C02, A)."""
    code = raw.strip().upper()
    if not code:
        raise ValueError("Give the revision a code, such as R0.")
    if len(code) > MAX_CODE or not _CODE.match(code):
        raise ValueError(f"A revision code is a letter or a digit, then letters, digits, dots or dashes, at most {MAX_CODE} characters "
                         "(R0, P1, C02, A).")
    return code


def _next_letters(s: str) -> str:
    """The next run of capitals: A to B, Z to AA, AZ to BA."""
    out, carry = [], True
    for ch in reversed(s):
        if carry:
            ch, carry = ("A", True) if ch == "Z" else (chr(ord(ch) + 1), False)
        out.append(ch)
    if carry:
        out.append("A")
    return "".join(reversed(out))


def next_code(last: str | None) -> str:
    """The code that follows ``last``, by the habit of the codes so far (interpretation 243): the number at its end counted on, its
    width kept (R0 to R1, P09 to P10, C1.2 to C1.3); else its capitals at the end counted on (A to B, Z to AA). R0 for a first
    revision; empty when ``last`` follows neither habit, and the code is then entered."""
    if not last:
        return FIRST_CODE
    m = re.match(r"^(.*?)(\d+)$", last)
    if m:
        head, digits = m.groups()
        return head + str(int(digits) + 1).zfill(len(digits))
    m = re.match(r"^(.*?)([A-Z]+)$", last)
    if m:
        head, letters = m.groups()
        return head + _next_letters(letters)
    return ""


def natural_key(text: str) -> tuple[tuple[int, int | str], ...]:
    """Sorts numbers as people read them: DWG-2 before DWG-10."""
    return tuple((0, int(part)) if part.isdigit() else (1, part.casefold()) for part in re.findall(r"\d+|\D+", text))


def suggest_number(project_code: str, kind: str, numbers: Iterable[str]) -> str:
    """The next free number of a kind in a project: ``<project code>-<kind code>-<three digits>``, one after the highest of that
    pattern already given (interpretation 242). The project code is cleaned to what a number may hold."""
    prefix = re.sub(r"[^A-Za-z0-9./_()-]+", "-", project_code.strip()).strip("-") or "DOC"
    stem = f"{prefix}-{KINDS[kind][1]}-"
    pattern = re.compile(rf"^{re.escape(stem.casefold())}(\d+)$")
    used = [int(m.group(1)) for n in numbers if (m := pattern.match(n.casefold()))]
    return f"{stem}{(max(used) if used else 0) + 1:03d}"[:MAX_NUMBER]


def reference(project_code: str, number: int) -> str:
    """A transmittal's reference: ``<project code>-TR-<three digits>``, numbered in the project from 1."""
    return f"{project_code.strip()}-TR-{number:03d}"


@dataclass(frozen=True)
class Item:
    """A document a draft transmittal lists, as it stands: its number, its current revision's code and status, and whether that
    revision holds a calculation not approved."""

    number: str
    code: str | None  # None: the document has no revision (it cannot: a document is registered with its first)
    status: str | None
    unapproved_calculation: bool = False


def revision_problems(status: str, unapproved_calculation: bool) -> list[str]:
    """Why a revision may not be recorded with this status (interpretation 245): a design's calculation issued for construction, or
    as built, is an approved one."""
    if status not in STATUSES:
        return [f"Choose the revision's status from: {', '.join(STATUSES.values())}."]
    if status in RELEASED and unapproved_calculation:
        return [f"A calculation not yet approved is not issued {STATUSES[status].lower()}: have the design approved, or issue it for "
                "approval or for comments."]
    return []


def issue_problems(purpose: str, items: Sequence[Item], to_name: str, to_organisation: str) -> list[str]:
    """Why a draft transmittal may not be issued (interpretation 244); none when it may."""
    out: list[str] = []
    if purpose not in PURPOSES:
        out.append(f"Choose the purpose from: {', '.join(PURPOSES.values())}.")
    if not (to_name.strip() or to_organisation.strip()):
        out.append("Say to whom the transmittal goes: a name, an organisation or both.")
    if not items:
        out.append("A transmittal sends at least one document: add documents from the register.")
    numbers = [it.number.casefold() for it in items]
    if len(set(numbers)) != len(numbers):
        out.append("A document is listed twice: send it once.")
    for it in items:
        if it.code is None or it.status is None:
            out.append(f"{it.number} has no revision to send.")
            continue
        need = PURPOSE_NEEDS.get(purpose)
        if need is not None and it.status != need:
            out.append(f"{it.number} {it.code} is {STATUSES[it.status].lower()}; a transmittal {PURPOSES[purpose].lower()} sends only "
                       f"revisions issued {STATUSES[need].lower()}.")
        if it.status in RELEASED and it.unapproved_calculation:
            out.append(f"{it.number} {it.code} holds a calculation not approved; it is not sent {STATUSES[it.status].lower()}.")
    return out
