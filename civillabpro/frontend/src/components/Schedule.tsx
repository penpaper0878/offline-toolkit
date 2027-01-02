import type { Bbs, Quantities, QuantityLine } from "../api/types";
import { fmt } from "../lib/format";
import { Unit } from "./Fx";

const th = "py-1.5 px-2 font-semibold text-[11px] text-[var(--clp-ink-3)]";
const td = "py-1.5 px-2";

/** The number of members a schedule is for: one where it does not say. */
export const memberCount = (n: number | undefined) => (typeof n === "number" && n >= 1 ? n : 1);

export function BbsTable({ bbs }: { bbs: Bbs }) {
  const n = memberCount(bbs.members);
  const grouped = n > 1;
  return (
    <div className="p-3 overflow-x-auto">
      {grouped && (
        <p className="mb-2 text-[12.5px]">
          For <b className="num">{n}</b> members{bbs.member_marks?.length ? <>: {bbs.member_marks.join(", ")}</> : null}. One member's steel:{" "}
          <span className="num">{fmt(bbs.member_weight_kg, 2)}</span> kg.
        </p>
      )}
      <table className="w-full min-w-[720px] border-collapse text-[12.5px]">
        <thead>
          <tr className="text-left border-b border-[var(--clp-border)]">
            <th className={th}>Mark</th><th className={th}>Description</th><th className={th}>Shape</th><th className={`${th} text-center`}>Dia</th>
            {grouped ? <><th className={`${th} text-center`}>Nos. each</th><th className={`${th} text-center`}>Total nos.</th></> : <th className={`${th} text-center`}>Nos.</th>}
            <th className={th}>Dimensions (mm)</th><th className={`${th} text-right`}>Cut length (mm)</th>
            <th className={`${th} text-right`}>Total (m)</th><th className={`${th} text-right`}>Mass (kg)</th>
          </tr>
        </thead>
        <tbody>
          {bbs.items.map((it) => (
            <tr key={it.mark} className="border-b border-[var(--clp-border)] align-top" title={`Cutting length: ${it.formula}`}>
              <td className={`${td} font-semibold`}>{it.mark}</td>
              <td className={td}>{it.description}</td>
              <td className={`${td} text-[var(--clp-ink-2)]`}>{it.shape}</td>
              <td className={`${td} text-center num`}>T{it.dia}</td>
              <td className={`${td} text-center num`}>{it.count}</td>
              {grouped && <td className={`${td} text-center num`}>{it.total_count ?? it.count * n}</td>}
              <td className={`${td} num text-[var(--clp-ink-2)]`}>{Object.entries(it.dims).map(([k, v]) => `${k} ${fmt(v, 0)}`).join(", ")}</td>
              <td className={`${td} text-right num`}>{fmt(it.cutting_length_mm, 0)}</td>
              <td className={`${td} text-right num`}>{fmt(it.total_length_m, 2)}</td>
              <td className={`${td} text-right num`}>{fmt(it.weight_kg, 2)}</td>
            </tr>
          ))}
          <tr className="font-semibold">
            <td className={td} /><td className={td}>Total</td><td className={td} colSpan={grouped ? 7 : 6} />
            <td className={`${td} text-right num`}>{fmt(bbs.total_weight_kg, 2)}</td>
          </tr>
        </tbody>
      </table>
      <div className="mt-3 flex flex-wrap gap-2">
        {bbs.summary.map((s) => (
          <div key={s.dia} className="px-2.5 py-1 rounded border border-[var(--clp-border)] bg-[var(--clp-panel-2)] text-xs num">
            <b>T{s.dia}</b> {fmt(s.length_m, 2)} m, {fmt(s.weight_kg, 2)} kg
          </div>
        ))}
      </div>
      <ul className="mt-3 pl-4 text-[11.5px] text-[var(--clp-ink-3)] leading-relaxed">{bbs.notes.map((n) => <li key={n}>{n}</li>)}</ul>
    </div>
  );
}

type QuantityRow = [string, number | null, number, string, number | undefined];
const LINE_DP: Record<QuantityLine["unit"], number> = { m3: 3, m2: 2, kg: 1, m: 2, no: 0 };  // as the server's LINE_DP

export function QuantitiesPanel({ q }: { q: Quantities }) {
  const n = memberCount(q.members);
  const one = n > 1 ? q.per_member ?? {} : {};  // one member's, under the group's
  const rows: QuantityRow[] = [
    ...(q.concrete_m3 !== undefined ? [  // a member's
      ["Concrete", q.concrete_m3, 3, "m3", one.concrete_m3],
      ["Formwork", q.formwork_m2 ?? null, 2, "m2", one.formwork_m2],
      ["Reinforcement", q.steel_kg ?? null, 1, "kg", one.steel_kg],
      ["Steel per volume of concrete", q.steel_kg_per_m3 ?? null, 1, "kg/m3", undefined],
    ] as QuantityRow[] : []),
    ...(q.pcc_m3 !== undefined ? [["Levelling course", q.pcc_m3, 3, "m3", one.pcc_m3] as QuantityRow] : []),
    ...(q.excavation_m3 !== undefined ? [["Excavation", q.excavation_m3, 3, "m3", one.excavation_m3] as QuantityRow] : []),
    ...(q.backfill_m3 !== undefined ? [["Backfill", q.backfill_m3, 3, "m3", one.backfill_m3] as QuantityRow] : []),
    // a design's own lines (D104): a count kept as "no" is shown as Nos
    ...(q.lines ?? []).map((ln) => [ln.label, ln.value, LINE_DP[ln.unit], ln.unit === "no" ? "Nos" : ln.unit, undefined] as QuantityRow),
  ];
  return (
    <div className="p-3">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-2">
        {rows.map(([label, value, dp, unit, each]) => (
          <div key={label} className="px-3 py-2 rounded border border-[var(--clp-border)] bg-[var(--clp-panel-2)]">
            <div className="text-[11px] text-[var(--clp-ink-3)]">{label}{each !== undefined ? `, ${n} members` : ""}</div>
            <div className="text-lg font-semibold num leading-tight">{fmt(value, dp)} <span className="text-xs font-normal text-[var(--clp-ink-2)]"><Unit>{unit}</Unit></span></div>
            {each !== undefined && <div className="text-[11px] text-[var(--clp-ink-3)] num">{fmt(each, dp)} <Unit>{unit}</Unit> each</div>}
          </div>
        ))}
      </div>
      <ul className="mt-3 pl-4 text-[11.5px] text-[var(--clp-ink-3)] leading-relaxed">{q.basis.map((n) => <li key={n}>{n}</li>)}</ul>
    </div>
  );
}
