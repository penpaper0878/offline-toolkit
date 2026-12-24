import AddOutlined from "@mui/icons-material/AddOutlined";
import EditNoteOutlined from "@mui/icons-material/EditNoteOutlined";
import GridOnOutlined from "@mui/icons-material/GridOnOutlined";
import PictureAsPdfOutlined from "@mui/icons-material/PictureAsPdfOutlined";
import SendOutlined from "@mui/icons-material/SendOutlined";
import Button from "@mui/material/Button";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type ApiError, download } from "../api/client";
import { useDocuments, useInvalidatingMutation, useTransmittals } from "../api/hooks";
import type { Transmittal } from "../api/types";
import { KINDS, PURPOSES, sentText, STATUSES } from "../lib/documents";
import { fmtDate } from "../lib/format";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";
import { Card, Empty } from "./Card";
import { RegisterDialog } from "./DocumentDialogs";

const th = "py-2 px-2 font-semibold";
const td = "py-1.5 px-2";

/** A transmittal's state as an icon and a word. */
export function TransmittalStatus({ status, issuedAt }: { status: "draft" | "issued"; issuedAt: string | null }) {
  return status === "issued"
    ? <span className="inline-flex items-center gap-1 text-[12px] font-semibold text-[var(--clp-ok)]"><SendOutlined sx={{ fontSize: 14 }} />Issued {fmtDate(issuedAt)}</span>
    : <span className="inline-flex items-center gap-1 text-[12px] font-semibold text-[var(--clp-ink-3)]"><EditNoteOutlined sx={{ fontSize: 16 }} />Draft</span>;
}

/** The project's document register and its transmittals (PLAT-013). */
export function ProjectDocuments({ projectId, projectCode }: { projectId: string; projectCode: string }) {
  const documents = useDocuments(projectId);
  const transmittals = useTransmittals(projectId);
  const can = useAuth((s) => s.can);
  const notify = useUi((s) => s.notify);
  const navigate = useNavigate();
  const [registering, setRegistering] = useState(false);
  const fail = (e: unknown) => notify((e as ApiError).message, "error");
  const prepare = useInvalidatingMutation(() => api<Transmittal>(`/projects/${projectId}/transmittals`, { method: "POST", body: { purpose: "for_approval", items: [] } }));
  const docs = documents.data?.items ?? [];

  return (
    <>
      <Card title="Document register" className="mt-3" action={(
        <>
          {docs.length > 0 && (
            <>
              <Button startIcon={<PictureAsPdfOutlined />} onClick={() => download(`/projects/${projectId}/documents/register.pdf`, `${projectCode}_document_register.pdf`).catch(fail)}>Register</Button>
              <Button startIcon={<GridOnOutlined />} onClick={() => download(`/projects/${projectId}/documents/register.xlsx`, `${projectCode}_document_register.xlsx`).catch(fail)}>Excel</Button>
            </>
          )}
          {can("document:write") && <Button variant="contained" startIcon={<AddOutlined />} onClick={() => setRegistering(true)}>Register document</Button>}
        </>
      )}>
        {documents.error ? <div className="p-4 text-[var(--clp-bad)]" role="alert">{(documents.error as Error).message}</div>
          : !documents.data ? <div className="p-4 text-[var(--clp-ink-3)]">Loading the register</div>
          : docs.length === 0 ? (
            <Empty title="No documents registered yet">
              <span>Number the drawings, calculations and reports that leave the office, keep each revision with its status, and send them on transmittals.</span>
            </Empty>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-[13px] border-collapse" aria-label="Document register">
                <thead>
                  <tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                    <th className={`${th} pl-3`}>Document no.</th><th className={th}>Title</th><th className={th}>Kind</th><th className={th}>Rev.</th>
                    <th className={th}>Status</th><th className={th}>Date</th><th className={`${th} pr-3`}>Sent on</th>
                  </tr>
                </thead>
                <tbody>
                  {docs.map((d) => (
                    <tr key={d.id} className="border-b border-[var(--clp-border)] last:border-0 hover:bg-[var(--clp-panel-2)]">
                      <td className={`${td} pl-3 whitespace-nowrap`}><Link to={`/documents/${d.id}`} className="font-semibold text-[var(--clp-accent)] no-underline hover:underline">{d.number}</Link></td>
                      <td className={td}>{d.title}</td>
                      <td className={`${td} text-[var(--clp-ink-2)]`}>{KINDS[d.kind]}</td>
                      <td className={`${td} num font-semibold`}>{d.current.code}</td>
                      <td className={td}>{STATUSES[d.current.status]}</td>
                      <td className={`${td} whitespace-nowrap text-[var(--clp-ink-2)]`}>{fmtDate(d.current.revised_on)}</td>
                      <td className={`${td} pr-3 text-[var(--clp-ink-2)]`}>{sentText(d.current.sent)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
      </Card>

      <Card title="Transmittals" className="mt-3" action={can("document:write") && (
        <Button variant="contained" startIcon={<SendOutlined />} disabled={docs.length === 0 || prepare.isPending} onClick={() => prepare.mutate(undefined, {
          onSuccess: (t) => navigate(`/transmittals/${t.id}`), onError: fail,
        })}>New transmittal</Button>
      )}>
        {(transmittals.data ?? []).length === 0 ? (
          <Empty title="No transmittals yet">
            <span>{docs.length ? "A transmittal sends documents from the register to someone outside the office, with a receipt to sign." : "Register documents first; a transmittal sends them."}</span>
          </Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-[13px] border-collapse" aria-label="Transmittals">
              <thead>
                <tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                  <th className={`${th} pl-3`}>Reference</th><th className={th}>To</th><th className={th}>Purpose</th><th className={`${th} text-right`}>Documents</th>
                  <th className={th}>Status</th><th className={`${th} pr-3`}>Received</th>
                </tr>
              </thead>
              <tbody>
                {transmittals.data!.map((t) => (
                  <tr key={t.id} className="border-b border-[var(--clp-border)] last:border-0 hover:bg-[var(--clp-panel-2)]">
                    <td className={`${td} pl-3 whitespace-nowrap`}><Link to={`/transmittals/${t.id}`} className="font-semibold text-[var(--clp-accent)] no-underline hover:underline">{t.reference}</Link></td>
                    <td className={td}>{t.to || <span className="text-[var(--clp-ink-3)]">Not yet said</span>}</td>
                    <td className={td}>{PURPOSES[t.purpose]}</td>
                    <td className={`${td} text-right num`}>{t.documents}</td>
                    <td className={td}><TransmittalStatus status={t.status} issuedAt={t.issued_at} /></td>
                    <td className={`${td} pr-3 text-[var(--clp-ink-2)] whitespace-nowrap`}>{t.received_on ? fmtDate(t.received_on) : t.status === "issued" ? "Not recorded" : "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      <RegisterDialog open={registering} onClose={() => setRegistering(false)} projectId={projectId} />
    </>
  );
}
