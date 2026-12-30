// Leaders and records (stage 3): the ranking bars (every qualifying player on one stat, the average marked). The charts the owner
// picked on 23 December are in leaderlook.tsx.
import { useMemo } from "react";
import type { SbsBar } from "../api";
import { ab, fx } from "../format";
import { useTheme } from "../theme";
import { alpha, nameRoom, useWidth } from "./charts";
import { EChart, type Option } from "./EChart";
import { look, ts } from "./look";

const show = (v: number, d: number) => (d ? fx(v, d) : Math.round(v).toLocaleString("en-GB"));

/** One bar per player, best (or worst) first; the player you looked for lit in gold; the average as a dashed line. */
export function RankBars({ rows, reference, decimals, best }: { rows: SbsBar[]; reference: number | null; decimals: number; best: boolean }) {
  const t = useTheme();
  const [box, w] = useWidth();
  const tag = (r: SbsBar) => r.sub ?? (r.team === r.player ? "" : ab(r.team));      // (a team's own bar doesn't say the team again)
  const names = nameRoom(rows.map((r) => r.player), 17, w);
  const option = useMemo<Option>(() => {
    const L = look(t), col = best ? t.blue : t.loss;
    // room on the right for the longest figure and what follows it, so nothing is cut off
    const room = Math.max(...rows.map((r) => r.text.length * 11 + tag(r).length * 9), 40) + 24;
    return {
      grid: { left: 6, right: room, top: 6, bottom: 6, containLabel: true },
      xAxis: { type: "value", show: false, scale: false },
      yAxis: { type: "category", inverse: true, data: rows.map((r) => r.player), triggerEvent: true, axisLine: { show: false }, axisTick: { show: false },
        axisLabel: { color: t.ink, fontFamily: "Bebas Neue", fontSize: ts(17), margin: 10, ...names.axis } },
      tooltip: { ...L.TT, formatter: (p: { dataIndex: number }) => { const r = rows[p.dataIndex]; return r ? `${r.player}${r.team === r.player ? "" : ` (${r.team})`}: ${r.text}` : ""; } },
      series: [{ type: "bar", barWidth: "60%",
        data: rows.map((r) => ({ value: r.value, name: r.player, ...(r.id ? { match: r.id } : {}),
          itemStyle: { color: r.hi ? t.led : col, borderRadius: 0, ...(r.hi ? L.glow(alpha(t.led, 0.5)) : {}) } })),
        label: { show: true, position: "right", formatter: (p: { dataIndex: number }) => { const r = rows[p.dataIndex]; return r ? `{v|${r.text}}{t|${tag(r)}}` : ""; },
          rich: { v: { ...L.VAL(17) }, t: { fontFamily: "Bebas Neue", fontSize: ts(14), color: t.dim, padding: [0, 0, 0, 8] } } },
        ...(reference != null ? { markLine: { silent: true, symbol: "none", lineStyle: { color: t.dim, type: "dashed", width: 1.5 },
          label: { formatter: `average ${show(reference, Math.max(decimals, 1))}`, color: t.dim, fontFamily: "Inter", fontSize: ts(10), position: "end" },
          data: [{ xAxis: reference }] } } : {}) }],
    };
  }, [t, rows, reference, decimals, best, names.key]);
  return <div ref={box}><EChart option={option} height={Math.max(rows.length < 3 ? 74 : 120, rows.length * (names.lines > 1 ? Math.max(34, ts(17) * names.lines + 10) : 34) + 30)} label="Each one's figure, ranked" /></div>;
}
