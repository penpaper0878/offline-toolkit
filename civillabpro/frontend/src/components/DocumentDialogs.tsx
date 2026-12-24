import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import FormControlLabel from "@mui/material/FormControlLabel";
import MenuItem from "@mui/material/MenuItem";
import Radio from "@mui/material/Radio";
import RadioGroup from "@mui/material/RadioGroup";
import TextField from "@mui/material/TextField";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type ApiError } from "../api/client";
import { useDesigns, useDocuments, useElements, useInvalidatingMutation, useProjectFiles } from "../api/hooks";
import type { DocumentKind, DocumentRevision, RegisterDocument, RevisionInput, RevisionStatus, StoredFile } from "../api/types";
import { freeFiles, KINDS, STATUSES, statusRefusal, today } from "../lib/documents";
import { fmtBytes, refusals, uploadPath } from "../lib/files";
import { titleCase } from "../lib/format";
import { useUi } from "../stores/ui";

type Source = "file" | "upload" | "design";

/** A revision as the form holds it, before any file is sent. */
export interface RevisionDraft { source: Source; fileId: string; upload: File | null; designId: string; code: string; status: RevisionStatus; date: string; note: string }

export const blankRevision = (source: Source = "file"): RevisionDraft =>
  ({ source, fileId: "", upload: null, designId: "", code: "", status: "for_approval", date: today(), note: "" });

/** The revision to send, once a new file has been added to the project (``uploaded``). */
export function revisionInput(d: RevisionDraft, uploaded?: string): RevisionInput {
  const base = { status: d.status, revised_on: d.date || undefined, note: d.note, ...(d.code.trim() ? { code: d.code.trim() } : {}) };
  return d.source === "design" ? { ...base, design_id: d.designId } : { ...base, file_id: d.source === "upload" ? uploaded : d.fileId };
}

/** Why the chosen status cannot go with the chosen design's calculation, or null. */
function useRefusal(projectId: string, d: RevisionDraft): string | null {
  const designs = useDesigns(projectId);
  const design = d.source === "design" ? designs.data?.find((x) => x.id === d.designId) : undefined;
  return statusRefusal(d.status, design ? design.review_status === "approved" : null);
}

/** The fields of a revision: where it comes from (a file of the project, a new file, a design's calculation), its code, status,
 * date and what changed. */
function RevisionFields({ projectId, draft, set, nextCode }: { projectId: string; draft: RevisionDraft; set: (d: RevisionDraft) => void; nextCode: string }) {
  const files = useProjectFiles(projectId);
  const documents = useDocuments(projectId);
  const designs = useDesigns(projectId);
  const elements = useElements();
  const title = (type: string) => elements.data?.find((e) => e.type === type)?.title ?? titleCase(type);
  const free = freeFiles(files.data?.items ?? [], documents.data?.items ?? []);
  const refusal = useRefusal(projectId, draft);
  const tooBig = draft.upload && files.data ? refusals([draft.upload], files.data.max_size)[0] : undefined;
  return (
    <div className="flex flex-col gap-3">
      <RadioGroup row value={draft.source} onChange={(e) => set({ ...draft, source: e.target.value as Source })} aria-label="The revision is">
        <FormControlLabel value="file" control={<Radio size="small" />} label="A file of the project" />
        <FormControlLabel value="upload" control={<Radio size="small" />} label="A new file" />
        <FormControlLabel value="design" control={<Radio size="small" />} label="A design's calculation" />
      </RadioGroup>
      {draft.source === "file" && (
        <TextField select label="File" value={draft.fileId} onChange={(e) => set({ ...draft, fileId: e.target.value })}
          helperText={free.length ? "A file is one revision of one document; files already in the register are not offered." : "Every file of the project is in the register already: add a new file."}>
          {free.map((f) => <MenuItem key={f.id} value={f.id}>{f.name} ({fmtBytes(f.size)})</MenuItem>)}
        </TextField>
      )}
      {draft.source === "upload" && (
        <div className="flex flex-col gap-1">
          <input type="file" aria-label="New file" onChange={(e) => set({ ...draft, upload: e.target.files?.[0] ?? null })} />
          <span className={`text-[12px] ${tooBig ? "text-[var(--clp-bad)]" : "text-[var(--clp-ink-3)]"}`}>
            {tooBig ?? "It is added to the project's files, then kept as this revision."}
          </span>
        </div>
      )}
      {draft.source === "design" && (
        <TextField select label="Design" value={draft.designId} onChange={(e) => set({ ...draft, designId: e.target.value })}
          disabled={designs.data?.length === 0} error={designs.data?.length === 0}
          helperText={designs.data?.length === 0 ? "The project has no saved designs yet."
            : "Its calculation report at its current revision is kept as a PDF; revising the design later leaves this revision as it was."}>
          {(designs.data ?? []).map((x) => (
            <MenuItem key={x.id} value={x.id}>{title(x.element_type)} {x.name}, R{x.revision} ({x.review_status === "approved" ? "approved" : "not approved"})</MenuItem>
          ))}
        </TextField>
      )}
      <div className="grid grid-cols-3 gap-3">
        <TextField label="Revision code" value={draft.code} onChange={(e) => set({ ...draft, code: e.target.value })} placeholder={nextCode || "Enter it"}
          helperText={nextCode ? `Empty: ${nextCode}` : "The codes so far need one entered"} slotProps={{ htmlInput: { maxLength: 12 } }} />
        <TextField select label="Status" value={draft.status} onChange={(e) => set({ ...draft, status: e.target.value as RevisionStatus })}
          error={!!refusal} helperText={refusal ?? " "}>
          {Object.entries(STATUSES).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
        </TextField>
        <TextField label="Date" type="date" value={draft.date} onChange={(e) => set({ ...draft, date: e.target.value })} slotProps={{ inputLabel: { shrink: true } }} />
      </div>
      <TextField label="What changed" value={draft.note} onChange={(e) => set({ ...draft, note: e.target.value })} multiline minRows={2}
        placeholder="e.g. Grid C moved 300 mm east; beam B4 deepened to 600 mm" slotProps={{ htmlInput: { maxLength: 4000 } }} />
    </div>
  );
}

function ready(d: RevisionDraft, maxSize: number | undefined): boolean {
  if (d.source === "file") return !!d.fileId;
  if (d.source === "design") return !!d.designId;
  return !!d.upload && maxSize !== undefined && refusals([d.upload], maxSize).length === 0;
}

/** Adds a chosen new file to the project's files first, when the revision is one. */
function useSendRevision(projectId: string) {
  const files = useProjectFiles(projectId);
  return async (d: RevisionDraft, send: (input: RevisionInput) => Promise<unknown>) => {
    let uploaded: string | undefined;
    if (d.source === "upload" && d.upload) uploaded = (await api<StoredFile>(uploadPath(projectId, d.upload.name), { method: "POST", file: d.upload })).id;
    try {
      return await send(revisionInput(d, uploaded));
    } catch (e) {
      const err = e as ApiError;
      if (uploaded) err.message = `${err.message} The file was added to the project's files and stays there.`;
      throw err;
    } finally {
      if (uploaded) void files.refetch();
    }
  };
}

export function RegisterDialog({ open, onClose, projectId }: { open: boolean; onClose: () => void; projectId: string }) {
  return <Dialog open={open} onClose={onClose} maxWidth="md" fullWidth aria-label="Register a document">{open && <RegisterBody onClose={onClose} projectId={projectId} />}</Dialog>;
}

/** Mounts each time the dialog opens, so it starts empty. */
function RegisterBody({ onClose, projectId }: { onClose: () => void; projectId: string }) {
  const notify = useUi((s) => s.notify);
  const navigate = useNavigate();
  const documents = useDocuments(projectId);
  const files = useProjectFiles(projectId);
  const [kind, setKind] = useState<DocumentKind>("drawing");
  const [number, setNumber] = useState("");
  const [title, setTitle] = useState("");
  const [rev, setRev] = useState<RevisionDraft>(blankRevision());
  const sendRevision = useSendRevision(projectId);
  const save = useInvalidatingMutation(() => sendRevision(rev, (revision) =>
    api<RegisterDocument>(`/projects/${projectId}/documents`, { method: "POST", body: { number: number.trim() || undefined, title: title.trim(), kind, revision } })));
  const suggested = documents.data?.suggested[kind] ?? "";
  const refused = !!useRefusal(projectId, rev);
  return (
    <>
      <DialogTitle>Register a document</DialogTitle>
      <DialogContent>
        <div className="flex flex-col gap-3 pt-2">
          <div className="grid grid-cols-3 gap-3">
            <TextField select label="Kind" value={kind} onChange={(e) => {
              const k = e.target.value as DocumentKind;
              setKind(k);
              if (k === "calculation" && rev.source === "file" && !rev.fileId) setRev({ ...rev, source: "design" });
            }}>
              {Object.entries(KINDS).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
            </TextField>
            <TextField label="Number" value={number} onChange={(e) => setNumber(e.target.value)} placeholder={suggested}
              helperText={suggested ? `Empty: ${suggested}` : " "} slotProps={{ htmlInput: { maxLength: 60 } }} />
            <TextField label="Title" value={title} onChange={(e) => setTitle(e.target.value)} autoFocus slotProps={{ htmlInput: { maxLength: 300 } }} />
          </div>
          <h3 className="m-0 text-[12.5px] font-semibold">First revision</h3>
          <RevisionFields projectId={projectId} draft={rev} set={setRev} nextCode="R0" />
        </div>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!title.trim() || refused || !ready(rev, files.data?.max_size) || save.isPending} onClick={() => save.mutate(undefined, {
          onSuccess: (d) => { notify(`${(d as RegisterDocument).number} registered`, "success"); onClose(); navigate(`/documents/${(d as RegisterDocument).id}`); },
          onError: (e) => notify((e as ApiError).message, "error"),
        })}>{save.isPending ? "Registering" : "Register"}</Button>
      </DialogActions>
    </>
  );
}

export function RevisionDialog({ open, onClose, document }: { open: boolean; onClose: () => void; document: RegisterDocument }) {
  return <Dialog open={open} onClose={onClose} maxWidth="md" fullWidth aria-label="Add a revision">{open && <RevisionBody onClose={onClose} document={document} />}</Dialog>;
}

function RevisionBody({ onClose, document: doc }: { onClose: () => void; document: RegisterDocument }) {
  const notify = useUi((s) => s.notify);
  const files = useProjectFiles(doc.project_id);
  const src = doc.current.source;
  // a calculation is revised from its design again, by default; a drawing from another file
  const [rev, setRev] = useState<RevisionDraft>({ ...blankRevision(src.kind === "design" ? "design" : "file"), designId: src.kind === "design" ? src.design_id : "" });
  const refused = !!useRefusal(doc.project_id, rev);
  const sendRevision = useSendRevision(doc.project_id);
  const save = useInvalidatingMutation(() => sendRevision(rev, (revision) => api<RegisterDocument>(`/documents/${doc.id}/revisions`, { method: "POST", body: revision })));
  return (
    <>
      <DialogTitle>Revise {doc.number}</DialogTitle>
      <DialogContent>
        <div className="flex flex-col gap-3 pt-2">
          <p className="m-0 text-[12.5px] text-[var(--clp-ink-2)]">{doc.title}. Now at {doc.current.code}, {STATUSES[doc.current.status].toLowerCase()}; that revision becomes superseded.</p>
          <RevisionFields projectId={doc.project_id} draft={rev} set={setRev} nextCode={doc.next_code} />
        </div>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!ready(rev, files.data?.max_size) || refused || (!rev.code.trim() && !doc.next_code) || save.isPending}
          onClick={() => save.mutate(undefined, {
            onSuccess: () => { notify(`${doc.number} revised`, "success"); onClose(); },
            onError: (e) => notify((e as ApiError).message, "error"),
          })}>{save.isPending ? "Adding" : "Add the revision"}</Button>
      </DialogActions>
    </>
  );
}

export function EditDocumentDialog({ open, onClose, document }: { open: boolean; onClose: () => void; document: RegisterDocument }) {
  return <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth aria-label="Edit the document">{open && <EditDocumentBody onClose={onClose} document={document} />}</Dialog>;
}

function EditDocumentBody({ onClose, document: doc }: { onClose: () => void; document: RegisterDocument }) {
  const notify = useUi((s) => s.notify);
  const [number, setNumber] = useState(doc.number);
  const [title, setTitle] = useState(doc.title);
  const [kind, setKind] = useState<DocumentKind>(doc.kind);
  const save = useInvalidatingMutation(() => api<RegisterDocument>(`/documents/${doc.id}`, { method: "PATCH", body: { number: number.trim(), title: title.trim(), kind } }));
  const changed = number.trim() !== doc.number || title.trim() !== doc.title || kind !== doc.kind;
  return (
    <>
      <DialogTitle>Edit {doc.number}</DialogTitle>
      <DialogContent>
        <div className="flex flex-col gap-3 pt-2">
          <TextField label="Number" value={number} onChange={(e) => setNumber(e.target.value)} disabled={doc.sent}
            helperText={doc.sent ? "It went out on a transmittal, so its number stays as it was sent." : " "} slotProps={{ htmlInput: { maxLength: 60 } }} />
          <TextField label="Title" value={title} onChange={(e) => setTitle(e.target.value)} slotProps={{ htmlInput: { maxLength: 300 } }} />
          <TextField select label="Kind" value={kind} onChange={(e) => setKind(e.target.value as DocumentKind)}>
            {Object.entries(KINDS).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
          </TextField>
        </div>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!changed || !number.trim() || !title.trim() || save.isPending} onClick={() => save.mutate(undefined, {
          onSuccess: () => { notify("Document updated", "success"); onClose(); }, onError: (e) => notify((e as ApiError).message, "error"),
        })}>Save</Button>
      </DialogActions>
    </>
  );
}

export function EditRevisionDialog({ revision, onClose, documentNumber }: { revision: DocumentRevision | null; onClose: () => void; documentNumber: string }) {
  return (
    <Dialog open={!!revision} onClose={onClose} maxWidth="sm" fullWidth aria-label="Edit the revision">
      {revision && <EditRevisionBody revision={revision} onClose={onClose} documentNumber={documentNumber} />}
    </Dialog>
  );
}

function EditRevisionBody({ revision: r, onClose, documentNumber }: { revision: DocumentRevision; onClose: () => void; documentNumber: string }) {
  const notify = useUi((s) => s.notify);
  const [status, setStatus] = useState<RevisionStatus>(r.status);
  const [date, setDate] = useState(r.revised_on);
  const [note, setNote] = useState(r.note);
  const save = useInvalidatingMutation(() => api<RegisterDocument>(`/document-revisions/${r.id}`, { method: "PATCH", body: { status, revised_on: date, note } }));
  const refusal = statusRefusal(status, r.source.kind === "design" ? r.source.review_status === "approved" : null);
  const changed = status !== r.status || date !== r.revised_on || note !== r.note;
  return (
    <>
      <DialogTitle>Edit {documentNumber} {r.code}</DialogTitle>
      <DialogContent>
        <div className="flex flex-col gap-3 pt-2">
          <p className="m-0 text-[12.5px] text-[var(--clp-ink-2)]">Until it goes out on a transmittal; its code and file stay. For another file, add a revision.</p>
          <div className="grid grid-cols-2 gap-3">
            <TextField select label="Status" value={status} onChange={(e) => setStatus(e.target.value as RevisionStatus)} error={!!refusal} helperText={refusal ?? " "}>
              {Object.entries(STATUSES).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
            </TextField>
            <TextField label="Date" type="date" value={date} onChange={(e) => setDate(e.target.value)} slotProps={{ inputLabel: { shrink: true } }} />
          </div>
          <TextField label="What changed" value={note} onChange={(e) => setNote(e.target.value)} multiline minRows={2} slotProps={{ htmlInput: { maxLength: 4000 } }} />
        </div>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!changed || !!refusal || !date || save.isPending} onClick={() => save.mutate(undefined, {
          onSuccess: () => { notify("Revision updated", "success"); onClose(); }, onError: (e) => notify((e as ApiError).message, "error"),
        })}>Save</Button>
      </DialogActions>
    </>
  );
}
