import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import type { DesignResult, ElementSpec, SchemaProp } from "../api/types";
import { addressLine, inputGroups, type PrintMeta } from "../lib/print";
import { PrintSheet } from "./PrintSheet";

const PROPS: Record<string, SchemaProp> = {
  mark: { title: "Member mark", type: "string", group: "Member" },
  mode: { title: "Input mode", enum: ["loads", "forces"], labels: { loads: "Loads (UDL)", forces: "Factored forces" }, group: "Loading" },
  depth_mm: { title: "Overall depth D", type: "number", unit: "mm", group: "Geometry" },
  cover: { title: "Cover", anyOf: [{ type: "number" }, { type: "null" }], unit: "mm", group: "Geometry", description: "Blank takes IS 456 Table 16" },
  dead: { title: "Dead load", type: "number", unit: "kN/m", group: "Loading", show_if: { mode: "loads" } },
  mu: { title: "Moment M_u", type: "number", unit: "kN m", group: "Loading", show_if: { mode: "forces" } },
  self: { title: "Add self-weight", type: "boolean", group: "Loading" },
  spans: { title: "Spans", type: "array", group: "Geometry", items: { properties: { length: { title: "Length", type: "number", unit: "m" }, load: { title: "Load", type: "number", unit: "kN/m" } } } },
};
const VALUES = { mark: "B1", mode: "loads", depth_mm: 500, cover: null, dead: 12.5, mu: 90, self: true, spans: [{ length: 4, load: 10 }, { length: 5.25, load: 12 }] };

describe("inputs for print", () => {
  it("groups the visible inputs in the property grid's order and words", () => {
    expect(inputGroups(PROPS, VALUES)).toEqual([
      ["Member", [{ key: "mark", title: "Member mark", value: "B1", unit: "" }]],
      ["Loading", [
        { key: "mode", title: "Input mode", value: "Loads (UDL)", unit: "" },
        { key: "dead", title: "Dead load", value: "12.50", unit: "kN/m" },
        { key: "self", title: "Add self-weight", value: "Yes", unit: "" },
      ]],
      ["Geometry", [
        { key: "depth_mm", title: "Overall depth D", value: "500", unit: "mm" },
        { key: "cover", title: "Cover", value: "- (Blank takes IS 456 Table 16)", unit: "mm" },
        { key: "spans", title: "Spans", value: "1. length 4 m, load 10 kN/m\n2. length 5.25 m, load 12 kN/m", unit: "" },
      ]],
    ]);
  });
});

describe("the members a design is for, in print (STR-028)", () => {
  const GROUP: Record<string, SchemaProp> = {
    mark: PROPS.mark,
    members: { title: "Number of members", type: "integer", default: 1, unit: "Nos", group: "Member", quiet_default: true },
    member_marks: { title: "Marks of the members", anyOf: [{ type: "string" }, { type: "null" }], default: null, group: "Member", quiet_default: true, blank: "none",
      description: "One for each member" },
  };
  const titles = (values: Record<string, unknown>) => inputGroups(GROUP, values)[0][1].map((r) => `${r.title}: ${r.value}`);
  it("prints them only away from their defaults, a design saved before them as one member", () => {
    expect(titles({ mark: "F1", members: 1, member_marks: null })).toEqual(["Member mark: F1"]);
    expect(titles({ mark: "F1" })).toEqual(["Member mark: F1"]);
    expect(titles({ mark: "F1", members: 3 })).toEqual(["Member mark: F1", "Number of members: 3"]);
    expect(titles({ mark: "F1", members: 2, member_marks: "A1, A2" })).toEqual(["Member mark: F1", "Number of members: 2", "Marks of the members: A1, A2"]);
  });
});

const SPEC: ElementSpec = {
  type: "beam", title: "RCC beam", description: "", engine_version: "1.4.0", code_basis: ["IS 456:2000"], limitations: [], defaults: VALUES,
  input_schema: { properties: PROPS }, discipline: "structural", member: true,
};
const RESULT: DesignResult = {
  element_type: "beam", engine_version: "1.4.0", code_basis: ["IS 456:2000", "SP 16:1980"], status: "ok", stop_message: null, checks_passed: 2,
  checks_total: 2, max_utilisation: 0.94, key_results: [{ label: "Design moment", sym: "M_u", value: 77.71, unit: "kN m", dp: 2 }], data: {},
  reinforcement: null, bbs: null, quantities: null, charts: null,
  sheet: { flags: [], sections: [{ title: "1. Loads", items: [
    { kind: "step", ref: "Cl. 22.2", title: "Effective span", eq: "l_eff = l + d", sub: "4000 + 455", value: 4455, unit: "mm", dp: 0 },
    { kind: "check", id: "c1", ref: "Cl. 26.5.1.1", title: "Minimum steel", lhs_label: "A_st", lhs: 603, op: ">=", rhs_label: "A_st,min", rhs: 160, unit: "mm2", ok: true, util: 0.27, dp: 0 },
  ] }] },
  drawing: { title: "B1", notes: ["Cover 25 mm."], views: [{ id: "section", title: "Section A-A", scale_note: "1:10", bounds: [0, 0, 230, 500],
    items: [{ t: "polyline", layer: "concrete", closed: true, points: [[0, 0], [230, 0], [230, 500], [0, 500]] }] }] },
};
const META: PrintMeta = {
  organisation: "Sahyadri Consultants", project: "Ward 12 Community Hall", job: "SC-1", client: "Municipal Corporation", calculation: "RCC beam B1",
  revision: "R2", designed: "Asha Kulkarni", checked: "Meera Shah", date: "07 Dec 2026", trial: false, printedBy: "Asha Kulkarni", printedAt: "07 Dec 2026, 10:00",
};
const show = (meta: PrintMeta, notReady: string | null = null, result: DesignResult | undefined = RESULT) =>
  render(<MemoryRouter><PrintSheet spec={SPEC} values={VALUES} result={result} meta={meta} notReady={notReady} /></MemoryRouter>);

describe("print version", () => {
  it("prints a saved revision with its title block, inputs, sheet, checks and drawing", () => {
    show(META);
    const block = screen.getByRole("table", { name: "Title block" });
    expect(within(block).getByText("R2")).toBeInTheDocument();
    expect(within(block).getByText("Meera Shah")).toBeInTheDocument();
    expect(screen.queryByRole("note")).toBeNull();
    expect(screen.getByText(/Design basis: IS 456:2000, SP 16:1980\. Engine beam 1\.4\.0\./)).toBeInTheDocument();
    expect(within(screen.getByRole("table", { name: "Summary" })).getByText("77.71")).toBeInTheDocument();
    expect(within(screen.getByRole("table", { name: "Input data" })).getByText("Loads (UDL)")).toBeInTheDocument();
    expect(screen.getByText("Effective span")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Section A-A" })).toBeInTheDocument();
    expect(screen.getByText(/R2 as saved\./)).toBeInTheDocument();
  });

  it("marks a trial as not a revision of record", () => {
    show({ ...META, trial: true, revision: "Not saved", checked: "-" });
    expect(screen.getByRole("note")).toHaveTextContent("Trial calculation, not saved");
    expect(within(screen.getByRole("table", { name: "Title block" })).getByText("Not saved")).toBeInTheDocument();
    expect(screen.getByText(/Trial: not a revision of record\./)).toBeInTheDocument();
  });

  it("prints a notice instead of results that do not match the inputs", () => {
    show({ ...META, trial: true }, "The calculation is still updating: print again in a moment.");
    expect(screen.getByRole("alert")).toHaveTextContent("still updating");
    expect(screen.queryByRole("table", { name: "Summary" })).toBeNull();
    expect(screen.getByRole("table", { name: "Title block" })).toBeInTheDocument();
  });

  it("carries the organisation's logo and address line when it has them (PLAT-017)", () => {
    const { unmount } = show({ ...META, logo: "data:image/png;base64,iVBORw0KGgo=", letterhead: addressLine("Shanti Arcade\n\nRajkot 360005 ", " office@sahyadri.example") });
    const block = screen.getByRole("table", { name: "Title block" });
    const logo = within(block).getByRole("img", { name: "Logo of Sahyadri Consultants" });
    expect(logo.closest("td")).toHaveAttribute("rowspan", "3");
    expect(screen.getByLabelText("Address and contact")).toHaveTextContent("Shanti Arcade, Rajkot 360005 | office@sahyadri.example");
    unmount();
    show(META);
    expect(within(screen.getByRole("table", { name: "Title block" })).queryByRole("img")).toBeNull();
    expect(screen.queryByLabelText("Address and contact")).toBeNull();
  });
});
