import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { DesignHistory, DesignResult, DesignRevision, SchemaProp } from "../api/types";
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

function setup({ designId = "d1", canLoad = true } = {}) {
  const qc = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity, retry: false } } });
  qc.setQueryData(["design", "d1", "history"], HISTORY);
  qc.setQueryData(["design", "d1", "revision", 0], REV0);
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

  it("asks for a first save on a new design", () => {
    setup({ designId: "none" });
    expect(screen.getByText(/Save the design to start its history/)).toBeInTheDocument();
  });
});
