import AddOutlined from "@mui/icons-material/AddOutlined";
import CloseOutlined from "@mui/icons-material/CloseOutlined";
import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
import PictureAsPdfOutlined from "@mui/icons-material/PictureAsPdfOutlined";
import SendOutlined from "@mui/icons-material/SendOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import IconButton from "@mui/material/IconButton";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";
import Tooltip from "@mui/material/Tooltip";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type ApiError, download } from "../api/client";
import { useDocuments, useInvalidatingMutation, useProject, useTransmittal } from "../api/hooks";
import type { Transmittal, TransmittalPurpose } from "../api/types";
import { Card, PageHeader } from "../components/Card";
import { TransmittalStatus } from "../components/ProjectDocuments";
import { notListed, PURPOSES, recipient, STATUSES, today } from "../lib/documents";
import { fmtBytes } from "../lib/files";
import { fmtDate } from "../lib/format";
import { useOnChange, useTab } from "../shell/hooks";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";

const th = "py-2 px-2 font-semibold";
const td = "py-1.5 px-2 align-top";
type Items = { document_id: string; copies: number }[];

/** A transmittal (PLAT-013): a draft is prepared and issued; an issued one is kept as it went out, with its receipt. */
export function TransmittalPage() {
  const { transmittalId } = useParams();
  const tr = useTransmittal(transmittalId);
  const project = useProject(tr.data?.project_id);
  const can = useAuth((s) => s.can);
  const notify = useUi((s) => s.notify);
  const navigate = useNavigate();
  useTab(tr.data ? `Transmittal ${tr.data.reference}` : undefined);
  const fail = (e: unknown) => notify((e as ApiError).message, "error");
  const patch = useInvalidatingMutation((body: Partial<Transmittal> | { items: Items }) => api<Transmittal>(`/transmittals/${transmittalId}`, { method: "PATCH", body }));
  const issue = useInvalidatingMutation(() => api<Transmittal>(`/transmittals/${transmittalId}/issue`, { method: "POST" }));
  const remove = useInvalidatingMutation(() => api<void>(`/transmittals/${transmittalId}`, { method: "DELETE" }), () => ["transmittal", transmittalId ?? ""]);

  if (tr.error) return <div className="p-6 text-[var(--clp-bad)]" role="alert">{(tr.error as Error).message} <Link to="/projects">Back to projects</Link></div>;
  if (!tr.data) return <div className="p-6 text-[var(--clp-ink-3)]">Loading the transmittal</div>;
  const t = tr.data;
  const draft = t.status === "draft";
  const write = draft && can("document:write");
  const back = `/projects/${t.project_id}`;
  const items = (): Items => t.items.map((i) => ({ document_id: i.document_id!, copies: i.copies }));
  const setItems = (next: Items) => patch.mutate({ items: next }, { onError: fail });

  return (
    <div className="p-5 max-w-[1400px] mx-auto flex flex-col gap-3">
      <PageHeader title={`Transmittal ${t.reference}`} subtitle={project.data ? `Project ${project.data.code}, ${project.data.name}` : undefined}>
        <TransmittalStatus status={t.status} issuedAt={t.issued_at} />
        <Button component={Link} to={back}>Project</Button>
        <Button startIcon={<PictureAsPdfOutlined />} onClick={() => download(`/transmittals/${t.id}/transmittal.pdf`, `${t.reference}.pdf`).catch(fail)}>PDF</Button>
        {write && (
          <Button color="error" startIcon={<DeleteOutlined />} onClick={() => {
            if (window.confirm(`Delete the draft ${t.reference}?`)) remove.mutate(undefined, { onSuccess: () => navigate(back), onError: fail });
          }}>Delete</Button>
        )}
        {draft && can("document:issue") && (
          <Tooltip describeChild title={t.problems.length ? "Settle what is listed below first" : "Each document's current revision goes; the transmittal is then kept as it went out"}>
            <span>
              <Button variant="contained" startIcon={<SendOutlined />} disabled={t.problems.length > 0 || issue.isPending} onClick={() => {
                if (window.confirm(`Issue ${t.reference} to ${recipient(t)} with ${t.items.length} document(s)? It is then kept as it went out.`)) {
                  issue.mutate(undefined, { onSuccess: () => notify(`${t.reference} issued`, "success"), onError: fail });
                }
              }}>Issue</Button>
            </span>
          </Tooltip>
        )}
      </PageHeader>

      {draft && t.problems.length > 0 && (
        <Alert severity="warning"><div className="font-semibold">Before it is issued</div><ul className="m-0 pl-5">{t.problems.map((p) => <li key={p}>{p}</li>)}</ul></Alert>
      )}
      {!draft && (
        <Alert severity="success">
          Issued {PURPOSES[t.purpose].toLowerCase()} on {fmtDate(t.issued_at)} by {t.issued_by_name}; prepared by {t.prepared_by_name}. It is kept as it went out.
        </Alert>
      )}

      {write ? <DraftForm key={t.updated_at} t={t} save={(body) => patch.mutate(body, { onSuccess: () => notify("Saved", "success"), onError: fail })} saving={patch.isPending} /> : (
        <Card title="To and why">
          <dl className="m-0 p-3 grid grid-cols-[140px_1fr] gap-y-1.5 text-[13px]">
            <dt className="text-[var(--clp-ink-3)]">To</dt><dd className="m-0 whitespace-pre-line">{[t.to_name, t.to_organisation, t.address].filter((x) => x.trim()).join("\n") || "-"}</dd>
            <dt className="text-[var(--clp-ink-3)]">Purpose</dt><dd className="m-0">{PURPOSES[t.purpose]}</dd>
            <dt className="text-[var(--clp-ink-3)]">Remarks</dt><dd className="m-0 whitespace-pre-line">{t.remarks || "-"}</dd>
          </dl>
        </Card>
      )}

      <Card title="Documents" action={write && <AddDocument t={t} add={(id) => setItems([...items(), { document_id: id, copies: 0 }])} />}>
        <div className="overflow-x-auto">
          <table className="w-full text-[13px] border-collapse" aria-label="Documents sent">
            <thead>
              <tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                <th className={`${th} pl-3`}>No.</th><th className={th}>Document no.</th><th className={th}>Title</th><th className={th}>Rev.</th><th className={th}>Status</th>
                <th className={th}>Date</th><th className={th}>Electronic copy</th><th className={th}>Printed copies</th><th className={`${th} pr-3`} />
              </tr>
            </thead>
            <tbody>
              {t.items.length === 0 && <tr><td colSpan={9} className={`${td} pl-3 text-[var(--clp-ink-3)]`}>No documents yet{write ? ": add them from the register." : "."}</td></tr>}
              {t.items.map((i, k) => (
                <tr key={i.document_id ?? k} className="border-b border-[var(--clp-border)] last:border-0">
                  <td className={`${td} pl-3 num`}>{k + 1}</td>
                  <td className={`${td} whitespace-nowrap`}>{i.document_id ? <Link to={`/documents/${i.document_id}`} className="font-semibold text-[var(--clp-accent)] no-underline hover:underline">{i.number}</Link> : i.number}</td>
                  <td className={td}>{i.title}</td>
                  <td className={`${td} num font-semibold`}>{i.code}</td>
                  <td className={td}>{STATUSES[i.status]}</td>
                  <td className={`${td} whitespace-nowrap`}>{fmtDate(i.revised_on)}</td>
                  <td className={`${td} max-w-[260px] break-all`}>{i.file ? <>{i.file.name} <span className="text-[11px] text-[var(--clp-ink-3)] whitespace-nowrap">{fmtBytes(i.file.size)}</span></> : "-"}</td>
                  <td className={td}>
                    {write ? <Copies value={i.copies} label={`Printed copies of ${i.number}`} onSave={(n) => setItems(items().map((x, j) => j === k ? { ...x, copies: n } : x))} />
                      : i.copies ? String(i.copies) : "Electronic only"}
                  </td>
                  <td className={`${td} pr-3 text-right`}>
                    {write && <Tooltip title="Take it off the transmittal"><IconButton aria-label={`Remove ${i.number}`} onClick={() => setItems(items().filter((_, j) => j !== k))}><CloseOutlined fontSize="small" /></IconButton></Tooltip>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="m-0 px-3 py-2 text-[12px] text-[var(--clp-ink-3)] border-t border-[var(--clp-border)]">
          {draft ? "A draft lists each document at its current revision; a revision added before it is issued is the one that goes."
            : "As sent. The PDF lists each electronic copy with its SHA-256 digest, so the receiver can tell each file is the one sent."}
        </p>
      </Card>

      {!draft && <Receipt t={t} />}
    </div>
  );
}

/** The draft's recipient, purpose and remarks; mounts afresh each time the transmittal is saved. */
function DraftForm({ t, save, saving }: { t: Transmittal; save: (body: Partial<Transmittal>) => void; saving: boolean }) {
  const [toName, setToName] = useState(t.to_name);
  const [toOrg, setToOrg] = useState(t.to_organisation);
  const [address, setAddress] = useState(t.address);
  const [purpose, setPurpose] = useState<TransmittalPurpose>(t.purpose);
  const [remarks, setRemarks] = useState(t.remarks);
  const changed = toName !== t.to_name || toOrg !== t.to_organisation || address !== t.address || purpose !== t.purpose || remarks !== t.remarks;
  return (
    <Card title="To and why" action={<Button variant="contained" disabled={!changed || saving} onClick={() => save({ to_name: toName, to_organisation: toOrg, address, purpose, remarks })}>Save</Button>}>
      <div className="p-3 grid grid-cols-1 md:grid-cols-2 gap-3">
        <TextField label="To (name)" value={toName} onChange={(e) => setToName(e.target.value)} placeholder="e.g. The Executive Engineer" slotProps={{ htmlInput: { maxLength: 200 } }} />
        <TextField label="Organisation" value={toOrg} onChange={(e) => setToOrg(e.target.value)} placeholder="e.g. Municipal Corporation" slotProps={{ htmlInput: { maxLength: 200 } }} />
        <TextField label="Address" value={address} onChange={(e) => setAddress(e.target.value)} multiline minRows={2} slotProps={{ htmlInput: { maxLength: 1000 } }} />
        <div className="flex flex-col gap-3">
          <TextField select label="Purpose" value={purpose} onChange={(e) => setPurpose(e.target.value as TransmittalPurpose)}
            helperText={purpose === "for_construction" || purpose === "as_built" ? "Sends only revisions issued with the same status" : " "}>
            {Object.entries(PURPOSES).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
          </TextField>
        </div>
        <TextField className="md:col-span-2" label="Remarks" value={remarks} onChange={(e) => setRemarks(e.target.value)} multiline minRows={2}
          placeholder="e.g. Please return one copy signed." slotProps={{ htmlInput: { maxLength: 4000 } }} />
      </div>
    </Card>
  );
}

/** Choose a document of the register the draft does not list yet. */
function AddDocument({ t, add }: { t: Transmittal; add: (documentId: string) => void }) {
  const documents = useDocuments(t.project_id);
  const [chosen, setChosen] = useState("");
  const free = notListed(documents.data?.items ?? [], t);
  return (
    <div className="flex items-center gap-2">
      <TextField select size="small" label="Document" value={chosen} onChange={(e) => setChosen(e.target.value)} sx={{ minWidth: 320 }} disabled={free.length === 0}>
        {free.map((d) => <MenuItem key={d.id} value={d.id}>{d.number} {d.current.code}: {d.title}</MenuItem>)}
      </TextField>
      <Button startIcon={<AddOutlined />} disabled={!chosen} onClick={() => { add(chosen); setChosen(""); }}>Add</Button>
    </div>
  );
}

/** Printed copies, saved when the field is left. */
function Copies({ value, label, onSave }: { value: number; label: string; onSave: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useOnChange(value, (v) => setText(String(v)));  // the saved number, once the list comes back
  const commit = () => {
    const n = Math.max(0, Math.min(99, Math.round(Number(text) || 0)));
    setText(String(n));
    if (n !== value) onSave(n);
  };
  return <TextField size="small" type="number" value={text} onChange={(e) => setText(e.target.value)} onBlur={commit}
    onKeyDown={(e) => { if (e.key === "Enter") commit(); }} sx={{ width: 90 }} slotProps={{ htmlInput: { min: 0, max: 99, "aria-label": label } }} helperText={Number(text) ? " " : "Electronic only"} />;
}

/** Who signed for it at the other end, and when; recorded again to correct it. */
function Receipt({ t }: { t: Transmittal }) {
  const can = useAuth((s) => s.can);
  const notify = useUi((s) => s.notify);
  const [open, setOpen] = useState(!t.received_by);
  const [by, setBy] = useState(t.received_by);
  const [on, setOn] = useState(t.received_on ?? today());
  const record = useInvalidatingMutation(() => api<Transmittal>(`/transmittals/${t.id}/receipt`, { method: "POST", body: { received_by: by.trim(), received_on: on } }));
  const mayRecord = can("document:issue");
  return (
    <Card title="Receipt">
      <div className="p-3 flex flex-col gap-3 text-[13px]">
        {t.received_by
          ? <div>Received by <b>{t.received_by}</b> on {fmtDate(t.received_on)}; recorded by {t.receipt_recorded_by_name}.</div>
          : <div className="text-[var(--clp-ink-2)]">Not recorded yet. The PDF carries a receipt for the receiver to sign and return.</div>}
        {mayRecord && t.received_by && !open && <div><Button onClick={() => setOpen(true)}>Correct the receipt</Button></div>}
        {mayRecord && open && (
          <div className="flex flex-wrap items-start gap-3">
            <TextField label="Received by" value={by} onChange={(e) => setBy(e.target.value)} sx={{ minWidth: 260 }} slotProps={{ htmlInput: { maxLength: 200 } }} />
            <TextField label="On" type="date" value={on} onChange={(e) => setOn(e.target.value)} slotProps={{ inputLabel: { shrink: true } }} />
            <Button variant="contained" disabled={!by.trim() || !on || record.isPending} onClick={() => record.mutate(undefined, {
              onSuccess: () => { notify("Receipt recorded", "success"); setOpen(false); }, onError: (e) => notify((e as ApiError).message, "error"),
            })}>Record the receipt</Button>
          </div>
        )}
      </div>
    </Card>
  );
}
