import Button from "@mui/material/Button";
import { type ReactElement, useState } from "react";
import { CartesianGrid, LabelList, Legend, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";
import type { Chart, ChartAxis, ChartSeries, LabelSide } from "../api/types";
import { fmt } from "../lib/format";
import { Fx, Prose } from "./Fx";

// Categorical slots, validated together for colour-blind separation in both themes. A series names its slot, so an entity keeps its
// colour when another is left out; one that names none takes slot 1 if it is the first, slot 2 otherwise (the column's capacity and
// design forces). The data and the figure adopted are drawn in neutral inks.
const SLOTS = ["var(--viz-series-1)", "var(--viz-series-2)", "var(--viz-series-3)", "var(--viz-series-4)", "var(--viz-series-5)"];
const INKS = { muted: "var(--clp-ink-3)", strong: "var(--clp-ink)" };

function colour(s: ChartSeries, i: number): string {
  if (s.ink) return INKS[s.ink];
  if (s.slot && s.slot >= 1 && s.slot <= SLOTS.length) return SLOTS[s.slot - 1];
  return SLOTS[Math.min(i, 1)];
}

/** An axis's title, with its unit where it has one. */
export function axisTitle(a: ChartAxis): string {
  return a.unit ? `${a.label.replace(/_/g, "")} (${a.unit})` : a.label.replace(/_/g, "");
}

/** A value on an axis: a year as a year, anything else to `dp` decimals. */
function onAxis(a: ChartAxis, v: number, dp: number): string {
  return a.year ? String(Math.round(v)) : fmt(v, dp);
}

interface Point { x: number; y: number; label?: string; series: string; side: LabelSide }

/** Labels read away from each other: in a series of points, the leftmost label goes to the left of its point; a series may set all
 * its labels to the left, or each point's side (or none, its label not drawn). */
function sides(points: [number, number][], left = false, given?: LabelSide[]): LabelSide[] {
  if (given) return points.map((_, i) => given[i] ?? "right");
  if (left) return points.map(() => "left");
  if (points.length < 2) return points.map(() => "right");
  const leftmost = points.reduce((best, p, i) => (p[0] < points[best][0] ? i : best), 0);
  return points.map((_, i) => (i === leftmost ? "left" : "right"));
}

interface Box { x?: number; width?: number }
const MARGIN = { top: 8, right: 16, bottom: 14, left: 4 };
const LABEL_EM = 6.4; // the width of a character of an 11 px label, near enough to keep a label within the chart

/** Whether a point's label reads to its left: on the side asked, unless it would run off the chart there and fits on the other side
 * (the last point of a curve near the plot's right edge, on a narrow panel). */
export function labelLeft(left: boolean, cx: number, label: string, plot?: Box): boolean {
  if (plot?.x === undefined || plot.width === undefined) return left;
  const wide = 9 + label.length * LABEL_EM;
  const offRight = cx + wide > plot.x + plot.width + MARGIN.right, offLeft = cx - wide < plot.x;
  return left ? !(offLeft && !offRight) : offRight && !offLeft;
}

/** The chart at a fixed width as it is, or in a container that follows its panel. */
function Sized({ width, children }: { width?: number; children: ReactElement }) {
  return width ? children : <ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer>;
}

/**
 * An x-y chart from the generic result contract, with a table view of every series. With `width` the chart is drawn at that fixed
 * size, without the table switch: for print, where a responsive container has nothing to measure.
 */
export function ChartView({ chart, width }: { chart: Chart; width?: number }) {
  const [asTable, setAsTable] = useState(false);
  const below = chart.series.some((s) => s.points.some(([, y]) => y < 0)); // hogging moments, for one, are drawn negative
  const many = chart.series.length > 3; // the legend takes more than one line
  const xTicks = [...(chart.x.ticks ?? [])].sort((p, q) => p - q); // ticks of the axis's own: it runs from the first to the last
  // room for the longest tick (a population of 2,40,000 is six digits) beside the turned axis title
  const yDigits = Math.max(...chart.series.flatMap((s) => s.points.map(([, y]) => String(Math.round(Math.abs(y))).length + (y < 0 ? 1 : 0))), 1);
  const yWidth = Math.max(56, 24 + 7 * yDigits);
  const data = chart.series.map((s) => {
    const side = sides(s.points, s.labels_left, s.label_sides);
    return s.points.map(([x, y], i): Point => ({ x, y, label: s.labels?.[i], series: s.name, side: side[i] }));
  });

  return (
    <section className="p-3" aria-label={chart.title}>
      <header className="flex items-center gap-2 mb-1">
        <h3 className="m-0 text-[12.5px] font-semibold"><Prose>{chart.title}</Prose></h3>
        {!width && <Button size="small" className="!ml-auto" onClick={() => setAsTable(!asTable)}>{asTable ? "Chart" : "Table"}</Button>}
      </header>
      {asTable ? (
        <div className="max-h-[300px] overflow-y-auto">
          {chart.series.map((s, i) => (
            <table key={s.name} className="w-full text-[12px] border-collapse mb-3">
              <caption className="text-left font-semibold text-[11.5px] py-1">{s.name}</caption>
              <thead>
                <tr className="text-left text-[11px] text-[var(--clp-ink-3)] border-b border-[var(--clp-border)]">
                  {s.labels && <th className="py-1 font-semibold">Point</th>}
                  <th className="py-1 font-semibold text-right"><Fx>{chart.x.label}</Fx>{chart.x.unit && ` (${chart.x.unit})`}</th>
                  <th className="py-1 font-semibold text-right"><Fx>{chart.y.label}</Fx>{chart.y.unit && ` (${chart.y.unit})`}</th>
                </tr>
              </thead>
              <tbody>
                {data[i].map((p, j) => (
                  <tr key={j} className="border-b border-[var(--clp-border)] last:border-0">
                    {s.labels && <td className="py-0.5">{p.label}</td>}
                    <td className="py-0.5 text-right num">{onAxis(chart.x, p.x, 2)}</td>
                    <td className="py-0.5 text-right num">{onAxis(chart.y, p.y, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ))}
        </div>
      ) : (
        <div className={many ? "h-[280px]" : "h-[236px]"} role="img" aria-label={`${chart.title}: ${chart.series.map((s) => s.name).join(" and ")}`}>
          <Sized width={width}>
            <ScatterChart margin={MARGIN} {...(width ? { width, height: many ? 280 : 236 } : {})}>
              <CartesianGrid stroke="var(--viz-grid)" />
              <XAxis type="number" dataKey="x" name={chart.x.label} unit="" tick={{ fontSize: 11, fill: "var(--clp-ink-3)" }} tickLine={false}
                axisLine={{ stroke: "var(--viz-axis)" }} ticks={xTicks.length ? xTicks : undefined}
                domain={xTicks.length ? [(lo: number) => Math.min(lo, xTicks[0]), (hi: number) => Math.max(hi, xTicks[xTicks.length - 1])]
                  : chart.x.from_zero === false ? ["auto", "auto"] : [0, "auto"]}
                tickFormatter={(v: number) => (chart.x.year ? String(Math.round(v)) : String(v))}
                label={{ value: axisTitle(chart.x), position: "insideBottom", offset: -8, fontSize: 11, fill: "var(--clp-ink-2)" }} />
              <YAxis type="number" dataKey="y" name={chart.y.label} tick={{ fontSize: 11, fill: "var(--clp-ink-3)" }} tickLine={false} axisLine={false}
                domain={[below || chart.y.from_zero === false ? "auto" : 0, "auto"]} width={yWidth}
                label={{ value: axisTitle(chart.y), angle: -90, position: "insideLeft", offset: 6, fontSize: 11, fill: "var(--clp-ink-2)" }} />
              <Tooltip
                cursor={{ stroke: "var(--clp-ink-3)", strokeDasharray: "3 3" }}
                content={({ active, payload }) => {
                  const p = active ? (payload?.[0]?.payload as Point | undefined) : undefined;
                  return p ? (
                    <div className="rounded border border-[var(--clp-border)] bg-[var(--clp-panel)] px-2.5 py-1.5 text-xs shadow-md">
                      <div className="text-[var(--clp-ink-2)]">{p.label ?? p.series}</div>
                      <div className="num"><Fx>{chart.x.label}</Fx> {onAxis(chart.x, p.x, 2)} {chart.x.unit}</div>
                      <div className="num"><Fx>{chart.y.label}</Fx> {onAxis(chart.y, p.y, 1)} {chart.y.unit}</div>
                    </div>
                  ) : null;
                }}
              />
              {/* in the order the engine gives (each method keeps its place), the names in the text ink: the marker carries the colour; a gap
                  below it clears the top tick's label */}
              <Legend verticalAlign="top" height={many ? undefined : 32} iconSize={10} itemSorter={null} wrapperStyle={{ fontSize: 11, paddingBottom: 8 }}
                formatter={(name: string) => <span style={{ color: "var(--clp-ink-2)" }}>{name}</span>} />
              {chart.series.map((s, i) => s.kind === "line" ? (
                <Scatter key={s.name} name={s.name} data={data[i]} fill={colour(s, i)} lineType="joint"
                  line={{ stroke: colour(s, i), strokeWidth: 2, ...(s.dashed ? { strokeDasharray: "6 4" } : {}) }}
                  shape={() => <g />} legendType={s.dashed ? "plainline" : "line"} isAnimationActive={false} />
              ) : (
                <Scatter key={s.name} name={s.name} data={data[i]} fill={colour(s, i)} shape="circle" legendType="circle"
                  stroke="var(--clp-panel)" strokeWidth={2} isAnimationActive={false}>
                  <LabelList
                    dataKey="label"
                    content={(p) => {
                      const pt = data[i][Number(p.index)];
                      if (!pt?.label || pt.side === "none" || p.x === undefined || p.y === undefined) return null;
                      // p.x / p.y locate the marker's box; its centre is half the marker size further on
                      const cx = Number(p.x) + Number(p.width ?? 0) / 2, cy = Number(p.y) + Number(p.height ?? 0) / 2;
                      const left = labelLeft(pt.side === "left", cx, pt.label, p.parentViewBox as Box | undefined);
                      return <text x={cx + (left ? -9 : 9)} y={cy} dy={4} textAnchor={left ? "end" : "start"} fontSize={11} fill="var(--clp-ink-2)"
                        stroke="var(--clp-panel)" strokeWidth={3} paintOrder="stroke">{pt.label}</text>; // a halo, to read across a line
                    }}
                  />
                </Scatter>
              ))}
            </ScatterChart>
          </Sized>
        </div>
      )}
      {chart.note && <p className="m-0 mt-1 text-[11.5px] text-[var(--clp-ink-3)]"><Prose>{chart.note}</Prose></p>}
    </section>
  );
}
