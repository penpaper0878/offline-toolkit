import { fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FileFormat, SchemaProp, Sheet } from "../api/types";
import { inputGroups } from "../lib/print";
import { useAuth } from "../stores/auth";
import { CalcSheet, RESULT_ROWS } from "./CalcSheet";
import { FileImportDialog, importFile, MOST_TEXT, readText } from "./FileImport";
import { PAGE_ROWS, PropertyGrid, validateAll, validateField, type Values } from "./PropertyGrid";

// A network's tables as the server's schema gives them (engine 1.1.0, WAT-040): text IDs to a pattern, a pipe's label blank for its
// row's number, and the map kept for the EPANET file, not printed.
const ID = "^[!#-:<-Z\\\\-~][!#-:<-~]{0,30}$";
const INVALID = "An ID: up to 31 letters, digits or signs, with no space, double quote or semicolon, and not starting with \"[\".";
const NODE: SchemaProp = { title: "Node", type: "string", pattern: ID, invalid: INVALID, group: "Network" };
const PROPS: Record<string, SchemaProp> = {
  junctions: { title: "Junctions", type: "array", group: "Network", minItems: 1, maxItems: 3000, items: { properties: {
    node: NODE, ground_m: { title: "Ground", type: "number", unit: "m" },
  } } },
  pipes: { title: "Pipes", type: "array", group: "Network", minItems: 1, maxItems: 4000, items: { properties: {
    pipe_id: { title: "Pipe", anyOf: [{ type: "string", pattern: ID }, { type: "null" }], invalid: INVALID, row_label: true, blank: "row number" },
    from_node: { ...NODE, title: "From" }, to_node: { ...NODE, title: "To" }, length_m: { title: "Length", type: "number", unit: "m" },
  } } },
  coordinates: { title: "Coordinates", type: "array", group: "Map", report: false, items: { properties: {
    node: NODE, x: { title: "X", type: "number" }, y: { title: "Y", type: "number" },
  } } },
};
const junctions = (n: number) => Array.from({ length: n }, (_, i) => ({ node: `J-${i + 1}`, ground_m: 570 + i / 10 }));

function Grid({ start }: { start: Values }) {
  const [values, setValues] = useState(start);
  return <PropertyGrid properties={PROPS} values={values} errors={validateAll(PROPS, values)} onChange={(k, v) => setValues((o) => ({ ...o, [k]: v }))} />;
}

describe("a network's tables in the property grid", () => {
  it("checks an ID against its pattern, a blank label being the row's number", () => {
    expect(validateField(NODE, "J-1")).toBeNull();
    expect(validateField(NODE, "[J1")).toBe(INVALID);
    expect(validateField(NODE, "J 1")).toBe(INVALID);
    expect(validateField(NODE, "x".repeat(32))).toBe(INVALID);
    expect(validateField(NODE, "")).toBe("Enter a value.");
    expect(validateField(PROPS.pipes.items!.properties!.pipe_id, null)).toBeNull();
    const errors = validateAll(PROPS, { junctions: junctions(2), pipes: [{ pipe_id: "P;1", from_node: "R", to_node: "J-1", length_m: 10 }], coordinates: [] });
    expect(errors).toEqual({ pipes: `Row 1, pipe: ${INVALID}` });
  });

  it("edits IDs as text, shows a blank label as the row's number and marks an ID that does not fit", () => {
    render(<Grid start={{ junctions: junctions(2), pipes: [{ pipe_id: null, from_node: "R1", to_node: "J-1", length_m: 300 }], coordinates: [] }} />);
    const label = screen.getByLabelText("Pipe, row 1");
    expect(label).toHaveValue("");
    expect(label).toHaveAttribute("placeholder", "1");
    const to = screen.getByLabelText("To, row 1");
    fireEvent.change(to, { target: { value: "J 2" } });
    expect(to).toHaveValue("J 2");
    expect(to).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent(`Row 1, to: ${INVALID}`);
    fireEvent.change(to, { target: { value: "J-2" } });
    expect(to).not.toHaveAttribute("aria-invalid");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("shows a node numbered under engine 1.0.0 as its digits", () => {
    render(<Grid start={{ junctions: [{ node: 11, ground_m: 580 }], pipes: [], coordinates: [] }} />);
    expect(screen.getByLabelText("Node, row 1")).toHaveValue("11");
  });

  it("pages a long table, adds a row on the last page with its label blank, and goes to a row that breaks a limit", () => {
    const pipes = Array.from({ length: 120 }, (_, i) => ({ pipe_id: `P${i + 1}`, from_node: "R1", to_node: `J-${i + 1}`, length_m: 100 }));
    pipes[104].to_node = "J;105";
    render(<Grid start={{ junctions: junctions(3), pipes, coordinates: [] }} />);
    const table = screen.getByRole("table", { name: "Pipes" });
    expect(within(table).getAllByRole("row")).toHaveLength(PAGE_ROWS + 1);
    const pages = screen.getByRole("navigation", { name: "Pages of Pipes" });
    expect(pages).toHaveTextContent("Rows 1 to 50 of 120");
    expect(screen.queryByRole("navigation", { name: "Pages of Junctions" })).toBeNull(); // a table that fits one page has none
    fireEvent.click(within(pages).getByRole("button", { name: "Next page" }));
    expect(pages).toHaveTextContent("Rows 51 to 100 of 120");
    expect(screen.getByLabelText("Pipe, row 51")).toHaveValue("P51");

    fireEvent.click(screen.getByRole("button", { name: "Show row 105" }));
    expect(pages).toHaveTextContent("Rows 101 to 120 of 120");
    expect(screen.getByLabelText("To, row 105")).toHaveAttribute("aria-invalid", "true");
    expect(screen.queryByRole("button", { name: "Show row 105" })).toBeNull();

    fireEvent.click(within(pages).getByRole("button", { name: "First page" }));
    const page = within(pages).getByLabelText("Page of Pipes");
    fireEvent.change(page, { target: { value: "2" } });
    fireEvent.keyDown(page, { key: "Enter" });
    expect(pages).toHaveTextContent("Rows 51 to 100 of 120");

    fireEvent.click(screen.getAllByRole("button", { name: "Add row" })[1]);
    expect(pages).toHaveTextContent("Rows 101 to 121 of 121");
    expect(screen.getByLabelText("Pipe, row 121")).toHaveValue("");  // copied from the row above, but for its label
    expect(screen.getByLabelText("To, row 121")).toHaveValue("J-120");
  });
});

describe("a table of results", () => {
  const sheet = (n: number): Sheet => ({ flags: [], sections: [{ title: "Solution", items: [{
    kind: "table", ref: "Gradient method", title: "The pipes at the peak",
    columns: [{ title: "Pipe", unit: "", dp: 0 }, { title: "Flow", unit: "L/s", dp: 2 }],
    rows: Array.from({ length: n }, (_, i) => [`P-${i + 1}`, i / 4]),
  }] }] });

  it("pages on screen and shows every row in print", () => {
    const { unmount } = render(<CalcSheet sheet={sheet(250)} />);
    const table = screen.getByRole("table", { name: "The pipes at the peak" });
    expect(within(table).getAllByRole("row")).toHaveLength(RESULT_ROWS + 1);
    expect(screen.getByRole("navigation", { name: "Pages of The pipes at the peak" })).toHaveTextContent("Rows 1 to 100 of 250");
    fireEvent.click(screen.getByRole("button", { name: "Last page" }));
    expect(within(table).getByText("P-250")).toBeInTheDocument();
    unmount();
    render(<CalcSheet sheet={sheet(250)} all />);
    expect(within(screen.getByRole("table", { name: "The pipes at the peak" })).getAllByRole("row")).toHaveLength(251);
    expect(screen.queryByRole("navigation")).toBeNull();
  });
});

describe("printing a network's inputs", () => {
  it("leaves out the map, prints a blank label as the row's number and a numbered node as its digits", () => {
    const groups = Object.fromEntries(inputGroups(PROPS, {
      junctions: [{ node: 1002, ground_m: 570 }],
      pipes: [{ pipe_id: null, from_node: 1001, to_node: "J&2", length_m: 1500 }, { pipe_id: "P-9", from_node: "J&2", to_node: 1002, length_m: 20.5 }],
      coordinates: [{ node: "1001", x: 0, y: 0 }],
    }));
    expect(Object.keys(groups)).toEqual(["Network"]);
    expect(groups.Network.map((r) => r.value)).toEqual([
      "1. node 1002, ground 570 m",
      "1. pipe 1, from 1001, to J&2, length 1,500 m\n2. pipe P-9, from J&2, to 1002, length 20.50 m",
    ]);
  });
});

const EPANET: FileFormat = { format: "epanet", title: "EPANET network (INP)", extensions: [".inp"], suffix: "" };

describe("reading an EPANET file", () => {
  beforeEach(() => useAuth.setState({ accessToken: "a" }));
  afterEach(() => { vi.unstubAllGlobals(); useAuth.setState({ accessToken: null }); });

  it("decodes UTF-8, and Windows-1252 where the bytes are not UTF-8", async () => {
    expect(await readText(new Blob([new TextEncoder().encode("[TITLE]\nZone 1 \u2013 \u00b0C\n")]))).toBe("[TITLE]\nZone 1 \u2013 \u00b0C\n");
    expect(await readText(new Blob([new Uint8Array([0x5b, 0x54, 0x5d, 0x0a, 0x96, 0x20, 0xb0, 0x43])]))).toBe("[T]\n\u2013 \u00b0C");
  });

  it("sends the file's name and text, and returns what was read or why it was not", async () => {
    const read = { values: { junctions: [{ node: "J1" }] }, summary: ["net.inp: Zone 1"], notes: ["Left out: pipe P7, closed."] };
    const fetch = vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(read), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ error: { code: "validation_error", message: "The file has pump PU1: ...", details: [
        { field: "file", message: "The file has pump PU1: ..." }, { field: "file", message: "The file has check valves in pipe P1: ..." }] } }), { status: 422 }));
    vi.stubGlobal("fetch", fetch);
    const file = new File(["[JUNCTIONS]\n J1 10 1\n"], "zone/net.inp");
    expect(await importFile("distribution_network", EPANET, file)).toEqual({ format: EPANET, name: "zone/net.inp", read });
    const [url, init] = fetch.mock.calls[0];
    expect(url).toBe("/api/v1/structural/distribution_network/import/epanet");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ name: "zone/net.inp", text: "[JUNCTIONS]\n J1 10 1\n" });
    expect(await importFile("distribution_network", EPANET, file)).toEqual({ format: EPANET, name: "zone/net.inp",
      refused: ["The file has pump PU1: ...", "The file has check valves in pipe P1: ..."] });
    const big = new File(["x"], "big.inp");
    Object.defineProperty(big, "size", { value: MOST_TEXT + 1 });
    expect(await importFile("distribution_network", EPANET, big)).toEqual({ format: EPANET, name: "big.inp",
      refused: ["big.inp is larger than 20 MB: more than any network the design takes."] });
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it("shows what was read and the notes, or why the file was not read", () => {
    const onClose = vi.fn();
    const { unmount } = render(<FileImportDialog onClose={onClose} outcome={{ format: EPANET, name: "net.inp",
      read: { values: {}, summary: ["net.inp: Zone 1", "9 junctions, 2 reservoirs and 14 pipes"], notes: ["Left out: pipes P-5 and P-7, closed."] } }} />);
    expect(screen.getByRole("dialog", { name: "EPANET network (INP) read" })).toBeInTheDocument();
    expect(within(screen.getByRole("list", { name: "What was read" })).getAllByRole("listitem").map((li) => li.textContent))
      .toEqual(["net.inp: Zone 1", "9 junctions, 2 reservoirs and 14 pipes"]);
    expect(screen.getByRole("list", { name: "Notes on the file" })).toHaveTextContent("Left out: pipes P-5 and P-7, closed.");
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onClose).toHaveBeenCalled();
    unmount();
    render(<FileImportDialog onClose={onClose} outcome={{ format: EPANET, name: "net.inp", refused: ["The file has pump PU1: ..."] }} />);
    expect(screen.getByRole("dialog", { name: "net.inp was not read" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("The file has pump PU1: ...");
  });
});
