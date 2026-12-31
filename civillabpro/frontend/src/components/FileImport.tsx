import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import { api, ApiError } from "../api/client";
import type { FileFormat, FileRead } from "../api/types";

/** The most text a file read may hold, as the server takes it: more than any network the design takes. */
export const MOST_TEXT = 20_000_000;

/** A file's text: UTF-8 where it is, else Windows-1252, the code page EPANET writes on a Windows computer set to English. */
export async function readText(file: Blob): Promise<string> {
  const bytes = await file.arrayBuffer();
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder("windows-1252").decode(bytes);
  }
}

/** What reading a file came to: the inputs it gave, or why it could not be taken (each item the server named). */
export type FileOutcome = { format: FileFormat; name: string } & ({ read: FileRead } | { refused: string[] });

/** Read a file into an element's inputs through the server (D96): nothing is saved, the caller merges the values. A file the server
 * refuses comes back as its reasons; any other failure is thrown. */
export async function importFile(elementType: string, format: FileFormat, file: File): Promise<FileOutcome> {
  if (file.size > MOST_TEXT) {
    return { format, name: file.name, refused: [`${file.name} is larger than ${MOST_TEXT / 1e6} MB: more than any network the design takes.`] };
  }
  const text = await readText(file);
  try {
    const read = await api<FileRead>(`/structural/${elementType}/import/${format.format}`, { method: "POST", body: { name: file.name, text } });
    return { format, name: file.name, read };
  } catch (e) {
    if (e instanceof ApiError && e.status === 422) {
      const items = e.details.map((d) => d.message).filter(Boolean);
      return { format, name: file.name, refused: items.length ? items : [e.message] };
    }
    throw e;
  }
}

/** What a file gave, shown once it is read: what was read and what was left out or taken otherwise; or why it could not be taken. */
export function FileImportDialog({ outcome, onClose }: { outcome: FileOutcome; onClose: () => void }) {
  const ok = "read" in outcome;
  return (
    <Dialog open onClose={onClose} maxWidth="sm" fullWidth aria-labelledby="file-import-title">
      <DialogTitle id="file-import-title" sx={{ fontSize: 15, fontWeight: 600 }}>
        {ok ? `${outcome.format.title} read` : `${outcome.name} was not read`}
      </DialogTitle>
      <DialogContent dividers className="text-[13px]">
        {ok ? (
          <>
            <p className="mt-0">The inputs the file holds are in the editor; the others are as they were. Check them, then save to keep them as a revision.</p>
            <ul className="m-0 pl-5" aria-label="What was read">{outcome.read.summary.map((line) => <li key={line}>{line}</li>)}</ul>
            {outcome.read.notes.length > 0 && (
              <>
                <h3 className="mt-3 mb-1 text-[12.5px] font-semibold">Notes</h3>
                <ul className="m-0 pl-5 text-[var(--clp-ink-2)]" aria-label="Notes on the file">{outcome.read.notes.map((n) => <li key={n}>{n}</li>)}</ul>
              </>
            )}
          </>
        ) : (
          <>
            <p className="mt-0">The file cannot be taken as it is: nothing was changed.</p>
            <ul className="m-0 pl-5 text-[var(--clp-bad)]" aria-label="Why the file was not read" role="alert">{outcome.refused.map((m) => <li key={m}>{m}</li>)}</ul>
          </>
        )}
      </DialogContent>
      <DialogActions><Button onClick={onClose} variant={ok ? "contained" : "text"}>Close</Button></DialogActions>
    </Dialog>
  );
}
