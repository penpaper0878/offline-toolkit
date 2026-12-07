import type { DesignResult, KeyResult, SchemaProp } from "../api/types";
import { isVisible, type Values } from "../components/PropertyGrid";
import { fmt } from "./format";

export interface Difference { key: string; title: string; unit: string; then: string; now: string }

/** An input as the property grid would read it: its label, Yes or No, a table's row count, or blank. */
export function showInput(p: SchemaProp, value: unknown): string {
  if (value === null || value === undefined || value === "") return "blank";
  if (Array.isArray(value)) return `${value.length} row${value.length === 1 ? "" : "s"}`;
  if (typeof value === "boolean") return value ? "Yes" : "No";
  const label = p.labels?.[String(value)] ?? p.anyOf?.find((o) => o.labels)?.labels?.[String(value)];
  if (label) return label;
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

const same = (a: unknown, b: unknown) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/**
 * The inputs that differ between a revision and the values on screen, in the schema's order. A field is compared where it shows
 * for either set; a field the schema no longer has is left out, as the property grid leaves it out. A table whose rows changed but
 * not their number reads "3 rows, edited".
 */
export function inputChanges(props: Record<string, SchemaProp>, then: Values, now: Values): Difference[] {
  const out: Difference[] = [];
  for (const [key, p] of Object.entries(props)) {
    if (!isVisible(p, then) && !isVisible(p, now)) continue;
    if (same(then[key], now[key])) continue;
    const a = showInput(p, then[key]);
    let b = showInput(p, now[key]);
    if (a === b) b += ", edited";
    out.push({ key, title: p.title ?? key, unit: p.unit ?? "", then: a, now: b });
  }
  return out;
}

/** A revision's inputs made ready for the editor: the schema's fields only, with today's defaults for fields added since. */
export function loadable(props: Record<string, SchemaProp>, defaults: Values, inputs: Values): Values {
  const out: Values = { ...defaults };
  for (const key of Object.keys(props)) if (key in inputs) out[key] = inputs[key];
  return out;
}

export interface ResultRow { label: string; unit: string; then: string; now: string; changed: boolean }

const showKey = (k: KeyResult | undefined) => (k ? fmt(k.value, k.dp) : "-");
const STATUS: Record<string, string> = { ok: "All checks OK", not_ok: "Checks not met", stopped: "Stopped" };

/** The headline results of a revision beside those on screen: status, checks, the highest utilisation, then each key result by its label. */
export function resultChanges(then: Partial<DesignResult>, now: DesignResult | undefined): ResultRow[] {
  const row = (label: string, unit: string, a: string, b: string): ResultRow => ({ label, unit, then: a, now: b, changed: a !== b });
  const util = (r: Partial<DesignResult> | undefined) => (r?.max_utilisation === null || r?.max_utilisation === undefined ? "-" : r.max_utilisation.toFixed(2));
  const checks = (r: Partial<DesignResult> | undefined) => (r?.checks_total === undefined ? "-" : `${r.checks_passed} of ${r.checks_total}`);
  const rows = [
    row("Result", "", STATUS[then.status ?? ""] ?? "-", now ? STATUS[now.status] : "-"),
    row("Checks OK", "", checks(then), checks(now)),
    row("Highest utilisation", "", util(then), util(now)),
  ];
  const labels = [...(then.key_results ?? []).map((k) => k.label), ...(now?.key_results ?? []).map((k) => k.label)];
  for (const label of [...new Set(labels)]) {
    const a = then.key_results?.find((k) => k.label === label);
    const b = now?.key_results.find((k) => k.label === label);
    rows.push(row(label, (a ?? b)?.unit ?? "", showKey(a), showKey(b)));
  }
  return rows;
}
