// Insights (stage 3): home wins against away wins in every competition, and one measure of scoring season by season.
import { useMemo } from "react";
import type { ArcChart, HomeRow } from "../api";
import { useTheme } from "../theme";
import { EChart, type Option } from "./EChart";
import { look, ts } from "./look";
import { plural } from "../format";

/** Black or white, whichever reads better on a bar of this colour (so the % inside shows in every team's look). */
const inkOn = (hex: string) => {
  const h = hex.replace("#", ""), n = (i: number) => parseInt(h.slice(i, i + 2), 16) / 255;
  const lin = (c: number) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  const lum = 0.2126 * lin(n(0)) + 0.7152 * lin(n(2)) + 0.0722 * lin(n(4));
  return lum > 0.2 ? "#111111" : "#ffffff";
};

/** Home side won, away side won, drawn: one stacked bar per competition (in the agreed order), each part its
 *  share of the matches at home grounds (ties and games without a result left out, as in every win percentage). */
export function HomeBars({ rows }: { rows: HomeRow[] }) {
  const t = useTheme();
  const option = useMemo<Option>(() => {
    const L = look(t);
    const part = (name: string, key: "home" | "away" | "other", text: "home_text" | "away_text" | "other_text", colour: string, inside: boolean) => ({
      name, type: "bar", stack: "all", barWidth: "58%", itemStyle: { color: colour },
      data: rows.map((r) => ({ value: r[key], tip: r[text] })),
      label: { show: inside, position: "inside", ...L.VAL(13), color: inkOn(colour),
        formatter: (p: { value: number }) => (p.value >= 9 ? `${Math.round(p.value)}%` : "") },
    });
    return {
      legend: { top: 0, left: 0, textStyle: { color: t.ink, fontFamily: "Inter", fontSize: ts(11) } },
      grid: { left: 6, right: 16, top: 34, bottom: 24, containLabel: true },
      xAxis: { type: "value", max: 100, name: "% of matches", nameLocation: "middle", nameGap: 26, ...L.AX,
        nameTextStyle: { color: t.dim, fontFamily: "Inter", fontSize: ts(11) } },
      yAxis: { type: "category", inverse: true, data: rows.map((r) => r.label), axisLine: { show: false }, axisTick: { show: false },
        axisLabel: { color: t.ink, fontFamily: "Bebas Neue", fontSize: ts(14), margin: 10 } },
      tooltip: { ...L.TT, trigger: "item", formatter: (p: { seriesName: string; name: string; value: number; data: { tip: string } }) =>
        `<b>${p.name}</b><br/>${p.seriesName}: ${p.data.tip} (${Math.round(p.value)}%)` },
      series: [part("Home side won", "home", "home_text", t.blue, true), part("Away side won", "away", "away_text", t.loss, true),
        ...(rows.some((r) => r.other > 0) ? [part("Drawn", "other", "other_text", t.grey, false)] : [])],
    };
  }, [t, rows]);
  return <EChart option={option} height={Math.max(220, 44 * rows.length + 80)} label="Home wins against away wins" />;
}

/** The colours of the players compared, in the order picked, the first in blue; but the only one of them who plays for you is always the gold one. */
export const pickColours = (t: ReturnType<typeof useTheme>, yours: boolean[] = []) => {
  const only = yours.filter(Boolean).length === 1 ? yours.indexOf(true) : 1, rest = [t.blue, t.win, t.violet];
  return [0, 1, 2, 3].map((i) => (i === only ? t.led : rest.shift()!));
};

/** Career arc (stage 5): the usual change since a player's 1st season here, one line for new players and one for those
 *  already playing when the career began; a dashed line at 0 (no change), each point labelled; hover for how many
 *  players stand behind that step. */
export function ArcLines({ c }: { c: ArcChart }) {
  const t = useTheme();
  const option = useMemo<Option>(() => {
    const L = look(t);
    const most = Math.max(...c.lines.map((l) => l.points.length));
    const labels = Array.from({ length: most }, (_, i) => c.lines.flatMap((l) => l.points).find((p) => p.n === i + 1)?.label ?? `${i + 1}`);
    const colours = [t.blue, t.grey];
    return {
      legend: { top: 0, left: 0, textStyle: { color: t.ink, fontFamily: "Inter", fontSize: ts(11) } },
      grid: { left: 52, right: 24, top: 40, bottom: 40 },
      xAxis: { type: "category", data: labels, name: "Season of their career here", nameLocation: "middle", nameGap: 28, ...L.AX,
        nameTextStyle: { color: t.dim, fontFamily: "Inter", fontSize: ts(11) } },
      yAxis: { type: "value", boundaryGap: ["18%", "18%"], ...L.AX, axisLabel: { ...(L.AX as { axisLabel?: object }).axisLabel, showMinLabel: false } },      // (the lowest one stood on the first season's name)
      tooltip: { ...L.TT, trigger: "item", formatter: (p: { seriesIndex: number; dataIndex: number }) => {
        const ln = c.lines[p.seriesIndex], x = ln?.points[p.dataIndex];
        return x && ln ? `<b>${ln.name}</b><br/>${x.label}: ${x.text}<br/>${x.n === 1 ? plural(x.players, "player") : `${x.players} players' change from the season before`}` : ""; } },
      series: c.lines.map((ln, i) => ({
        name: ln.name, type: "line", symbol: "circle", symbolSize: 8, labelLayout: { hideOverlap: true }, lineStyle: { width: 2.5, color: colours[i % 2] }, itemStyle: { color: colours[i % 2] },
        // (each figure on the outer side of its line: above the higher one, under the lower)
        data: ln.points.map((p) => { const o = c.lines[1 - i]?.points.find((x) => x.n === p.n); return { value: p.v, label: { position: o == null ? "top" : p.v > o.v || (p.v === o.v && !i) ? "top" : "bottom" } }; }),
        label: { show: true, ...L.VAL(11), color: t.ink, formatter: (p: { dataIndex: number }) => ln.points[p.dataIndex]?.text ?? "" },
        ...(i === 0 ? { markLine: { silent: true, symbol: "none", label: { show: false }, lineStyle: { type: "dashed", color: t.dim, width: 1 }, data: [{ yAxis: 0 }] } } : {}),
      })),
    };
  }, [t, c]);
  return <EChart option={option} height={270} label={c.title} />;
}
