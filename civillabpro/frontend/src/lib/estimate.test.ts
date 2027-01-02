import { describe, expect, it } from "vitest";
import type { DesignQuantities, Deviation, EstimateItem, EstimateItemResult } from "../api/types";
import { designOptions, linkUnit, lowerFirst, quantityText, reasonsMissing, sourceCaption, takeNewRates, withReason } from "./estimate";

const item = (id: string, kind: "sor" | "analysis" | "manual", rate: number): EstimateItem => ({
  id, item_no: "", description: "Plain cement concrete 1:4:8", unit: "cum", rate, quantity_mode: "direct", quantity: 2, measurements: [], design: null,
  rate_source: { kind, sor_item_id: null, book_title: kind === "sor" ? "Schedule 2026" : "", item_code: kind === "sor" ? "5.1.2" : "", analysis_id: kind === "analysis" ? "a1" : null },
});
const result = (id: string, patch: Partial<EstimateItemResult> = {}): EstimateItemResult => ({ id, no: "1", quantity: 2, amount: 0, stale: false, rate_stale: false, ...patch });
const now = (rate: number, same_unit = true) => ({ title: "PCC 1:4:8", unit: same_unit ? "cum" : "sqm", rate, same_unit, changed: same_unit });

describe("rates from a rate analysis changed since (EST-010)", () => {
  it("takes the analysis's new rate for each item the server marks, and leaves the rest", () => {
    const items = [item("a", "analysis", 3071.01), item("b", "analysis", 3071.01), item("c", "sor", 7240), item("d", "analysis", 3071.01)];
    const results = new Map([
      ["a", result("a", { rate_stale: true, analysis_now: now(3130.24) })],
      ["b", result("b", { analysis_now: { ...now(3071.01), changed: false } })],
      ["c", result("c")],
      ["d", result("d", { analysis_now: now(1535.51, false) })], // per sqm now: reported, never taken
    ]);
    const { items: next, taken } = takeNewRates(items, results);
    expect(taken).toBe(1);
    expect(next.map((x) => x.rate)).toEqual([3130.24, 3071.01, 7240, 3071.01]);
    expect(next[0].rate_source).toEqual(items[0].rate_source); // still from the analysis
    expect(next[1]).toBe(items[1]);
    // an item typed over since the preview (now entered) is not taken back
    const typed = { ...items[0], rate: 3000, rate_source: { ...items[0].rate_source, kind: "manual" as const, analysis_id: null } };
    expect(takeNewRates([typed], results)).toEqual({ items: [typed], taken: 0 });
  });

  it("names the analysis, or says the rate is kept once the analysis is gone", () => {
    expect(sourceCaption(item("a", "analysis", 1), result("a", { analysis_now: now(1) }))).toBe("Rate analysis PCC 1:4:8");
    expect(sourceCaption(item("a", "analysis", 1), result("a"))).toBe("From a rate analysis no longer held: the rate is kept");
    expect(sourceCaption(item("a", "analysis", 1))).toBe("Rate from a rate analysis"); // not yet worked out
    expect(sourceCaption(item("c", "sor", 1))).toBe("Schedule 2026, item 5.1.2");
    expect(sourceCaption(item("m", "manual", 1))).toBe("");
  });
});

describe("a reason against each deviation (EST-012)", () => {
  const dev = (item_id: string, kind: Deviation["kind"]): Deviation => ({ item_id, kind, no: "1", description: "", change: 0, reason: null });
  it("counts the changes without a reason, a blank one being none and one for an item not deviating not counted", () => {
    const lines = [dev("a", "changed"), dev("b", "added"), dev("c", "omitted")];
    expect(reasonsMissing(lines, undefined)).toBe(3);
    expect(reasonsMissing(lines, { a: "A fifth footing.", b: "   ", z: "for an item not changed" })).toBe(2);
    expect(reasonsMissing([], { a: "x" })).toBe(0);
  });
  it("sets a reason, and takes one cleared out", () => {
    expect(withReason(undefined, "a", "Site instruction 4.")).toEqual({ a: "Site instruction 4." });
    const r = { a: "x", b: "y" };
    expect(withReason(r, "a", "  ")).toEqual({ b: "y" });
    expect(r).toEqual({ a: "x", b: "y" }); // not changed in place
  });
});

describe("quantities taken from designs: a member's and a calculation's own lines (D104)", () => {
  const footing: DesignQuantities = { design_id: "f", name: "F2", element_type: "footing", title: "RCC isolated footing", revision: 3, status: "ok",
    members: 4, quantities: { concrete_m3: 8.12, excavation_m3: 23.21 } };
  const sewers: DesignQuantities = { design_id: "s", name: "Zone 1", element_type: "sewer_manholes", title: "Manhole schedule", revision: 1,
    status: "ok", quantities: {}, lines: [{ key: "pipe_200", label: "RCC pipes of 200 mm bore", unit: "m", value: 211.2 },
      { key: "manholes_1200", label: "Manholes of 1200 mm", unit: "no", value: 3 }] };

  it("offers a member's quantities, then each design's own lines with their descriptions and units", () => {
    const o = designOptions([footing, sewers]);
    expect(o.map((x) => x.value)).toEqual(["f|concrete_m3", "f|excavation_m3", "s|pipe_200", "s|manholes_1200"]);
    expect(o[0].label).toBe("F2 (RCC isolated footing, R3, 4 Nos): concrete 8.12 m3");
    expect(o[2]).toMatchObject({ what: "RCC pipes of 200 mm bore", unit: "m", qty: 211.2 });
    expect(o[2].label).toBe("Zone 1 (Manhole schedule, R1): RCC pipes of 200 mm bore 211.20 m");
    expect(o[3]).toMatchObject({ unit: "Nos", qty: 3 });  // a count kept as "no", shown as Nos
    expect(o[3].label).toContain("manholes of 1200 mm 3 Nos"); // a count in whole numbers
    expect(quantityText(211.2, "m")).toBe("211.20 m");
  });

  it("reads a link's unit as recorded, or a member's fixed unit for a link saved before designs had lines", () => {
    expect(linkUnit({ design_id: "s", key: "manholes_1200", unit: "no" })).toBe("Nos");
    expect(linkUnit({ design_id: "f", key: "steel_kg" })).toBe("kg");
    expect(linkUnit({ design_id: "f", key: "gone" })).toBe("");
    expect([lowerFirst("Excavation"), lowerFirst("RCC pipes"), lowerFirst("")]).toEqual(["excavation", "RCC pipes", ""]);
  });
});
