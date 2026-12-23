import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";
import { useInvalidatingMutation } from "./hooks";

function setup() {
  const qc = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity, retry: false } } });
  for (const key of [["estimate", "e1"], ["estimate", "e1", "history"], ["estimate", "e2"], ["estimates"], ["project", "p1"]]) qc.setQueryData(key, { key });
  const wrapper = ({ children }: { children: ReactNode }) => <QueryClientProvider client={qc}>{children}</QueryClientProvider>;
  const stale = (key: unknown[]) => qc.getQueryState(key)?.isInvalidated;
  return { qc, wrapper, stale };
}

describe("a mutation marks the cached records stale", () => {
  it("every one after a change", async () => {
    const { wrapper, stale } = setup();
    const { result } = renderHook(() => useInvalidatingMutation(async () => "saved"), { wrapper });
    await act(() => result.current.mutateAsync(undefined));
    expect([stale(["estimate", "e1"]), stale(["estimate", "e2"]), stale(["estimates"]), stale(["project", "p1"])]).toEqual([true, true, true, true]);
  });

  it("all but the record a delete removed, which is not fetched again only to be answered not found", async () => {
    const { wrapper, stale } = setup();
    const { result } = renderHook(() => useInvalidatingMutation(async (id: string) => id, (id) => ["estimate", id]), { wrapper });
    await act(() => result.current.mutateAsync("e1"));
    expect([stale(["estimate", "e1"]), stale(["estimate", "e1", "history"])]).toEqual([false, false]);
    expect([stale(["estimate", "e2"]), stale(["estimates"]), stale(["project", "p1"])]).toEqual([true, true, true]);
  });
});
