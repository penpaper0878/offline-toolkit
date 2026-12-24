import AddOutlined from "@mui/icons-material/AddOutlined";
import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
import EditOutlined from "@mui/icons-material/EditOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import IconButton from "@mui/material/IconButton";
import Tooltip from "@mui/material/Tooltip";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type ApiError, download } from "../api/client";
import { useDocument, useInvalidatingMutation, useProject } from "../api/hooks";
import type { DocumentRevision, RegisterDocument } from "../api/types";
import { Card, PageHeader } from "../components/Card";
import { EditDocumentDialog, EditRevisionDialog, RevisionDialog } from "../components/DocumentDialogs";
import { KINDS, sourceText, STATUSES } from "../lib/documents";
import { fmtBytes } from "../lib/files";
import { fmtDate } from "../lib/format";
import { useTab } from "../shell/hooks";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";

const th = "py-2 px-2 font-semibold";
const td = "py-1.5 px-2 align-top";

/** One document of the register (PLAT-013): its revisions, newest first, each with its file and where it was sent. */
export function DocumentPage() {
  const { documentId } = useParams();
  const doc = useDocument(documentId);
  const project = useProject(doc.data?.project_id);
  const can = useAuth((s) => s.can);
  const notify = useUi((s) => s.notify);
  const navigate = useNavigate();
  const [revising, setRevising] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editingRev, setEditingRev] = useState<DocumentRevision | null>(null);
  useTab(doc.data ? `${doc.data.number} ${doc.data.title}` : undefined);
  const fail = (e: unknown) => notify((e as ApiError).message, "error");
  const remove = useInvalidatingMutation((id: string) => api<void>(`/documents/${id}`, { method: "DELETE" }), (id) => ["document", id]);
  const removeRev = useInvalidatingMutation((id: string) => api<RegisterDocument>(`/document-revisions/${id}`, { method: "DELETE" }));

  if (doc.error) return <div className="p-6 text-[var(--clp-bad)]" role="alert">{(doc.error as Error).message} <Link to="/projects">Back to projects</Link></div>;
  if (!doc.data) return <div className="p-6 text-[var(--clp-ink-3)]">Loading the document</div>;
  const d = doc.data;
  const write = can("document:write");
  const back = `/projects/${d.project_id}`;

  return (
    <div className="p-5 max-w-[1400px] mx-auto flex flex-col gap-3">
      <PageHeader title={`${d.number} ${d.title}`}
        subtitle={`${KINDS[d.kind]}, at ${d.current.code}: ${STATUSES[d.current.status].toLowerCase()}.${project.data ? ` Project ${project.data.code}, ${project.data.name}.` : ""}`}>
        <Button component={Link} to={back}>Project</Button>
        {write && <Button startIcon={<EditOutlined />} onClick={() => setEditing(true)}>Edit</Button>}
        {write && !d.sent && (
          <Tooltip describeChild title="Its revisions go from the register; their files stay among the project's files">
            <Button color="error" startIcon={<DeleteOutlined />} onClick={() => {
              if (window.confirm(`Delete ${d.number} and its ${d.revisions.length} revision(s) from the register? The files stay with the project.`)) {
                remove.mutate(d.id, { onSuccess: () => { notify(`${d.number} deleted`, "success"); navigate(back); }, onError: fail });
              }
            }}>Delete</Button>
          </Tooltip>
        )}
        {write && <Button variant="contained" startIcon={<AddOutlined />} onClick={() => setRevising(true)}>Add revision</Button>}
      </PageHeader>
      {d.sent && <Alert severity="info">It has gone out on a transmittal: its number is fixed, and what was sent stays in the register as it was sent.</Alert>}

      <Card title="Revisions">
        <div className="overflow-x-auto">
          <table className="w-full text-[13px] border-collapse" aria-label="Revisions">
            <thead>
              <tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                <th className={`${th} pl-3`}>Rev.</th><th className={th}>Status</th><th className={th}>Date</th><th className={th}>What changed</th>
                <th className={th}>File</th><th className={th}>From</th><th className={th}>Recorded by</th><th className={th}>Sent on</th><th className={`${th} pr-3`} />
              </tr>
            </thead>
            <tbody>
              {d.revisions.map((r, k) => {
                const unsent = r.sent.length === 0;
                return (
                  <tr key={r.id} className={`border-b border-[var(--clp-border)] last:border-0 ${r.current ? "" : "text-[var(--clp-ink-2)]"}`}>
                    <td className={`${td} pl-3 whitespace-nowrap`}>
                      <span className="font-semibold num">{r.code}</span>
                      <span className={`ml-1.5 text-[11px] ${r.current ? "text-[var(--clp-ok)] font-semibold" : "text-[var(--clp-ink-3)]"}`}>{r.current ? "current" : "superseded"}</span>
                    </td>
                    <td className={td}>{STATUSES[r.status]}</td>
                    <td className={`${td} whitespace-nowrap`}>{fmtDate(r.revised_on)}</td>
                    <td className={`${td} whitespace-pre-line`}>{r.note || <span className="text-[var(--clp-ink-3)]">-</span>}</td>
                    <td className={`${td} max-w-[280px]`}>
                      <button type="button" aria-label={`Download ${r.file.name}`} onClick={() => download(`/files/${r.file.id}/content`, r.file.name).catch(fail)}
                        className="text-[var(--clp-accent)] bg-transparent border-0 p-0 cursor-pointer hover:underline text-left break-all">{r.file.name}</button>
                      <div className="text-[11px] text-[var(--clp-ink-3)]">{fmtBytes(r.file.size)}</div>
                    </td>
                    <td className={td}>{sourceText(r.source)}</td>
                    <td className={td}>{r.created_by_name}</td>
                    <td className={td}>
                      {unsent ? <span className="text-[var(--clp-ink-3)]">Not sent</span> : r.sent.map((s) => (
                        <div key={s.transmittal_id}><Link to={`/transmittals/${s.transmittal_id}`} className="text-[var(--clp-accent)] no-underline hover:underline">{s.reference}</Link>
                          <span className="text-[11px] text-[var(--clp-ink-3)]"> {fmtDate(s.issued_at)}</span></div>
                      ))}
                    </td>
                    <td className={`${td} pr-3 text-right whitespace-nowrap`}>
                      {write && unsent && (
                        <Tooltip title="Change its status, date or note"><IconButton aria-label={`Edit ${r.code}`} onClick={() => setEditingRev(r)}><EditOutlined fontSize="small" /></IconButton></Tooltip>
                      )}
                      {write && unsent && k === 0 && d.revisions.length > 1 && (
                        <Tooltip title="Delete this revision; its file stays with the project"><IconButton aria-label={`Delete ${r.code}`} onClick={() => {
                          if (window.confirm(`Delete revision ${r.code} of ${d.number}? ${d.revisions[1].code} becomes current again.`)) {
                            removeRev.mutate(r.id, { onSuccess: () => notify(`${r.code} deleted`, "success"), onError: fail });
                          }
                        }}><DeleteOutlined fontSize="small" /></IconButton></Tooltip>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="m-0 px-3 py-2 text-[12px] text-[var(--clp-ink-3)] border-t border-[var(--clp-border)]">
          Registered by {d.created_by_name || "someone no longer listed"}. A revision's file is kept while the register holds it; a design's calculation is kept as its report was
          when the revision was recorded.
        </p>
      </Card>

      <RevisionDialog open={revising} onClose={() => setRevising(false)} document={d} />
      <EditDocumentDialog open={editing} onClose={() => setEditing(false)} document={d} />
      <EditRevisionDialog revision={editingRev} onClose={() => setEditingRev(null)} documentNumber={d.number} />
    </div>
  );
}
