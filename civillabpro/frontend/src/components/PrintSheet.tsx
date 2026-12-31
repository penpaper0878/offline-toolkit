import type { DesignResult, ElementSpec } from "../api/types";
import { fmt } from "../lib/format";
import { inputGroups, type PrintMeta } from "../lib/print";
import { CalcSheet, ChecksTable } from "./CalcSheet";
import { ChartView } from "./ChartView";
import { StaticDrawing } from "./DrawingCanvas";
import { fxNodes, Unit } from "./Fx";
import type { Values } from "./PropertyGrid";
import { BbsTable, QuantitiesPanel } from "./Schedule";

const STATUS = { ok: "All checks OK", not_ok: "Checks not met", stopped: "Stopped" } as const;
const h2 = "mt-5 mb-2 text-[14px] font-semibold border-b border-[var(--clp-ink)] pb-0.5";
const cell = "py-1 px-2 border-b border-[var(--clp-border)] align-top";

/**
 * The title block as the reports print it: the organisation's logo, when there is one, in a panel down its left side, and the
 * address and contact line beneath it (PLAT-017).
 */
export function TitleBlock({ meta }: { meta: Pick<PrintMeta, "organisation" | "project" | "job" | "calculation" | "client" | "revision" | "designed" | "checked" | "date" | "logo" | "letterhead"> }) {
  const rows: [string, string][][] = [
    [["Organisation", meta.organisation], ["Project", meta.project], ["Job no.", meta.job]],
    [["Calculation", meta.calculation], ["Client", meta.client], ["Rev.", meta.revision]],
    [["Designed", meta.designed], ["Checked", meta.checked], ["Date", meta.date]],
  ];
  const panel = meta.logo ? 34 / 180 : 0; // the reports' 34 mm panel on 180 mm of text width
  const width = (frac: number) => ({ width: `${(frac * (1 - panel) * 100).toFixed(1)}%` });
  return (
    <>
      <table className="w-full border-collapse text-[12px] table-fixed" aria-label="Title block">
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {i === 0 && meta.logo && (
                <td rowSpan={3} className="border border-[var(--clp-border)] p-2 text-center align-middle" style={{ width: `${(panel * 100).toFixed(1)}%` }}>
                  <img src={meta.logo} alt={`Logo of ${meta.organisation}`} className="inline-block max-w-full max-h-[17.6mm] object-contain" />
                </td>
              )}
              {r.map(([k, v], c) => (
                <td key={k} className="border border-[var(--clp-border)] px-2 py-1" style={width([0.4, 0.4, 0.2][c])}>
                  <div className="text-[9px] uppercase tracking-wide text-[var(--clp-ink-3)]">{k}</div>
                  <div className="font-semibold truncate">{v || "-"}</div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {meta.letterhead && <p className="m-0 mt-1 text-[10px] text-[var(--clp-ink-3)]" aria-label="Address and contact">{meta.letterhead}</p>}
    </>
  );
}

/**
 * The calculation as printed from the browser (UI-012): the title block, a summary, the inputs, the calculation sheet, the checks,
 * the bar schedule, the quantities, the drawings and the charts, in the light palette whatever the theme. A trial (inputs not saved
 * as a revision) says so at the top. Until the results on screen match the inputs on screen it prints a notice instead.
 */
export function PrintSheet({ spec, values, result, meta, notReady }: {
  spec: ElementSpec;
  values: Values;
  result: DesignResult | undefined;
  meta: PrintMeta;
  /** Why the results on screen cannot be printed yet, or null when they can. */
  notReady: string | null;
}) {
  return (
    <div className="clp-print text-[12px]" aria-label="Print version of the calculation">
      <TitleBlock meta={meta} />
      {notReady || !result ? (
        <p role="alert" className="mt-6 text-[14px]">{notReady ?? "There is no calculation to print yet."}</p>
      ) : (
        <>
          {meta.trial && (
            <p className="mt-3 mb-0 px-3 py-2 border-2 border-[var(--clp-warn)] font-semibold" role="note">
              Trial calculation, not saved: these inputs are not a revision of record. Issue the report from a saved revision.
            </p>
          )}
          <h1 className="mt-4 mb-1 text-[18px]">{meta.calculation}</h1>
          <p className="m-0">
            Design basis: {result.code_basis.join(", ")}. Engine {spec.type.replace(/_/g, " ")} {result.engine_version}.{" "}
            <b>{STATUS[result.status]}</b> ({result.checks_passed} of {result.checks_total} checks
            {result.max_utilisation !== null ? `, highest utilisation ${result.max_utilisation.toFixed(2)}` : ""}).
          </p>
          {result.status === "stopped" && result.stop_message && <p className="mt-2 mb-0 font-semibold">{result.stop_message}</p>}

          <h2 className={h2}>Summary</h2>
          <table className="w-full border-collapse" aria-label="Summary">
            <tbody>
              {result.key_results.map((k) => (
                <tr key={k.label}>
                  <td className={`${cell} w-1/2`}>{k.label}</td>
                  <td className={`${cell} num font-semibold`}>{fmt(k.value, k.dp)}</td>
                  <td className={cell}><Unit>{k.unit}</Unit></td>
                </tr>
              ))}
            </tbody>
          </table>

          <h2 className={h2}>Input data</h2>
          <table className="w-full border-collapse" aria-label="Input data">
            {inputGroups(spec.input_schema.properties, values).map(([group, rows]) => (
              <tbody key={group} className="clp-print-keep">
                <tr><th colSpan={3} className="text-left py-1 px-2 bg-[var(--clp-panel-2)] text-[11px]">{group}</th></tr>
                {rows.map((r) => (
                  <tr key={r.key}>
                    <td className={`${cell} w-1/2`}>{fxNodes(r.title, true)}</td>
                    <td className={`${cell} whitespace-pre-line`}>{r.value}</td>
                    <td className={cell}>{r.unit && <Unit>{r.unit}</Unit>}</td>
                  </tr>
                ))}
              </tbody>
            ))}
          </table>

          <h2 className={h2}>Calculation</h2>
          <CalcSheet sheet={result.sheet} all />

          <h2 className={`${h2} clp-print-break`}>Checks</h2>
          <ChecksTable sheet={result.sheet} />

          {result.bbs && <><h2 className={h2}>Bar bending schedule</h2><BbsTable bbs={result.bbs} /></>}
          {result.quantities && <><h2 className={h2}>Quantities</h2><QuantitiesPanel q={result.quantities} /></>}

          {result.drawing && result.drawing.views.length > 0 && (
            <>
              <h2 className={`${h2} clp-print-break`}>Drawing{result.drawing.views.length > 1 ? "s" : ""}</h2>
              {result.drawing.views.map((v) => (
                <figure key={v.id} className="clp-print-keep m-0 mb-4">
                  <StaticDrawing view={v} height="95mm" />
                  <figcaption className="text-[11px] text-[var(--clp-ink-2)]">{v.title}{v.scale_note ? `, ${v.scale_note}` : ""}. Dimensions in mm.</figcaption>
                </figure>
              ))}
              {result.drawing.notes.length > 0 && (
                <ol className="m-0 pl-5 text-[11px]">{result.drawing.notes.map((n, i) => <li key={i}>{n}</li>)}</ol>
              )}
            </>
          )}

          {result.charts && result.charts.length > 0 && (
            <>
              <h2 className={h2}>Charts</h2>
              {result.charts.map((c) => <div key={c.id} className="clp-print-keep"><ChartView chart={c} width={660} /></div>)}
            </>
          )}

          <p className="mt-6 pt-1 border-t border-[var(--clp-border)] text-[10px] text-[var(--clp-ink-3)]">
            Printed from CivilLabPro OS by {meta.printedBy} on {meta.printedAt}. {spec.title} engine {result.engine_version}.
            {meta.trial ? " Trial: not a revision of record." : ` ${meta.revision} as saved.`}
          </p>
        </>
      )}
    </div>
  );
}
