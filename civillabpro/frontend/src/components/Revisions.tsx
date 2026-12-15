import ArticleOutlined from "@mui/icons-material/ArticleOutlined";
import DesignServicesOutlined from "@mui/icons-material/DesignServicesOutlined";
import PictureAsPdfOutlined from "@mui/icons-material/PictureAsPdfOutlined";
import TableChartOutlined from "@mui/icons-material/TableChartOutlined";
import Button from "@mui/material/Button";
import IconButton from "@mui/material/IconButton";
import Tooltip from "@mui/material/Tooltip";
import { useState } from "react";
import { download } from "../api/client";
import { useDesignComparison, useDesignHistory, useDesignRevision } from "../api/hooks";
import type { CheckSide, ComparedAmount, DesignResult, DesignRevision, DesignRevisionSummary, SchemaProp } from "../api/types";
import { fmt, fmtDate, fmtDateTime } from "../lib/format";
import { inputChanges, loadable, resultChanges } from "../lib/revisions";
import { fxNodes, Unit } from "./Fx";
import type { Values } from "./PropertyGrid";
import { ReviewChip, StatusChip } from "./Status";

const th = "py-1.5 px-2 font-semibold text-left";
const td = "py-1 px-2 align-top";

/** Who approved a revision, as recorded. */
export function approval(r: Pick<DesignRevisionSummary, "review_status" | "approved_by_name" | "approved_at">): string {
  if (r.review_status !== "approved") return "Not approved";
  if (!r.approved_by_name) return "Approved (the checker was not recorded)";
  return `Approved by ${r.approved_by_name}${r.approved_at ? ` on ${fmtDate(r.approved_at)}` : ""}`;
}

/**
 * A saved design's revisions, newest first. Selecting one shows who saved and approved it, its documents as issued, and how its
 * inputs and results differ from what is on screen, or from another revision (STR-027); a superseded revision's inputs can be loaded
 * into the editor to save again.
 */
export function RevisionHistory({ designId, props, defaults, values, live, canLoad, onLoad, onError }: {
  designId: string | undefined;
  props: Record<string, SchemaProp>;
  defaults: Values;
  values: Values;
  live: DesignResult | undefined;
  canLoad: boolean;
  onLoad: (inputs: Values, revision: number) => void;
  onError: (e: unknown) => void;
}) {
  const history = useDesignHistory(designId);
  const revs = history.data?.revisions ?? [];
  const [picked, setPicked] = useState<number | null>(null);
  const [against, setAgainst] = useState<number | null>(null); // null: what is on screen
  // The revision before the current one by default: what changed last.
  const selected = revs.find((r) => r.revision === picked) ?? revs[1] ?? revs[0];
  const detail = useDesignRevision(designId, selected?.revision);

  if (!designId) return <p className="p-4 m-0 text-[13px] text-[var(--clp-ink-3)]">Save the design to start its history. Each save after that is a revision, kept with its inputs, results and documents.</p>;
  if (history.error) return <p className="p-4 m-0 text-[13px] text-[var(--clp-bad)]" role="alert">The history could not be loaded. {(history.error as Error).message}</p>;
  if (!history.data) return <p className="p-4 m-0 text-[13px] text-[var(--clp-ink-3)]">Loading the history</p>;

  return (
    <div className="text-[13px]">
      <table className="w-full border-collapse" aria-label="Revisions">
        <thead>
          <tr className="text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
            <th className={th}>Rev.</th><th className={th}>Result</th><th className={th}>Review</th><th className={th}>Saved</th>
          </tr>
        </thead>
        <tbody>
          {revs.map((r) => {
            const on = r.revision === selected?.revision;
            return (
              <tr key={r.revision} aria-selected={on} tabIndex={0} onClick={() => setPicked(r.revision)} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && setPicked(r.revision)}
                className={`border-b border-[var(--clp-border)] cursor-pointer ${on ? "bg-[var(--clp-panel-2)] shadow-[inset_3px_0_0_var(--clp-accent)]" : "hover:bg-[var(--clp-panel-2)]"}`}>
                <td className={`${td} num font-semibold whitespace-nowrap`}>R{r.revision}{r.current && <span className="ml-1 text-[11px] font-normal text-[var(--clp-ink-3)]">current</span>}</td>
                <td className={td}><StatusChip status={r.status} /></td>
                <td className={td}><ReviewChip status={r.review_status} /></td>
                <td className={`${td} text-[var(--clp-ink-2)]`}>{r.saved_by_name || "-"}<div className="text-[11px] text-[var(--clp-ink-3)] whitespace-nowrap">{r.saved_at ? fmtDate(r.saved_at) : "date not recorded"}</div></td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {revs.length === 1 && <p className="px-3 m-0 mt-2 text-[12px] text-[var(--clp-ink-3)]">No earlier revision yet: saving changed inputs supersedes this one and keeps it here.</p>}
      {selected && (
        <RevisionDetail designId={designId} summary={selected} detail={detail.data} loading={detail.isLoading} props={props} defaults={defaults} values={values}
          live={live} canLoad={canLoad} onLoad={onLoad} onError={onError} others={revs.map((x) => x.revision).filter((n) => n !== selected.revision)}
          against={against !== null && against !== selected.revision && revs.some((x) => x.revision === against) ? against : null} onAgainst={setAgainst} />
      )}
    </div>
  );
}

function RevisionDetail({ designId, summary: r, detail, loading, props, defaults, values, live, canLoad, onLoad, onError, others, against, onAgainst }: {
  designId: string; summary: DesignRevisionSummary; detail: DesignRevision | undefined; loading: boolean; props: Record<string, SchemaProp>;
  defaults: Values; values: Values; live: DesignResult | undefined; canLoad: boolean; onLoad: (inputs: Values, revision: number) => void; onError: (e: unknown) => void;
  others: number[]; against: number | null; onAgainst: (rev: number | null) => void;
}) {
  const base = `/designs/${designId}/revisions/${r.revision}`;
  const get = (file: string) => download(`${base}/${file}`, `R${r.revision}_${file}`).catch(onError);
  const inputs = detail ? inputChanges(props, detail.inputs, values) : [];
  const results = detail ? resultChanges(detail.result, live) : [];
  return (
    <section className="mt-3 border-t border-[var(--clp-border)]" aria-label={`Revision R${r.revision}`}>
      <div className="px-3 pt-3 flex items-center gap-2">
        <h3 className="m-0 text-[13px] font-semibold">R{r.revision}{r.current ? " (current)" : ""}</h3>
        <div className="ml-auto flex">
          <Tooltip title={`Report of R${r.revision} (PDF)`}><IconButton size="small" aria-label={`Report of R${r.revision}`} onClick={() => get("report.pdf")}><PictureAsPdfOutlined fontSize="small" /></IconButton></Tooltip>
          <Tooltip title={`Report of R${r.revision} (Word)`}><IconButton size="small" aria-label={`Word report of R${r.revision}`} onClick={() => get("report.docx")}><ArticleOutlined fontSize="small" /></IconButton></Tooltip>
          <Tooltip title={`Bar schedule of R${r.revision} (Excel)`}><span><IconButton size="small" aria-label={`Bar schedule of R${r.revision}`} disabled={!detail?.result.bbs} onClick={() => get("bbs.xlsx")}><TableChartOutlined fontSize="small" /></IconButton></span></Tooltip>
          <Tooltip title={`Drawing of R${r.revision} (DXF)`}><span><IconButton size="small" aria-label={`Drawing of R${r.revision}`} disabled={!detail?.result.drawing} onClick={() => get("drawing.dxf")}><DesignServicesOutlined fontSize="small" /></IconButton></span></Tooltip>
        </div>
      </div>
      <dl className="px-3 my-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[12px]">
        <dt className="text-[var(--clp-ink-3)]">Saved</dt><dd className="m-0">{r.saved_by_name || "-"}{r.saved_at && `, ${fmtDateTime(r.saved_at)}`}</dd>
        <dt className="text-[var(--clp-ink-3)]">Review</dt><dd className="m-0">{approval(r)}</dd>
        {r.superseded_at && <><dt className="text-[var(--clp-ink-3)]">Superseded</dt><dd className="m-0">{fmtDateTime(r.superseded_at)}</dd></>}
        <dt className="text-[var(--clp-ink-3)]">Engine</dt><dd className="m-0">{r.engine_version}</dd>
      </dl>
      {!r.current && canLoad && detail && (
        <div className="px-3 mb-2">
          <Button size="small" variant="outlined" onClick={() => onLoad(loadable(props, defaults, detail.inputs), r.revision)}>Load these inputs</Button>
          <div className="mt-1 text-[11px] text-[var(--clp-ink-3)]">Puts them in the editor; save to issue them as the next revision.</div>
        </div>
      )}
      {others.length > 0 && (
        <div className="px-3 mt-3 flex items-center gap-2 text-[12px]">
          <label htmlFor="rev-against" className="text-[var(--clp-ink-3)]">Compare with</label>
          <select id="rev-against" value={against === null ? "" : String(against)} onChange={(e) => onAgainst(e.target.value === "" ? null : Number(e.target.value))}
            className="h-6 px-1 bg-transparent border border-[var(--clp-border)] rounded text-[12px] text-[var(--clp-ink)] cursor-pointer">
            <option value="">What is on screen</option>
            {others.map((n) => <option key={n} value={n}>R{n}</option>)}
          </select>
        </div>
      )}
      {against !== null ? <RevisionComparison designId={designId} a={r.revision} b={against} onError={onError} /> : loading || !detail ? <p className="px-3 m-0 text-[var(--clp-ink-3)]">Loading R{r.revision}</p> : (
        <>
          <h4 className="px-3 mt-3 mb-1 text-[12px] font-semibold">Inputs against those on screen</h4>
          {inputs.length === 0 ? <p className="px-3 m-0 text-[12px] text-[var(--clp-ink-3)]">The same inputs as on screen.</p> : (
            <table className="w-full border-collapse" aria-label="Inputs changed">
              <thead><tr className="text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]"><th className={th}>Input</th><th className={th}>R{r.revision}</th><th className={th}>On screen</th></tr></thead>
              <tbody>
                {inputs.map((d) => (
                  <tr key={d.key} className="border-b border-[var(--clp-border)] last:border-0">
                    <td className={td}>{fxNodes(d.title, true)}{d.unit && <span className="text-[11px] text-[var(--clp-ink-3)]"> <Unit>{d.unit}</Unit></span>}</td>
                    <td className={`${td} num`}>{d.then}</td><td className={`${td} num font-semibold`}>{d.now}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <h4 className="px-3 mt-3 mb-1 text-[12px] font-semibold">Results against those on screen</h4>
          <table className="w-full border-collapse" aria-label="Results compared">
            <thead><tr className="text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]"><th className={th}>Result</th><th className={th}>R{r.revision}</th><th className={th}>On screen</th></tr></thead>
            <tbody>
              {results.map((x) => (
                <tr key={x.label} className="border-b border-[var(--clp-border)] last:border-0">
                  <td className={td}>{x.label}{x.unit && <span className="text-[11px] text-[var(--clp-ink-3)]"> <Unit>{x.unit}</Unit></span>}</td>
                  <td className={`${td} num`}>{x.then}</td><td className={`${td} num ${x.changed ? "font-semibold" : "text-[var(--clp-ink-3)]"}`}>{x.now}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {r.engine_version !== live?.engine_version && live && (
            <p className="px-3 m-0 mt-2 text-[11px] text-[var(--clp-ink-3)]">R{r.revision} was worked by engine {r.engine_version}; the results on screen by {live.engine_version}.</p>
          )}
        </>
      )}
    </section>
  );
}

const signed = (q: ComparedAmount) => (q.change === null ? "-" : q.change === 0 ? "0" : `${q.change > 0 ? "+" : ""}${fmt(q.change, q.dp)}`);

function Verdict({ side }: { side: CheckSide | null }) {
  if (!side) return <span className="text-[var(--clp-ink-3)]">-</span>;
  return <>{side.shown} <span className={`font-semibold ${side.ok ? "text-[var(--clp-ok)]" : "text-[var(--clp-bad)]"}`}>{side.ok ? "OK" : "Not OK"}</span></>;
}

/** Two recorded revisions side by side, from the server: the inputs that differ, the results, the checks that changed, the quantities and the steel. */
function RevisionComparison({ designId, a, b, onError }: { designId: string; a: number; b: number; onError: (e: unknown) => void }) {
  const cmp = useDesignComparison(designId, a, b);
  if (cmp.error) return <p className="px-3 m-0 mt-2 text-[12px] text-[var(--clp-bad)]" role="alert">The comparison could not be loaded. {(cmp.error as Error).message}</p>;
  if (!cmp.data) return <p className="px-3 m-0 mt-2 text-[var(--clp-ink-3)]">Comparing R{a} with R{b}</p>;
  const c = cmp.data;
  const n = c.counts;
  const differ = c.checks.filter((x) => x.state !== "same");
  const ra = `R${a}`, rb = `R${b}`;
  const head = (cols: string[]) => (
    <thead><tr className="text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">{cols.map((h, i) => <th key={h} className={`${th} ${i ? "text-right" : ""}`}>{h}</th>)}</tr></thead>
  );
  const amounts = (rows: ComparedAmount[], label: string) => (
    <table className="w-full border-collapse" aria-label={label}>
      {head(["Item", ra, rb, "Change"])}
      <tbody>
        {rows.map((q) => (
          <tr key={q.label} className={`border-b border-[var(--clp-border)] last:border-0 ${q.label === "Total" ? "font-semibold" : ""}`}>
            <td className={td}>{q.label}{q.unit && <span className="text-[11px] text-[var(--clp-ink-3)]"> <Unit>{q.unit}</Unit></span>}</td>
            <td className={`${td} num text-right`}>{fmt(q.a, q.dp)}</td><td className={`${td} num text-right`}>{fmt(q.b, q.dp)}</td>
            <td className={`${td} num text-right ${q.change ? "font-semibold" : "text-[var(--clp-ink-3)]"}`}>{signed(q)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
  return (
    <div aria-label={`${ra} compared with ${rb}`} role="group">
      <div className="px-3 mt-2 flex items-start gap-2">
        <p className="m-0 text-[12px] text-[var(--clp-ink-2)]">
          {n.inputs === 1 ? "1 input differs" : `${n.inputs} inputs differ`}. Checks: {n.changed} changed ({n.worse} worse), {n.added} added, {n.removed} removed, {n.same} the same.
        </p>
        <Tooltip title={`Comparison of ${ra} and ${rb} (PDF)`}>
          <IconButton size="small" className="!ml-auto" aria-label={`Comparison of ${ra} and ${rb}`}
            onClick={() => download(`/designs/${designId}/compare.pdf?a=${a}&b=${b}`, `${ra}_${rb}_comparison.pdf`).catch(onError)}>
            <PictureAsPdfOutlined fontSize="small" />
          </IconButton>
        </Tooltip>
      </div>
      {c.a.engine_version !== c.b.engine_version && (
        <p className="px-3 m-0 mt-1 text-[11px] text-[var(--clp-ink-3)]">{ra} was worked by engine {c.a.engine_version} and {rb} by {c.b.engine_version}; each is shown as worked then.</p>
      )}
      <h4 className="px-3 mt-3 mb-1 text-[12px] font-semibold">Inputs</h4>
      {c.inputs.length === 0 ? <p className="px-3 m-0 text-[12px] text-[var(--clp-ink-3)]">The same inputs in both.</p> : (
        <table className="w-full border-collapse" aria-label="Inputs compared">
          <thead><tr className="text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]"><th className={th}>Input</th><th className={th}>{ra}</th><th className={th}>{rb}</th></tr></thead>
          <tbody>
            {c.inputs.map((d) => (
              <tr key={d.key} className="border-b border-[var(--clp-border)] last:border-0">
                <td className={td}>{fxNodes(d.title, true)}{d.unit && <span className="text-[11px] text-[var(--clp-ink-3)]"> <Unit>{d.unit}</Unit></span>}</td>
                <td className={`${td} num`}>{d.a.map((x, i) => <div key={i}>{x}</div>)}</td>
                <td className={`${td} num font-semibold`}>{d.b.map((x, i) => <div key={i}>{x}</div>)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <h4 className="px-3 mt-3 mb-1 text-[12px] font-semibold">Results</h4>
      <table className="w-full border-collapse" aria-label="Results of the two revisions">
        <thead><tr className="text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]"><th className={th}>Result</th><th className={th}>{ra}</th><th className={th}>{rb}</th></tr></thead>
        <tbody>
          {c.results.map((x) => (
            <tr key={x.label} className="border-b border-[var(--clp-border)] last:border-0">
              <td className={td}>{x.label}{x.unit && <span className="text-[11px] text-[var(--clp-ink-3)]"> <Unit>{x.unit}</Unit></span>}</td>
              <td className={`${td} num`}>{x.a}</td><td className={`${td} num ${x.changed ? "font-semibold" : "text-[var(--clp-ink-3)]"}`}>{x.b}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <h4 className="px-3 mt-3 mb-1 text-[12px] font-semibold">Checks that differ</h4>
      {differ.length === 0 ? <p className="px-3 m-0 text-[12px] text-[var(--clp-ink-3)]">Every check is the same in both.</p> : (
        <table className="w-full border-collapse" aria-label="Checks that differ">
          {head(["Check", ra, rb])}
          <tbody>
            {differ.map((x, i) => (
              <tr key={`${x.id}-${i}`} className="border-b border-[var(--clp-border)] last:border-0">
                <td className={td}>{fxNodes(x.title, true)}
                  <div className="text-[11px] text-[var(--clp-ink-3)]">{x.ref}{x.state === "added" ? `; added in ${rb}` : x.state === "removed" ? `; not in ${rb}` : ""}</div>
                </td>
                <td className={`${td} num text-right whitespace-nowrap`}><Verdict side={x.a} /></td><td className={`${td} num text-right whitespace-nowrap`}><Verdict side={x.b} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {n.same > 0 && differ.length > 0 && <p className="px-3 m-0 mt-1 text-[11px] text-[var(--clp-ink-3)]">The other {n.same} {n.same === 1 ? "check is" : "checks are"} the same in both.</p>}
      {c.quantities.length > 0 && <><h4 className="px-3 mt-3 mb-1 text-[12px] font-semibold">Quantities</h4>{amounts(c.quantities, "Quantities compared")}</>}
      {c.steel.length > 0 && <><h4 className="px-3 mt-3 mb-1 text-[12px] font-semibold">Steel by diameter</h4>{amounts(c.steel, "Steel by diameter")}</>}
    </div>
  );
}
