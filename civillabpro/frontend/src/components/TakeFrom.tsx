import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import FormControlLabel from "@mui/material/FormControlLabel";
import Radio from "@mui/material/Radio";
import RadioGroup from "@mui/material/RadioGroup";
import { useState } from "react";
import { api } from "../api/client";
import { useDesigns } from "../api/hooks";
import type { Design, ImportFrom, SchemaProp } from "../api/types";
import { fmtDate, withArticle } from "../lib/format";

type Row = Record<string, unknown>;

/** The rows a table takes from a saved design's data (D94): each column named in ``from.columns`` from the list of that name, zipped
 * row by row; a whole-number column rounded; the other columns kept from the row in the same place, or their default. Returns why
 * not, as a sentence, where the design has no such lists (a calculation that stopped). */
export function takeRows(from: ImportFrom, cols: [string, SchemaProp][], data: Record<string, unknown>, current: unknown, maxItems?: number): Row[] | string {
  const lists = Object.entries(from.columns ?? {}).map(([col, source]) => [col, data[source]] as const);
  if (lists.some(([, l]) => !Array.isArray(l) || l.length === 0)) return `That ${from.title.toLowerCase()} has no figures to take: open it and correct it first.`;
  const n = Math.min(...lists.map(([, l]) => (l as unknown[]).length), maxItems ?? Infinity);
  const kept = Array.isArray(current) ? (current as Row[]) : [];
  const types = Object.fromEntries(cols.map(([k, p]) => [k, (p.anyOf?.find((o) => o.type !== "null") ?? p).type]));
  return Array.from({ length: n }, (_, i) => {
    const row: Row = Object.fromEntries(cols.map(([k, p]) => [k, kept[i]?.[k] ?? p.default ?? null]));
    for (const [col, l] of lists) {
      const v = (l as unknown[])[i];
      row[col] = typeof v === "number" && types[col] === "integer" ? Math.round(v) : v;
    }
    return row;
  });
}

/** The figures a text field's hint takes from a saved design's data (D97): each field named in ``from.fields`` the figure of that name
 * (a number, a word, or nothing where the design leaves it blank), a whole-number field rounded. Returns why not, as a sentence, where
 * the design is not of a kind the hint takes (``from.only``: a circular reservoir for a rectangular tank) or gives no such figure (a
 * revision saved before it did). */
export function takeFields(from: ImportFrom, properties: Record<string, SchemaProp>, data: Record<string, unknown>): Record<string, unknown> | string {
  const what = from.title.toLowerCase();
  for (const [key, words] of Object.entries(from.only ?? {})) {
    // a design saved before it gave the figure is not known to be of another kind: it is asked to be saved again, as for a figure
    if (data[key] === undefined) return `That ${what} does not give its ${key.replace(/_/g, " ")}: open it and save it again.`;
    if (!words.includes(data[key] as string)) return `That ${what} cannot be taken: ${from.only_why ?? "it is not of a kind designed here"}.`;
  }
  const values: Record<string, unknown> = {};
  for (const [field, source] of Object.entries(from.fields ?? {})) {
    const p = properties[field];
    const v = data[source];
    if (v === undefined) return `That ${what} has no figure for "${p?.title ?? field}": open it and save it again.`;
    const type = (p?.anyOf?.find((o) => o.type !== "null") ?? p)?.type;
    values[field] = typeof v === "number" && type === "integer" ? Math.round(v) : v;
  }
  return values;
}

/** The note a table taken from a design records: which design, at which revision (interpretation 257). */
export const takenFrom = (from: ImportFrom, d: Pick<Design, "name" | "revision">) => `${from.title} ${d.name} R${d.revision}`;

/** Choose a design of the kind a table or a form's figures can be filled from, among those saved in the project, and read it whole
 * (D94, D97). */
export function TakeFromDialog({ projectId, from, exclude, onClose, onTake }: {
  projectId: string; from: ImportFrom; exclude?: string; onClose: () => void; onTake: (design: Design) => void;
}) {
  const designs = useDesigns(projectId);
  const offered = (designs.data ?? []).filter((d) => d.element_type === from.element_type && d.id !== exclude);
  const [picked, setPicked] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const what = from.title.toLowerCase();
  const take = async () => {
    setBusy(true);
    setError(null);
    try {
      onTake(await api<Design>(`/designs/${picked}`));
      onClose();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open onClose={onClose} maxWidth="xs" fullWidth aria-labelledby="take-from-title">
      <DialogTitle id="take-from-title">Take from {withArticle(what)}</DialogTitle>
      <DialogContent>
        {designs.isLoading ? <div className="text-[var(--clp-ink-3)]">Loading</div>
          : offered.length === 0 ? <div className="text-[13px] text-[var(--clp-ink-2)]">No {what} is saved in this project yet. Save one, then take its figures here.</div>
          : (
            <>
              <p className="mt-0 text-[12.5px] text-[var(--clp-ink-2)]">Its figures replace {from.fields ? "those entered" : "the rows"}; the sheet records which {what} and revision they came from. Revising it later leaves these as they are: take them again.</p>
              <RadioGroup value={picked} onChange={(e) => setPicked(e.target.value)} aria-label={`The ${what}`}>
                {offered.map((d) => (
                  <FormControlLabel key={d.id} value={d.id} disabled={d.status === "stopped"} control={<Radio size="small" />}
                    label={<span className="text-[13px]">{d.name}, R{d.revision} <span className="text-[var(--clp-ink-3)]">({d.status === "stopped" ? "stopped: no figures" : d.review_status === "approved" ? "approved" : "not approved"}, {fmtDate(d.updated_at)})</span></span>} />
                ))}
              </RadioGroup>
            </>
          )}
        {error && <div className="mt-2 text-[12px] text-[var(--clp-bad)]" role="alert">{error}</div>}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!picked || busy} onClick={take}>Take the figures</Button>
      </DialogActions>
    </Dialog>
  );
}
