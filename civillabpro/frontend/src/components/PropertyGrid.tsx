import AddOutlined from "@mui/icons-material/AddOutlined";
import CallReceivedOutlined from "@mui/icons-material/CallReceivedOutlined";
import CloseOutlined from "@mui/icons-material/CloseOutlined";
import Button from "@mui/material/Button";
import IconButton from "@mui/material/IconButton";
import Switch from "@mui/material/Switch";
import Tooltip from "@mui/material/Tooltip";
import { useLayoutEffect, useRef, useState } from "react";
import type { ImportFrom, SchemaProp } from "../api/types";
import { withArticle } from "../lib/format";
import { Unit } from "./Fx";
import { Pager, usePaging } from "./Pager";

export type Values = Record<string, unknown>;
type Row = Record<string, unknown>;

/** The non-null branch of an optional field, or the field itself. */
function core(p: SchemaProp): SchemaProp {
  return p.anyOf?.find((o) => o.type !== "null") ?? p;
}
export const isOptional = (p: SchemaProp) => !!p.anyOf?.some((o) => o.type === "null");
// A row shows when every condition holds; a condition is one value or a list of allowed values.
export const isVisible = (p: SchemaProp, values: Values) =>
  !p.show_if || Object.entries(p.show_if).every(([k, v]) => (Array.isArray(v) ? v.includes(values[k]) : values[k] === v));

/** The columns of a table field (a list of records), or null for any other field. */
export function tableColumns(p: SchemaProp): [string, SchemaProp][] | null {
  const c = core(p);
  return c.type === "array" && c.items?.properties ? Object.entries(c.items.properties) : null;
}

/** Rows a table shows at a time (WAT-040): a network's thousands of pipes are paged. */
export const PAGE_ROWS = 50;

const patterns = new Map<string, RegExp>();
/** A text field's pattern, compiled once for the thousands of cells of a network that share it. */
function pattern(source: string): RegExp {
  let re = patterns.get(source);
  if (!re) { re = new RegExp(source); patterns.set(source, re); }
  return re;
}

/** The first row of a table that breaks a limit, and how: its index from nought, or null for a limit of the table itself. */
export function tableError(p: SchemaProp, value: unknown): { row: number | null; message: string } | null {
  const c = core(p);
  const cols = tableColumns(p) ?? [];
  const rows = Array.isArray(value) ? (value as Row[]) : [];
  if (c.minItems !== undefined && rows.length < c.minItems) return { row: null, message: `At least ${c.minItems} rows.` };
  if (c.maxItems !== undefined && rows.length > c.maxItems) return { row: null, message: `At most ${c.maxItems.toLocaleString("en-IN")} rows.` };
  for (const [i, row] of rows.entries()) {
    for (const [k, col] of cols) {
      const e = validateField(col, row?.[k]);
      if (e) return { row: i, message: `Row ${(i + 1).toLocaleString("en-IN")}, ${(col.title ?? k).toLowerCase()}: ${e}` };
    }
  }
  return null;
}

/** Client-side check against the limits the schema declares; the server remains the authority. */
export function validateField(p: SchemaProp, value: unknown): string | null {
  const c = core(p);
  if (tableColumns(p)) return tableError(p, value)?.message ?? null;
  if (value === null || value === undefined || value === "") return isOptional(p) ? null : "Enter a value.";
  if (c.type === "number" || c.type === "integer") {
    if (typeof value !== "number" || !Number.isFinite(value)) return "Enter a number.";
    if (c.type === "integer" && !Number.isInteger(value)) return "Enter a whole number.";
    if (c.minimum !== undefined && value < c.minimum) return `Not less than ${c.minimum}.`;
    if (c.exclusiveMinimum !== undefined && value <= c.exclusiveMinimum) return `Greater than ${c.exclusiveMinimum}.`;
    if (c.maximum !== undefined && value > c.maximum) return `Not more than ${c.maximum}.`;
  }
  if (c.type === "string" && typeof value === "string") {
    if (c.minLength !== undefined && value.length < c.minLength) return "Enter a value.";
    if (c.maxLength !== undefined && value.length > c.maxLength) return `At most ${c.maxLength} characters.`;
    if (c.pattern && !pattern(c.pattern).test(value)) return p.invalid ?? c.invalid ?? "Not a valid entry.";
  }
  return null;
}

export function validateAll(props: Record<string, SchemaProp>, values: Values): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const [key, p] of Object.entries(props)) {
    if (!isVisible(p, values)) continue;
    const e = validateField(p, values[key]);
    if (e) errors[key] = e;
  }
  return errors;
}

const cell = "h-7 w-full px-1.5 bg-transparent border-0 outline-none text-[12.5px] text-[var(--clp-ink)] num focus:bg-[color-mix(in_srgb,var(--clp-accent)_9%,transparent)]";

function NumberCell({ id, value, onChange, placeholder, disabled, label }: { id: string; value: number | null; onChange: (v: number | null) => void; placeholder?: string; disabled?: boolean; label?: string }) {
  // While the cell has focus it shows the text as typed, so a half-typed number ("12.", "-") stays on screen; the parsed
  // value goes up on every valid keystroke. Otherwise it shows the value.
  const [draft, setText] = useState<string | null>(null);
  const text = draft ?? (value === null ? "" : String(value));
  return (
    <input
      id={id}
      aria-label={label}
      inputMode="decimal"
      disabled={disabled}
      value={text}
      placeholder={placeholder}
      onFocus={() => setText(text)}
      onBlur={() => setText(null)}
      onChange={(e) => {
        const t = e.target.value.replace(",", ".");
        setText(t);
        if (t.trim() === "") onChange(null);
        else if (/^-?\d*\.?\d+$/.test(t.trim())) onChange(Number(t));
        else onChange(Number.NaN);
      }}
      className={`${cell} text-right`}
    />
  );
}

/** A cell of text (an ID): blank is null where the column may be left blank, its placeholder what blank means (the row's number for
 * a row's label). A number saved before the column took text (a node of a network under engine 1.0.0) shows as its digits. */
function TextCell({ id, value, onChange, placeholder, disabled, label, error }: { id: string; value: unknown; onChange: (v: string | null) => void; placeholder?: string; disabled?: boolean; label: string; error: string | null }) {
  return (
    <input id={id} aria-label={label} value={value === null || value === undefined ? "" : String(value)} placeholder={placeholder} disabled={disabled}
      spellCheck={false} autoComplete="off" aria-invalid={error ? true : undefined} title={error ?? undefined}
      onChange={(e) => onChange(e.target.value === "" ? null : e.target.value)}
      className={`${cell} text-left ${error ? "bg-[color-mix(in_srgb,var(--clp-bad)_12%,transparent)]" : ""}`} />
  );
}

/** The text of a choice: its label, or the value itself. */
const choice = (p: SchemaProp, o: unknown) => p.labels?.[String(o)] ?? core(p).labels?.[String(o)] ?? String(o);
/** Where a field can be filled from (D94, D97): none, one or more kinds of design. */
const importsFrom = (p: SchemaProp): ImportFrom[] => {
  const hint = p.import_from ?? core(p).import_from;
  return hint ? (Array.isArray(hint) ? hint : [hint]) : [];
};

/** A button for each kind of design a field can be filled from. */
function TakeButtons({ hints, onImport, disabled }: { hints: ImportFrom[]; onImport: (from: ImportFrom) => void; disabled?: boolean }) {
  return (
    <>
      {hints.map((h) => (
        <Button key={h.element_type} size="small" startIcon={<CallReceivedOutlined sx={{ fontSize: 15 }} />} className="!mt-1" disabled={disabled}
          onClick={() => onImport(h)}>Take from {withArticle(h.title.toLowerCase())}</Button>
      ))}
    </>
  );
}

/** A list of records edited as a small table: a row per record, a column per field (a number, a choice or text), rows added (copying
 * the last, its label left blank) and removed, or all of them taken from another design saved in the project where the field says
 * where from (D94). More rows than a page are shown a page at a time, with a way to the first row that breaks a limit. */
function TableField({ id, prop, cols, value, onChange, onImport, disabled }: { id: string; prop: SchemaProp; cols: [string, SchemaProp][]; value: unknown; onChange: (v: Row[]) => void; onImport?: (from: ImportFrom) => void; disabled?: boolean }) {
  const rows = Array.isArray(value) ? (value as Row[]) : [];
  const c = core(prop);
  const paging = usePaging(rows.length, PAGE_ROWS);
  const fresh = (): Row => (rows.length ? { ...rows[rows.length - 1], ...Object.fromEntries(cols.filter(([, p]) => p.row_label).map(([k]) => [k, null])) }
    : Object.fromEntries(cols.map(([k, p]) => [k, p.default ?? null])));
  const set = (i: number, k: string, v: unknown) => onChange(rows.map((r, j) => (j === i ? { ...r, [k]: v } : r)));
  const bad = paging.pages > 1 ? tableError(prop, rows) : null;
  const elsewhere = bad?.row !== null && bad?.row !== undefined && (bad.row < paging.start || bad.row >= paging.end) ? bad.row : null;
  const th = "px-1.5 py-1 font-semibold text-[11px] text-[var(--clp-ink-2)] text-right align-bottom";
  // A choice column takes half the width and its cells cut long labels short (the list shows them whole); the table is then laid
  // out by its header, so a long label cannot widen it past the panel.
  const choices = cols.some(([, p]) => core(p).enum);
  return (
    <div className="px-2.5 pb-1.5">
      <table className={`w-full border-collapse text-[12px] ${choices ? "table-fixed" : ""}`} aria-label={prop.title}>
        <thead>
          <tr className="border-b border-[var(--clp-border)]">
            <th className={`${th} w-6 text-left`}>#</th>
            {cols.map(([k, p]) => (
              <th key={k} className={`${th} ${core(p).enum ? "w-1/2 text-left" : ""}`} title={p.description}>{p.title ?? k}{p.unit ? <span className="font-normal text-[var(--clp-ink-3)]"> <Unit>{p.unit}</Unit></span> : null}</th>
            ))}
            <th className="w-7"><span className="sr-only">Remove</span></th>
          </tr>
        </thead>
        <tbody>
          {rows.slice(paging.start, paging.end).map((r, n) => {
            const i = paging.start + n;
            return (
            <tr key={i} className="border-b border-[var(--clp-border)]">
              <td className="px-1.5 text-[11px] text-[var(--clp-ink-3)] num">{i + 1}</td>
              {cols.map(([k, p]) => {
                const options = core(p).enum;
                const label = `${p.title ?? k}, row ${i + 1}`;
                const text = core(p).type === "string" && !options;
                return (
                  <td key={k} className={`border-l border-[var(--clp-border)] ${text ? "min-w-[40px]" : ""}`}>
                    {text ? (
                      <TextCell id={`${id}-${i}-${k}`} label={label} value={r[k]} disabled={disabled} error={validateField(p, r[k])}
                        placeholder={p.row_label ? String(i + 1) : isOptional(p) ? p.blank : undefined}
                        onChange={(v) => set(i, k, v === null && !isOptional(p) ? "" : v)} />
                    ) : options ? (
                      <select id={`${id}-${i}-${k}`} aria-label={label} value={r[k] === null || r[k] === undefined ? "" : String(r[k])} disabled={disabled}
                        title={r[k] === null || r[k] === undefined ? undefined : choice(p, r[k])}
                        onChange={(e) => set(i, k, typeof options[0] === "number" ? Number(e.target.value) : e.target.value)} className={`${cell} cursor-pointer truncate`}>
                        {options.map((o) => <option key={String(o)} value={String(o)}>{choice(p, o)}</option>)}
                      </select>
                    ) : (
                      <NumberCell id={`${id}-${i}-${k}`} label={label} value={typeof r[k] === "number" ? (r[k] as number) : null}
                        onChange={(v) => set(i, k, v)} placeholder={isOptional(p) ? p.blank ?? "auto" : undefined} disabled={disabled} />
                    )}
                  </td>
                );
              })}
              <td className="text-center">
                <IconButton size="small" aria-label={`Remove row ${i + 1}`} disabled={disabled || rows.length <= (c.minItems ?? 0)}
                  onClick={() => onChange(rows.filter((_, j) => j !== i))}><CloseOutlined sx={{ fontSize: 14 }} /></IconButton>
              </td>
            </tr>
            );
          })}
          {rows.length === 0 && <tr><td colSpan={cols.length + 2} className="px-1.5 py-1 text-[11.5px] text-[var(--clp-ink-3)]">None</td></tr>}
        </tbody>
      </table>
      <div className="mt-1 flex flex-wrap items-center gap-x-2">
        <Pager paging={paging} label={prop.title ?? id} />
        {elsewhere !== null && (
          <Button size="small" color="error" onClick={() => paging.showRow(elsewhere)}>Show row {(elsewhere + 1).toLocaleString("en-IN")}</Button>
        )}
      </div>
      <div className="flex flex-wrap gap-x-2">
        <Button size="small" startIcon={<AddOutlined sx={{ fontSize: 15 }} />} className="!mt-1" disabled={disabled || rows.length >= (c.maxItems ?? Infinity)}
          onClick={() => { onChange([...rows, fresh()]); paging.showRow(rows.length); }}>Add row</Button>
        {onImport && <TakeButtons hints={importsFrom(prop).filter((h) => h.columns)} onImport={onImport} disabled={disabled} />}
      </div>
    </div>
  );
}

interface Props {
  properties: Record<string, SchemaProp>; values: Values; errors: Record<string, string>; onChange: (key: string, value: unknown) => void; disabled?: boolean;
  /** Fill a table, or the fields a text field names, from another design saved in the project, where the field says where from (D94,
   * D97); without it the buttons are not shown. */
  onImport?: (key: string, from: ImportFrom) => void;
}

const UNIT_COLUMN = 46; // px: room for "kN/m2"; a schema with longer units (m3/m2/day) gets a wider column

/** The width of the unit column: the widest unit of the schema as the page draws it (its markup and font), measured on a hidden
 * probe, so that every row keeps the same columns and none is cut; the rows shown or hidden by others do not move it. The probe is
 * measured again when its units change size: a grid drawn while hidden measures nothing until it is shown. */
function useUnitColumn(units: string[]) {
  const probe = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(UNIT_COLUMN);
  const key = units.join("\n");
  useLayoutEffect(() => {
    const el = probe.current;
    if (!el) return;
    const measure = () => {
      const widths = [...el.children].map((c) => c.getBoundingClientRect().width);
      setWidth(Math.max(UNIT_COLUMN, Math.ceil(Math.max(0, ...widths)) + 14)); // its padding, 6 px a side, and 2 px to spare
    };
    measure();
    if (typeof ResizeObserver === "undefined") return;
    const watch = new ResizeObserver(measure);
    for (const c of el.children) watch.observe(c);
    return () => watch.disconnect();
  }, [key]);
  const element = (
    <div ref={probe} aria-hidden className="absolute left-0 top-0 h-0 overflow-hidden invisible pointer-events-none text-[11px]">
      {units.map((u) => <span key={u} className="block w-max whitespace-nowrap"><Unit>{u}</Unit></span>)}
    </div>
  );
  return [width, element] as const;
}

/** Two-column property grid generated from an element's input schema: grouped, with units, limits and conditional rows. */
export function PropertyGrid({ properties, values, errors, onChange, onImport, disabled }: Props) {
  const units = [...new Set(Object.values(properties).filter((p) => !tableColumns(p)).map((p) => p.unit ?? "").filter(Boolean))];
  const [unitColumn, unitProbe] = useUnitColumn(units);
  const groups = new Map<string, [string, SchemaProp][]>();
  for (const [key, p] of Object.entries(properties)) {
    if (!isVisible(p, values)) continue;
    const g = p.group ?? "Input";
    groups.set(g, [...(groups.get(g) ?? []), [key, p]]);
  }
  return (
    <div className="relative text-[12.5px]" role="form" aria-label="Design inputs">
      {unitProbe}
      {[...groups].map(([group, fields]) => (
        <fieldset key={group} className="m-0 p-0 border-0" disabled={disabled}>
          <legend className="w-full px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide text-[var(--clp-ink-2)] bg-[var(--clp-panel-2)] border-y border-[var(--clp-border)]">{group}</legend>
          {fields.map(([key, p]) => {
            const c = core(p);
            const value = values[key];
            const error = errors[key];
            const id = `pg-${key}`;
            const cols = tableColumns(p);
            if (cols) {
              return (
                <div key={key} className={`border-b border-[var(--clp-border)] ${error ? "bg-[color-mix(in_srgb,var(--clp-bad)_8%,transparent)]" : ""}`}>
                  <Tooltip title={p.description ?? ""} placement="left">
                    <div className="px-2.5 pt-1 pb-0.5">{p.title ?? key}</div>
                  </Tooltip>
                  <TableField id={id} prop={p} cols={cols} value={value} onChange={(v) => onChange(key, v)} disabled={disabled}
                    onImport={onImport ? (from) => onImport(key, from) : undefined} />
                  {error && <div className="px-2.5 pb-1 text-[11px] text-[var(--clp-bad)]" role="alert">{error}</div>}
                </div>
              );
            }
            const options = c.enum;
            const fills = importsFrom(p).filter((h) => h.fields);
            let control;
            if (c.type === "boolean") {
              control = <div className="flex justify-end pr-1"><Switch id={id} size="small" checked={!!value} onChange={(e) => onChange(key, e.target.checked)} /></div>;
            } else if (options) {
              control = (
                <select id={id} value={value === null || value === undefined ? "" : String(value)} onChange={(e) => {
                  const raw = e.target.value;
                  onChange(key, raw === "" ? null : typeof options[0] === "number" ? Number(raw) : raw);
                }} className={`${cell} cursor-pointer`}>
                  {isOptional(p) && <option value="">{p.blank ? p.blank.charAt(0).toUpperCase() + p.blank.slice(1) : "Auto"}</option>}
                  {options.map((o) => <option key={String(o)} value={String(o)}>{p.labels?.[String(o)] ?? String(o)}</option>)}
                </select>
              );
            } else if (c.type === "number" || c.type === "integer") {
              control = <NumberCell id={id} value={typeof value === "number" ? value : null} onChange={(v) => onChange(key, v)} placeholder={isOptional(p) ? p.blank ?? "auto" : undefined} disabled={disabled} />;
            } else {
              control = <input id={id} value={typeof value === "string" ? value : ""} onChange={(e) => onChange(key, isOptional(p) && e.target.value === "" ? null : e.target.value)}
                placeholder={isOptional(p) ? p.blank : undefined} className={cell} />;
            }
            return (
              <div key={key} style={{ gridTemplateColumns: `minmax(0,1fr) 136px ${unitColumn}px` }}
                className={`grid items-center border-b border-[var(--clp-border)] ${error ? "bg-[color-mix(in_srgb,var(--clp-bad)_8%,transparent)]" : ""}`}>
                <Tooltip title={p.description ?? ""} placement="left">
                  <label htmlFor={id} className="px-2.5 py-1 truncate">{p.title ?? key}</label>
                </Tooltip>
                <div className="border-l border-[var(--clp-border)]">{control}</div>
                <div className="px-1.5 text-[11px] text-[var(--clp-ink-3)] border-l border-[var(--clp-border)] h-7 flex items-center"><Unit>{p.unit ?? ""}</Unit></div>
                {error && <div className="col-span-3 px-2.5 pb-1 text-[11px] text-[var(--clp-bad)]" role="alert">{error}</div>}
                {onImport && fills.length > 0 && (
                  <div className="col-span-3 flex flex-wrap gap-x-2 px-2.5 pb-1">
                    <TakeButtons hints={fills} onImport={(from) => onImport(key, from)} disabled={disabled} />
                  </div>
                )}
              </div>
            );
          })}
        </fieldset>
      ))}
    </div>
  );
}
