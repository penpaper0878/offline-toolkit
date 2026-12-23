import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
import EditOutlined from "@mui/icons-material/EditOutlined";
import PictureAsPdfOutlined from "@mui/icons-material/PictureAsPdfOutlined";
import TaskAltOutlined from "@mui/icons-material/TaskAltOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Tooltip from "@mui/material/Tooltip";
import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type ApiError, download } from "../api/client";
import { useBill, useEstimate, useInvalidatingMutation, useProject } from "../api/hooks";
import type { Bill, BillInput } from "../api/types";
import { BillDialog, billTitle, BillStatus } from "../components/Bills";
import { Card, PageHeader } from "../components/Card";
import { fmt, fmtDate } from "../lib/format";
import { useTab } from "../shell/hooks";
import { useAuth } from "../stores/auth";
import { useUi } from "../stores/ui";

const th = "py-2 px-2 font-semibold";
const td = "py-1.5 px-2";

function PaymentRow({ label, value, strong, note }: { label: string; value: number; strong?: boolean; note?: string }) {
  return (
    <tr className={`border-b border-[var(--clp-border)] last:border-0 ${strong ? "font-semibold" : ""}`}>
      <td className={td}>{label}{note && <span className="text-[11px] font-normal text-[var(--clp-ink-3)]"> {note}</span>}</td>
      <td className={`${td} text-right num`}>{fmt(value)}</td>
    </tr>
  );
}

export function BillPage() {
  const { billId } = useParams();
  const bill = useBill(billId);
  const est = useEstimate(bill.data?.estimate_id);
  const project = useProject(est.data?.project_id);
  const can = useAuth((s) => s.can);
  const notify = useUi((s) => s.notify);
  const navigate = useNavigate();
  useTab(bill.data ? `Bill ${bill.data.number}${est.data ? ` ${est.data.title}` : ""}` : undefined);
  const [editing, setEditing] = useState(false);
  const pass = useInvalidatingMutation((id: string) => api<Bill>(`/bills/${id}/pass`, { method: "POST" }));
  const remove = useInvalidatingMutation((id: string) => api<void>(`/bills/${id}`, { method: "DELETE" }), (id) => ["bill", id]);
  const fail = (e: unknown) => notify((e as ApiError).message, "error");
  const initial = useMemo<BillInput>(() => bill.data
    ? { kind: bill.data.kind, upto: bill.data.upto, premium_pct: bill.data.premium_pct, deductions: bill.data.deductions, notes: bill.data.notes }
    : { kind: "running", upto: "", premium_pct: 0, deductions: [], notes: "" }, [bill.data]);

  if (bill.error) return <div className="p-6 text-[var(--clp-bad)]" role="alert">{(bill.error as Error).message} <Link to="/estimation">Back to estimation</Link></div>;
  if (!bill.data) return <div className="p-6 text-[var(--clp-ink-3)]">Loading the bill</div>;
  const b = bill.data;
  const f = b.figures;
  const draft = b.status === "draft";
  const book = `/estimates/${b.estimate_id}/measurement-book`;
  const premiumLabel = f.premium_pct >= 0 ? `Tender premium, ${fmt(f.premium_pct)} % above` : `Tender rebate, ${fmt(-f.premium_pct)} % below`;

  return (
    <div className="p-5 max-w-[1500px] mx-auto flex flex-col gap-3">
      <PageHeader title={`${billTitle(b)}: ${est.data?.title ?? ""}`}
        subtitle={`Work up to ${fmtDate(b.upto)}${project.data ? `.  ${project.data.code}  ${project.data.name}` : ""}`}>
        <BillStatus bill={b} />
        <Button component={Link} to={book}>Measurement book</Button>
        <Button startIcon={<PictureAsPdfOutlined />} onClick={() => download(`/bills/${b.id}/bill.pdf`, "bill.pdf").catch(fail)}>PDF</Button>
        {draft && can("estimate:write") && <Button startIcon={<EditOutlined />} onClick={() => setEditing(true)}>Change</Button>}
        {draft && can("estimate:write") && (
          <Tooltip describeChild title="Delete the draft"><Button color="error" startIcon={<DeleteOutlined />} onClick={() => {
            if (window.confirm(`Delete the draft of bill ${b.number}?`)) remove.mutate(b.id, { onSuccess: () => navigate(book), onError: fail });
          }}>Delete</Button></Tooltip>)}
        {draft && can("estimate:issue") && (
          <Tooltip describeChild title="Passed by someone other than the one who prepared it; its figures and entries are then fixed">
            <Button variant="contained" startIcon={<TaskAltOutlined />} disabled={pass.isPending} onClick={() => {
              if (window.confirm(`Pass bill ${b.number} for Rs ${fmt(f.net_rounded, 0)}? Its figures are then fixed and its entries paid.`)) {
                pass.mutate(b.id, { onSuccess: () => notify(`Bill ${b.number} passed`, "success"), onError: fail });
              }
            }}>Pass the bill</Button></Tooltip>)}
      </PageHeader>

      {draft && <Alert severity="info">A draft: its figures are worked out afresh from the measurement book each time it is opened, until it is passed.</Alert>}
      {draft && b.left_out > 0 && (
        <Alert severity="warning">
          {b.kind === "final"
            ? `${b.left_out} ${b.left_out === 1 ? "entry is" : "entries are"} not paid by this bill. A final bill pays every entry: check them, delete them, or date the bill after them.`
            : `${b.left_out} ${b.left_out === 1 ? "entry" : "entries"} up to ${fmtDate(b.upto)} ${b.left_out === 1 ? "is" : "are"} not yet checked, and left for a later bill.`}
        </Alert>)}
      {!draft && <Alert severity="success">Passed by {b.passed_by_name} on {fmtDate(b.passed_at)}. Prepared by {b.prepared_by_name}.</Alert>}

      <Card title="Abstract of the work done">
        <div className="overflow-x-auto">
          <table className="w-full text-[12.5px] border-collapse" aria-label="Abstract of the bill">
            <thead>
              <tr className="text-left text-[11px] text-[var(--clp-ink-3)]">
                <th className={th} rowSpan={2}>No.</th><th className={th} rowSpan={2}>Description</th><th className={th} rowSpan={2}>Unit</th>
                <th className={`${th} text-center border-b border-[var(--clp-border)]`} colSpan={3}>Quantity</th><th className={`${th} text-right`} rowSpan={2}>Rate (Rs)</th>
                <th className={`${th} text-center border-b border-[var(--clp-border)]`} colSpan={3}>Amount (Rs)</th>
              </tr>
              <tr className="text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                {["Up to date", "Previous", "This bill", "Up to date", "Previous", "This bill"].map((h, k) => <th key={k} className={`${th} text-right`}>{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {f.lines.length === 0 && <tr><td colSpan={10} className={`${td} text-[var(--clp-ink-3)]`}>No checked work to pay up to this date.</td></tr>}
              {f.lines.map((ln) => (
                <tr key={ln.item_id} className="border-b border-[var(--clp-border)] last:border-0">
                  <td className={`${td} font-semibold`}>{ln.no}</td>
                  <td className={td}><div className="line-clamp-2">{ln.description}</div>{!ln.in_estimate && <div className="text-[11px] text-[var(--clp-warn)]">not in the estimate's current revision</div>}</td>
                  <td className={td}>{ln.unit}</td>
                  <td className={`${td} text-right num`}>{fmt(ln.qty_upto)}</td>
                  <td className={`${td} text-right num text-[var(--clp-ink-2)]`}>{fmt(ln.qty_prev)}</td>
                  <td className={`${td} text-right num font-semibold`}>{fmt(ln.qty_this)}</td>
                  <td className={`${td} text-right num`}>{fmt(ln.rate)}</td>
                  <td className={`${td} text-right num`}>{fmt(ln.amount_upto)}</td>
                  <td className={`${td} text-right num text-[var(--clp-ink-2)]`}>{fmt(ln.amount_prev)}</td>
                  <td className={`${td} text-right num font-semibold`}>{fmt(ln.amount_this)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <Card title="Payment">
          <table className="w-full text-[13px] border-collapse" aria-label="Payment">
            <tbody>
              <PaymentRow label="Value of the work up to date" value={f.value_upto} />
              {f.premium_pct !== 0 && <PaymentRow label={premiumLabel} value={f.premium_upto} />}
              <PaymentRow label="Total up to date" value={f.total_upto} strong />
              <PaymentRow label="Less paid in earlier bills" note={f.previous_bill ? `(to bill ${f.previous_bill})` : "(none)"} value={f.total_prev} />
              <PaymentRow label="This bill" value={f.this_bill} strong />
              {f.deductions.map((d, k) => <PaymentRow key={k} label={`Less ${d.label}, ${fmt(d.pct)} %`} value={d.amount} />)}
              <PaymentRow label="Net payable" value={f.net} strong />
              <tr className="font-semibold text-[15px]"><td className={td}>Net payable, to the rupee</td><td className={`${td} text-right num`}>Rs {fmt(f.net_rounded, 0)}</td></tr>
            </tbody>
          </table>
          <div className="px-3 pb-3 text-[12.5px] italic text-[var(--clp-ink-2)]">{f.words}</div>
        </Card>
        <Card title="Measurement book entries paid">
          <div className="p-3 text-[13px] flex flex-col gap-2">
            <div>{b.entries.length === 0 ? "None." : `${b.entries.length === 1 ? "Entry" : "Entries"} ${b.entries.join(", ")}.`}</div>
            {b.notes && <div className="whitespace-pre-wrap text-[var(--clp-ink-2)]">{b.notes}</div>}
            <div className="text-[11.5px] text-[var(--clp-ink-3)]">
              Quantities up to date are the entries paid by this bill and earlier ones; amounts at the issued estimate's rates, to the paisa.
              What earlier bills paid is as they were passed, so a change of rate since is settled here.
            </div>
          </div>
        </Card>
      </div>

      <BillDialog open={editing} onClose={() => setEditing(false)} estimateId={b.estimate_id} bill={b} initial={initial} />
    </div>
  );
}
