#!/usr/bin/env python3
"""Independent hand check of design groups (STR-028): one design for several members.

For every element and several numbers of members, from the engine's result for one member (the engine called directly, without the
group) and by a different route from the group's:

  * each bar's total number is its number in one member times the members;
  * its total length is the total number times the cutting length (the group: one member's length times the members), and its mass
    that length times the unit mass, to the unit mass's rounding;
  * the summary by diameter is summed afresh from the bars, and the total mass from the summary;
  * each quantity that adds up is the members times one member's; the reinforcement is the schedule's total mass to 0.1 kg; the steel
    per volume of concrete and the member's length are one member's;
  * the key results give the members, and the steel and concrete for the group with one member's beside them;
  * the calculation (its sections and checks), the numbers it reports and the drawing are one member's, unchanged.

Run:  python tests/handcheck/check_groups.py
"""

from __future__ import annotations

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.structural.domain.registry import ELEMENTS  # noqa: E402

MEMBERS = (2, 3, 7, 40)
ADDS = ("concrete_m3", "formwork_m2", "pcc_m3", "excavation_m3", "backfill_m3")
EXTRA = {"footing": {"founding_depth_mm": 1500}}  # so the earthwork is measured too


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got: float, want: float, tol: float) -> None:
        nonlocal n_values
        n_values += 1
        if abs(got - want) > tol:
            bad.append(f"{label}: {got} against {want} (tolerance {tol})")

    def equal(label: str, got: object, want: object) -> None:
        nonlocal n_values
        n_values += 1
        if got != want:
            bad.append(f"{label}: {got!r} against {want!r}")

    for et, spec in sorted(ELEMENTS.items()):
        if not spec.member:  # a calculation, not a member: no schedule or quantities to multiply (D93)
            continue
        inputs = EXTRA.get(et, {})
        one = spec.design(spec.input_model.model_validate(inputs))
        for n in MEMBERS:
            marks = ", ".join(f"G{i}" for i in range(1, n + 1))
            _, group, r = spec.run({**inputs, "members": n, "member_marks": marks})
            tag = f"{et} x{n}"
            equal(f"{tag} marks", group.marks(), [f"G{i}" for i in range(1, n + 1)])

            b1, b = one["bbs"], r["bbs"]
            equal(f"{tag} schedule members", (b["members"], b["member_marks"][-1], b["member_weight_kg"]), (n, f"G{n}", b1["total_weight_kg"]))
            by_dia: dict[int, list[float]] = {}
            for it1, it in zip(b1["items"], b["items"], strict=True):
                total = it1["count"] * n
                length = total * it1["cutting_length_mm"] / 1000.0
                equal(f"{tag} bar {it['mark']} numbers", (it["count"], it["total_count"]), (it1["count"], total))
                near(f"{tag} bar {it['mark']} length", it["total_length_m"], length, 0.0005 * n)
                near(f"{tag} bar {it['mark']} mass", it["weight_kg"], length * it1["unit_weight_kg_m"], 0.005 * n + length * 0.00005)
                d = by_dia.setdefault(it["dia"], [0.0, 0.0])
                d[0] += length
                d[1] += length * it1["unit_weight_kg_m"]
            for row in b["summary"]:
                length, mass = by_dia[row["dia"]]
                near(f"{tag} T{row['dia']} length", row["length_m"], length, 0.005 * n + 0.01)
                # the unit weight is shown to four places: half a unit of the fourth over the size's whole length, as for each bar
                near(f"{tag} T{row['dia']} mass", row["weight_kg"], mass, 0.005 * n * len(b["items"]) + length * 0.00005)
            near(f"{tag} schedule mass", b["total_weight_kg"], sum(row["weight_kg"] for row in b["summary"]), 0.005 * len(b["summary"]) + 1e-9)

            q1, q = one["quantities"], r["quantities"]
            for k in ADDS:
                if q1.get(k) is not None:
                    near(f"{tag} {k}", q[k], n * q1[k], 1e-6)
                    near(f"{tag} {k} one member", q["per_member"][k], q1[k], 0)
            near(f"{tag} steel", q["steel_kg"], b["total_weight_kg"], 0.05 + 1e-9)
            equal(f"{tag} ratio and length", (q["steel_kg_per_m3"], q["length_m"], q["members"]), (q1["steel_kg_per_m3"], q1["length_m"], n))

            keys = {k["label"]: k["value"] for k in r["key_results"]}
            keys1 = {k["label"]: k["value"] for k in one["key_results"]}
            equal(f"{tag} members", keys["Members"], n)
            for label, key in (("Steel", "steel_kg"), ("Concrete", "concrete_m3")):
                if label in keys1:
                    equal(f"{tag} {label} for the group and one", (keys[label], keys[f"{label}, one member"]), (q[key], keys1[label]))
            equal(f"{tag} other key results", {k: v for k, v in keys.items() if k != "Members" and not k.startswith(("Steel", "Concrete"))},
                  {k: v for k, v in keys1.items() if not k.startswith(("Steel", "Concrete"))})

            equal(f"{tag} calculation", r["sheet"]["sections"], one["sheet"]["sections"])
            equal(f"{tag} data, drawing, outcome", (r["data"], r["drawing"], r["status"], r["checks_passed"], r["max_utilisation"]),
                  (one["data"], one["drawing"], one["status"], one["checks_passed"], one["max_utilisation"]))
            equal(f"{tag} note", sum(1 for f in r["sheet"]["flags"] if f"for {n} members" in f["message"]), 1)

        _, _, single = spec.run(inputs)
        equal(f"{et} one member unchanged", single, one)

    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of schedules, quantities and key results for groups of {', '.join(map(str, MEMBERS))} members of "
          f"{sum(s.member for s in ELEMENTS.values())} elements agree with the independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
