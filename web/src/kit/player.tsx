// The Player page's pieces: bars for one stat split one way (with the player's own overall as a dashed line), every innings
// with the form line, match impact, rank over time, and the standard batting and bowling tables (the same columns in every
// competition). The charts picked on 23 December are in kit/playerlook.tsx.
import { useMemo } from "react";
import type { Bar, FormT, RecordTableT } from "../api";
import { f1, fx } from "../format";
import { useTheme } from "../theme";
import { FEW, Name } from "./base";
import { alpha, nameRoom, useWidth } from "./charts";
import { EChart, type Option } from "./EChart";
import { look, ts } from "./look";
import { inkOn, throughLine } from "./measure";

/** One stat split one way, as horizontal bars: the label on the left, the number at the end, the player's overall as a
 *  dashed line. `lowBetter`: economy (the shortest bar is the best). */
export function SplitBars({ rows, reference, dec = 1, height, unit = "", lowBetter = false }: {
  rows: Bar[]; reference?: number | null; dec?: number; height?: number; unit?: string; lowBetter?: boolean;
}) {
  const t = useTheme();
  const [box, w] = useWidth();
  const shown = useMemo(() => rows.filter((r) => r.value != null), [rows]);
  const names = nameRoom(shown.map((r) => r.label), 15, w);
  const option = useMemo<Option>(() => {
    const L = look(t), vals = shown.map((r) => r.value ?? 0);
    const best = lowBetter ? Math.min(...vals) : Math.max(...vals), max = Math.max(...vals, reference ?? 0, 1) * 1.05;
    // (a figure the dashed line would run through stands inside its bar instead: 23 December)
    const inside = (v: number, lit: boolean) => throughLine(v, reference, max, fx(v, dec) + unit, 17) ? { label: { position: "insideRight", color: lit ? inkOn(t.led) : t.ink } } : {};
    return {
      grid: { left: 6, right: 70, top: 8, bottom: 8, containLabel: true },
      xAxis: { show: false, max },
      yAxis: { type: "category", inverse: true, data: shown.map((r) => r.label), axisLine: { show: false }, axisTick: { show: false },
        axisLabel: { color: t.ink, fontFamily: "Bebas Neue", fontSize: ts(15), margin: 10, ...names.axis } },
      tooltip: { ...L.TT, formatter: (p: { dataIndex: number }) => { const r = shown[p.dataIndex]; return r ? `${r.label}: ${r.value == null ? "–" : fx(+r.value, dec)}${unit}${r.note ? `<br/><span style="opacity:.75">${r.note}</span>` : ""}` : ""; } },
      series: [{ type: "bar", barWidth: "58%",
        data: shown.map((r) => ({ value: r.value, itemStyle: { color: r.value === best && shown.length > 1 ? t.led : alpha(t.led, 0.55), borderRadius: 0 },
          ...inside(r.value ?? 0, r.value === best && shown.length > 1) })),
        label: { show: true, position: "right", ...L.VAL(17), formatter: (p: { value: number }) => fx(+p.value, dec) + unit },
        ...(reference != null ? { markLine: { silent: true, symbol: "none", label: { show: false }, lineStyle: { color: t.ink, type: "dashed", width: 1.5, opacity: 0.6 },
          data: [{ xAxis: reference }] } } : {}) }],
    };
  }, [t, shown, reference, dec, unit, lowBetter, names.key]);
  if (!shown.length) return <div className="empty">Nothing to show yet.</div>;
  const tall = names.lines > 1 ? 34 + shown.length * Math.max(40, ts(15) * names.lines + 10) : 0;
  return <div ref={box}><EChart option={option} height={Math.max(tall, height ?? Math.max(110, 34 + shown.length * 40))} label="Split" /></div>;
}

/** Every innings (or innings bowled) as a bar, oldest first; the average over the last few as a line; the average
 *  over all of them dashed. */
export function FormBars({ f, unit }: { f: FormT; unit: "runs" | "wickets" }) {
  const t = useTheme();
  const [box, w] = useWidth();
  const option = useMemo<Option>(() => {
    const L = look(t), n = f.values.length;
    // every how-many-th one is numbered under the bars: as many as fit the chart's width, about 40px a number (found on
    // the owner's save: 130 Tests in a third-width tile ran the numbers together)
    const fit = Math.max(2, Math.floor((Math.max(w, 240) - 52) / 40));
    const col = (v: number) => (unit === "runs" ? (v >= 100 ? t.win : v >= 50 ? alpha(t.win, 0.75) : alpha(t.led, 0.6)) : v >= 4 ? t.win : alpha(t.led, 0.6));
    return {
      grid: { left: 36, right: 14, top: 18, bottom: 22 },
      tooltip: { ...L.TT, trigger: "axis", axisPointer: { type: "shadow" }, formatter: (ps: { dataIndex: number }[]) => {
        const i = ps[0]?.dataIndex ?? 0, r = f.rolling[i];
        return `${f.labels[i] ?? ""}${r != null ? `<br/><span style="opacity:.75">${unit === "runs" ? "average" : "wickets an innings"} over the last ${f.window}: ${unit === "runs" ? f1(r) : fx(r, 2)}</span>` : ""}`; } },
      xAxis: { type: "category", data: f.values.map((_, i) => String(i + 1)), ...L.AX, splitLine: { show: false },
        axisLabel: { ...L.AX.axisLabel, interval: Math.max(0, Math.ceil(n / fit) - 1) } },
      yAxis: { ...L.AX, axisLine: { show: false }, minInterval: 1 },
      series: [
        { type: "bar", barWidth: n > 60 ? "70%" : "58%", cursor: "pointer", data: f.values.map((v, i) => ({ value: v, match: f.ids?.[i], itemStyle: { color: col(v), borderRadius: 0 } })) },
        { type: "line", data: f.rolling, symbol: "none", smooth: 0.2, lineStyle: { color: t.led, width: 3 }, connectNulls: false, z: 5,
          ...(f.overall != null ? { markLine: { silent: true, symbol: "none", label: { show: false }, lineStyle: { color: t.ink, type: "dashed", width: 1.5, opacity: 0.55 },
            data: [{ yAxis: f.overall }] } } : {}) },
      ],
    };
  }, [t, f, unit, w]);
  return <div ref={box}><EChart option={option} height={300} label="Form" /></div>;
}

/** One number a match: green for a win. */
export function ImpactBars({ rows }: { rows: { label: string; value: number; won: boolean; note: string; id?: string }[] }) {
  const t = useTheme();
  const [box, w] = useWidth();
  const option = useMemo<Option>(() => {
    const L = look(t), n = rows.length;
    // every how-many-th one is numbered under the bars: as many as fit the chart's width, about 40px a number (found on
    // the owner's save: 130 Tests in a third-width tile ran the numbers together)
    const fit = Math.max(2, Math.floor((Math.max(w, 240) - 52) / 40));
    return {
      grid: { left: 40, right: 12, top: 14, bottom: 22 },
      tooltip: { ...L.TT, formatter: (p: { dataIndex: number }) => { const r = rows[p.dataIndex]; return r ? `${r.label}: <b>${r.value}</b> (${r.note})${r.won ? " · won" : ""}` : ""; } },
      xAxis: { type: "category", data: rows.map((_, i) => String(i + 1)), ...L.AX, splitLine: { show: false },
        axisLabel: { ...L.AX.axisLabel, interval: Math.max(0, Math.ceil(n / fit) - 1) } },
      yAxis: { ...L.AX, axisLine: { show: false } },
      series: [{ type: "bar", barWidth: "60%", cursor: "pointer", data: rows.map((r) => ({ value: r.value, match: r.id, itemStyle: { color: r.won ? t.win : alpha(t.led, 0.6), borderRadius: 0 } })) }],
    };
  }, [t, rows, w]);
  return <div ref={box}><EChart option={option} height={280} label="Match impact" />
    <div className="legend" style={{ marginBottom: 12 }}><span><i style={{ background: t.win }} />won</span>{rows.some((r) => !r.won) && <span><i style={{ background: alpha(t.led, 0.6) }} />not won</span>}<span>one bar a match, oldest first</span></div></div>;
}

/** The standard batting or bowling table: hover a column name for what it means. */
export function RecordTable({ t }: { t: RecordTableT }) {
  return (
    <div className="scrollx"><table className="c rec"><thead><tr>{t.cols.map((c) => (
      <th key={c} className={c === t.first ? "" : "r"} title={t.help[c] || undefined}>{c === t.first ? (c === "section" ? "Competition" : "Season") : c}</th>))}</tr></thead>
      <tbody>{t.rows.map((r, i) => {
        const inns = Number(r.Inns ?? 0);
        return (
          <tr key={i}>{t.cols.map((c) => {
            // the sum on hover comes from the one site-wide explainer (howto.ts), made from this row's own columns
            const few = ["Avg", "SR", "Econ"].includes(c) && r[c] != null && r[c] !== "–" && inns < FEW;
            return (
              <td key={c} className={c === t.first ? "" : "r"}>{c === t.first ? <Name p={String(r[c] ?? "")} px={19} />
                : <span className={`tn ${["Runs", "Wkts"].includes(c) ? "" : "dimn"}${few ? " few" : ""}`}>{r[c] ?? "–"}</span>}</td>);
          })}</tr>);
      })}</tbody></table>
      {t.rows.some((r) => Number(r.Inns ?? 0) < FEW) && <div className="note">Point at an average, strike rate or economy for how
        it's worked out; a dotted one rests on fewer than {FEW} innings: few games, treat with care.</div>}</div>
  );
}

