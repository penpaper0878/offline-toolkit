import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { DesignComparison, DesignHistory, DesignResult, DesignRevision, SchemaProp } from "../api/types";
import { inputChanges, loadable, resultChanges, showInput } from "../lib/revisions";
import { approval, RevisionHistory } from "./Revisions";

const PROPS: Record<string, SchemaProp> = {
  mode: { title: "Input mode", enum: ["loads", "forces"], labels: { loads: "Loads (UDL)", forces: "Factored forces" } },
  depth_mm: { title: "Overall depth D", type: "number", unit: "mm" },
  fck: { title: "Concrete grade", enum: [20, 25], labels: { "20": "M20", "25": "M25" } },
  dead: { title: "Dead load", type: "number", unit: "kN/m", show_if: { mode: "loads" } },
  mu: { title: "Moment", anyOf: [{ type: "number" }, { type: "null" }], unit: "kN m", show_if: { mode: "forces" } },
  spans: { title: "Spans", type: "array", items: { properties: { length: { title: "Length", type: "number" } } } },
  self: { title: "Add self-weight", type: "boolean" },
};
const R0 = { mode: "loads", depth_mm: 450, fck: 20, dead: 12, mu: null, spans: [{ length: 4 }, { length: 5 }], self: true, retired_field: 3 };
const NOW = { mode: "loads", depth_mm: 500, fck: 25, dead: 12, mu: 80, spans: [{ length: 4 }, { length: 5.5 }], self: true };

const result = (status: "ok" | "not_ok", util: number, d: number): DesignResult => ({
  element_type: "beam", engine_version: "1.4.0", code_basis: [], status, stop_message: null, checks_passed: status === "ok" ? 12 : 11, checks_total: 12,
  max_utilisation: util, key_results: [{ label: "Effective depth", sym: "d", value: d, unit: "mm", dp: 0 }], data: {}, reinforcement: null,
  sheet: { sections: [], flags: [] }, bbs: null, quantities: null, drawing: null,
});

describe("comparing a revision with the screen", () => {
  it("lists the inputs that differ, as the property grid reads them", () => {
    expect(inputChanges(PROPS, R0, NOW)).toEqual([
      { key: "depth_mm", title: "Overall depth D", unit: "mm", then: "450", now: "500" },
      { key: "fck", title: "Concrete grade", unit: "", then: "M20", now: "M25" },
      { key: "spans", title: "Spans", unit: "", then: "2 rows", now: "2 rows, edited" },
    ]); // mu is hidden in both (loads mode); the retired field is not in the schema
    expect(inputChanges(PROPS, R0, { ...R0, mode: "forces" }).map((d) => [d.key, d.then, d.now])).toEqual([["mode", "Loads (UDL)", "Factored forces"]]);
    expect(inputChanges(PROPS, R0, { ...R0, retired_field: 9 })).toEqual([]);
    expect([showInput(PROPS.mu, null), showInput(PROPS.self, false), showInput(PROPS.spans, [{}])]).toEqual(["blank", "No", "1 row"]);
  });

  it("loads only the schema's fields, with today's defaults for fields added since", () => {
    const { mu, ...old } = R0;
    expect(mu).toBeNull();
    expect(loadable(PROPS, { ...NOW, mu: 50 }, old)).toEqual({ mode: "loads", depth_mm: 450, fck: 20, dead: 12, mu: 50, spans: R0.spans, self: true });
  });

  it("puts the headline results side by side", () => {
    const rows = resultChanges(result("not_ok", 1.08, 410), result("ok", 0.92, 455));
    expect(rows.map((r) => [r.label, r.then, r.now, r.changed])).toEqual([
      ["Result", "Checks not met", "All checks OK", true],
      ["Checks OK", "11 of 12", "12 of 12", true],
      ["Highest utilisation", "1.08", "0.92", true],
      ["Effective depth", "410", "455", true],
    ]);
    expect(resultChanges({ status: "ok" }, undefined)[1]).toMatchObject({ then: "-", now: "-", changed: false });
  });

  it("says who approved a revision, or that it was not recorded", () => {
    expect(approval({ review_status: "draft", approved_by_name: "", approved_at: null })).toBe("Not approved");
    expect(approval({ review_status: "approved", approved_by_name: "", approved_at: null })).toBe("Approved (the checker was not recorded)");
    expect(approval({ review_status: "approved", approved_by_name: "Meera Shah", approved_at: "2026-12-01T10:00:00Z" })).toBe("Approved by Meera Shah on 01 Dec 2026");
  });
});

const summary = (revision: number, current: boolean) => ({
  revision, current, status: current ? "ok" as const : "not_ok" as const, review_status: current ? "draft" as const : "approved" as const, engine_version: "1.4.0",
  saved_by_name: "Asha Kulkarni", saved_at: `2026-12-0${revision + 1}T10:00:00Z`, approved_by_name: current ? "" : "Meera Shah",
  approved_at: current ? null : "2026-12-01T12:00:00Z", superseded_at: current ? null : "2026-12-02T10:00:00Z", max_utilisation: current ? 0.92 : 1.08,
  checks_passed: current ? 12 : 11, checks_total: 12,
});
const HISTORY: DesignHistory = { design_id: "d1", element_type: "beam", name: "B1", revisions: [summary(1, true), summary(0, false)] };
const REV0: DesignRevision = { ...summary(0, false), inputs: R0, result: result("not_ok", 1.08, 410) };
const side = (shown: string, ok: boolean) => ({ ok, util: Number(shown), lhs: 1, rhs: 1, shown });
const COMPARISON: DesignComparison = {
  design_id: "d1", element_type: "beam", name: "B1", a: { ...summary(0, false), engine_version: "1.3.0" }, b: summary(1, true),
  inputs: [{ key: "depth_mm", group: "Geometry", title: "Overall depth D", unit: "mm", a: ["450"], b: ["500"] },
    { key: "spans", group: "Geometry", title: "Spans", unit: "", a: ["1. length 4", "2. length 5"], b: ["1. length 4", "2. length 5.5"] }],
  results: [{ label: "Result", unit: "", a: "Checks not met", b: "All checks OK", changed: true }, { label: "Checks met", unit: "", a: "11 of 12", b: "12 of 12", changed: true }],
  checks: [
    { id: "moment", ref: "IS 456:2000, Cl. 38.1", title: "Moment of resistance", unit: "", state: "changed", a: side("1.08", false), b: side("0.92", true) },
    { id: "shear", ref: "Cl. 40.4", title: "Shear", unit: "", state: "same", a: side("0.50", true), b: side("0.50", true) },
    { id: "curtail", ref: "Cl. 26.2.3", title: "Curtailment", unit: "", state: "removed", a: side("0.40", true), b: null },
  ],
  quantities: [{ label: "Concrete", unit: "m3", a: 0.513, b: 0.564, change: 0.051, dp: 3 }],
  steel: [{ label: "T12", unit: "kg", a: 23.44, b: 7.81, change: -15.63, dp: 2 }, { label: "Total", unit: "kg", a: 30.54, b: 30.08, change: -0.46, dp: 2 }],
  counts: { changed: 1, added: 0, removed: 1, same: 1, worse: 0, inputs: 2 },
};

function setup({ designId = "d1", canLoad = true } = {}) {
  const qc = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity, retry: false } } });
  qc.setQueryData(["design", "d1", "history"], HISTORY);
  qc.setQueryData(["design", "d1", "revision", 0], REV0);
  qc.setQueryData(["design", "d1", "compare", 0, 1], COMPARISON);
  const onLoad = vi.fn();
  render(
    <QueryClientProvider client={qc}>
      <RevisionHistory designId={designId === "none" ? undefined : designId} props={PROPS} defaults={NOW} values={NOW} live={result("ok", 0.92, 455)}
        canLoad={canLoad} onLoad={onLoad} onError={() => {}} />
    </QueryClientProvider>,
  );
  return onLoad;
}

describe("revision history panel", () => {
  it("lists the revisions and opens the one before the current", () => {
    setup();
    const rows = within(screen.getByRole("table", { name: "Revisions" })).getAllByRole("row");
    expect(rows.map((r) => r.textContent)).toEqual([expect.stringContaining("Rev."), expect.stringMatching(/^R1current/), expect.stringMatching(/^R0/)]);
    expect(rows[2]).toHaveAttribute("aria-selected", "true");
    const r0 = screen.getByRole("region", { name: "Revision R0" });
    expect(within(r0).getByText("Approved by Meera Shah on 01 Dec 2026")).toBeInTheDocument();
    const inputs = within(screen.getByRole("table", { name: "Inputs changed" })).getAllByRole("row").slice(1).map((r) => r.textContent);
    expect(inputs).toEqual(["Overall depth D mm450500", "Concrete gradeM20M25", "Spans2 rows2 rows, edited"]);
    expect(within(screen.getByRole("table", { name: "Results compared" })).getByText("1.08")).toBeInTheDocument();
  });

  it("loads a superseded revision's inputs into the editor", () => {
    const onLoad = setup();
    fireEvent.click(screen.getByRole("button", { name: "Load these inputs" }));
    expect(onLoad).toHaveBeenCalledWith({ mode: "loads", depth_mm: 450, fck: 20, dead: 12, mu: null, spans: R0.spans, self: true }, 0); // R0's own blank kept
  });

  it("offers a reader the documents but not the loading", () => {
    setup({ canLoad: false });
    expect(screen.queryByRole("button", { name: "Load these inputs" })).toBeNull();
    expect(screen.getByRole("button", { name: "Report of R0" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Word report of R0" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Bar schedule of R0" })).toBeDisabled(); // R0 stopped before detailing in this made-up result
  });

  it("compares a revision with another, as the server worked them out", () => {
    setup();
    expect(screen.getByRole("table", { name: "Inputs changed" })).toBeInTheDocument(); // with what is on screen, until another revision is chosen
    fireEvent.change(screen.getByLabelText("Compare with"), { target: { value: "1" } });
    const cmp = screen.getByRole("group", { name: "R0 compared with R1" });
    expect(within(cmp).getByText(/2 inputs differ\. Checks: 1 changed \(0 worse\), 0 added, 1 removed, 1 the same\./)).toBeInTheDocument();
    expect(within(cmp).getByText("R0 was worked by engine 1.3.0 and R1 by 1.4.0; each is shown as worked then.")).toBeInTheDocument();
    const inputs = within(screen.getByRole("table", { name: "Inputs compared" })).getAllByRole("row").slice(1).map((r) => r.textContent);
    expect(inputs).toEqual(["Overall depth D mm450500", "Spans1. length 42. length 51. length 42. length 5.5"]);
    const checks = within(screen.getByRole("table", { name: "Checks that differ" })).getAllByRole("row").slice(1).map((r) => r.textContent);
    expect(checks).toEqual(["Moment of resistanceIS 456:2000, Cl. 38.11.08 Not OK0.92 OK", "CurtailmentCl. 26.2.3; not in R10.40 OK-"]);
    expect(within(cmp).getByText("The other 1 check is the same in both.")).toBeInTheDocument();
    const steel = within(screen.getByRole("table", { name: "Steel by diameter" })).getAllByRole("row").slice(1).map((r) => r.textContent);
    expect(steel).toEqual(["T12 kg23.447.81-15.63", "Total kg30.5430.08-0.46"]);
    expect(within(screen.getByRole("table", { name: "Quantities compared" })).getByText("+0.051")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Comparison of R0 and R1" })).toBeEnabled();
    expect(screen.queryByRole("table", { name: "Inputs changed" })).toBeNull();
    fireEvent.change(screen.getByLabelText("Compare with"), { target: { value: "" } });
    expect(screen.getByRole("table", { name: "Inputs changed" })).toBeInTheDocument();
  });

  it("asks for a first save on a new design", () => {
    setup({ designId: "none" });
    expect(screen.getByText(/Save the design to start its history/)).toBeInTheDocument();
  });
});
