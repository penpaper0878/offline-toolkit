import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Chart, ElementSpec, Me, SchemaProp } from "../api/types";
import { axisTitle, ChartView, labelLeft } from "../components/ChartView";
import { inputGroups } from "../lib/print";
import { useAuth } from "../stores/auth";
import { SeweragePage } from "./SeweragePage";
import { StructuralPage } from "./StructuralPage";
import { WaterPage } from "./WaterPage";

const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
const BASIS = { structural: "IS 456:2000", water: "CPHEEO Water Supply Manual:1999", sewerage: "CPHEEO Sewerage Manual:2013" };
const SCHEDULE_BASIS = ["IS 4111 (Part 1):1986", "CPHEEO Sewerage Manual:2013"];
const spec = (type: string, title: string, discipline: ElementSpec["discipline"], member: boolean): ElementSpec => ({
  type, title, description: `${title} described`, engine_version: "1.0.0", code_basis: [BASIS[discipline]],
  limitations: [`${title} limits`], defaults: {}, input_schema: { properties: {} }, discipline, member,
});
const ELEMENTS = [spec("beam", "RCC beam", "structural", true), spec("population_forecast", "Population forecast", "water", false),
  spec("sewer_network", "Sewer network", "sewerage", false),
  { ...spec("sewer_manholes", "Manhole schedule", "sewerage", false), code_basis: SCHEDULE_BASIS, takeoff: true },
  spec("sewage_pumping_station", "Sewage pumping station", "sewerage", false),
  { ...spec("sewage_treatment_plant", "Sewage treatment plant", "sewerage", false),
    code_basis: ["CPHEEO Sewerage Manual:2013", "MoEFCC STP Standards:2017"] }];
const PROJECTS = { items: [{ id: "p1", code: "SC-1301", name: "Sahyadri Nagar water supply" }], total: 1 };

function renderPage(page: React.ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}><MemoryRouter>{page}</MemoryRouter></QueryClientProvider>);
}

describe("a discipline's page lists its own elements (D93)", () => {
  beforeEach(() => {
    useAuth.setState({ accessToken: "a", me: { permissions: ["design:read", "design:write"] } as unknown as Me });
    vi.stubGlobal("fetch", vi.fn((url: string) => Promise.resolve(json(url.includes("/structural/elements") ? ELEMENTS : PROJECTS))));
  });
  afterEach(() => { vi.unstubAllGlobals(); useAuth.setState({ accessToken: null, me: null }); });

  it("water engineering offers the population forecast, a calculation, in the project chosen", async () => {
    renderPage(<WaterPage />);
    const start = await screen.findByRole("link", { name: "New population forecast" });
    expect(start).toHaveAttribute("href", "/projects/p1/designs/new/population_forecast");
    expect(screen.getByText("CPHEEO Water Supply Manual:1999")).toBeInTheDocument();
    expect(screen.queryByText("RCC beam")).toBeNull();
    expect(screen.queryByText("Sewer network")).toBeNull();
    expect(screen.getByText("Later calculations")).toBeInTheDocument(); // the roadmap's water supply calculations are all built
  });

  it("sewerage engineering offers the sewer network, its manhole schedule, pumping station and treatment plant, and lists what joins them next", async () => {
    renderPage(<SeweragePage />);
    const start = await screen.findByRole("link", { name: "New sewer network" });
    expect(start).toHaveAttribute("href", "/projects/p1/designs/new/sewer_network");
    expect(screen.getByRole("link", { name: "New manhole schedule" })).toHaveAttribute("href", "/projects/p1/designs/new/sewer_manholes");
    expect(screen.getByText("IS 4111 (Part 1):1986")).toBeInTheDocument();
    expect(screen.queryByText("Population forecast")).toBeNull();
    expect(screen.getByText("Next calculations")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "New sewage pumping station" }))
      .toHaveAttribute("href", "/projects/p1/designs/new/sewage_pumping_station");
    expect(screen.getByRole("link", { name: "New sewage treatment plant" }))
      .toHaveAttribute("href", "/projects/p1/designs/new/sewage_treatment_plant");
    expect(screen.getByText("MoEFCC STP Standards:2017")).toBeInTheDocument();
    expect(screen.getByText(/^Sewage treatment by sequencing batch reactors/)).toBeInTheDocument();
    expect(screen.queryByText(/^Sewage treatment: screens/)).toBeNull(); // built: no longer listed as next
  });

  it("structural design offers its members and not the water calculations", async () => {
    renderPage(<StructuralPage />);
    expect(await screen.findByRole("link", { name: "New rcc beam design" })).toBeInTheDocument();
    expect(screen.queryByText("Population forecast")).toBeNull();
    expect(screen.queryByText("Staircase")).toBeNull(); // every member of phases 1 and 2 is built: none is listed as next
  });
});

const FORECAST: Chart = {
  id: "forecast", title: "Population forecast, Sahyadri Nagar", x: { label: "Year", unit: "", from_zero: false, year: true },
  y: { label: "Population", unit: "persons" },
  series: [
    { name: "Census", kind: "point", ink: "muted", points: [[2001, 76920], [2011, 92180]] },
    { name: "Arithmetical increase", kind: "line", slot: 1, points: [[2011, 92180], [2058, 150730]] },
    { name: "Logistic curve", kind: "line", slot: 5, points: [[2011, 92180], [2058, 187663]] },
    { name: "Mean of the methods (adopted)", kind: "line", ink: "strong", dashed: true, points: [[2011, 92180], [2058, 187926]] },
    { name: "Adopted", kind: "point", ink: "strong", labels_left: true, points: [[2028, 121091], [2058, 187926]], labels: ["2028", "2058"] },
  ],
};

describe("a chart against the years", () => {
  it("titles an axis without a unit by its label alone, and shows years as years", () => {
    expect(axisTitle({ label: "Year", unit: "" })).toBe("Year");
    expect(axisTitle({ label: "M_ux", unit: "kN m" })).toBe("Mux (kN m)");
    render(<ChartView chart={FORECAST} />);
    expect(screen.getByRole("img")).toHaveAccessibleName(/Census and Arithmetical increase and Logistic curve/);
    fireEvent.click(screen.getByRole("button", { name: "Table" }));
    const headers = screen.getAllByRole("columnheader").map((h) => h.textContent);
    expect(headers).toContain("Year");
    expect(headers).toContain("Population (persons)");
    expect(screen.getAllByText("2058").length).toBeGreaterThan(0);
    expect(screen.queryByText("2,058.00")).toBeNull();
    expect(screen.getAllByText("1,87,926.0")).toHaveLength(2); // the mean and the adopted point, with Indian digit grouping
  });
});

describe("labels of points close together", () => {
  it("draws each label on the side the series gives, or none, the table naming every point", () => {
    const efficiency: Chart = {
      id: "efficiency", title: "Efficiency of a pump", x: { label: "Flow of a pump", unit: "L/s" }, y: { label: "Efficiency", unit: "%" },
      series: [
        { name: "Efficiency of a pump", kind: "line", slot: 2, points: [[0, 0], [100, 68.6], [175, 84.0], [250, 67.0]] },
        { name: "Operating points", kind: "point", ink: "strong", points: [[177.5, 84.0], [190.5, 82.9], [210.1, 80.3], [225.7, 76.5]],
          labels: ["2 at lowest", "2 at highest", "1 at lowest", "1 at highest"], label_sides: ["left", "none", "none", "right"] },
      ],
    };
    const drawn = (width: number) => {
      const { container } = render(<ChartView chart={efficiency} width={width} />);
      const out = [...container.querySelectorAll(".recharts-label-list text")].map((t) => [t.textContent, t.getAttribute("text-anchor")]);
      cleanup();
      return out;
    };
    expect(drawn(800)).toEqual([["2 at lowest", "end"], ["1 at highest", "start"]]);
    expect(drawn(480)).toEqual([["2 at lowest", "end"], ["1 at highest", "end"]]); // narrower: the last would run off the chart
    render(<ChartView chart={efficiency} />);
    fireEvent.click(screen.getByRole("button", { name: "Table" }));
    for (const name of ["2 at lowest", "2 at highest", "1 at lowest", "1 at highest"]) expect(screen.getByText(name)).toBeInTheDocument();
  });

  it("reads a label to the other side where it would run off the chart", () => {
    const plot = { x: 60, width: 300 }; // the plot from 60 to 360 px, with 16 px of margin to its right
    expect(labelLeft(false, 200, "1 at highest", plot)).toBe(false); // room to the right
    expect(labelLeft(false, 340, "1 at highest", plot)).toBe(true); // the last point near the right edge
    expect(labelLeft(true, 80, "2 at lowest", plot)).toBe(false); // near the axis: read to the right
    expect(labelLeft(true, 80, "2 at lowest")).toBe(true); // no plot measured: as asked
  });
});

describe("an axis with ticks of its own", () => {
  it("ticks at the diameters offered, not at round steps", () => {
    const cost: Chart = {
      id: "cost", title: "Present worth by diameter", x: { label: "Nominal diameter", unit: "mm", from_zero: false, ticks: [500, 600, 700, 800] },
      y: { label: "Present worth", unit: "₹ lakh" },
      series: [{ name: "Total", kind: "line", ink: "strong", points: [[500, 2594], [600, 2427], [700, 2535], [800, 2713]] }],
    };
    const { container } = render(<ChartView chart={cost} width={480} />);
    const ticks = [...container.querySelectorAll(".recharts-cartesian-axis-tick-value")].map((t) => t.textContent);
    expect(ticks.slice(0, 4)).toEqual(["500", "600", "700", "800"]); // the x axis first, then the y axis's round steps from nought
    expect(ticks[4]).toBe("0");
    cleanup();
    const wider = render(<ChartView chart={{ ...cost, x: { ...cost.x, ticks: [800, 400, 600] } }} width={480} />).container;
    const out = [...wider.querySelectorAll(".recharts-cartesian-axis-tick-value")].map((t) => t.textContent);
    expect(out.slice(0, 3)).toEqual(["400", "600", "800"]); // in order, the axis widened to a tick beyond the points
  });
});

describe("printing a year", () => {
  it("prints a year without a thousands separator, in a field and in a table's column", () => {
    const props: Record<string, SchemaProp> = {
      base_year: { title: "Base year", type: "integer", group: "Design period", unit: "", year: true },
      census: { title: "Census figures", type: "array", group: "Census", unit: "", items: { properties: {
        year: { title: "Year", type: "integer", unit: "", year: true }, population: { title: "Population", type: "integer", unit: "persons" } } } },
    };
    const groups = Object.fromEntries(inputGroups(props, { base_year: 2028, census: [{ year: 2011, population: 92180 }] }));
    expect(groups["Design period"][0].value).toBe("2028");
    expect(groups["Census"][0].value).toBe("1. year 2011, population 92,180 persons");
  });
});
