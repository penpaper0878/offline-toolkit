import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import type { DrawingView, SchemaProp, Sheet } from "../api/types";
import { CalcSheet, ChecksTable } from "./CalcSheet";
import { renderPrimitives } from "./DrawingCanvas";
import { Fx, fxNodes } from "./Fx";
import { isVisible, PropertyGrid, validateAll, validateField } from "./PropertyGrid";
import { clauseUrl, RefLink, StandardStatusChip } from "./Standards";

describe("Fx markup", () => {
  it("renders subscripts, Greek letters, powers and signs", () => {
    const { container } = render(<Fx>{"tau_c,max >= tau_v = V_u x 10^3 / (b d), f_ck <= 55, gamma b D, sqrt(d_b')"}</Fx>);
    expect(container.textContent).toBe("τc,max ≥ τv = Vu × 103 / (b d), fck ≤ 55, γ b D, √(db')");
    expect([...container.querySelectorAll("sub")].map((s) => s.textContent)).toEqual(["c,max", "v", "u", "ck", "b"]);
    expect(container.querySelector("sup")?.textContent).toBe("3");
  });

  it("renders a symbol with its own subscript as a power, and decimal powers", () => {
    const { container } = render(<Fx>{"(M_ux/M_ux1)^alpha_n + (90/125)^1.660"}</Fx>);
    expect(container.textContent).toBe("(Mux/Mux1)αn + (90/125)1.660");
    expect([...container.querySelectorAll("sup")].map((s) => s.textContent)).toEqual(["αn", "1.660"]);
  });

  it("renders a root as a power in brackets, and leaves other brackets alone", () => {
    const { container } = render(<Fx>{"b_r = (V_r / k)^(1/3) = (16.28 / 1.5)^(1/3), p = 10^(8.07 - 1730 / T)"}</Fx>);
    expect(container.textContent).toBe("br = (Vr / k)1/3 = (16.28 / 1.5)1/3, p = 10^(8.07 - 1730 / T)");
    expect([...container.querySelectorAll("sup")].map((s) => s.textContent)).toEqual(["1/3", "1/3"]);
  });

  it("renders a negative power: a strain in units of 10^-6", () => {
    const { container } = render(<Fx>{"psi_cs = 0.3626 x 300 x 10^-6 / 450"}</Fx>);
    expect(container.textContent).toBe("psics = 0.3626 × 300 × 10-6 / 450");
    expect(container.querySelector("sup")?.textContent).toBe("-6");
  });

  it("leaves words alone in prose: the x axis is not a product", () => {
    const { container } = render(<span>{fxNodes("Moment capacity about x at P_u, about the x axis", true)}</span>);
    expect(container.textContent).toBe("Moment capacity about x at Pu, about the x axis");
    const { container: eq } = render(<span>{fxNodes("0.87 x 500")}</span>);
    expect(eq.textContent).toBe("0.87 × 500");
  });

  it("raises the power in units and leaves plain words alone", () => {
    const { container } = render(<Fx>N/mm2 and kN/m3 for the maximum beam</Fx>);
    expect([...container.querySelectorAll("sup")].map((s) => s.textContent)).toEqual(["2", "3"]);
    expect(container.textContent).toBe("N/mm2 and kN/m3 for the maximum beam");
  });
});

const PROPS: Record<string, SchemaProp> = {
  mode: { title: "Input mode", enum: ["loads", "forces"], group: "Loading", labels: { loads: "Loads (UDL)", forces: "Factored forces" } },
  width_mm: { title: "Width b", type: "number", minimum: 150, maximum: 2000, unit: "mm", group: "Geometry" },
  cover: { title: "Cover", anyOf: [{ type: "number", minimum: 15, maximum: 100 }, { type: "null" }], unit: "mm", group: "Geometry", description: "Blank takes Table 16" },
  dead: { title: "Dead load", type: "number", minimum: 0, unit: "kN/m", group: "Loading", show_if: { mode: "loads" } },
  mu: { title: "Moment", anyOf: [{ type: "number", exclusiveMinimum: 0 }, { type: "null" }], unit: "kN m", group: "Loading", show_if: { mode: "forces" } },
  self: { title: "Add self-weight", type: "boolean", group: "Loading" },
  founding: { title: "Founding depth", anyOf: [{ type: "number", minimum: 300 }, { type: "null" }], unit: "mm", group: "Geometry", blank: "none" },
};

describe("property grid", () => {
  it("validates against the schema limits", () => {
    expect(validateField(PROPS.width_mm, 100)).toBe("Not less than 150.");
    expect(validateField(PROPS.width_mm, 2500)).toBe("Not more than 2000.");
    expect(validateField(PROPS.width_mm, null)).toBe("Enter a value.");
    expect(validateField(PROPS.width_mm, Number.NaN)).toBe("Enter a number.");
    expect(validateField(PROPS.cover, null)).toBeNull(); // optional
    expect(validateField(PROPS.mu, 0)).toBe("Greater than 0.");
    expect(validateField(PROPS.width_mm, 230)).toBeNull();
  });

  it("ignores rows that are hidden for the current mode", () => {
    const values = { mode: "loads", width_mm: 230, cover: null, dead: -1, mu: 0, self: true };
    expect(isVisible(PROPS.mu, values)).toBe(false);
    expect(validateAll(PROPS, values)).toEqual({ dead: "Not less than 0." });
  });

  it("shows a row whose condition lists several values when any of them is chosen", () => {
    const flange = { title: "Flange thickness", type: "number", group: "Geometry", show_if: { section: ["t_beam", "l_beam"] } };
    expect(isVisible(flange, { section: "t_beam" })).toBe(true);
    expect(isVisible(flange, { section: "l_beam" })).toBe(true);
    expect(isVisible(flange, { section: "rectangular" })).toBe(false);
  });

  it("renders groups, units and conditional rows, and reports edits", () => {
    const onChange = vi.fn();
    render(<PropertyGrid properties={PROPS} values={{ mode: "loads", width_mm: 230, cover: null, dead: 12, mu: null, self: true }} errors={{ width_mm: "Not less than 150." }} onChange={onChange} />);
    expect(screen.getByText("Geometry")).toBeInTheDocument();
    expect(screen.getByLabelText("Dead load")).toHaveValue("12");
    expect(screen.queryByLabelText("Moment")).toBeNull();
    expect(screen.getByRole("alert")).toHaveTextContent("Not less than 150.");
    expect(screen.getByLabelText("Cover")).toHaveAttribute("placeholder", "auto");
    expect(screen.getByLabelText("Founding depth")).toHaveAttribute("placeholder", "none"); // what a blank means, where it is not "auto"

    fireEvent.change(screen.getByLabelText("Width b"), { target: { value: "300" } });
    expect(onChange).toHaveBeenLastCalledWith("width_mm", 300);
    fireEvent.change(screen.getByLabelText("Width b"), { target: { value: "" } });
    expect(onChange).toHaveBeenLastCalledWith("width_mm", null);
    fireEvent.change(screen.getByLabelText("Input mode"), { target: { value: "forces" } });
    expect(onChange).toHaveBeenLastCalledWith("mode", "forces");
    fireEvent.click(screen.getByLabelText("Add self-weight"));
    expect(onChange).toHaveBeenLastCalledWith("self", false);
  });

  it("widens the unit column of every row to the widest unit, measured as drawn, and keeps 46 px for short ones", () => {
    const row = (label: string) => screen.getByLabelText(label).closest("div[style]") as HTMLElement;
    const { unmount } = render(<PropertyGrid properties={PROPS} values={{ mode: "loads", width_mm: 230, cover: null, dead: 12, self: true }} errors={{}} onChange={() => {}} />);
    expect(row("Width b").style.gridTemplateColumns).toMatch(/ 136px 46px$/); // nothing measured in the test's page
    unmount();
    const rect = vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      return { width: this.textContent === "m3/m2/day" ? 56.3 : 20 } as DOMRect;
    });
    const loading = { ...PROPS, loading: { title: "Surface loading", type: "number", group: "Loads", unit: "m3/m2/day" } };
    render(<PropertyGrid properties={loading} values={{ mode: "loads", width_mm: 230, cover: null, dead: 12, self: true, loading: 30 }} errors={{}} onChange={() => {}} />);
    expect(row("Width b").style.gridTemplateColumns).toMatch(/ 136px 71px$/); // 57 px and the padding
    expect(row("Surface loading").style.gridTemplateColumns).toMatch(/ 136px 71px$/);
    rect.mockRestore();
  });

  const SPANS: SchemaProp = {
    title: "Spans", type: "array", group: "Geometry", minItems: 2, maxItems: 3,
    items: { properties: {
      clear_span_mm: { title: "Clear span", type: "number", minimum: 1000, unit: "mm", default: 5000 },
      span: { title: "Span", type: "integer", minimum: 1 },
    } },
  };

  it("validates a table field row by row and against its row limits", () => {
    expect(validateField(SPANS, [{ clear_span_mm: 5000, span: 1 }])).toBe("At least 2 rows.");
    expect(validateField(SPANS, [{ clear_span_mm: 5000, span: 1 }, { clear_span_mm: 500, span: 1 }])).toBe("Row 2, clear span: Not less than 1000.");
    expect(validateField(SPANS, [{ clear_span_mm: 5000, span: 1 }, { clear_span_mm: 4000, span: 1.5 }])).toBe("Row 2, span: Enter a whole number.");
    expect(validateField(SPANS, [{ clear_span_mm: 5000, span: 1 }, { clear_span_mm: 4000, span: 2 }])).toBeNull();
  });

  it("edits a table field: cells, added rows copying the last, removed rows", () => {
    const onChange = vi.fn();
    const rows = [{ clear_span_mm: 5000, span: 1 }, { clear_span_mm: 6500, span: 2 }];
    render(<PropertyGrid properties={{ span_table: SPANS }} values={{ span_table: rows }} errors={{}} onChange={onChange} />);
    expect(screen.getByRole("table", { name: "Spans" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Clear span, row 2"), { target: { value: "7000" } });
    expect(onChange).toHaveBeenLastCalledWith("span_table", [rows[0], { clear_span_mm: 7000, span: 2 }]);
    fireEvent.click(screen.getByRole("button", { name: "Add row" }));
    expect(onChange).toHaveBeenLastCalledWith("span_table", [...rows, { clear_span_mm: 6500, span: 2 }]);
    expect(screen.getByRole("button", { name: "Remove row 1" })).toBeDisabled(); // two rows is the least allowed
  });
});

const SHEET: Sheet = {
  flags: [{ level: "warning", message: "Check that the leg fits the supporting member.", ref: "IS 456:2000, Cl. 26.2.1" }],
  sections: [{
    title: "4. Flexure",
    items: [
      { kind: "step", ref: "IS 456:2000, Annex G-1.1(c)", title: "Limiting moment of resistance", eq: "M_u,lim = 0.36 f_ck b x_u,max (d - 0.42 x_u,max)", sub: "0.36 x 25 x 230", value: 124.5622, unit: "kN m", dp: 2 },
      { kind: "check", id: "moment", ref: "IS 456:2000, Cl. 38.1", title: "Moment of resistance as detailed", lhs_label: "M_u", lhs: 75.78, op: "<=", rhs_label: "M_u,R", rhs: 95.65, unit: "kN m", ok: true, util: 0.792, dp: 2 },
      { kind: "check", id: "deflection", ref: "IS 456:2000, Cl. 23.2.1", title: "Span to effective depth ratio", lhs_label: "l/d", lhs: 28, op: "<=", rhs_label: "allowable", rhs: 23.45, unit: "", ok: false, util: 1.194, dp: 2 },
    ],
  }],
};

describe("calculation sheet", () => {
  it("shows every line with its clause, value and verdict", () => {
    render(<MemoryRouter><CalcSheet sheet={SHEET} /></MemoryRouter>);
    expect(screen.getByText("4. Flexure")).toBeInTheDocument();
    expect(screen.getByText("IS 456:2000, Annex G-1.1(c)")).toBeInTheDocument();
    // a reference to a standard opens the clause in the standards library
    expect(screen.getByRole("link", { name: "IS 456:2000, Cl. 38.1" })).toHaveAttribute("href", "/standards/cite?ref=IS+456%3A2000%2C+Cl.+38.1");
    expect(screen.getByText("124.56")).toBeInTheDocument();
    expect(screen.getByText("OK")).toBeInTheDocument();
    expect(screen.getByText("Not OK")).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent("Check that the leg fits");
  });

  it("shows a table of results with its units, the numbers to their decimals and a dash for none", () => {
    const sheet: Sheet = {
      flags: [],
      sections: [{
        title: "Junctions",
        items: [
          { kind: "table", ref: "Interpretation 278", title: "Junctions at the peak", columns: [{ title: "Node", unit: "", dp: 0 },
            { title: "Ground", unit: "m", dp: 2 }, { title: "Population", unit: "", dp: 0 }], rows: [["2", 589, 1100], ["1000", null, 600]] },
          { kind: "check", id: "residual", ref: "Interpretation 278", title: "Least residual head", lhs_label: "p_min", lhs: 12.38, op: ">=",
            rhs_label: "p_r", rhs: 12, unit: "m", ok: true, util: null, dp: 2 },
        ],
      }],
    };
    render(<MemoryRouter><CalcSheet sheet={sheet} /></MemoryRouter>);
    const table = screen.getByRole("table", { name: "Junctions at the peak" });
    expect(within(table).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Node", "Groundm", "Population"]);
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows[0]).toHaveTextContent("2589.001,100"); // the population grouped as in India; the node's number as written
    expect(within(rows[1]).getAllByRole("cell").map((c) => c.textContent)).toEqual(["1000", "-", "600"]);
    expect(screen.getByText("OK")).toBeInTheDocument();
  });

  it("lists failed checks first", () => {
    render(<MemoryRouter><ChecksTable sheet={SHEET} /></MemoryRouter>);
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows[0]).toHaveTextContent("Span to effective depth ratio");
    expect(rows[0]).toHaveTextContent("Not OK");
    expect(rows[1]).toHaveTextContent("0.79");
  });
});

describe("standards library", () => {
  it("links references that name a standard, and only those", () => {
    const { container } = render(<MemoryRouter><RefLink text="SP 16:1980, Cl. 2.3.2" />|<RefLink text="Input" />|<RefLink text="Interpretation 96" /></MemoryRouter>);
    expect(screen.getAllByRole("link")).toHaveLength(1);
    expect(screen.getByRole("link")).toHaveAttribute("href", "/standards/cite?ref=SP+16%3A1980%2C+Cl.+2.3.2");
    expect(container.textContent).toBe("SP 16:1980, Cl. 2.3.2|Input|Interpretation 96");
  });

  it("addresses a clause by its key and marks an edition out of force", () => {
    expect(clauseUrl("s1", "Cl. 26.5.1.1")).toBe("/standards/s1/clauses/Cl.%2026.5.1.1");
    expect(clauseUrl("s1", "")).toBe("/standards/s1");
    render(<><StandardStatusChip status="superseded" /><StandardStatusChip status="not_checked" /></>);
    expect(screen.getByText("Superseded")).toBeInTheDocument();
    expect(screen.getByText("Not checked")).toBeInTheDocument();
  });
});

describe("drawing renderer", () => {
  const view: DrawingView = {
    id: "section", title: "Section A-A", scale_note: "to scale", bounds: [-50, -60, 400, 460],
    items: [
      { t: "polyline", points: [[0, 0], [230, 0], [230, 450], [0, 450]], closed: true, layer: "concrete" },
      { t: "circle", cx: 46, cy: 46, r: 8, layer: "rebar", filled: true },
      { t: "line", x1: 0, y1: 0, x2: 10, y2: 10, layer: "stirrup" },
      { t: "dim", x1: 0, y1: 0, x2: 230, y2: 0, offset: -44, horizontal: true, text: "230", h: 20, layer: "dimension" },
      { t: "dim", x1: 0, y1: 0, x2: 0, y2: 450, offset: -44, horizontal: false, text: "450", h: 20, layer: "dimension" },
      { t: "leader", x: 184, y: 46, tx: 260, ty: 4, text: "3-T16", h: 20, layer: "text" },
      { t: "text", x: 115, y: -100, text: "Cover 30 mm", h: 16, anchor: "middle", layer: "text" },
    ],
  };

  it("mirrors y so the model's upward axis draws upward on screen", () => {
    const { container } = render(<svg>{renderPrimitives(view.items, view.bounds[3])}</svg>);
    // bottom-left bar at y = 46 in the model sits near the bottom of a 460-high view
    expect(container.querySelector("circle")).toHaveAttribute("cy", String(460 - 46));
    expect(container.querySelector("polygon")).toHaveAttribute("points", "0,460 230,460 230,10 0,10");
  });

  it("draws dimensions with their text and leaders with their label", () => {
    const { container } = render(<svg>{renderPrimitives(view.items, view.bounds[3])}</svg>);
    const texts = [...container.querySelectorAll("text")].map((t) => t.textContent);
    expect(texts).toEqual(["230", "450", "3-T16", "Cover 30 mm"]);
    expect(container.querySelectorAll("line").length).toBe(1 + 5 + 5 + 1); // stirrup, two dimensions (line, 2 extensions, 2 ticks), leader
    expect(container.innerHTML).not.toMatch(/NaN|undefined/);
  });
});

describe("chart view", () => {
  it("lists every series in its table view", async () => {
    const { ChartView } = await import("./ChartView");
    const chart = {
      id: "interaction_x", title: "Interaction about the x axis, 12-T12", x: { label: "M_ux", unit: "kN m" }, y: { label: "P_u", unit: "kN" },
      series: [
        { name: "Capacity", kind: "line" as const, points: [[150, 0], [160, 400], [0, 2000]] as [number, number][] },
        { name: "Design forces", kind: "point" as const, points: [[90, 1200], [90, 1200]] as [number, number][], labels: ["Case 1", "Case 2"] },
      ],
      note: "Uniaxial capacity by strain compatibility.",
    };
    render(<ChartView chart={chart} />);
    expect(screen.getByRole("img")).toHaveAccessibleName(/Capacity and Design forces/);
    fireEvent.click(screen.getByRole("button", { name: "Table" }));
    expect(screen.getByText("Capacity")).toBeInTheDocument();
    expect(screen.getByText("Case 2")).toBeInTheDocument();
    expect(screen.getAllByRole("row")).toHaveLength(2 + 3 + 2); // two header rows, three curve points, two design points
  });
});

describe("chart view, negative values", () => {
  it("draws values below zero (hogging moments) rather than clipping them", async () => {
    const { ChartView } = await import("./ChartView");
    const chart = {
      id: "moments", title: "Design moment envelope", x: { label: "x", unit: "m" }, y: { label: "M_u", unit: "kN m" },
      series: [{ name: "Greatest sagging", kind: "line" as const, points: [[0, 0], [2.5, 130]] as [number, number][] },
        { name: "Greatest hogging", kind: "line" as const, points: [[0, 0], [5, -270]] as [number, number][] }],
    };
    render(<ChartView chart={chart} />);
    fireEvent.click(screen.getByRole("button", { name: "Table" }));
    expect(screen.getByText("-270.0")).toBeInTheDocument();
  });
});
