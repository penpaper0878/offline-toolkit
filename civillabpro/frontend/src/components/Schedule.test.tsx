import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Bbs, Quantities } from "../api/types";
import { BbsTable, QuantitiesPanel } from "./Schedule";

const ITEM = { mark: "a", description: "Bars along L", shape: "straight", dia: 20, count: 8, dims: { A: 2100 }, cutting_length_mm: 2100, total_length_m: 16.8,
  unit_weight_kg_m: 2.4662, weight_kg: 41.43, formula: "A = side - 2 cover" };
const ONE: Bbs = { member: "F1", members: 1, items: [ITEM], summary: [{ dia: 20, length_m: 16.8, weight_kg: 41.43 }], total_weight_kg: 41.43, stirrup_count: 0, notes: [] };
const FOUR: Bbs = { ...ONE, members: 4, member_marks: ["A1", "A2", "B1", "B2"], member_weight_kg: 41.43, total_weight_kg: 165.72,
  items: [{ ...ITEM, total_count: 32, total_length_m: 67.2, weight_kg: 165.72 }], summary: [{ dia: 20, length_m: 67.2, weight_kg: 165.72 }] };
const heads = () => screen.getAllByRole("columnheader").map((h) => h.textContent);

describe("bar bending schedule of a design for several members (STR-028)", () => {
  it("gives each bar's number in one member and in all, and names the members", () => {
    render(<BbsTable bbs={FOUR} />);
    expect(heads()).toEqual(["Mark", "Description", "Shape", "Dia", "Nos. each", "Total nos.", "Dimensions (mm)", "Cut length (mm)", "Total (m)", "Mass (kg)"]);
    const row = screen.getAllByRole("row")[1];
    expect(within(row).getAllByRole("cell").map((c) => c.textContent).slice(4, 6)).toEqual(["8", "32"]);
    expect(screen.getByText(/members: A1, A2, B1, B2\. One member's steel:/)).toBeInTheDocument();
    expect(within(screen.getAllByRole("row")[2]).getAllByRole("cell").at(-1)?.textContent).toBe("165.72");
  });

  it("keeps one member's schedule as it was", () => {
    render(<BbsTable bbs={ONE} />);
    expect(heads()).toContain("Nos.");
    expect(heads()).not.toContain("Total nos.");
    expect(screen.queryByText(/One member's steel/)).toBeNull();
  });

  it("gives the quantities for all members, one member's under each", () => {
    const q: Quantities = { length_m: 2.2, concrete_m3: 8.12, formwork_m2: 15.3, steel_kg: 319.6, steel_kg_per_m3: 39.4, pcc_m3: 1.764, basis: [], members: 4,
      per_member: { concrete_m3: 2.03, formwork_m2: 3.825, steel_kg: 79.9, pcc_m3: 0.441 } };
    render(<QuantitiesPanel q={q} />);
    expect(screen.getByText("Concrete, 4 members").nextSibling?.textContent).toBe("8.120 m3");
    expect(screen.getByText("Concrete, 4 members").parentElement?.textContent).toContain("2.030 m3 each");
    expect(screen.getByText("Steel per volume of concrete")).toBeInTheDocument();
  });

  it("gives a calculation's own lines and no member's quantities (D104)", () => {
    const q: Quantities = { basis: ["Pipes measured between the manholes' inner faces."], lines: [
      { key: "pipe_200", label: "RCC pipes of 200 mm bore", unit: "m", value: 211.2 },
      { key: "excavation_0_15", label: "Excavation of trenches, 0 to 1.5 m deep", unit: "m3", value: 96.4371 },
      { key: "manholes_1200", label: "Manholes of 1200 mm", unit: "no", value: 3 },
    ] };
    render(<QuantitiesPanel q={q} />);
    expect(screen.queryByText("Concrete")).toBeNull();
    expect(screen.queryByText("Steel per volume of concrete")).toBeNull();
    expect(screen.getByText("RCC pipes of 200 mm bore").nextSibling?.textContent).toBe("211.20 m");
    expect(screen.getByText("Excavation of trenches, 0 to 1.5 m deep").nextSibling?.textContent).toBe("96.437 m3");
    expect(screen.getByText("Manholes of 1200 mm").nextSibling?.textContent).toBe("3 Nos");
    expect(screen.getByText("Pipes measured between the manholes' inner faces.")).toBeInTheDocument();
  });
});
