import type { Deviation, EstimateItem, EstimateItemResult } from "../api/types";

/** The caption under an item's description: where its rate comes from, as the server reports it (EST-010 for an analysis). */
export function sourceCaption(it: EstimateItem, r?: EstimateItemResult): string {
  const s = it.rate_source;
  if (s.kind === "sor") return [s.book_title, s.item_code].filter(Boolean).join(", item ");
  if (s.kind === "analysis") {
    if (r?.analysis_now) return `Rate analysis ${r.analysis_now.title}`;
    return r ? "From a rate analysis no longer held: the rate is kept" : "Rate from a rate analysis";
  }
  return s.item_code ? `Item ${s.item_code}, rate entered` : "";
}

/** The items with each rate whose analysis has changed since replaced by the analysis's rate now, as the server offers it; the
 *  items taken, and the rest as they are. The rate stays from the analysis, so the server checks it again on the preview. */
export function takeNewRates(items: EstimateItem[], results: ReadonlyMap<string, EstimateItemResult>): { items: EstimateItem[]; taken: number } {
  let taken = 0;
  const next = items.map((it) => {
    const r = results.get(it.id);
    if (it.rate_source.kind !== "analysis" || !r?.rate_stale || !r.analysis_now?.same_unit) return it;
    taken += 1;
    return { ...it, rate: r.analysis_now.rate };
  });
  return { items: next, taken };
}

/** The reasons to keep (EST-012): each one given for a deviation the revision still shows, as typed; one left blank, or for an
 *  item that no longer deviates, is not counted. The changes still without a reason, by how many. */
export function reasonsMissing(lines: Deviation[], reasons: Readonly<Record<string, string>> | undefined): number {
  return lines.filter((ln) => !(reasons?.[ln.item_id] ?? "").trim()).length;
}

/** The document's reasons with one item's set; a reason cleared is taken out. */
export function withReason(reasons: Readonly<Record<string, string>> | undefined, id: string, text: string): Record<string, string> {
  const next = { ...(reasons ?? {}) };
  if (text.trim()) next[id] = text; else delete next[id];
  return next;
}
