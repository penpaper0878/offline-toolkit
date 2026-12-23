import PictureAsPdfOutlined from "@mui/icons-material/PictureAsPdfOutlined";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import IconButton from "@mui/material/IconButton";
import Tooltip from "@mui/material/Tooltip";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { type ApiError, download } from "../api/client";
import { useEstimate, useEstimateComparison, useEstimateHistory, useProject } from "../api/hooks";
import type { AbstractCompareLine, CompareLine, EstimateComparison } from "../api/types";
import { Card, Empty, PageHeader } from "../components/Card";
import { EstimateStatus, input } from "../components/EstimateCommon";
import { fmt, fmtDate } from "../lib/format";
import { useTab } from "../shell/hooks";
import { useUi } from "../stores/ui";

const th = "py-2 px-2 font-semibold";
const td = "py-1.5 px-2";
const KIND: Record<CompareLine["kind"], { label: string; tone: string }> = {
  added: { label: "added", tone: "text-[var(--clp-ok)]" },
  omitted: { label: "omitted", tone: "text-[var(--clp-bad)]" },
  changed: { label: "changed", tone: "text-[var(--clp-warn)]" },
  unchanged: { label: "", tone: "" },
};
const money = (v: number | null | undefined) => (v === null || v === undefined ? "" : fmt(v));
const blankZero = (v: number) => (v ? fmt(v) : "");
const signed = (v: number | null, dp?: number) => (v === null ? "" : v === 0 ? "" : `${v > 0 ? "+" : "-"}${fmt(Math.abs(v), dp)}`);

function ItemsTable({ c }: { c: EstimateComparison }) {
  const ra = `R${c.rev_a}`, rb = `R${c.rev_b}`;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-[12.5px] border-collapse" aria-label="Items compared">
        <thead>
          <tr className="text-left text-[11px] text-[var(--clp-ink-3)]">
            <th className={th} rowSpan={2}>No.</th><th className={th} rowSpan={2}>Description</th><th className={th} rowSpan={2}>Unit</th>
            <th className={`${th} text-center border-b border-[var(--clp-border)]`} colSpan={3}>{ra}</th>
            <th className={`${th} text-center border-b border-[var(--clp-border)]`} colSpan={3}>{rb}</th>
            <th className={`${th} text-right`} rowSpan={2}>Excess (Rs)</th><th className={`${th} text-right`} rowSpan={2}>Saving (Rs)</th>
          </tr>
          <tr className="text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
            {["Quantity", "Rate (Rs)", "Amount (Rs)", "Quantity", "Rate (Rs)", "Amount (Rs)"].map((h, k) => <th key={k} className={`${th} text-right`}>{h}</th>)}
          </tr>
        </thead>
        <tbody>
          {c.lines.map((ln) => {
            const muted = ln.kind === "unchanged" ? "text-[var(--clp-ink-3)]" : "";
            return (
              <tr key={ln.item_id} className={`border-b border-[var(--clp-border)] last:border-0 ${muted}`}>
                <td className={`${td} font-semibold`}>{ln.no}</td>
                <td className={td}>
                  <div className="line-clamp-2">{ln.description}</div>
                  {ln.kind !== "unchanged" && (
                    <div className={`text-[11px] font-semibold ${KIND[ln.kind].tone}`}>
                      {ln.kind === "added" ? `added in ${rb}` : ln.kind === "omitted" ? `omitted in ${rb}` : "changed"}
                      {ln.a && ln.b && ln.unit_a !== ln.unit && <span className="font-normal text-[var(--clp-ink-3)]"> (unit was {ln.unit_a})</span>}
                      {ln.quantity_change ? <span className="font-normal text-[var(--clp-ink-3)]"> quantity {signed(ln.quantity_change, 3)}</span> : null}
                      {ln.rate_change ? <span className="font-normal text-[var(--clp-ink-3)]"> rate {signed(ln.rate_change)}</span> : null}
                    </div>)}
                  {ln.kind !== "unchanged" && (ln.reason
                    ? <div className="text-[11.5px] italic text-[var(--clp-ink-2)] whitespace-pre-wrap">Reason: {ln.reason}</div>
                    : <div className="text-[11px] text-[var(--clp-ink-3)]">No reason recorded.</div>)}
                </td>
                <td className={td}>{ln.unit}</td>
                {[ln.a, ln.b].map((s, k) => [
                  <td key={`q${k}`} className={`${td} text-right num`}>{s ? fmt(s.quantity, 3) : ""}</td>,
                  <td key={`r${k}`} className={`${td} text-right num`}>{s ? fmt(s.rate) : ""}</td>,
                  <td key={`a${k}`} className={`${td} text-right num ${k ? "font-semibold" : ""}`}>{s ? fmt(s.amount) : ""}</td>,
                ])}
                <td className={`${td} text-right num text-[var(--clp-bad)]`}>{blankZero(ln.excess)}</td>
                <td className={`${td} text-right num text-[var(--clp-ok)]`}>{blankZero(ln.saving)}</td>
              </tr>
            );
          })}
          <tr className="font-semibold border-t border-[var(--clp-border)]">
            <td className={td} /><td className={td} colSpan={8}>Items together</td>
            <td className={`${td} text-right num`}>{fmt(c.excess)}</td><td className={`${td} text-right num`}>{fmt(c.saving)}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function AbstractTable({ c }: { c: EstimateComparison }) {
  const strong = new Set(["Sub-total", "Total", "Say (rounded to the rupee)"]);
  const pct = (x: AbstractCompareLine) => {
    if (x.pct_a === null && x.pct_b === null) return "";
    if (x.pct_a === null || x.pct_a === x.pct_b) return ` @ ${x.pct_b} %`;
    if (x.pct_b === null) return ` @ ${x.pct_a} %`;
    return ` @ ${x.pct_a} %, then ${x.pct_b} %`;
  };
  return (
    <table className="w-full text-[13px] border-collapse" aria-label="Abstracts compared">
      <thead>
        <tr className="text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
          <th className={`${th} text-left`} /><th className={`${th} text-right`}>R{c.rev_a} (Rs)</th><th className={`${th} text-right`}>R{c.rev_b} (Rs)</th>
          <th className={`${th} text-right`}>Excess (Rs)</th><th className={`${th} text-right`}>Saving (Rs)</th>
        </tr>
      </thead>
      <tbody>
        {c.abstract.map((x, k) => (
          <tr key={k} className={`border-b border-[var(--clp-border)] last:border-0 ${strong.has(x.label) ? "font-semibold" : ""}`}>
            <td className={td}>{x.label}{pct(x)}</td>
            <td className={`${td} text-right num`}>{money(x.a)}</td><td className={`${td} text-right num`}>{money(x.b)}</td>
            <td className={`${td} text-right num`}>{blankZero(x.excess)}</td><td className={`${td} text-right num`}>{blankZero(x.saving)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function EstimateHistoryPage() {
  const { estimateId } = useParams();
  const est = useEstimate(estimateId);
  const history = useEstimateHistory(estimateId);
  const project = useProject(est.data?.project_id);
  const notify = useUi((s) => s.notify);
  useTab(est.data ? `History ${est.data.title}` : undefined);
  const revs = history.data?.revisions ?? [];
  const [chosen, setPair] = useState<{ a: number; b: number } | null>(null);
  // The newest against the one before it, until a pair is chosen.
  const pair = chosen ?? (revs.length >= 2 ? { a: revs[1].revision, b: revs[0].revision } : null);
  const cmp = useEstimateComparison(estimateId, pair?.a ?? null, pair?.b ?? null);
  const fail = (e: unknown) => notify((e as ApiError).message, "error");

  if (est.error || history.error) return <div className="p-6 text-[var(--clp-bad)]" role="alert">{((est.error ?? history.error) as Error).message} <Link to="/estimation">Back to estimation</Link></div>;
  if (!est.data || !history.data) return <div className="p-6 text-[var(--clp-ink-3)]">Loading the history</div>;
  const e = est.data;
  const h = history.data;
  const c = cmp.data;
  const notKept = h.not_kept.map((r) => `R${r}`).join(", ");
  const pick = (side: "a" | "b") => (
    <label className="flex items-center gap-2 text-[12.5px]">
      <span className="text-[var(--clp-ink-3)]">{side === "a" ? "From" : "To"}</span>
      <select className={`${input} w-auto`} aria-label={side === "a" ? "Compare from revision" : "Compare to revision"} value={pair?.[side] ?? ""}
        onChange={(ev) => setPair({ ...(pair ?? { a: 0, b: 0 }), [side]: Number(ev.target.value) })}>
        {revs.map((r) => <option key={r.revision} value={r.revision}>R{r.revision} {r.status === "issued" ? "issued" : "draft"}</option>)}
      </select>
    </label>
  );

  return (
    <div className="p-5 max-w-[1500px] mx-auto flex flex-col gap-3">
      <PageHeader title={`History: ${e.title}`} subtitle={project.data ? `${project.data.code}  ${project.data.name}` : undefined}>
        <EstimateStatus status={e.status} revision={e.revision} />
        <Button component={Link} to={`/estimates/${e.id}`}>Estimate</Button>
      </PageHeader>

      {h.not_kept.length > 0 && (
        <Alert severity="info">{notKept} {h.not_kept.length === 1 ? "was" : "were"} issued before the history was kept, so {h.not_kept.length === 1 ? "it is" : "they are"} not
          recorded and cannot be compared or printed again.</Alert>)}

      <Card title="Revisions">
        <div className="overflow-x-auto">
          <table className="w-full text-[12.5px] border-collapse" aria-label="Revisions">
            <thead>
              <tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                <th className={th}>Revision</th><th className={`${th} text-right`}>Total (Rs)</th><th className={`${th} text-right`}>Items</th>
                <th className={th}>Prepared by</th><th className={th}>Issued</th><th className={th}>Notes</th><th className={th} />
              </tr>
            </thead>
            <tbody>
              {revs.map((r) => (
                <tr key={r.revision} className="border-b border-[var(--clp-border)] last:border-0 align-top">
                  <td className={td}><EstimateStatus status={r.status} revision={r.revision} />{r.current && <span className="text-[11px] text-[var(--clp-ink-3)]"> current</span>}</td>
                  <td className={`${td} text-right num font-semibold`}>{fmt(r.total, 0)}</td>
                  <td className={`${td} text-right num`}>{r.item_count}</td>
                  <td className={td}>{r.prepared_by_name || "-"}</td>
                  <td className={td}>{r.issued_at ? `${r.issued_by_name}, ${fmtDate(r.issued_at)}` : "not issued"}</td>
                  <td className={`${td} max-w-[420px]`}><div className="line-clamp-3 whitespace-pre-wrap text-[var(--clp-ink-2)]">{r.notes}</div></td>
                  <td className={`${td} text-right`}>
                    <Tooltip title={`R${r.revision} as ${r.status === "issued" ? "issued" : "it stands"} (PDF)`}>
                      <IconButton size="small" aria-label={`PDF of R${r.revision}`}
                        onClick={() => download(`/estimates/${e.id}/revisions/${r.revision}/estimate.pdf`, `estimate_R${r.revision}.pdf`).catch(fail)}>
                        <PictureAsPdfOutlined fontSize="small" /></IconButton>
                    </Tooltip>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Comparative statement" action={revs.length >= 2 && (
        <div className="flex flex-wrap items-center gap-3">
          {pick("a")}{pick("b")}
          <Button size="small" startIcon={<PictureAsPdfOutlined />} disabled={!c}
            onClick={() => pair && download(`/estimates/${e.id}/compare.pdf?a=${pair.a}&b=${pair.b}`, "comparison.pdf").catch(fail)}>PDF</Button>
        </div>)}>
        {revs.length < 2 ? (
          <Empty title="One revision so far">Once the estimate is issued and revised, each revision can be compared with another here.</Empty>
        ) : pair && pair.a === pair.b ? (
          <div className="p-4 text-[13px] text-[var(--clp-ink-3)]">Choose two different revisions.</div>
        ) : cmp.error ? (
          <div className="p-4 text-[13px] text-[var(--clp-bad)]" role="alert">{(cmp.error as Error).message}</div>
        ) : !c ? (
          <div className="p-4 text-[13px] text-[var(--clp-ink-3)]">Comparing</div>
        ) : (
          <div className="flex flex-col gap-3 pb-3">
            <div className="px-3 pt-3 text-[13px]">
              <span className="font-semibold">
                {c.change === 0 ? `R${c.rev_b} carries the same figure as R${c.rev_a}.`
                  : `R${c.rev_b} is Rs ${fmt(Math.abs(c.change), 0)} ${c.change > 0 ? "more" : "less"} than R${c.rev_a}${c.change_pct !== null ? ` (${fmt(Math.abs(c.change_pct))} %)` : ""}.`}
              </span>
              <span className="text-[var(--clp-ink-2)]"> {c.counts.changed} changed, {c.counts.added} added, {c.counts.omitted} omitted, {c.counts.unchanged} unchanged.</span>
              {c.status_b === "draft" && <span className="text-[var(--clp-ink-3)]"> R{c.rev_b} is a draft: its figures are as it stands now.</span>}
            </div>
            <ItemsTable c={c} />
            <div className="px-3 max-w-[760px]"><AbstractTable c={c} /></div>
            <div className="px-3 text-[11.5px] text-[var(--clp-ink-3)]">
              Items are matched by their identifier in the estimate, which each keeps from revision to revision; each amount is as its revision worked it
              out. Quantities and rates are compared only where the unit is the same.
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
