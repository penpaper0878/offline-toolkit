import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, renderHook, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { MemoryRouter } from "react-router-dom";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { BillDialog } from "../components/Bills";
import { PropertyGrid } from "../components/PropertyGrid";
import { useUi } from "../stores/ui";
import { CommandPalette } from "./CommandPalette";
import { useOnChange } from "./hooks";

// State that follows a prop, set while rendering or by mounting afresh rather than by an effect (UI-013).

describe("useOnChange", () => {
  it("resets when the key changes, and not on the first render or on a render with the same key", () => {
    const { result, rerender } = renderHook(({ k }) => {
      const [n, setN] = useState(0);
      const [resets, setResets] = useState<string[]>([]);
      useOnChange(k, (key) => { setN(0); setResets((r) => [...r, key]); });
      return { n, bump: () => setN((x) => x + 1), resets };
    }, { initialProps: { k: "a" } });
    act(() => result.current.bump());
    rerender({ k: "a" });
    expect(result.current).toMatchObject({ n: 1, resets: [] });
    rerender({ k: "b" });
    expect(result.current).toMatchObject({ n: 0, resets: ["b"] });
    act(() => result.current.bump());
    rerender({ k: "a" }); // back to an earlier key is a change too
    expect(result.current).toMatchObject({ n: 0, resets: ["b", "a"] });
  });
});

describe("number cell", () => {
  const props = { depth: { title: "Depth", type: "number", unit: "mm" } } as const;

  it("keeps a half-typed number while it has focus and shows the value otherwise", () => {
    const grid = (depth: number | null) => <PropertyGrid properties={props} values={{ depth }} errors={{}} onChange={() => {}} />;
    const { rerender } = render(grid(450));
    const cell = screen.getByLabelText("Depth");
    expect(cell).toHaveValue("450");
    fireEvent.focus(cell);
    fireEvent.change(cell, { target: { value: "5." } });
    rerender(grid(Number.NaN)); // the parent holds the half-typed number as not a number
    expect(cell).toHaveValue("5.");
    fireEvent.change(cell, { target: { value: "5.5" } });
    rerender(grid(5.5));
    fireEvent.blur(cell);
    expect(cell).toHaveValue("5.5");
    rerender(grid(600)); // loaded from a revision while the cell is not being typed in
    expect(cell).toHaveValue("600");
    rerender(grid(null));
    expect(cell).toHaveValue("");
  });
});

const wrap = (ui: React.ReactNode) => (
  <QueryClientProvider client={new QueryClient()}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>
);

describe("dialogs start afresh each time they open", () => {
  it("a bill dialog drops what was typed when it is closed without saving", async () => {
    const initial = { kind: "running" as const, upto: "2026-12-01", premium_pct: 0, deductions: [], notes: "From the last bill" };
    const dialog = (open: boolean) => wrap(<BillDialog open={open} onClose={() => {}} estimateId="e1" bill={null} initial={initial} />);
    const { rerender } = render(dialog(true));
    fireEvent.change(screen.getByLabelText("Notes"), { target: { value: "Typed, then cancelled" } });
    expect(screen.getByLabelText("Notes")).toHaveValue("Typed, then cancelled");
    rerender(dialog(false));
    await waitFor(() => expect(screen.queryByLabelText("Notes")).toBeNull());
    rerender(dialog(true));
    expect(screen.getByLabelText("Notes")).toHaveValue("From the last bill");
  });

  beforeAll(() => { Element.prototype.scrollIntoView = vi.fn(); }); // not in jsdom; the palette keeps its selection in view

  it("the Ctrl K palette opens on an empty box", async () => {
    render(wrap(<CommandPalette />));
    act(() => useUi.getState().setPaletteOpen(true));
    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "z" } });
    expect(screen.getByLabelText("Search")).toHaveValue("z");
    expect(screen.getByText(/Nothing matches/)).toBeInTheDocument();
    act(() => useUi.getState().setPaletteOpen(false));
    await waitFor(() => expect(screen.queryByLabelText("Search")).toBeNull());
    act(() => useUi.getState().setPaletteOpen(true));
    expect(screen.getByLabelText("Search")).toHaveValue("");
    expect(screen.getByRole("option", { name: "Go to Dashboard" })).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(screen.getByLabelText("Search"), { key: "ArrowDown" });
    expect(screen.getByRole("option", { name: "Go to Projects" })).toHaveAttribute("aria-selected", "true");
  });
});
