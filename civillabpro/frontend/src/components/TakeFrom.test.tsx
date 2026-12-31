import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Design, ImportFrom, Me, SchemaProp } from "../api/types";
import { inputGroups } from "../lib/print";
import { useAuth } from "../stores/auth";
import { PropertyGrid, tableColumns } from "./PropertyGrid";
import { takeFields, takenFrom, TakeFromDialog, takeRows } from "./TakeFrom";

const FROM: ImportFrom = { element_type: "population_forecast", title: "Population forecast", columns: { year: "years", population: "adopted" }, note: "population_source" };
const STAGES: SchemaProp = {
  title: "Populations", type: "array", minItems: 1, maxItems: 6, import_from: FROM,
  items: { properties: {
    year: { title: "Year", type: "integer", year: true, default: 2058 },
    population: { title: "Resident", type: "integer", unit: "persons", default: 10000 },
    floating: { title: "Floating", type: "integer", unit: "persons", default: 0 },
  } },
};
const INSTITUTIONS: SchemaProp = {
  title: "Institutions", type: "array", maxItems: 20,
  items: { properties: {
    kind: { title: "Institution", type: "string", enum: ["hospital_large", "cinema"], labels: { hospital_large: "Hospitals with more than 100 beds (450 l per bed)", cinema: "Cinemas (15 l per seat)" } },
    number: { title: "Number", type: "integer", unit: "units" },
    rate: { title: "Rate", anyOf: [{ type: "number" }, { type: "null" }], blank: "Table 2.3", unit: "l/d" },
  } },
};
const DATA = { years: [2028, 2043, 2058], adopted: [121090.6, 151817.2, 187925.5] };

describe("a table taken from another design saved in the project (D94)", () => {
  it("zips the design's lists into rows, rounds whole numbers and keeps the other columns", () => {
    const rows = takeRows(FROM, tableColumns(STAGES)!, DATA, [{ year: 2030, population: 1, floating: 3000 }], 6);
    expect(rows).toEqual([
      { year: 2028, population: 121091, floating: 3000 },
      { year: 2043, population: 151817, floating: 0 },
      { year: 2058, population: 187926, floating: 0 },
    ]);
    expect(takeRows(FROM, tableColumns(STAGES)!, DATA, [], 2)).toHaveLength(2);
    expect(takeRows(FROM, tableColumns(STAGES)!, {}, [])).toBe("That population forecast has no figures to take: open it and correct it first.");
    expect(takenFrom(FROM, { name: "Sahyadri Nagar", revision: 2 })).toBe("Population forecast Sahyadri Nagar R2");
  });

  it("offers the button only where the grid can take, and a choice column as a list", () => {
    const onImport = vi.fn();
    const onChange = vi.fn();
    const props = { stages: STAGES, institutions: INSTITUTIONS };
    const values = { stages: [{ year: 2058, population: 187926, floating: 4000 }], institutions: [{ kind: "cinema", number: 900, rate: null }] };
    const { rerender } = render(<PropertyGrid properties={props} values={values} errors={{}} onChange={onChange} onImport={onImport} />);
    fireEvent.click(screen.getByRole("button", { name: "Take from a population forecast" }));
    expect(onImport).toHaveBeenCalledWith("stages", FROM);
    expect(screen.getAllByRole("button", { name: /Take from/ })).toHaveLength(1);

    const kind = screen.getByRole("combobox", { name: "Institution, row 1" });
    expect(kind).toHaveValue("cinema");
    fireEvent.change(kind, { target: { value: "hospital_large" } });
    expect(onChange).toHaveBeenCalledWith("institutions", [{ kind: "hospital_large", number: 900, rate: null }]);
    expect(screen.getByRole("textbox", { name: "Rate, row 1" })).toHaveAttribute("placeholder", "Table 2.3");

    rerender(<PropertyGrid properties={props} values={values} errors={{}} onChange={onChange} />);
    expect(screen.queryByRole("button", { name: /Take from/ })).toBeNull();
  });

  it("prints a choice by its label and a blank cell by what it means", () => {
    const groups = inputGroups({ institutions: { ...INSTITUTIONS, group: "Other demands" } }, { institutions: [{ kind: "cinema", number: 900, rate: null }] });
    expect(groups[0][1][0].value).toBe("1. institution Cinemas (15 l per seat), number 900 units, rate Table 2.3");
  });
});

const MAIN: ImportFrom = { element_type: "transmission_main", title: "Transmission main",
  fields: { bore_mm: "bore_mm", c_value: "c", roughness_mm: "roughness_mm", formula: "formula", working: "pumps" } };
const LEVELS: ImportFrom[] = [
  { element_type: "service_reservoir", title: "Service reservoir", fields: { low_level_m: "lwl", high_level_m: "fsl" } },
  { element_type: "intake_well", title: "Intake well", fields: { low_level_m: "lwl", high_level_m: "hfl" } },
];
const FORM: Record<string, SchemaProp> = {
  main_source: { title: "Source of the main", type: "string", group: "Rising main", import_from: MAIN },
  bore_mm: { title: "Bore of the main", type: "number", unit: "mm", group: "Rising main" },
  c_value: { title: "Hazen-Williams C", anyOf: [{ type: "number" }, { type: "null" }], group: "Rising main" },
  roughness_mm: { title: "Roughness k", anyOf: [{ type: "number" }, { type: "null" }], group: "Rising main" },
  formula: { title: "Friction loss by", type: "string", enum: ["hazen_williams", "darcy_weisbach"], group: "Rising main" },
  working: { title: "Working pumps", type: "integer", group: "Rising main" },
  levels_source: { title: "Source of the levels", type: "string", group: "Suction", import_from: LEVELS },
  low_level_m: { title: "Lowest water level", type: "number", unit: "m", group: "Suction" },
};

describe("a form's figures taken from another design saved in the project (D97)", () => {
  it("takes each field from the figure of its name, a blank as nothing, a whole number rounded", () => {
    expect(takeFields(MAIN, FORM, { bore_mm: 600, c: 140, roughness_mm: null, formula: "hazen_williams", pumps: 2.0000001 }))
      .toEqual({ bore_mm: 600, c_value: 140, roughness_mm: null, formula: "hazen_williams", working: 2 });
    expect(takeFields(MAIN, FORM, { c: 140 })).toBe('That transmission main has no figure for "Bore of the main": open it and save it again.');
  });

  it("takes only from a design of the kind the hint names, and says why not of another", () => {
    const plan: ImportFrom = {
      element_type: "service_reservoir", title: "Service reservoir", fields: { compartments: "compartments", length_m: "length" },
      only: { shape: ["rectangular"], kind: ["gsr", "sump"] },
      only_why: "it is circular or elevated, and only a rectangular tank resting on the ground is designed here",
    };
    const tank: Record<string, SchemaProp> = {
      compartments: { title: "Compartments", type: "integer" }, length_m: { title: "Length of a compartment", type: "number", unit: "m" },
    };
    expect(takeFields(plan, tank, { shape: "rectangular", kind: "sump", compartments: 1, length: 8 })).toEqual({ compartments: 1, length_m: 8 });
    const refused = "That service reservoir cannot be taken: it is circular or elevated, and only a rectangular tank resting on the ground is designed here.";
    expect(takeFields(plan, tank, { shape: "circular", kind: "gsr", compartments: 1, length: null })).toBe(refused);
    expect(takeFields(plan, tank, { shape: "rectangular", kind: "esr", compartments: 1, length: 8 })).toBe(refused);
    // a revision saved before the data gave its shape is not taken unchecked, nor called circular: it is to be saved again
    expect(takeFields(plan, tank, { kind: "gsr", compartments: 1, length: 8 }))
      .toBe("That service reservoir does not give its shape: open it and save it again.");
    expect(takeFields({ ...plan, only_why: undefined }, tank, { shape: "circular", kind: "gsr" }))
      .toBe("That service reservoir cannot be taken: it is not of a kind designed here.");
  });

  it("offers a button under the text field for each kind of design it can take from", () => {
    const onImport = vi.fn();
    render(<PropertyGrid properties={FORM} values={{ main_source: "", levels_source: "", formula: "hazen_williams" }} errors={{}} onChange={vi.fn()} onImport={onImport} />);
    fireEvent.click(screen.getByRole("button", { name: "Take from a transmission main" }));
    expect(onImport).toHaveBeenLastCalledWith("main_source", MAIN);
    fireEvent.click(screen.getByRole("button", { name: "Take from an intake well" }));
    expect(onImport).toHaveBeenLastCalledWith("levels_source", LEVELS[1]);
    expect(screen.getAllByRole("button", { name: /Take from/ }).map((b) => b.textContent))
      .toEqual(["Take from a transmission main", "Take from a service reservoir", "Take from an intake well"]);
  });
});

const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
const summary = (id: string, name: string, status: string, element_type = "population_forecast") =>
  ({ id, project_id: "p1", element_type, name, status, review_status: "draft", revision: 1, updated_at: "2026-12-26T10:00:00Z" });

describe("choosing the forecast to take from", () => {
  beforeEach(() => { useAuth.setState({ accessToken: "a", me: { permissions: ["design:read"] } as unknown as Me }); });
  afterEach(() => { vi.unstubAllGlobals(); useAuth.setState({ accessToken: null, me: null }); });

  function open(onTake: (d: Design) => void, designs: unknown[]) {
    vi.stubGlobal("fetch", vi.fn((url: string) => Promise.resolve(json(url.endsWith("/designs")
      ? designs : { ...summary("f1", "Sahyadri Nagar", "ok"), inputs: {}, result: { data: DATA } }))));
    const onClose = vi.fn();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={client}><TakeFromDialog projectId="p1" from={FROM} exclude="self" onClose={onClose} onTake={onTake} /></QueryClientProvider>);
    return onClose;
  }

  it("lists the project's forecasts, not a stopped one's figures, and reads the one chosen", async () => {
    const onTake = vi.fn();
    const onClose = open(onTake, [summary("f1", "Sahyadri Nagar", "ok"), summary("f2", "Old census", "stopped"), summary("b1", "B1", "ok", "beam"),
      summary("self", "This one", "ok")]);
    const ok = await screen.findByRole("radio", { name: /Sahyadri Nagar, R1/ });
    expect(screen.getByRole("radio", { name: /Old census.*stopped: no figures/ })).toBeDisabled();
    expect(screen.queryByText(/B1/)).toBeNull();
    expect(screen.queryByText(/This one/)).toBeNull();
    fireEvent.click(ok);
    fireEvent.click(screen.getByRole("button", { name: "Take the figures" }));
    await waitFor(() => expect(onTake).toHaveBeenCalled());
    expect(onTake.mock.calls[0][0].result.data).toEqual(DATA);
    expect(onClose).toHaveBeenCalled();
  });

  it("names a design by its article and says the figures replace those entered", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(json([summary("w1", "River intake", "ok", "intake_well")]))));
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={client}><TakeFromDialog projectId="p1" from={LEVELS[1]} onClose={vi.fn()} onTake={vi.fn()} /></QueryClientProvider>);
    expect(await screen.findByRole("radio", { name: /River intake, R1/ })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Take from an intake well" })).toBeInTheDocument();
    expect(screen.getByText(/Its figures replace those entered/)).toBeInTheDocument();
  });

  it("says so when the project has none", async () => {
    open(vi.fn(), [summary("b1", "B1", "ok", "beam")]);
    expect(await screen.findByText("No population forecast is saved in this project yet. Save one, then take its figures here.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Take the figures" })).toBeDisabled();
  });
});
