import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { Me, StandardsSearchHit } from "../api/types";
import { libraryLines } from "../lib/librarySearch";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";
import { CommandPalette } from "./CommandPalette";

const hit = (standard_id: string, standard: string, clause: string, title: string, found_in: StandardsSearchHit["found_in"]): StandardsSearchHit =>
  ({ standard_id, standard, clause, title, snippet: "", found_in });

const IS456 = "s-456";
const HITS = [
  hit(IS456, "IS 456:2000", "26.5.1.1", "Minimum tension reinforcement", "clause"),
  hit(IS456, "IS 456:2000", "26.5.1.1", "Minimum tension reinforcement", "engines"),
  hit(IS456, "IS 456:2000", "26.5.1.1", "Minimum tension reinforcement", "note"),
  hit(IS456, "IS 456:2000", "", "Plain and reinforced concrete", "standard"),
  hit("s-1786", "IS 1786:2008", "Table 1", "", "engines"),
];

describe("library hits in the palette (STD-004)", () => {
  it("lists each standard or clause once, where it was found first, in the library's order", () => {
    expect(libraryLines(HITS)).toEqual([
      { key: `${IS456}|26.5.1.1`, standardId: IS456, clause: "26.5.1.1", title: "IS 456:2000, 26.5.1.1  Minimum tension reinforcement", subtitle: "Clause entry" },
      { key: `${IS456}|`, standardId: IS456, clause: "", title: "IS 456:2000  Plain and reinforced concrete", subtitle: "Register" },
      { key: "s-1786|Table 1", standardId: "s-1786", clause: "Table 1", title: "IS 1786:2008, Table 1", subtitle: "Cited by the engines" },
    ]);
    expect(libraryLines(HITS, 2).map((l) => l.key)).toEqual([`${IS456}|26.5.1.1`, `${IS456}|`]);
  });
});

function Where() {
  const location = useLocation();
  return <output data-testid="where">{location.pathname + location.search}</output>;
}

const ME = (permissions: string[]) => ({ id: "u", full_name: "Asha", role: "engineer", permissions }) as unknown as Me;
const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });

describe("the Ctrl K palette searches the standards library too", () => {
  let fetchMock: ReturnType<typeof vi.fn>;
  beforeAll(() => { Element.prototype.scrollIntoView = vi.fn(); });
  beforeEach(() => {
    fetchMock = vi.fn((url: string) => Promise.resolve(url.startsWith("/api/v1/standards/search")
      ? json({ hits: [...HITS, ...Array.from({ length: 6 }, (_, i) => hit(`s-${i}`, `IS ${800 + i}:2007`, "", "Steel", "standard"))], total: 11 })
      : json([{ kind: "project", id: "p1", title: "SC-01  Ward 12 Community Hall", subtitle: "Rajkot", project_id: "p1" }])));
    vi.stubGlobal("fetch", fetchMock);
    useAuth.setState({ accessToken: "a", session: true, me: ME(["project:read", "standards:read"]) });
  });
  afterEach(() => { vi.unstubAllGlobals(); act(() => useUi.getState().setPaletteOpen(false)); });

  const open = () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter initialEntries={["/"]}><CommandPalette /><Routes><Route path="*" element={<Where />} /></Routes></MemoryRouter>
      </QueryClientProvider>,
    );
    act(() => useUi.getState().setPaletteOpen(true));
  };

  it("lists six lines from the library after the projects and designs, opens a clause, and offers the rest on the library's page", async () => {
    open();
    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "reinforcement" } });
    const clause = await screen.findByRole("option", { name: /IS 456:2000, 26\.5\.1\.1\s+Minimum tension reinforcement/ });
    const options = screen.getAllByRole("option").map((o) => o.textContent ?? "");
    expect(options[0]).toMatch(/^SC-01 {2}Ward 12 Community Hall/);
    expect(options.slice(1, 7).every((o) => /^IS /.test(o))).toBe(true);
    expect(options[7]).toBe("Show all 11 results in the standards library");
    expect(screen.getByText("Standards library")).toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([u]) => u)).toContain("/api/v1/standards/search?q=reinforcement");

    fireEvent.click(clause);
    expect(screen.getByTestId("where")).toHaveTextContent("/standards/s-456/clauses/26.5.1.1");
  });

  it("opens the library's own search for the rest", async () => {
    open();
    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "steel IS" } });
    fireEvent.click(await screen.findByRole("option", { name: "Show all 11 results in the standards library" }));
    expect(screen.getByTestId("where")).toHaveTextContent("/standards?q=steel+IS");
  });

  it("does not ask the library for someone whose role cannot read it", async () => {
    useAuth.setState({ me: ME(["project:read"]) });
    open();
    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "reinforcement" } });
    expect(await screen.findByRole("option", { name: /Ward 12 Community Hall/ })).toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([u]) => u).some((u) => u.startsWith("/api/v1/standards"))).toBe(false);
    expect(screen.queryByText("Standards library")).toBeNull();
  });
});
