import ArrowForwardOutlined from "@mui/icons-material/ArrowForwardOutlined";
import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
import DownloadOutlined from "@mui/icons-material/DownloadOutlined";
import EditOutlined from "@mui/icons-material/EditOutlined";
import UploadFileOutlined from "@mui/icons-material/UploadFileOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import TextField from "@mui/material/TextField";
import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type ApiError, download } from "../api/client";
import { useElements, useInvalidatingMutation, useStandard } from "../api/hooks";
import type { ClauseRow } from "../api/types";
import { Card, Empty, PageHeader } from "../components/Card";
import { BookmarkToggle, clauseUrl, ImportStandardsDialog, KIND_LABEL, outOfForce, StandardDialog, StandardStatusChip } from "../components/Standards";
import { fmtDate } from "../lib/format";
import { lastChecked, todayIso } from "../lib/statusCheck";
import { useTab } from "../shell/hooks";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";

const th = "py-2 px-2 font-semibold";
const td = "py-1.5 px-2";

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  if (children === null || children === undefined || children === "") return null;
  return (<><dt className="text-[var(--clp-ink-3)]">{label}</dt><dd className="m-0">{children}</dd></>);
}

export function StandardPage() {
  const { standardId } = useParams();
  const s = useStandard(standardId);
  useTab(s.data?.key);
  const can = useAuth((st) => st.can);
  const notify = useUi((st) => st.notify);
  const navigate = useNavigate();
  const elements = useElements();
  const [editing, setEditing] = useState(false);
  const [importing, setImporting] = useState(false);
  const [filter, setFilter] = useState("");
  const [open, setOpen] = useState("");
  const remove = useInvalidatingMutation(() => api<void>(`/standards/${standardId}`, { method: "DELETE" }), () => ["standard", standardId]);
  const recordCheck = useInvalidatingMutation(() => api<unknown>(`/standards/${standardId}`, { method: "PATCH", body: { checked_on: todayIso() } }));
  const fail = (e: unknown) => notify((e as ApiError).message, "error");
  const short = useMemo(() => Object.fromEntries((elements.data ?? []).map((e) => [e.type, e.title.replace(/^RCC /, "")])), [elements.data]);

  const rows = useMemo<ClauseRow[]>(() => {
    const words = filter.toLowerCase().split(/\s+/).filter(Boolean);
    const all = s.data?.clauses ?? [];
    return words.length === 0 ? all : all.filter((c) => {
      const text = `${c.clause} ${c.title} ${c.elements.map((e) => short[e] ?? e).join(" ")}`.toLowerCase();
      return words.every((w) => text.includes(w));
    });
  }, [s.data, filter, short]);

  if (s.error) return <div className="p-8">{(s.error as ApiError).message} <Link to="/standards">Back to the library</Link></div>;
  if (!s.data) return <div className="p-6 text-[var(--clp-ink-3)]">Loading</div>;
  const d = s.data;
  const goTo = () => { if (open.trim()) navigate(clauseUrl(d.id, open.trim())); };

  return (
    <div className="p-5 max-w-[1400px] mx-auto flex flex-col gap-3">
      <div className="text-[12px]"><Link to="/standards" className="text-[var(--clp-ink-3)] no-underline hover:underline">Standards library</Link></div>
      <PageHeader title={`${d.key}  ${d.title}`} subtitle={`${KIND_LABEL[d.kind]}${d.body ? `, ${d.body}` : ""}${d.committee ? ` (${d.committee})` : ""}`}>
        <BookmarkToggle standardId={d.id} clause="" marked={d.bookmarked} label={d.key} />
        {can("standards:manage") && <>
          <Button startIcon={<EditOutlined />} onClick={() => setEditing(true)}>Edit</Button>
          <Button startIcon={<DeleteOutlined />} color="error" onClick={() => {
            if (window.confirm(`Remove ${d.key} from the register, with its ${d.clause_entries} clause entries and ${d.note_count} notes? Designs are not touched.`)) {
              remove.mutate(undefined, { onSuccess: () => navigate("/standards"), onError: fail });
            }
          }}>Remove</Button>
        </>}
      </PageHeader>

      {outOfForce(d.status) && (
        <Alert severity="error">
          The register marks this edition {d.status === "withdrawn" ? "withdrawn" : `superseded${d.superseded_by ? ` by ${d.superseded_by}` : ""}`}.
          {d.cited_clauses > 0 && ` CivilLabPro's engines cite ${d.cited_clauses} of its clauses: review the designs that rest on them.`}
        </Alert>
      )}

      {d.check_due && (
        <Alert severity="warning" action={can("standards:manage") && (
          <Button color="inherit" size="small" sx={{ whiteSpace: "nowrap" }} disabled={recordCheck.isPending}
            onClick={() => recordCheck.mutate(undefined, { onSuccess: () => notify(`The check of ${d.key}'s status is recorded for today.`, "success"), onError: fail })}>
            Record a check today
          </Button>
        )}>
          Its status wants checking again: {lastChecked(d)}, and the register relies on it ({d.status === "current" ? "current" : "under revision"}).
          Confirm it with the Bureau of Indian Standards, or the body that issues it, then record the date.
        </Alert>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-3 items-start">
        <Card title="The edition">
          <dl className="m-0 p-3 grid grid-cols-[150px_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-[13px]">
            <Fact label="Status"><StandardStatusChip status={d.status} /></Fact>
            <Fact label="Year">{d.year ?? "Not entered"}</Fact>
            <Fact label="Reaffirmed in">{d.reaffirmed}</Fact>
            <Fact label="Superseded by">{d.superseded_by}</Fact>
            <Fact label="Status checked on">{d.checked_on ? fmtDate(d.checked_on) : "Not recorded"}{d.check_due && d.checked_on && <span className="text-[var(--clp-warn)]"> (over a year ago)</span>}</Fact>
            <Fact label="CivilLabPro uses it for">{d.used_for}</Fact>
            <Fact label="Notes"><span className="whitespace-pre-wrap">{d.notes}</span></Fact>
          </dl>
        </Card>
        <Card title="Amendments">
          {d.amendments.length === 0 ? <Empty title="No amendments recorded" /> : (
            <table className="w-full text-[13px] border-collapse" aria-label="Amendments">
              <thead><tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                <th className={th}>No.</th><th className={th}>Date</th><th className={th}>What it changes</th></tr></thead>
              <tbody>
                {d.amendments.map((a) => (
                  <tr key={a.no} className="border-b border-[var(--clp-border)] last:border-0 align-top">
                    <td className={`${td} num`}>{a.no}</td>
                    <td className={`${td} whitespace-nowrap`}>{a.date}</td>
                    <td className={td}>
                      {a.note || <span className="text-[var(--clp-ink-3)]">Not recorded</span>}
                      {a.clauses.length > 0 && <div className="mt-0.5 text-[12px]">Touches {a.clauses.map((c, i) => (
                        <span key={c}>{i > 0 && ", "}<Link to={clauseUrl(d.id, c)} className="text-[var(--clp-accent)] no-underline hover:underline">{c}</Link></span>))}</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>

      <Card title={`Clause index (${d.clauses.length})`} action={<>
        <TextField size="small" placeholder="Filter" value={filter} onChange={(e) => setFilter(e.target.value)} slotProps={{ htmlInput: { "aria-label": "Filter the clauses" } }} sx={{ width: 180 }} />
        <TextField size="small" placeholder="Open a clause: Cl. 5.4" value={open} onChange={(e) => setOpen(e.target.value)} slotProps={{ htmlInput: { "aria-label": "Open a clause" } }}
          onKeyDown={(e) => { if (e.key === "Enter") goTo(); }} sx={{ width: 190 }} />
        <Button size="small" startIcon={<ArrowForwardOutlined />} onClick={goTo} disabled={!open.trim()}>Open</Button>
        {d.clause_entries > 0 && <Button size="small" startIcon={<DownloadOutlined />} onClick={() => download(`/standards/${d.id}/clauses/export.csv`, "clauses.csv").catch(fail)}>CSV</Button>}
        {can("standards:manage") && <Button size="small" startIcon={<UploadFileOutlined />} onClick={() => setImporting(true)}>Import entries</Button>}
      </>}>
        {d.clauses.length === 0 ? (
          <Empty title="No clauses yet">
            <span>The index lists the clauses CivilLabPro's engines cite, those your organisation has entered, noted or bookmarked, and those an amendment touches. Open any clause by its number to add an entry or a note.</span>
          </Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-[13px] border-collapse" aria-label="Clause index">
              <thead><tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                <th className={th}>Clause</th><th className={th}>Your entry</th><th className={th}>Cited by the engines of</th>
                <th className={`${th} text-right`}>Notes</th><th className={th}>Amended</th><th className={th} /></tr></thead>
              <tbody>
                {rows.map((c) => (
                  <tr key={c.clause} className="border-b border-[var(--clp-border)] last:border-0 hover:bg-[var(--clp-panel-2)]">
                    <td className={`${td} whitespace-nowrap`}><Link to={clauseUrl(d.id, c.clause)} className="font-semibold text-[var(--clp-accent)] no-underline hover:underline">{c.clause}</Link></td>
                    <td className={td}>{c.title}{c.has_summary && <span className="ml-1 text-[11px] text-[var(--clp-ink-3)]">(summary)</span>}</td>
                    <td className={`${td} text-[var(--clp-ink-2)]`}>{c.elements.map((e) => short[e] ?? e).join(", ")}</td>
                    <td className={`${td} text-right num`}>{c.note_count || ""}</td>
                    <td className={td}>{c.amended_by.length > 0 ? `No. ${c.amended_by.join(", ")}` : ""}</td>
                    <td className={`${td} text-right`}><BookmarkToggle standardId={d.id} clause={c.clause} marked={c.bookmarked} label={`${d.key}, ${c.clause}`} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {rows.length === 0 && <div className="p-4 text-[var(--clp-ink-3)]">No clause matches the filter.</div>}
          </div>
        )}
      </Card>

      <StandardDialog open={editing} onClose={() => setEditing(false)} standard={d} />
      <ImportStandardsDialog open={importing} onClose={() => setImporting(false)} title={`Import clause entries into ${d.key}`} path={`/standards/${d.id}/clauses/import`}
        help="A CSV file or an Excel workbook (first sheet) with a header row naming the columns clause and title (or summary). Write clauses as Cl. 26.5.1.1, 26.5.1.1, Table 19, Fig. 4 or Annex D-1.2. Use your own words, or text you hold a licence for. An entry the index has is updated; an empty cell keeps what is there." />
    </div>
  );
}
