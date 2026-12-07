import AddOutlined from "@mui/icons-material/AddOutlined";
import BookmarkBorderOutlined from "@mui/icons-material/BookmarkBorderOutlined";
import BookmarkOutlined from "@mui/icons-material/BookmarkOutlined";
import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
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
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, type ApiError } from "../api/client";
import { useInvalidatingMutation } from "../api/hooks";
import type { Amendment, Standard, StandardInput, StandardKind, StandardsImportResult, StandardStatus } from "../api/types";
import { useUi } from "../stores/ui";

export const STATUS_LABEL: Record<StandardStatus, string> = {
  current: "Current", under_revision: "Under revision", superseded: "Superseded", withdrawn: "Withdrawn", not_checked: "Not checked",
};
export const KIND_LABEL: Record<StandardKind, string> = {
  code_of_practice: "Code of practice", specification: "Specification", handbook: "Handbook", method_of_measurement: "Method of measurement", other: "Other",
};
const STATUS_TONE: Record<StandardStatus, string> = {
  current: "var(--clp-ok)", under_revision: "var(--clp-warn)", superseded: "var(--clp-bad)", withdrawn: "var(--clp-bad)", not_checked: "var(--clp-ink-3)",
};

/** A standard's status as a coloured label; one no longer in force is marked in the colour of a failed check. */
export function StandardStatusChip({ status }: { status: StandardStatus }) {
  const tone = STATUS_TONE[status];
  return (
    <span className="inline-block text-[11.5px] font-semibold px-1.5 py-px rounded border whitespace-nowrap"
      style={{ color: tone, borderColor: `color-mix(in srgb, ${tone} 45%, transparent)`, background: `color-mix(in srgb, ${tone} 8%, transparent)` }}>
      {STATUS_LABEL[status]}
    </span>
  );
}

export const outOfForce = (status: StandardStatus) => status === "superseded" || status === "withdrawn";

/** The library's page for a clause of a standard; the standard's own page for "" (the standard as a whole). */
export const clauseUrl = (standardId: string, clause: string) =>
  clause ? `/standards/${standardId}/clauses/${encodeURIComponent(clause)}` : `/standards/${standardId}`;

/** A calculation's reference, linked to the standards library where it names a standard ("IS 456:2000, Cl. 26.5.1.1(b)"). */
export function RefLink({ text }: { text: string }) {
  if (!/^\s*(IS|SP)\s*:?\s*\d/i.test(text)) return <>{text}</>;
  return (
    <Link to={`/standards/cite?${new URLSearchParams({ ref: text })}`} className="text-inherit no-underline hover:underline hover:text-[var(--clp-accent)]"
      title="Open the clause in the standards library">{text}</Link>
  );
}

/** A file chosen by the user as the body the imports read: CSV as text, Excel as base64. */
export async function fileBody(file: File): Promise<Record<string, string>> {
  if (/\.xls[xm]$/i.test(file.name)) {
    const bytes = new Uint8Array(await file.arrayBuffer());
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    return { filename: file.name, content_base64: btoa(bin) };
  }
  return { filename: file.name, content: await file.text() };
}

/** Import a file into the register or a clause index, then show what was added, updated and skipped. */
export function ImportStandardsDialog({ open, onClose, title, path, help }: { open: boolean; onClose: () => void; title: string; path: string; help: string }) {
  const notify = useUi((s) => s.notify);
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<StandardsImportResult | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const importIt = useInvalidatingMutation(async () => {
    if (!file) throw new Error("Choose a file.");
    return api<StandardsImportResult>(path, { method: "POST", body: await fileBody(file) });
  });
  const close = () => { setReport(null); setFile(null); onClose(); };
  const list = (label: string, items: string[]) => items.length > 0 && (
    <div><b>{items.length} {label}:</b> <span className="text-[var(--clp-ink-2)]">{items.slice(0, 12).join(", ")}{items.length > 12 ? ", ..." : ""}</span></div>
  );
  return (
    <Dialog open={open} onClose={close} maxWidth="sm" fullWidth aria-label={title}>
      <DialogTitle>{title}</DialogTitle>
      <DialogContent>
        {report ? (
          <div className="flex flex-col gap-2 pt-1 text-[13px]">
            {list("added", report.added)}
            {list("updated", report.updated)}
            {report.skipped.length > 0 && (<>
              <div><b>{report.skipped.length} row{report.skipped.length === 1 ? "" : "s"} skipped:</b></div>
              <ul className="m-0 pl-5 max-h-40 overflow-y-auto text-[12px]">{report.skipped.map((s) => <li key={s}>{s}</li>)}</ul>
            </>)}
          </div>
        ) : (
          <div className="flex flex-col gap-3 pt-1">
            <p className="m-0 text-[12.5px] text-[var(--clp-ink-2)]">{help}</p>
            <div className="flex items-center gap-2">
              <input ref={input} type="file" accept=".csv,.txt,.xlsx,.xlsm" hidden aria-label="File to import" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              <Button variant="outlined" startIcon={<UploadFileOutlined />} onClick={() => input.current?.click()}>Choose a file</Button>
              <span className="text-[12.5px] text-[var(--clp-ink-2)]">{file?.name ?? "No file chosen"}</span>
            </div>
          </div>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={close}>{report ? "Done" : "Cancel"}</Button>
        {!report && <Button variant="contained" disabled={!file || importIt.isPending}
          onClick={() => importIt.mutate(undefined, { onSuccess: setReport, onError: (e) => notify((e as ApiError).message, "error") })}>
          {importIt.isPending ? "Importing" : "Import"}
        </Button>}
      </DialogActions>
    </Dialog>
  );
}

const blank = (): StandardInput => ({ designation: "", year: null, title: "", kind: "code_of_practice", body: "Bureau of Indian Standards", committee: "",
  status: "not_checked", reaffirmed: null, superseded_by: "", amendments: [], checked_on: null, notes: "" });
const yearOf = (v: string) => (v.trim() ? Number(v.replace(/\D/g, "").slice(0, 4)) : null);

interface StandardFormProps { onClose: () => void; standard: Standard | null; onSaved?: (s: Standard) => void }

/** Add a standard to the register, or edit one: its edition, status, amendments (with the clauses each touches) and notes. */
export function StandardDialog({ open, ...props }: StandardFormProps & { open: boolean }) {
  return (
    <Dialog open={open} onClose={props.onClose} maxWidth="md" fullWidth aria-label={props.standard ? `Edit ${props.standard.key}` : "Add a standard"}>
      <StandardForm {...props} />
    </Dialog>
  );
}

const standardInput = (s: StandardInput): StandardInput => ({ designation: s.designation, year: s.year, title: s.title, kind: s.kind, body: s.body,
  committee: s.committee, status: s.status, reaffirmed: s.reaffirmed, superseded_by: s.superseded_by, amendments: s.amendments, checked_on: s.checked_on,
  notes: s.notes });

/** Mounts each time the dialog opens, so the form starts from the standard (or a blank one) then. */
function StandardForm({ onClose, standard, onSaved }: StandardFormProps) {
  const notify = useUi((s) => s.notify);
  const [f, setF] = useState<StandardInput>(() => standardInput(standard ?? blank()));
  // Each amendment's clauses as typed, comma separated.
  const [clauses, setClauses] = useState<string[]>(() => (standard?.amendments ?? []).map((a) => a.clauses.join(", ")));
  const save = useInvalidatingMutation(() => {
    const body = { ...f, amendments: f.amendments.map((a, i) => ({ ...a, clauses: (clauses[i] ?? "").split(",").map((c) => c.trim()).filter(Boolean) })) };
    return standard ? api<Standard>(`/standards/${standard.id}`, { method: "PATCH", body }) : api<Standard>("/standards", { method: "POST", body });
  });
  const setAmendment = (i: number, patch: Partial<Amendment>) => setF({ ...f, amendments: f.amendments.map((a, j) => (j === i ? { ...a, ...patch } : a)) });
  return (
    <>
      <DialogTitle>{standard ? `Edit ${standard.key}` : "Add a standard"}</DialogTitle>
      <DialogContent>
        <div className="flex flex-col gap-3 pt-1">
          <div className="grid grid-cols-[2fr_1fr_1fr] gap-2">
            <TextField label="Designation" required value={f.designation} onChange={(e) => setF({ ...f, designation: e.target.value })} placeholder="IS 1893 (Part 1)"
              helperText="As cited, without the year: IS 456, IS 875 (Part 1), SP 16, IRC:112" />
            <TextField label="Year (edition)" value={f.year ?? ""} onChange={(e) => setF({ ...f, year: yearOf(e.target.value) })} helperText="Empty until confirmed" />
            <TextField select label="Kind" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value as StandardKind })}>
              {Object.entries(KIND_LABEL).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
            </TextField>
          </div>
          <TextField label="Title" required value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
          <div className="grid grid-cols-4 gap-2">
            <TextField select label="Status" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value as StandardStatus })}>
              {Object.entries(STATUS_LABEL).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
            </TextField>
            <TextField label="Reaffirmed in" value={f.reaffirmed ?? ""} onChange={(e) => setF({ ...f, reaffirmed: yearOf(e.target.value) })} />
            <TextField label="Superseded by" value={f.superseded_by} onChange={(e) => setF({ ...f, superseded_by: e.target.value })} />
            <TextField label="Status checked on" type="date" value={f.checked_on ?? ""} onChange={(e) => setF({ ...f, checked_on: e.target.value || null })}
              slotProps={{ inputLabel: { shrink: true } }} />
          </div>
          <div className="grid grid-cols-[2fr_1fr] gap-2">
            <TextField label="Publisher" value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} />
            <TextField label="Committee" value={f.committee} onChange={(e) => setF({ ...f, committee: e.target.value })} placeholder="CED 2" />
          </div>
          <div>
            <div className="flex items-center mb-1">
              <span className="text-[12.5px] font-semibold">Amendments</span>
              <Button size="small" className="!ml-auto" startIcon={<AddOutlined />} onClick={() => {
                setF({ ...f, amendments: [...f.amendments, { no: String(f.amendments.length + 1), date: "", note: "", clauses: [] }] });
                setClauses([...clauses, ""]);
              }}>Add an amendment</Button>
            </div>
            {f.amendments.length === 0 ? <p className="m-0 text-[12.5px] text-[var(--clp-ink-3)]">None recorded.</p> : (
              <div className="flex flex-col gap-2">
                {f.amendments.map((a, i) => (
                  <div key={i} className="grid grid-cols-[70px_150px_minmax(0,1fr)_minmax(0,1fr)_auto] gap-2 items-start">
                    <TextField size="small" label="No." value={a.no} onChange={(e) => setAmendment(i, { no: e.target.value })} />
                    <TextField size="small" label="Date" value={a.date} onChange={(e) => setAmendment(i, { date: e.target.value })} placeholder="April 2024" />
                    <TextField size="small" label="What it changes" value={a.note} onChange={(e) => setAmendment(i, { note: e.target.value })} multiline maxRows={4} />
                    <TextField size="small" label="Clauses it touches" value={clauses[i] ?? ""} onChange={(e) => setClauses(clauses.map((c, j) => (j === i ? e.target.value : c)))}
                      placeholder="Cl. 5.1, Cl. 17.5, Table 5" />
                    <Tooltip describeChild title="Remove the amendment"><IconButton aria-label={`Remove amendment ${a.no}`} onClick={() => {
                      setF({ ...f, amendments: f.amendments.filter((_, j) => j !== i) });
                      setClauses(clauses.filter((_, j) => j !== i));
                    }}><DeleteOutlined fontSize="small" /></IconButton></Tooltip>
                  </div>
                ))}
              </div>
            )}
          </div>
          <TextField label="Notes" value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} multiline minRows={2} maxRows={8}
            helperText="Where the copy is kept, what the office takes from it, a revision in draft" />
        </div>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!f.designation.trim() || !f.title.trim() || save.isPending}
          onClick={() => save.mutate(undefined, { onSuccess: (s) => { onClose(); onSaved?.(s); }, onError: (e) => notify((e as ApiError).message, "error") })}>
          {standard ? "Save" : "Add"}
        </Button>
      </DialogActions>
    </>
  );
}

/** The reader's own bookmark of a clause or a standard. */
export function BookmarkToggle({ standardId, clause, marked, label }: { standardId: string; clause: string; marked: boolean; label: string }) {
  const notify = useUi((s) => s.notify);
  const q = new URLSearchParams({ key: clause });
  const toggle = useInvalidatingMutation(() =>
    marked ? api<void>(`/standards/${standardId}/bookmark?${q}`, { method: "DELETE" }) : api<unknown>(`/standards/${standardId}/bookmark?${q}`, { method: "PUT", body: {} }));
  return (
    <Tooltip describeChild title={marked ? "Remove from my bookmarks" : "Add to my bookmarks"}>
      <IconButton size="small" aria-label={`${marked ? "Remove the bookmark of" : "Bookmark"} ${label}`} aria-pressed={marked}
        onClick={() => toggle.mutate(undefined, { onError: (e) => notify((e as ApiError).message, "error") })}>
        {marked ? <BookmarkOutlined fontSize="small" className="text-[var(--clp-accent)]" /> : <BookmarkBorderOutlined fontSize="small" />}
      </IconButton>
    </Tooltip>
  );
}
