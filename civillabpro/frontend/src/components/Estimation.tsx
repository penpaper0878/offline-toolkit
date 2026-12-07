import AddOutlined from "@mui/icons-material/AddOutlined";
import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
import ManageSearchOutlined from "@mui/icons-material/ManageSearchOutlined";
import UploadFileOutlined from "@mui/icons-material/UploadFileOutlined";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import IconButton from "@mui/material/IconButton";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";
import Tooltip from "@mui/material/Tooltip";
import { useQuery } from "@tanstack/react-query";
import { Fragment, useEffect, useRef, useState } from "react";
import { api, type ApiError } from "../api/client";
import { useInvalidatingMutation, useSorBooks, useSorItems } from "../api/hooks";
import type { AnalysisKind, AnalysisLine, RateAnalysis, RateAnalysisInput, RepriceResult, SorBook, SorImportResult, SorItem } from "../api/types";
import { fmt } from "../lib/format";
import { useUi } from "../stores/ui";

const th = "py-1.5 px-2 font-semibold text-left";
const td = "py-1 px-2 align-top";

/** The schedule picked, while it is still there; otherwise the first or the latest one imported. */
const pickBook = (books: SorBook[] | undefined, picked: string, fallback: "first" | "latest") =>
  books?.some((b) => b.id === picked) ? picked : (fallback === "first" ? books?.[0] : books?.at(-1))?.id ?? "";

/** Search a schedule of rates and pick an item. */
export function SorPicker({ open, onClose, onPick, browseOnly = false, title }: {
  open: boolean; onClose: () => void; onPick?: (item: SorItem, book: SorBook) => void; browseOnly?: boolean; title?: string;
}) {
  const books = useSorBooks();
  const [picked, setBookId] = useState("");
  const bookId = pickBook(books.data, picked, "first");
  const [q, setQ] = useState("");
  const [term, setTerm] = useState("");
  useEffect(() => { const t = setTimeout(() => setTerm(q), 250); return () => clearTimeout(t); }, [q]);
  const items = useSorItems(bookId, term);
  const book = books.data?.find((b) => b.id === bookId);
  return (
    <Dialog open={open} onClose={onClose} maxWidth="lg" fullWidth aria-label="Schedule of rates">
      <DialogTitle>{title ?? (browseOnly ? "Schedule of rates" : "Add an item from a schedule of rates")}</DialogTitle>
      <DialogContent>
        {books.data?.length === 0 ? <p>No schedule of rates is imported yet: import one on the Quantity estimation page.</p> : (
          <div className="flex flex-col gap-3 pt-1">
            <div className="flex gap-2">
              <TextField select label="Schedule" value={bookId} onChange={(e) => setBookId(e.target.value)} sx={{ minWidth: 320 }}>
                {(books.data ?? []).map((b) => <MenuItem key={b.id} value={b.id}>{b.title} ({b.item_count} items)</MenuItem>)}
              </TextField>
              <TextField label="Search by code or words" value={q} onChange={(e) => setQ(e.target.value)} fullWidth autoFocus />
            </div>
            <div className="text-[12px] text-[var(--clp-ink-3)]">{items.data ? `${items.data.total} item${items.data.total === 1 ? "" : "s"}` : ""}{items.data && items.data.total > 100 ? ", the first 100 shown: narrow the search" : ""}</div>
            <div className="max-h-[55vh] overflow-y-auto border border-[var(--clp-border)] rounded">
              <table className="w-full text-[12.5px] border-collapse">
                <thead className="sticky top-0 bg-[var(--clp-panel-2)]"><tr><th className={th}>Code</th><th className={th}>Description</th><th className={th}>Unit</th><th className={`${th} text-right`}>Rate (Rs)</th>{!browseOnly && <th className={th} />}</tr></thead>
                <tbody>
                  {(items.data?.items ?? []).map((it) => (
                    <tr key={it.id} className="border-t border-[var(--clp-border)] hover:bg-[var(--clp-panel-2)]">
                      <td className={`${td} whitespace-nowrap font-semibold`}>{it.item_code}</td>
                      <td className={td}>{it.description}{it.chapter && <div className="text-[11px] text-[var(--clp-ink-3)]">{it.chapter}</div>}</td>
                      <td className={td}>{it.unit}</td>
                      <td className={`${td} text-right num`}>{fmt(it.rate)}</td>
                      {!browseOnly && <td className={td}><Button size="small" aria-label={`Add item ${it.item_code}`} onClick={() => book && onPick?.(it, book)}>Add</Button></td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Close</Button></DialogActions>
    </Dialog>
  );
}

/** Import a schedule of rates from a CSV file or an Excel workbook. */
export function ImportSorDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const notify = useUi((s) => s.notify);
  const [form, setForm] = useState({ title: "", authority: "", state: "", year: "" });
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<SorImportResult | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const importIt = useInvalidatingMutation(async () => {
    if (!file) throw new Error("Choose a file.");
    const body: Record<string, unknown> = { title: form.title, authority: form.authority, state: form.state, year: form.year ? Number(form.year) : null, filename: file.name };
    if (/\.xlsx?m?$/i.test(file.name)) {
      const bytes = new Uint8Array(await file.arrayBuffer());
      let bin = "";
      for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
      body.content_base64 = btoa(bin);
    } else body.content = await file.text();
    return api<SorImportResult>("/sor-books/import", { method: "POST", body });
  });
  const close = () => { setReport(null); setFile(null); setForm({ title: "", authority: "", state: "", year: "" }); onClose(); };
  return (
    <Dialog open={open} onClose={close} maxWidth="sm" fullWidth aria-label="Import a schedule of rates">
      <DialogTitle>Import a schedule of rates</DialogTitle>
      <DialogContent>
        {report ? (
          <div className="flex flex-col gap-2 pt-1">
            <p className="m-0">{report.imported} items imported into <b>{report.book.title}</b>{report.headings ? `, under ${report.headings} heading${report.headings === 1 ? "" : "s"}` : ""}.</p>
            {report.skipped.length > 0 && (<>
              <p className="m-0">{report.skipped.length} row{report.skipped.length === 1 ? "" : "s"} skipped:</p>
              <ul className="m-0 pl-5 max-h-40 overflow-y-auto text-[12px]">{report.skipped.map((s) => <li key={s}>{s}</li>)}</ul>
            </>)}
          </div>
        ) : (
          <div className="flex flex-col gap-3 pt-1">
            <p className="m-0 text-[12.5px] text-[var(--clp-ink-2)]">
              A CSV file or an Excel workbook (first sheet) with a header row naming the columns code, description, unit and rate (a chapter
              column is optional). A row with a code and a description but no unit or rate is a heading: it is put before the items whose codes
              start with its code. A row with only a description starts a chapter. Keep item codes as text in Excel, so that 5.10 stays 5.10.
            </p>
            <TextField label="Title" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g. CPWD DSR 2023, Gujarat R&B SOR 2024-25" />
            <div className="grid grid-cols-3 gap-2">
              <TextField label="Authority" value={form.authority} onChange={(e) => setForm({ ...form, authority: e.target.value })} />
              <TextField label="State" value={form.state} onChange={(e) => setForm({ ...form, state: e.target.value })} />
              <TextField label="Year" value={form.year} onChange={(e) => setForm({ ...form, year: e.target.value.replace(/\D/g, "").slice(0, 4) })} />
            </div>
            <div className="flex items-center gap-2">
              <input ref={input} type="file" accept=".csv,.txt,.xlsx,.xlsm" hidden aria-label="Schedule of rates file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              <Button variant="outlined" startIcon={<UploadFileOutlined />} onClick={() => input.current?.click()}>Choose a file</Button>
              <span className="text-[12.5px] text-[var(--clp-ink-2)]">{file?.name ?? "No file chosen"}</span>
            </div>
          </div>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={close}>{report ? "Done" : "Cancel"}</Button>
        {!report && <Button variant="contained" disabled={!form.title.trim() || !file || importIt.isPending}
          onClick={() => importIt.mutate(undefined, { onSuccess: setReport, onError: (e) => notify((e as ApiError).message, "error") })}>
          {importIt.isPending ? "Importing" : "Import"}
        </Button>}
      </DialogActions>
    </Dialog>
  );
}

const KINDS: AnalysisKind[] = ["material", "labour", "plant", "sundries"];
type AnalysisResult = Record<AnalysisKind | "cost" | "water" | "overheads_profit" | "total" | "rate", number> & { lines: number[] };
const KIND_LABEL: Record<AnalysisKind, string> = { material: "Material", labour: "Labour", plant: "Plant, carriage", sundries: "Sundries" };
const blankAnalysis = (): RateAnalysisInput => ({ title: "", unit: "", output_qty: 1, water_pct: 1, overheads_profit_pct: 15,
  lines: [{ kind: "material", description: "", unit: "", quantity: 0, rate: 0, item_code: "", book_title: "" }] });

/** Edit a rate analysis: its constituents, the output quantity and the percentages; the rate is worked out live by the server. */
export function RateAnalysisDialog({ open, onClose, analysis }: { open: boolean; onClose: () => void; analysis: RateAnalysis | null }) {
  return <Dialog open={open} onClose={onClose} maxWidth="lg" fullWidth aria-label="Rate analysis"><RateAnalysisForm onClose={onClose} analysis={analysis} /></Dialog>;
}

/** Mounts each time the dialog opens, so the form starts from the analysis (or a blank one) then. */
function RateAnalysisForm({ onClose, analysis }: { onClose: () => void; analysis: RateAnalysis | null }) {
  const notify = useUi((s) => s.notify);
  const [a, setA] = useState<RateAnalysisInput>(() => analysis
    ? { title: analysis.title, unit: analysis.unit, output_qty: analysis.output_qty, water_pct: analysis.water_pct,
      overheads_profit_pct: analysis.overheads_profit_pct, lines: analysis.lines }
    : blankAnalysis());
  const [picking, setPicking] = useState<number | null>(null); // the line taking a basic rate from a schedule
  const valid = a.output_qty > 0 && a.lines.every((l) => l.description.trim());
  const calc = useQuery({
    queryKey: ["analysis-calc", a], enabled: valid,
    queryFn: ({ signal }) => api<AnalysisResult>("/rate-analyses/calculate", { method: "POST", body: { ...a, title: a.title || "x", unit: a.unit || "x" }, signal }),
  });
  const save = useInvalidatingMutation(() => analysis
    ? api<RateAnalysis>(`/rate-analyses/${analysis.id}`, { method: "PUT", body: a })
    : api<RateAnalysis>("/rate-analyses", { method: "POST", body: a }));
  const setLine = (i: number, patch: Partial<AnalysisLine>) => setA({ ...a, lines: a.lines.map((l, k) => (k === i ? { ...l, ...patch } : l)) });
  const num = (v: string) => (v === "" ? 0 : Number(v));
  const r = calc.data;
  return (
    <>
      <DialogTitle>{analysis ? "Rate analysis" : "New rate analysis"}</DialogTitle>
      <DialogContent>
        <div className="flex flex-col gap-3 pt-1">
          <div className="grid grid-cols-[1fr_120px] gap-2">
            <TextField label="Item" required value={a.title} onChange={(e) => setA({ ...a, title: e.target.value })} />
            <TextField label="Unit" required value={a.unit} onChange={(e) => setA({ ...a, unit: e.target.value })} />
          </div>
          <table className="w-full text-[12.5px] border-collapse" aria-label="Constituents">
            <thead><tr className="text-[11px] text-[var(--clp-ink-3)]"><th className={th}>Kind</th><th className={th}>Description</th><th className={th}>Unit</th>
              <th className={th}>Quantity</th><th className={th}>Rate (Rs)</th><th className={`${th} text-right`}>Amount</th><th /></tr></thead>
            <tbody>
              {a.lines.map((l, i) => (
                <tr key={i}>
                  <td className={td}><TextField select size="small" value={l.kind} onChange={(e) => setLine(i, { kind: e.target.value as AnalysisKind })} slotProps={{ htmlInput: { "aria-label": `Kind, line ${i + 1}` } }}>
                    {KINDS.map((k) => <MenuItem key={k} value={k}>{KIND_LABEL[k]}</MenuItem>)}</TextField></td>
                  <td className={td}>
                    <div className="flex items-center gap-1">
                      <TextField size="small" fullWidth value={l.description} onChange={(e) => setLine(i, { description: e.target.value })} slotProps={{ htmlInput: { "aria-label": `Description, line ${i + 1}` } }} />
                      <Tooltip describeChild title="Take a basic rate from a schedule"><IconButton size="small" aria-label={`Basic rate from a schedule, line ${i + 1}`} onClick={() => setPicking(i)}><ManageSearchOutlined fontSize="small" /></IconButton></Tooltip>
                    </div>
                    {l.item_code ? <div className="text-[11px] text-[var(--clp-ink-3)] mt-0.5">{l.book_title ? `${l.book_title}, item ${l.item_code}` : `item ${l.item_code}, rate entered`}</div> : null}
                  </td>
                  <td className={td}><TextField size="small" value={l.unit} onChange={(e) => setLine(i, { unit: e.target.value })} sx={{ width: 80 }} slotProps={{ htmlInput: { "aria-label": `Unit, line ${i + 1}` } }} /></td>
                  <td className={td}><TextField size="small" type="number" value={l.quantity} onChange={(e) => setLine(i, { quantity: num(e.target.value) })} sx={{ width: 110 }} slotProps={{ htmlInput: { "aria-label": `Quantity, line ${i + 1}`, step: "any" } }} /></td>
                  <td className={td}><TextField size="small" type="number" value={l.rate} onChange={(e) => setLine(i, { rate: num(e.target.value), book_title: "" })} sx={{ width: 120 }} slotProps={{ htmlInput: { "aria-label": `Rate, line ${i + 1}`, step: "any" } }} /></td>
                  <td className={`${td} text-right num pt-3`}>{r?.lines?.[i] !== undefined ? fmt(r.lines[i]) : ""}</td>
                  <td className={td}><IconButton size="small" aria-label={`Remove line ${i + 1}`} disabled={a.lines.length <= 1} onClick={() => setA({ ...a, lines: a.lines.filter((_, k) => k !== i) })}><DeleteOutlined fontSize="small" /></IconButton></td>
                </tr>
              ))}
            </tbody>
          </table>
          <div><Button size="small" startIcon={<AddOutlined />} onClick={() => setA({ ...a, lines: [...a.lines, { ...a.lines[a.lines.length - 1], description: "", quantity: 0, rate: 0, item_code: "", book_title: "" }] })}>Add line</Button></div>
          <div className="grid grid-cols-3 gap-2 max-w-[560px]">
            <TextField label="Output quantity" type="number" value={a.output_qty} onChange={(e) => setA({ ...a, output_qty: num(e.target.value) })} slotProps={{ htmlInput: { step: "any" } }} helperText="Of the item, for these lines" />
            <TextField label="Water charges (%)" type="number" value={a.water_pct} onChange={(e) => setA({ ...a, water_pct: num(e.target.value) })} slotProps={{ htmlInput: { step: "any" } }} />
            <TextField label="Overheads and profit (%)" type="number" value={a.overheads_profit_pct} onChange={(e) => setA({ ...a, overheads_profit_pct: num(e.target.value) })} slotProps={{ htmlInput: { step: "any" } }} />
          </div>
          {r && (
            <div className="grid grid-cols-[auto_auto] gap-x-6 gap-y-0.5 w-fit text-[13px]" aria-label="Analysis result">
              {KINDS.map((k) => <Fragment key={k}><span className="text-[var(--clp-ink-2)]">{KIND_LABEL[k]}</span><span className="num text-right">{fmt(r[k])}</span></Fragment>)}
              <span className="text-[var(--clp-ink-2)]">Cost</span><span className="num text-right">{fmt(r.cost)}</span>
              <span className="text-[var(--clp-ink-2)]">Water charges</span><span className="num text-right">{fmt(r.water)}</span>
              <span className="text-[var(--clp-ink-2)]">Overheads and profit</span><span className="num text-right">{fmt(r.overheads_profit)}</span>
              <span className="font-semibold">Rate per {a.unit || "unit"}</span><span className="num text-right font-semibold">{fmt(r.rate)}</span>
            </div>
          )}
        </div>
      </DialogContent>
      <SorPicker open={picking !== null} title="Take a basic rate from a schedule" onClose={() => setPicking(null)} onPick={(item, book) => {
        if (picking !== null) setLine(picking, { description: item.description.slice(0, 300), unit: item.unit, rate: item.rate, item_code: item.item_code, book_title: book.title });
        setPicking(null);
      }} />
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!a.title.trim() || !a.unit.trim() || !valid || save.isPending}
          onClick={() => save.mutate(undefined, { onSuccess: () => { notify("Rate analysis saved", "success"); onClose(); }, onError: (e) => notify((e as ApiError).message, "error") })}>Save</Button>
      </DialogActions>
    </>
  );
}

const REPRICE_STATUS: Record<string, string> = { repriced: "new rate", same: "unchanged", missing: "not in the schedule", unit: "unit differs" };

/** Reprice the analyses' coded lines from another schedule: first what would change, then apply it. */
export function RepriceDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  return <Dialog open={open} onClose={onClose} maxWidth="md" fullWidth aria-label="Reprice rate analyses"><RepriceForm onClose={onClose} /></Dialog>;
}

/** Mounts each time the dialog opens: nothing is previewed yet and the latest schedule is offered. */
function RepriceForm({ onClose }: { onClose: () => void }) {
  const notify = useUi((s) => s.notify);
  const books = useSorBooks();
  const [picked, setBookId] = useState("");
  const bookId = pickBook(books.data, picked, "latest");
  const [seen, setSeen] = useState<RepriceResult | null>(null);
  const run = useInvalidatingMutation((apply: boolean) => api<RepriceResult>("/rate-analyses/reprice", { method: "POST", body: { book_id: bookId, apply } }));
  const fail = (e: unknown) => notify((e as ApiError).message, "error");
  const changes = (seen?.analyses ?? []).filter((x) => x.lines.some((l) => l.status === "repriced") || x.new_rate !== x.old_rate);
  return (
    <>
      <DialogTitle>Reprice rate analyses from a schedule</DialogTitle>
      <DialogContent>
        <div className="flex flex-col gap-3 pt-1">
          <div className="text-[12.5px] text-[var(--clp-ink-2)]">
            Each line taken from a schedule keeps the item's code. Here every such line takes the rate of the same code in the schedule chosen,
            where the unit agrees; the others are left as they are and listed. Estimates already priced from an analysis keep their rates.
          </div>
          <div className="flex items-center gap-2">
            <TextField select size="small" label="Schedule" value={bookId} onChange={(e) => { setBookId(e.target.value); setSeen(null); }} sx={{ minWidth: 320 }}>
              {(books.data ?? []).map((b) => <MenuItem key={b.id} value={b.id}>{b.title}</MenuItem>)}
            </TextField>
            <Button disabled={!bookId || run.isPending} onClick={() => run.mutate(false, { onSuccess: setSeen, onError: fail })}>See what changes</Button>
          </div>
          {seen && (
            <div className="flex flex-col gap-2" aria-label="Changes">
              {seen.analyses.length === 0 && <div className="text-[13px] text-[var(--clp-ink-3)]">No analysis has a line taken from a schedule.</div>}
              {seen.analyses.map((x) => (
                <div key={x.id} className="border border-[var(--clp-border)] rounded p-2">
                  <div className="flex items-baseline gap-2 text-[13px]">
                    <b>{x.title}</b>
                    <span className="ml-auto num">{fmt(x.old_rate)} to <b>{fmt(x.new_rate)}</b> per {x.unit}</span>
                  </div>
                  <table className="w-full text-[12px] border-collapse mt-1">
                    <thead><tr className="text-left text-[10.5px] text-[var(--clp-ink-3)]">
                      <th className="font-semibold pr-2">Code</th><th className="font-semibold pr-2">Line</th><th className="font-semibold pr-2 text-right">Rate now</th>
                      <th className="font-semibold pr-2 text-right">From the schedule</th><th /></tr></thead>
                    <tbody>
                      {x.lines.map((l, k) => (
                        <tr key={k} className={l.status === "missing" || l.status === "unit" ? "text-[var(--clp-warn)]" : ""}>
                          <td className="py-0.5 pr-2 whitespace-nowrap">{l.item_code}</td><td className="py-0.5 pr-2">{l.description}</td>
                          <td className="py-0.5 pr-2 text-right num">{fmt(l.old_rate)}</td>
                          <td className="py-0.5 pr-2 text-right num">{l.new_rate === null ? "" : fmt(l.new_rate)}</td>
                          <td className="py-0.5 whitespace-nowrap">{REPRICE_STATUS[l.status]}{l.status === "unit" ? ` (${l.schedule_unit})` : ""}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
              {seen.not_linked > 0 && <div className="text-[12px] text-[var(--clp-ink-3)]">{seen.not_linked} {seen.not_linked === 1 ? "analysis has" : "analyses have"} no line taken from a schedule and {seen.not_linked === 1 ? "is" : "are"} left as {seen.not_linked === 1 ? "it is" : "they are"}.</div>}
            </div>
          )}
        </div>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{seen?.applied ? "Close" : "Cancel"}</Button>
        <Button variant="contained" disabled={!seen || seen.applied || changes.length === 0 || run.isPending}
          onClick={() => run.mutate(true, { onSuccess: (r) => { setSeen(r); notify(`${changes.length} rate ${changes.length === 1 ? "analysis" : "analyses"} repriced from ${r.book_title}`, "success"); }, onError: fail })}>
          Reprice {changes.length || ""}</Button>
      </DialogActions>
    </>
  );
}
