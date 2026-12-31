import type { SchemaProp } from "../api/types";
import { isVisible, type Values } from "../components/PropertyGrid";
import { fmt } from "./format";

export interface InputRow { key: string; title: string; value: string; unit: string }

/** A value as entered; a year (a field marked `year`) without a thousands separator. */
const plain = (v: unknown, year = false): string => (v === null || v === undefined || v === "" ? "-"
  : typeof v === "number" ? (year ? String(Math.round(v)) : fmt(v, Number.isInteger(v) ? 0 : 2)) : String(v));
/** Whether a column holds text (a node's ID), blank or not. */
const isText = (c: SchemaProp) => c.type === "string" || !!c.anyOf?.some((o) => o.type === "string");
/** A cell of a table as entered: a choice by its label, a blank by what it means (its own placeholder; a row's label, the row's
 * number), a number with its unit; a number in a column of text (a node numbered under engine 1.0.0) as its digits. */
const cellText = (c: SchemaProp, v: unknown, row: number): string => {
  if (v === null || v === undefined || v === "") return c.row_label ? String(row) : (c.blank ?? "-");
  if (isText(c) && typeof v === "number") return String(v);
  const label = c.labels?.[String(v)] ?? c.anyOf?.find((o) => o.type !== "null")?.labels?.[String(v)];
  return label ?? `${plain(v, !!c.year)}${c.unit ? ` ${c.unit}` : ""}`;
};

/**
 * The inputs for print, grouped as the property grid groups them, in its order. Hidden fields, and fields kept for another use (a
 * network's map, for its EPANET file), are left out. A blank optional field says what blank means; a table gives one line per row,
 * each value with its column's title and unit (as the PDF report does).
 */
export function inputGroups(props: Record<string, SchemaProp>, values: Values): [string, InputRow[]][] {
  const groups = new Map<string, InputRow[]>();
  for (const [key, p] of Object.entries(props)) {
    if (!isVisible(p, values) || p.report === false) continue;
    const v = p.quiet_default ? (values[key] ?? p.default) : values[key];
    if (p.quiet_default && (v ?? null) === (p.default ?? null)) continue;  // a field every element shares, printed only away from its default
    const core = p.anyOf?.find((o) => o.type !== "null") ?? p;
    let value: string;
    if (Array.isArray(v)) {
      const cols = Object.entries(core.items?.properties ?? {});
      value = v.map((row: Record<string, unknown>, i) => `${i + 1}. ` + cols.map(([k, c]) => `${(c.title ?? k).toLowerCase()} ${cellText(c, row?.[k], i + 1)}`).join(", ")).join("\n") || "none";
    } else if (typeof v === "boolean") {
      value = v ? "Yes" : "No";
    } else if (v === null || v === undefined || v === "") {
      const means = p.description ?? core.description ?? (p.blank ? `blank: ${p.blank}` : "");
      value = means ? `- (${means})` : "-";
    } else {
      value = p.labels?.[String(v)] ?? core.labels?.[String(v)] ?? plain(v, !!(p.year ?? core.year));
    }
    const group = p.group ?? "Input";
    if (!groups.has(group)) groups.set(group, []);
    groups.get(group)!.push({ key, title: p.title ?? key, value, unit: Array.isArray(v) ? "" : (p.unit ?? "") });
  }
  return [...groups.entries()];
}

export interface PrintMeta {
  organisation: string;
  project: string;
  job: string;
  client: string;
  calculation: string;
  revision: string;
  designed: string;
  checked: string;
  date: string;
  /** Not a saved revision: the inputs on screen differ from any revision of record. */
  trial: boolean;
  printedBy: string;
  printedAt: string;
  /** The organisation's logo as a data URL, for the title block's left panel (PLAT-017). */
  logo?: string;
  /** The organisation's address and contact line (`addressLine`), under the title block. */
  letterhead?: string;
}

/**
 * The letterhead's address and contact as one line, as the reports print it at the foot of each page: the address's lines joined
 * with commas, then the contact details. Empty when neither is set.
 */
export function addressLine(address: string, contact: string): string {
  const joined = address.split(/\r?\n/).map((l) => l.trim()).filter(Boolean).join(", ");
  return [joined, contact.trim()].filter(Boolean).join("  |  ");
}
