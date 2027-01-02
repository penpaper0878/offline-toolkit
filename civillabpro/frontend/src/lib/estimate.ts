import type { DesignLink, DesignQuantities, Deviation, EstimateItem, EstimateItemResult, MemberQuantityKey } from "../api/types";
import { fmt } from "./format";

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

/** What each of a member's quantities is and the unit the design reports it in (as the server's DESIGN_QUANTITIES). A design's own
 *  lines (D104) carry their own. */
export const DESIGN_QUANTITY: Record<MemberQuantityKey, { label: string; unit: string }> = {
  concrete_m3: { label: "Concrete", unit: "m3" },
  formwork_m2: { label: "Formwork", unit: "m2" },
  steel_kg: { label: "Reinforcement steel", unit: "kg" },
  pcc_m3: { label: "Levelling course", unit: "m3" },
  excavation_m3: { label: "Excavation", unit: "m3" },
  backfill_m3: { label: "Backfill", unit: "m3" },
};

/** ", 4 Nos" for a design of several members (STR-028), whose quantities are for all of them; nothing for one. */
export const membersNote = (d: DesignQuantities) => ((d.members ?? 1) > 1 ? `, ${d.members} Nos` : "");

/** A unit as an item shows it: a count, kept as "no", as Nos. */
export const shownUnit = (unit: string) => (unit === "no" ? "Nos" : unit);
/** A description read on after a colon: "Pipes of 200 mm" as "pipes of 200 mm"; a name in capitals ("RCC") kept. */
export const lowerFirst = (text: string) => (/^[A-Z][a-z]/.test(text) ? text[0].toLowerCase() + text.slice(1) : text);

/** A design's quantity with its unit as an item shows them: a count in whole numbers ("19 Nos"), the rest to two places. */
export const quantityText = (qty: number, unit: string) => `${fmt(qty, unit === "Nos" ? 0 : 2)} ${unit}`;

/** The unit of a linked quantity: as the link recorded it, else a member's fixed unit (a link saved before designs had lines). */
export const linkUnit = (link: DesignLink) => shownUnit(link.unit || (DESIGN_QUANTITY as Record<string, { unit: string } | undefined>)[link.key]?.unit || "");

export interface DesignOption { value: string; design: DesignQuantities; key: string; what: string; unit: string; qty: number; label: string }

/** Every quantity the project's designs report, to take into an item: a member's fixed quantities, then each design's own lines. */
export const designOptions = (designs: DesignQuantities[] | undefined): DesignOption[] =>
  (designs ?? []).flatMap((d) => [
    ...(Object.keys(d.quantities) as MemberQuantityKey[]).map((key) => ({ key, what: DESIGN_QUANTITY[key].label, unit: DESIGN_QUANTITY[key].unit, qty: d.quantities[key] as number })),
    ...(d.lines ?? []).map((ln) => ({ key: ln.key, what: ln.label, unit: shownUnit(ln.unit), qty: ln.value })),
  ].map((o) => ({ ...o, value: `${d.design_id}|${o.key}`, design: d,
    label: `${d.name} (${d.title}, R${d.revision}${membersNote(d)}): ${lowerFirst(o.what)} ${quantityText(o.qty, o.unit)}` })));
