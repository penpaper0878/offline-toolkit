import AttachFileOutlined from "@mui/icons-material/AttachFileOutlined";
import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
import EditOutlined from "@mui/icons-material/EditOutlined";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import IconButton from "@mui/material/IconButton";
import TextField from "@mui/material/TextField";
import Tooltip from "@mui/material/Tooltip";
import { useQueryClient } from "@tanstack/react-query";
import { type DragEvent, useRef, useState } from "react";
import { api, type ApiError, download } from "../api/client";
import { useInvalidatingMutation, useProjectFiles } from "../api/hooks";
import type { StoredFile } from "../api/types";
import { fmtDate, timeAgo } from "../lib/format";
import { filesSummary, fmtBytes, refusals, uploadPath } from "../lib/files";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";
import { Card, Empty } from "./Card";

/** The project's files (PLAT-012): drawings, soil reports, letters and site photographs kept with the project. Files are added by
 * choosing them or dropping them on the card, one request each; a file the server would refuse (empty, too large) is not sent. */
export function ProjectFiles({ projectId }: { projectId: string }) {
  const files = useProjectFiles(projectId);
  const can = useAuth((s) => s.can);
  const notify = useUi((s) => s.notify);
  const qc = useQueryClient();
  const picker = useRef<HTMLInputElement>(null);
  const [progress, setProgress] = useState<string | null>(null);
  const [over, setOver] = useState(false);
  const [editing, setEditing] = useState<StoredFile | null>(null);
  const writable = can("file:write");
  const fail = (e: unknown) => notify((e as ApiError).message, "error");
  const remove = useInvalidatingMutation((f: StoredFile) => api<void>(`/files/${f.id}`, { method: "DELETE" }));

  const add = async (chosen: File[]) => {
    if (!files.data || chosen.length === 0) return;
    const refused = refusals(chosen, files.data.max_size);
    const sendable = chosen.filter((f) => f.size > 0 && f.size <= files.data!.max_size);
    let added = 0;
    try {
      for (const [i, f] of sendable.entries()) {
        setProgress(sendable.length > 1 ? `Adding ${i + 1} of ${sendable.length}` : `Adding ${f.name}`);
        await api<StoredFile>(uploadPath(projectId, f.name), { method: "POST", file: f });
        added += 1;
      }
    } catch (e) {
      refused.push((e as ApiError).message);
    } finally {
      setProgress(null);
      if (picker.current) picker.current.value = "";
      if (added) await qc.invalidateQueries({ queryKey: ["files", projectId] });
    }
    if (refused.length) notify(`${added ? `${added} added. ` : ""}Not added: ${refused.join(" ")}`, "error");
    else if (added) notify(added === 1 ? `${sendable[0].name} added` : `${added} files added`, "success");
  };

  const drop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    if (writable && !progress) void add(Array.from(e.dataTransfer.files));
  };

  return (
    <div onDragOver={(e) => { if (writable) { e.preventDefault(); setOver(true); } }} onDragLeave={() => setOver(false)} onDrop={drop}>
      <Card
        title="Files"
        className={`mt-3 ${over ? "outline-2 outline-dashed outline-[var(--clp-accent)]" : ""}`}
        action={writable && (
          <>
            <input ref={picker} type="file" multiple hidden aria-label="Files to add" onChange={(e) => void add(Array.from(e.target.files ?? []))} />
            <Button variant="contained" startIcon={<AttachFileOutlined />} disabled={!!progress || !files.data} onClick={() => picker.current?.click()}>
              {progress ?? "Add files"}
            </Button>
          </>
        )}
      >
        {files.error ? <div className="p-4 text-[var(--clp-bad)]" role="alert">{(files.error as Error).message}</div>
          : !files.data ? <div className="p-4 text-[var(--clp-ink-3)]">Loading files</div>
          : files.data.items.length === 0 ? (
            <Empty title="No files in this project yet">
              <span>Keep drawings, soil reports, letters and site photographs with the project{writable ? ": add them here or drop them on this card" : ""}. Up to {fmtBytes(files.data.max_size)} a file.</span>
            </Empty>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-[13px] border-collapse">
                  <thead>
                    <tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                      <th className="py-2 px-3 font-semibold">File</th><th className="py-2 px-2 font-semibold">Description</th>
                      <th className="py-2 px-2 font-semibold text-right">Size</th><th className="py-2 px-2 font-semibold">Added by</th>
                      <th className="py-2 px-2 font-semibold">Added</th><th className="py-2 px-3" />
                    </tr>
                  </thead>
                  <tbody>
                    {files.data.items.map((f) => (
                      <tr key={f.id} className="border-b border-[var(--clp-border)] last:border-0 hover:bg-[var(--clp-panel-2)]">
                        <td className="py-1.5 px-3 max-w-[360px]">
                          <button type="button" aria-label={`Download ${f.name}`} title={`Download ${f.name}`} onClick={() => download(`/files/${f.id}/content`, f.name).catch(fail)}
                            className="font-semibold text-[var(--clp-accent)] bg-transparent border-0 p-0 cursor-pointer hover:underline text-left break-all">{f.name}</button>
                        </td>
                        <td className="py-1.5 px-2 text-[var(--clp-ink-2)] whitespace-pre-line">{f.description}</td>
                        <td className="py-1.5 px-2 text-right num whitespace-nowrap">{fmtBytes(f.size)}</td>
                        <td className="py-1.5 px-2 text-[var(--clp-ink-2)]">{f.uploaded_by_name}</td>
                        <td className="py-1.5 px-2 text-[var(--clp-ink-2)] whitespace-nowrap" title={fmtDate(f.created_at)}>{timeAgo(f.created_at)}</td>
                        <td className="py-1.5 px-3 text-right whitespace-nowrap">
                          {writable && (
                            <>
                              <Tooltip title="Rename or describe"><IconButton aria-label={`Edit ${f.name}`} onClick={() => setEditing(f)}><EditOutlined fontSize="small" /></IconButton></Tooltip>
                              <Tooltip title="Delete file"><IconButton aria-label={`Delete ${f.name}`} onClick={() => {
                                if (window.confirm(`Delete ${f.name}? It cannot be brought back except from a backup.`)) {
                                  remove.mutate(f, { onSuccess: () => notify(`${f.name} deleted`, "success"), onError: fail });
                                }
                              }}><DeleteOutlined fontSize="small" /></IconButton></Tooltip>
                            </>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="m-0 px-3 py-2 text-[12px] text-[var(--clp-ink-3)] border-t border-[var(--clp-border)]">{filesSummary(files.data)}</p>
            </>
          )}
      </Card>
      <Dialog open={!!editing} onClose={() => setEditing(null)} maxWidth="sm" fullWidth aria-label="Edit file">
        {editing && <EditFile file={editing} onClose={() => setEditing(null)} />}
      </Dialog>
    </div>
  );
}

/** Mounts each time the dialog opens, so it starts from the file as it is. */
export function EditFile({ file, onClose }: { file: StoredFile; onClose: () => void }) {
  const notify = useUi((s) => s.notify);
  const [name, setName] = useState(file.name);
  const [description, setDescription] = useState(file.description);
  const save = useInvalidatingMutation(() => api<StoredFile>(`/files/${file.id}`, { method: "PATCH", body: { name: name.trim(), description } }));
  const changed = name.trim() !== file.name || description !== file.description;
  return (
    <>
      <DialogTitle>Edit file</DialogTitle>
      <DialogContent>
        <div className="flex flex-col gap-3 pt-1">
          <TextField label="Name" value={name} onChange={(e) => setName(e.target.value)} autoFocus slotProps={{ htmlInput: { maxLength: 255 } }} />
          <TextField label="Description" value={description} onChange={(e) => setDescription(e.target.value)} multiline minRows={2}
            placeholder="e.g. Soil investigation by the consultant, bore holes BH1 to BH4" slotProps={{ htmlInput: { maxLength: 2000 } }} />
          <p className="m-0 text-[12px] text-[var(--clp-ink-3)]">{fmtBytes(file.size)}, added by {file.uploaded_by_name || "someone no longer listed"} on {fmtDate(file.created_at)}. The contents do not change; add a new version as a file of its own.</p>
        </div>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!name.trim() || !changed || save.isPending} onClick={() => save.mutate(undefined, {
          onSuccess: () => { notify("File updated", "success"); onClose(); }, onError: (e) => notify((e as ApiError).message, "error"),
        })}>Save</Button>
      </DialogActions>
    </>
  );
}
