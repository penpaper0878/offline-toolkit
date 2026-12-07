import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
import EditOutlined from "@mui/icons-material/EditOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import IconButton from "@mui/material/IconButton";
import TextField from "@mui/material/TextField";
import Tooltip from "@mui/material/Tooltip";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type ApiError } from "../api/client";
import { useInvalidatingMutation, useStandardClause } from "../api/hooks";
import type { ClauseDetail, StandardNote } from "../api/types";
import { Card, Empty, PageHeader } from "../components/Card";
import { BookmarkToggle, outOfForce, StandardStatusChip } from "../components/Standards";
import { ReviewChip, StatusChip } from "../components/Status";
import { fmtDate, timeAgo } from "../lib/format";
import { useTab } from "../shell/hooks";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";

const th = "py-2 px-2 font-semibold";
const td = "py-1.5 px-2";

function EntryDialog({ open, onClose, c }: { open: boolean; onClose: () => void; c: ClauseDetail }) {
  return <Dialog open={open} onClose={onClose} maxWidth="md" fullWidth aria-label={`Entry for ${c.clause}`}><EntryForm onClose={onClose} c={c} /></Dialog>;
}

/** Mounts each time the dialog opens, so it starts from the entry as saved. */
function EntryForm({ onClose, c }: { onClose: () => void; c: ClauseDetail }) {
  const notify = useUi((s) => s.notify);
  const [title, setTitle] = useState(c.title);
  const [summary, setSummary] = useState(c.summary);
  const save = useInvalidatingMutation(() => api<ClauseDetail>(`/standards/${c.standard.id}/clause?${new URLSearchParams({ key: c.clause })}`,
    { method: "PUT", body: { title, summary } }));
  return (
    <>
      <DialogTitle>{c.standard.key}, {c.clause}: your entry</DialogTitle>
      <DialogContent>
        <div className="flex flex-col gap-3 pt-1">
          <TextField label="Title" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="The clause's heading, as your office refers to it" />
          <TextField label="Summary" value={summary} onChange={(e) => setSummary(e.target.value)} multiline minRows={5} maxRows={18}
            helperText="Your own words, or text you hold a licence for. Leave both empty to remove the entry." />
        </div>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={save.isPending}
          onClick={() => save.mutate(undefined, { onSuccess: onClose, onError: (e) => notify((e as ApiError).message, "error") })}>Save</Button>
      </DialogActions>
    </>
  );
}

/** The private note on a bookmark. Keyed by the clause, so it starts from that clause's note as saved. */
function BookmarkNote({ standardId, clause, note }: { standardId: string; clause: string; note: string }) {
  const notify = useUi((s) => s.notify);
  const [mark, setMark] = useState(note);
  const save = useInvalidatingMutation(() => api<unknown>(`/standards/${standardId}/bookmark?${new URLSearchParams({ key: clause })}`, { method: "PUT", body: { note: mark } }));
  return (
    <Card title="My bookmark">
      <div className="p-3 flex gap-2 items-center">
        <TextField size="small" value={mark} onChange={(e) => setMark(e.target.value)} placeholder="A private note on the bookmark" slotProps={{ htmlInput: { "aria-label": "Bookmark note" } }} className="flex-1" />
        <Button size="small" disabled={mark === note || save.isPending} onClick={() => save.mutate(undefined, { onError: (e) => notify((e as ApiError).message, "error") })}>Save</Button>
      </div>
    </Card>
  );
}

function Note({ n }: { n: StandardNote }) {
  const can = useAuth((s) => s.can);
  const notify = useUi((s) => s.notify);
  const [editing, setEditing] = useState(false);
  const [body, setBody] = useState(n.body);
  const fail = (e: unknown) => notify((e as ApiError).message, "error");
  const save = useInvalidatingMutation(() => api<StandardNote>(`/standards/notes/${n.id}`, { method: "PATCH", body: { body } }));
  const remove = useInvalidatingMutation(() => api<void>(`/standards/notes/${n.id}`, { method: "DELETE" }));
  return (
    <li className="px-3 py-2 border-b border-[var(--clp-border)] last:border-0">
      <div className="flex items-center gap-2 text-[11.5px] text-[var(--clp-ink-3)]">
        <b className="text-[var(--clp-ink-2)]">{n.author_name}</b>
        <span title={fmtDate(n.created_at)}>{timeAgo(n.created_at)}{Date.parse(n.updated_at) - Date.parse(n.created_at) > 1000 ? ", edited" : ""}</span>
        <span className="ml-auto flex">
          {n.mine && can("standards:note") && !editing && <Tooltip describeChild title="Edit the note"><IconButton size="small" aria-label="Edit the note" onClick={() => { setBody(n.body); setEditing(true); }}><EditOutlined fontSize="small" /></IconButton></Tooltip>}
          {(n.mine ? can("standards:note") : can("standards:manage")) && (
            <Tooltip describeChild title="Delete the note"><IconButton size="small" aria-label="Delete the note" onClick={() => {
              if (window.confirm(`Delete the note by ${n.author_name}?`)) remove.mutate(undefined, { onError: fail });
            }}><DeleteOutlined fontSize="small" /></IconButton></Tooltip>)}
        </span>
      </div>
      {editing ? (
        <div className="flex flex-col gap-1.5 mt-1">
          <TextField value={body} onChange={(e) => setBody(e.target.value)} multiline minRows={2} size="small" slotProps={{ htmlInput: { "aria-label": "Note" } }} />
          <div className="flex gap-1.5 justify-end">
            <Button size="small" onClick={() => setEditing(false)}>Cancel</Button>
            <Button size="small" variant="contained" disabled={!body.trim() || save.isPending}
              onClick={() => save.mutate(undefined, { onSuccess: () => setEditing(false), onError: fail })}>Save</Button>
          </div>
        </div>
      ) : <div className="mt-0.5 text-[13px] whitespace-pre-wrap">{n.body}</div>}
    </li>
  );
}

export function ClausePage() {
  const { standardId, clause = "" } = useParams();
  const c = useStandardClause(standardId, clause);
  const label = c.data ? `${c.data.standard.key}, ${c.data.clause}` : undefined;
  useTab(label);
  const can = useAuth((s) => s.can);
  const notify = useUi((s) => s.notify);
  const [editing, setEditing] = useState(false);
  const [note, setNote] = useState("");
  const fail = (e: unknown) => notify((e as ApiError).message, "error");
  const add = useInvalidatingMutation(() => api<StandardNote>(`/standards/${standardId}/notes`, { method: "POST", body: { clause: c.data?.clause ?? "", body: note } }));

  if (c.error) return <div className="p-8">{(c.error as ApiError).message} <Link to={standardId ? `/standards/${standardId}` : "/standards"}>Back</Link></div>;
  if (!c.data) return <div className="p-6 text-[var(--clp-ink-3)]">Loading</div>;
  const d = c.data;

  return (
    <div className="p-5 max-w-[1400px] mx-auto flex flex-col gap-3">
      <div className="text-[12px] flex gap-1 text-[var(--clp-ink-3)]">
        <Link to="/standards" className="text-inherit no-underline hover:underline">Standards library</Link>/
        <Link to={`/standards/${d.standard.id}`} className="text-inherit no-underline hover:underline">{d.standard.key}</Link>
      </div>
      <PageHeader title={`${d.standard.key}, ${d.clause}${d.title ? `  ${d.title}` : ""}`} subtitle={d.standard.title}>
        <StandardStatusChip status={d.standard.status} />
        <BookmarkToggle standardId={d.standard.id} clause={d.clause} marked={!!d.bookmark} label={`${d.standard.key}, ${d.clause}`} />
        {can("standards:manage") && <Button startIcon={<EditOutlined />} onClick={() => setEditing(true)}>{d.title || d.summary ? "Edit the entry" : "Add an entry"}</Button>}
      </PageHeader>

      {outOfForce(d.standard.status) && (
        <Alert severity="error">The register marks {d.standard.key} {d.standard.status === "withdrawn" ? "withdrawn" : `superseded${d.standard.superseded_by ? ` by ${d.standard.superseded_by}` : ""}`}: check this clause against the edition in force.</Alert>
      )}
      {d.amended_by.map((a) => (
        <Alert key={a.no} severity="warning">Amendment No. {a.no}{a.date ? ` (${a.date})` : ""} touches this clause{a.note ? `: ${a.note}` : "."}</Alert>
      ))}

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-3 items-start">
        <div className="flex flex-col gap-3">
          <Card title="Your organisation's entry">
            {d.title || d.summary ? (
              <div className="p-3 text-[13px]">
                {d.title && <div className="font-semibold">{d.title}</div>}
                {d.summary && <div className="mt-1 whitespace-pre-wrap">{d.summary}</div>}
                <div className="mt-2 text-[11.5px] text-[var(--clp-ink-3)]">{d.updated_by_name}{d.updated_at ? `, ${fmtDate(d.updated_at)}` : ""}</div>
              </div>
            ) : (
              <Empty title="No entry"><span>CivilLabPro ships no code text. {can("standards:manage") ? "Add the clause's title and a summary in your own words, or text you hold a licence for." : "One who keeps the register can add the clause's title and a summary."}</span></Empty>
            )}
          </Card>

          <Card title="In CivilLabPro">
            {d.cited_by.length === 0 ? (
              <Empty title="No engine cites this clause" />
            ) : (
              <div className="p-3 text-[13px] flex flex-col gap-2">
                <div>Cited by the engines of: <b>{d.cited_by.map((e) => e.element_title).join(", ")}</b>.</div>
                {d.uses.length > 0 && (<>
                  <div className="text-[var(--clp-ink-2)]">The steps and checks that cite it:</div>
                  <ul className="m-0 pl-5 text-[12.5px]">{d.uses.map((u) => <li key={u}>{u}</li>)}</ul>
                </>)}
              </div>
            )}
          </Card>

          <Card title={`Notes (${d.notes.length})`}>
            {d.notes.length === 0 && <div className="px-3 py-2 text-[12.5px] text-[var(--clp-ink-3)]">No notes yet.</div>}
            {d.notes.length > 0 && <ul className="m-0 p-0 list-none" aria-label="Notes">{d.notes.map((n) => <Note key={n.id} n={n} />)}</ul>}
            {can("standards:note") && (
              <div className="p-3 border-t border-[var(--clp-border)] flex flex-col gap-1.5">
                <TextField value={note} onChange={(e) => setNote(e.target.value)} multiline minRows={2} size="small" placeholder="A note for your colleagues: how the office reads it, a pitfall, a reference"
                  slotProps={{ htmlInput: { "aria-label": "New note" } }} />
                <div className="flex justify-end"><Button size="small" variant="contained" disabled={!note.trim() || add.isPending}
                  onClick={() => add.mutate(undefined, { onSuccess: () => setNote(""), onError: fail })}>Add the note</Button></div>
              </div>
            )}
          </Card>

          {d.bookmark && <BookmarkNote key={`${d.standard.id} ${d.clause}`} standardId={d.standard.id} clause={d.clause} note={d.bookmark.note} />}
        </div>

        <Card title={`Your designs citing it (${d.designs.length})`}>
          {d.designs_scanned < d.designs_total && <div className="px-3 pt-2 text-[12px] text-[var(--clp-ink-3)]">Read from the {d.designs_scanned} most recently saved of the {d.designs_total} designs that may cite it.</div>}
          {d.designs.length === 0 ? (
            <Empty title="No design cites it"><span>Read from each design's calculation as last saved.</span></Empty>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-[13px] border-collapse" aria-label="Designs citing the clause">
                <thead><tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                  <th className={th}>Design</th><th className={th}>Project</th><th className={th}>Status</th><th className={th}>Where it cites it</th></tr></thead>
                <tbody>
                  {d.designs.map((g) => (
                    <tr key={g.design_id} className="border-b border-[var(--clp-border)] last:border-0 align-top">
                      <td className={td}><Link to={`/designs/${g.design_id}`} className="font-semibold text-[var(--clp-accent)] no-underline hover:underline">{g.name}</Link>
                        <div className="text-[11.5px] text-[var(--clp-ink-3)]">{g.element_title}</div></td>
                      <td className={td}><Link to={`/projects/${g.project_id}`} className="text-[var(--clp-ink-2)] no-underline hover:underline">{g.project_code}</Link>
                        <div className="text-[11.5px] text-[var(--clp-ink-3)]">{g.project_name}</div></td>
                      <td className={td}><StatusChip status={g.status} /><div><ReviewChip status={g.review_status} /></div></td>
                      <td className={`${td} text-[12px]`}>
                        {g.details.length > 0 && <div className="text-[var(--clp-ink-3)]">{g.details.join(", ")}</div>}
                        {g.titles.map((t) => <div key={t}>{t}</div>)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      <EntryDialog open={editing} onClose={() => setEditing(false)} c={d} />
    </div>
  );
}
