"""The built-in clause index (``app/modules/standards/domain/cited.py``) is every clause the engines cite (structural, water and
sewerage).

It is generated from two sources, so a clause cannot be cited without being filed:

* the engines' source: every string that reads as a reference (``"IS 875 (Part 1):1987"``, ``f"{REF}, Cl. 26.5.1.1(a)"``) and every
  bare clause (``"Cl. 23.1.2(b)"``, which the engine prefixes with its code), filed under the element whose file it is in, with the
  step's or check's title where it is written out;
* the default design of every element, whose sheet cites what the element reaches through another's functions.

When an engine cites a new clause this test fails; regenerate the index with
``python -m tests.unit.test_standards_cited --write`` (from ``backend``) and commit it.
"""

from __future__ import annotations

import ast
import json
import pathlib
import re
import sys
from typing import Any

from app.engineering import cpheeo, cpheeo_sewerage, discharge, is456, is4111
from app.modules.standards.domain import cited
from app.modules.standards.domain.citation import clause_sort_key, normalise_clause, parse_ref
from app.modules.structural.domain.registry import ELEMENTS

MODULES = pathlib.Path(__file__).resolve().parents[2] / "app" / "modules"
DOMAIN = MODULES / "structural" / "domain"
DOMAINS = (DOMAIN, MODULES / "water" / "domain", MODULES / "sewerage" / "domain")
TARGET = pathlib.Path(cited.__file__)
CODE_NAMES = {"REF", "CODE"}  # module constants that hold a kernel's CODE
KERNEL_CODES = {"is456": is456.CODE, "cpheeo": cpheeo.CODE, "cps": cpheeo_sewerage.CODE, "is4111": is4111.CODE, "discharge": discharge.CODE}  # REF = <kernel>.CODE: the code a file's
# references name, the kernel by the name the engines import it as
PREFIXES = ("IS ", "SP ", "CPHEEO ", "MoEFCC ")
MAX_USES = 8

# file name prefix -> element; the longest prefix wins
_FILES = {"beam": "beam", "continuous_": "continuous_beam", "column": "column", "circular_column": "circular_column", "slab": "slab", "footing": "footing",
          "combined_footing": "combined_footing", "strap_footing": "strap_footing", "pile_cap": "pile_cap", "combined_pile_cap": "combined_pile_cap",
          "retaining_wall": "retaining_wall", "rectangular_tank": "rectangular_tank", "circular_tank": "circular_tank", "staircase": "staircase", "dog_legged_stair": "dog_legged_stair",
          "open_well_stair": "open_well_stair", "stair_across": "stair_across", "population": "population_forecast", "demand": "water_demand", "transmission": "transmission_main", "reservoir": "service_reservoir", "intake": "intake_well", "pumps": "pump_selection", "distribution": "distribution_network", "treatment": "treatment_plant", "simulation": "network_simulation", "network": "sewer_network",
          "manholes": "sewer_manholes", "pumping_station": "sewage_pumping_station", "sewage_treatment": "sewage_treatment_plant"}


# a module several elements share, filed under each of them
_SHARED = {"tank_sections": ("rectangular_tank", "circular_tank")}


def element_of(path: pathlib.Path) -> str | None:
    best = max((p for p in _FILES if path.stem.startswith(p)), key=len, default=None)
    return _FILES[best] if best else None


def elements_of(path: pathlib.Path) -> tuple[str, ...]:
    """The elements a file's citations are filed under: a shared module's every user, otherwise the element whose file it is."""
    if path.stem in _SHARED:
        return _SHARED[path.stem]
    element = element_of(path)
    return (element,) if element else ()


def file_code(tree: ast.Module) -> str:
    """The code a file's references name by REF or CODE: the kernel's it is assigned from (``REF = cpheeo.CODE``); IS 456 otherwise."""
    for n in tree.body:
        if (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in CODE_NAMES for t in n.targets)
                and isinstance(n.value, ast.Attribute) and n.value.attr == "CODE" and isinstance(n.value.value, ast.Name)
                and n.value.value.id in KERNEL_CODES):
            return KERNEL_CODES[n.value.value.id]
    return is456.CODE


def _render(node: ast.AST, code: str = is456.CODE) -> str | None:
    """A string or an f-string made of the code's name and text, as it renders; None for anything computed."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        out = []
        for v in node.values:
            if isinstance(v, ast.Constant):
                out.append(str(v.value))
            elif isinstance(v, ast.FormattedValue) and not v.format_spec and (
                    (isinstance(v.value, ast.Name) and v.value.id in CODE_NAMES)
                    or (isinstance(v.value, ast.Attribute) and v.value.attr == "CODE")):
                out.append(code)
            else:
                return None
        return "".join(out)
    return None


def _title(node: ast.AST) -> str | None:
    """A step's title as written: the text, the first of a choice, the text before a "+", or an f-string with "..." for what it
    computes ("{label}: minimum tension steel" files as "Minimum tension steel", "Slenderness about {axis}" as "Slenderness about ...")."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        text = node.value
    elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _title(node.left)
    elif isinstance(node, ast.IfExp):
        return _title(node.body)
    elif isinstance(node, ast.JoinedStr):
        text = "".join(v.value if isinstance(v, ast.Constant) else "..." for v in node.values)
        text = re.sub(r"^(\.\.\.[:;,]?\s*)+", "", text)
    else:
        return None
    text = " ".join(text.split()).strip(" :;,-")
    return text[0].upper() + text[1:] if len(re.sub(r"[^A-Za-z]", "", text)) >= 5 else None


def _docstrings(tree: ast.Module) -> set[int]:
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            ids.add(id(node.value))
    return ids


def scan_source(bare_files: set[str] | None = None) -> dict[tuple[str, str], tuple[set[str], set[str]]]:
    """(standard, clause) -> (elements, titles) from the engines' source. A mention without an edition (a field's description,
    "IS 875 (Part 1)") is not a citation. The files with bare clauses are added to ``bare_files``."""
    found: dict[tuple[str, str], tuple[set[str], set[str]]] = {}

    def add(ref: str, elements: tuple[str, ...], title: str | None) -> bool:
        cits = parse_ref(ref)
        if not cits or cits[0].year is None:
            return False
        for c in cits:
            els, titles = found.setdefault((c.standard, c.clause), (set(), set()))
            els.update(elements)
            if title:
                titles.add(title)
        return True

    for path in sorted(p for d in DOMAINS for p in d.glob("*.py")):
        element = elements_of(path)
        if not element:
            continue
        tree = ast.parse(path.read_text())
        code = file_code(tree)
        docs = _docstrings(tree)
        # module constants that name a standard (PILES = "IS 2911 (Part 1/Sec 2):2010"), read where the engine passes them by name
        named = {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
                 and isinstance(n.value.value, str) and n.value.value.startswith(PREFIXES) for t in n.targets if isinstance(t, ast.Name)}
        titled: dict[int, str] = {}
        for node in ast.walk(tree):  # the titles beside the references of steps and checks
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("step", "check"):
                i = 0 if node.func.attr == "step" else 1
                title = _title(node.args[i + 1]) if len(node.args) > i + 1 else None
                if title:
                    for part in ast.walk(node.args[i]):  # the reference may be chosen: "a if c else b"
                        titled[id(part)] = title
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in named:
                add(named[node.id], element, titled.get(id(node)))
                continue
            if id(node) in docs or not isinstance(node, (ast.Constant, ast.JoinedStr)):
                continue
            text = _render(node, code)
            if not text:
                continue
            if text.startswith(PREFIXES):
                add(text, element, titled.get(id(node)))
            elif isinstance(node, ast.Constant) and text.split(" ", 1)[0] in ("Cl.", "Table", "Fig.", "Annex") and normalise_clause(text):
                add(f"{code}, {text}", element, None)  # a clause the engine prefixes with its code
                if bare_files is not None:
                    bare_files.add(path.name)
    return found


def scan_designs() -> dict[tuple[str, str], set[str]]:
    """(standard, clause) -> elements, from every element's default design."""
    found: dict[tuple[str, str], set[str]] = {}

    def walk(node: Any, element: str) -> None:
        if isinstance(node, dict):
            ref = node.get("ref")
            if isinstance(ref, str):
                for c in parse_ref(ref) or []:
                    found.setdefault((c.standard, c.clause), set()).add(element)
            for v in node.values():
                walk(v, element)
        elif isinstance(node, list):
            for v in node:
                walk(v, element)

    for et, spec in ELEMENTS.items():
        res = spec.design(spec.input_model())
        walk(res["sheet"], et)
        for b in res["code_basis"]:
            for c in parse_ref(b) or []:
                found.setdefault((c.standard, c.clause), set()).add(et)
    return found


def build() -> dict[str, dict[str, tuple[tuple[str, ...], tuple[str, ...]]]]:
    src, runs = scan_source(), scan_designs()
    keys = set(src) | set(runs)
    out: dict[str, dict[str, tuple[tuple[str, ...], tuple[str, ...]]]] = {}
    for std, clause in sorted(keys, key=lambda k: (k[0], clause_sort_key(k[1]) if k[1] else (-1, ()))):
        els, titles = src.get((std, clause), (set(), set()))
        els = els | runs.get((std, clause), set())
        order = list(ELEMENTS)
        out.setdefault(std, {})[clause] = (tuple(sorted(els, key=order.index)), tuple(sorted(titles, key=str.lower))[:MAX_USES])
    return out


def render(index: dict[str, dict[str, tuple[tuple[str, ...], tuple[str, ...]]]]) -> str:
    q = lambda t: json.dumps(t, ensure_ascii=False)  # noqa: E731 - a JSON string is a Python string literal
    lines = [
        '"""Every clause the CivilLabPro engines cite: standard -> clause -> (the elements citing it, what they use it for).',
        "",
        "Generated by ``python -m tests.unit.test_standards_cited --write`` from the engines' source and default designs; do not edit.",
        "The titles are the engines' own step and check titles, not the code's text. The clause \"\" is the standard as a whole.",
        '"""',
        "",
        "CITED: dict[str, dict[str, tuple[tuple[str, ...], tuple[str, ...]]]] = {",
    ]
    for std, clauses in index.items():
        lines.append(f"    {q(std)}: {{")
        for clause, (els, titles) in clauses.items():
            head = f"        {q(clause)}: (({''.join(q(e) + ', ' for e in els).rstrip(', ')}{',' if len(els) == 1 else ''}), "
            if not titles:
                lines.append(head + "()),")
            else:
                lines.append(head + "(")
                lines += [f"            {q(t)}," for t in titles]
                lines.append("        )),")
        lines.append("    },")
    lines.append("}")
    return "\n".join(lines) + "\n"


def test_every_reference_in_the_engines_reads_as_a_citation():
    src = scan_source()
    assert ("IS 456:2000", "Cl. 26.5.1.1") in src and ("IS 456:2000", "Cl. 23.1.2") in src and ("IS 456:2000", "Annex G-2.2.2") in src
    assert ("SP 16:1980", "Cl. 2.3.2") in src and ("IS 875 (Part 1):1987", "") in src and ("IS 2502:1963", "") in src
    assert ("CPHEEO Water Supply Manual:1999", "Table 2.1") in src and ("CPHEEO Water Supply Manual:1999", "Cl. 2.2.7.8") in src
    for et, spec in ELEMENTS.items():
        res = spec.design(spec.input_model())
        refs = {i["ref"] for s in res["sheet"]["sections"] for i in s["items"]} | {f["ref"] for f in res["sheet"]["flags"]}
        for ref in refs:
            if ref.startswith(PREFIXES):
                assert parse_ref(ref), f"{et}: {ref!r} names a standard but does not read as a citation"


def test_the_index_is_up_to_date():
    assert cited.CITED == build(), "An engine cites a clause the index lacks: run python -m tests.unit.test_standards_cited --write"


def test_bare_clauses_are_filed_under_the_code_their_engine_cites():
    assert ("CPHEEO Water Supply Manual:1999", "Table 2.1") in scan_source()  # the label of the design period's check
    files: set[str] = set()
    scan_source(files)
    assert "beam.py" in files  # the flange width rules
    for name in files:
        path = next(d / name for d in DOMAINS if (d / name).exists())
        assert re.search(rf"^REF = ({'|'.join(KERNEL_CODES)})\.CODE$", path.read_text(), re.M), f"{name} has bare clauses but does not name its code by REF"


if __name__ == "__main__":
    if "--write" in sys.argv:
        TARGET.write_text(render(build()))
        print(f"wrote {TARGET}")
    else:
        print(render(build()))
