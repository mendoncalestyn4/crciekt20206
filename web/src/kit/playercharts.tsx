// The player page's charts, the owner's picks of 22 December (NEW_SITE_PLAN.md section 30): every innings as a skyline
// (11A) and the danger meter (12A).
import { useMemo } from "react";
import type { Band, FormT } from "../api";
import { f1, plural, rnd } from "../format";
import { asWords, useTheme } from "../theme";
import { useWidth } from "./charts";
import { EChart, type Option } from "./EChart";
import { look, NUMF, sc } from "./look";
import { inkOn, numWide, under, useFonts, wide } from "./measure";
import type { Theme } from "../api";

const LIT = { fifty: ["#ffdf8a", "#c98f2b"], hundred: ["#fff6d8", "#ffb52e"], thirty: "#8794b8", low: "#46578a" };
const down = (c: string[]) => ({ type: "linear", x: 0, y: 0, x2: 0, y2: 1, colorStops: c.map((color, i) => ({ offset: i / (c.length - 1), color })) });

/** Where the three names go: each in a line of its own above the buildings, over its own one, moved aside only so that
 *  no name covers another's thread down to its building. */
function placed(at: number[], widths: number[], from: number, to: number): { x: number; row: number }[] {
  const n = at.length, rows = n === 3 ? [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]] : n === 2 ? [[0, 1], [1, 0]] : [[0]];
  const spots = at.map((x, i) => [-0.5, 0.06, -1.06].map((k) => Math.max(from, Math.min(to - widths[i]!, k === -0.5 ? x - widths[i]! / 2 : k > 0 ? x + 8 : x - widths[i]! - 8))));
  let best: { cost: number; out: { x: number; row: number }[] } = { cost: Infinity, out: [] };
  const go = (i: number, row: number[], xs: number[]) => {
    if (i < n) { spots[i]!.forEach((x) => go(i + 1, row, [...xs, x])); return; }
    let cost = row.reduce((c, r, k) => c + (r === k ? 0 : 1), 0);
    xs.forEach((x, k) => { cost += Math.abs(x + widths[k]! / 2 - at[k]!) / 400;
      at.forEach((line, j) => { if (j !== k && row[j]! < row[k]! && line > x - 6 && line < x + widths[k]! + 6) cost += 100; }); });
    if (cost < best.cost) best = { cost, out: xs.map((x, k) => ({ x, row: row[k]! })) };
  };
  rows.forEach((r) => go(0, r, []));
  return best.out;
}

/** Chart 11: every innings as a building, oldest first, as tall as the runs made: fifties lit in gold (a hundred
 *  brighter, with a star), the three tallest named, the seasons as the streets underneath. */
/** The sky's own colour at a height (0 its top, 1 the ground), as its three stops have it: the words on it are dark where the light comes up. */
const SKY = [[0, 27, 47, 99], [0.62, 90, 111, 163], [1, 242, 201, 138]] as const;
const skyAt = (f: number): string => {
  const b = SKY.findIndex((s) => s[0] >= f), hi = SKY[b < 0 ? 2 : Math.max(1, b)]!, lo = SKY[b < 0 ? 1 : Math.max(0, b - 1)]!, k = Math.min(1, Math.max(0, (f - lo[0]) / (hi[0] - lo[0])));
  return `#${([1, 2, 3] as const).map((i) => rnd(lo[i] + (hi[i] - lo[i]) * k).toString(16).padStart(2, "0")).join("")}`;
};

export function Skyline({ f }: { f: FormT }) {
  const t = useTheme();
  const [box, w] = useWidth();
  const fonts = useFonts();
  const H = 414, base = 374;
  const option = useMemo<Option>(() => {
    const L = look(t), v = f.values, n = v.length, tall = Math.max(...v, 44), head = 118;   // (a tail-ender's 12 stays a low roof)
    // the scale leaves the three names a place of their own above the tallest building
    const max = (tall * base) / (base - head), sy = (x: number) => base - (x / max) * base;
    const marks = tall > 220 ? [100, 200, 300, 400] : tall > 130 ? [50, 100, 150, 200] : [50, 100], px = sc(16);
    const left = Math.ceil(numWide("100", px)) + 20, slot = Math.max(0.1, (Math.max(w, 300) - left - 6) / n), mid = (i: number) => left + (i + 0.5) * slot;
    // a hundred's star is as big as its place allows: two of them side by side stand as two small ones, and where the buildings are thinner than that the taller one has it
    const hundreds = v.flatMap((r, i) => (r >= 100 ? [i] : [])), starPx = new Map<number, number>();
    for (const i of hundreds) {
      const by = hundreds.filter((j) => j !== i && Math.abs(j - i) * slot < 14 && Math.abs(sy(v[j]!) - sy(v[i]!)) < 14);
      const near = Math.min(14, ...by.map((j) => Math.abs(j - i) * slot));
      starPx.set(i, near >= 7 ? near : by.some((j) => Math.abs(j - i) * slot < 7 && (v[j]! > v[i]! || (v[j] === v[i] && j < i))) ? 0 : 7);
    }
    const seasons = f.seasons ?? [], small = sc(13), under_ = { fontFamily: "Inter", fontWeight: 600, fontSize: small };
    const streets = seasons.reduce<{ s: string; a: number; b: number }[]>((a, s, i) => { const l = a[a.length - 1]; if (l && l.s === s) l.b = i; else a.push({ s, a: i, b: i }); return a; }, []);
    const top = [...v.keys()].sort((a, b) => v[b]! - v[a]! || b - a).slice(0, 3).filter((i) => v[i]! > 0);
    // "90* off 61 v South Africa · 02 Feb 2036" -> "90* v South Africa, 02 Feb 2036" (the date as everywhere on the site)
    const said = top.map((i) => (f.labels[i] ?? "").replace(/ off \d+/, "").replace(" · ", ", ")), name = sc(14), pad = 26;
    const at = placed(top.map(mid), said.map((s) => wide(s, name, 700) + pad), left, Math.max(w, 300) - 6);
    return {
      asDrawn: true,
      grid: { left, right: 6, top: 0, height: base },
      tooltip: { ...L.TT, trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: "rgba(255,255,255,.2)" } }, formatter: (ps: { dataIndex: number }[]) => {
        const i = ps[0]?.dataIndex ?? 0, r = f.rolling[i];
        return `${f.labels[i] ?? ""}${r != null ? `<br/><span style="opacity:.75">average over the last ${f.window}: ${f1(r)}</span>` : ""}`; } },
      xAxis: { type: "category", data: v.map((_, i) => String(i + 1)), show: false },
      yAxis: { type: "value", min: 0, max, show: false },
      graphic: { elements: [
        { type: "rect", z: -20, silent: true, shape: { x: 0, y: 0, width: Math.max(w, 300), height: base + 1, r: [16, 16, 0, 0] }, style: { fill: { ...down(["#1b2f63", "#f2c98a"]), colorStops: [{ offset: 0, color: "#1b2f63" }, { offset: 0.62, color: "#5a6fa3" }, { offset: 1, color: "#f2c98a" }] } } },
        ...marks.filter((m) => sy(m) > 14).flatMap((m) => [
          { type: "line", z: -10, silent: true, shape: { x1: left, y1: sy(m), x2: w - 6, y2: sy(m) }, style: { stroke: "#fff", lineWidth: 1.5, lineDash: [4, 8], opacity: 0.5 } },
          { type: "text", z: -10, silent: true, style: { text: String(m), x: left - 9, y: sy(m), textAlign: "right", textVerticalAlign: "middle", fill: inkOn(skyAt(sy(m) / base)), font: `700 ${px}px '${NUMF}'` } }]),
        ...streets.flatMap((s, k) => [
          ...(k ? [{ type: "line", silent: true, shape: { x1: left + s.a * slot, y1: base + 2, x2: left + s.a * slot, y2: base + 14 }, style: { stroke: t.dim, lineWidth: 1.5 } }] : []),
          ...(wide(s.s, small, 600) + 6 <= (s.b - s.a + 1) * slot ? [{ type: "text", silent: true, style: { text: s.s, x: (left + s.a * slot + left + (s.b + 1) * slot) / 2, y: base + 27, textAlign: "center", textVerticalAlign: "middle", fill: t.dim, font: `${under_.fontWeight} ${small}px Inter` } }] : [])]),
        ...top.flatMap((i, k) => { const p = at[k]!, y = 12 + p.row * 33, wd = wide(said[k]!, name, 700) + pad; return [
          { type: "line", z: 40, silent: true, shape: { x1: mid(i), y1: y + 13, x2: mid(i), y2: sy(v[i]!) - (v[i]! >= 100 ? 17 : 2) }, style: { stroke: "#ffdf8a", lineWidth: 1.5 } },
          { type: "rect", z: 50, info: { match: f.ids?.[i] }, cursor: "pointer", shape: { x: p.x, y, width: wd, height: 27, r: 13.5 }, style: { fill: "#fff" } },
          { type: "text", z: 51, info: { match: f.ids?.[i] }, cursor: "pointer", style: { text: said[k]!, x: p.x + wd / 2, y: y + 14, textAlign: "center", textVerticalAlign: "middle", fill: "#0f1b2d", font: `700 ${name}px Inter` } }]; }),
      ] },
      series: [{ type: "bar", barWidth: Math.max(1, Math.min(46, slot - Math.min(1, slot * 0.2))), cursor: "pointer", barMinHeight: 3,
        data: v.map((r, i) => ({ value: r, match: f.ids?.[i],
          itemStyle: r >= 50 ? { color: down(r >= 100 ? LIT.hundred : LIT.fifty), ...(slot >= 5 ? { decal: { symbol: "rect", symbolSize: 0.62, color: "rgba(110,68,12,.5)", dashArrayX: [[3, 3], [3, 3]], dashArrayY: [4, 5], rotation: 0 } } : {}) } : { color: r >= 30 ? LIT.thirty : LIT.low },
          ...(starPx.get(i) ? { label: { show: true, position: "top", distance: 1, formatter: "★", color: "#ffdf8a", fontSize: starPx.get(i) } } : {}) })) }],
    };
  }, [t, f, w, fonts]);
  const has = (a: number, b: number) => f.values.some((x) => x >= a && x < b);
  return (
    <div ref={box} className="sky"><EChart option={option} height={H} label="Every innings as a skyline" />
      <div className="legend">{has(100, 1e9) && <span><i style={{ background: LIT.hundred[1] }} />★ 100 or more</span>}<span><i style={{ background: LIT.fifty[1] }} />{has(100, 1e9) ? "50–99" : "50 or more"}</span>
        <span><i style={{ background: LIT.thirty }} />30–49</span><span><i style={{ background: LIT.low }} />under 30</span></div></div>
  );
}

const SAYS: Record<Band["state"], string> = { hot: "The danger zone", more: "More than most", safer: "Safer than most", same: "About the same",
  big: "Goes big more often", small: "Goes big less often", early: "Too early to say" };
const paint = (t: Theme): Record<Band["state"], string> => ({ hot: t.loss, more: t.warm, safer: t.win, same: t.led, big: t.win, small: t.warm, early: t.grey });

/** Chart 12: one box for each part of an innings: the share of the player's dismissals there, big, against every
 *  batter's under it; the danger zone outlined in red. */
export function DangerMeter({ rows }: { rows: Band[] }) {
  const t = useTheme(), col = paint(t);
  const [box, w] = useWidth();
  useFonts();
  const top = Math.max(...rows.flatMap((r) => [r.me ?? 0, r.all ?? 0]), 1) * 1.06, cw = ((w || 1100) - 14 * (rows.length - 1)) / rows.length;
  const px = Math.max(17, Math.min(28, Math.floor((28 * (cw - 22)) / Math.max(...rows.map((r) => wide(SAYS[r.state].toUpperCase(), 28, 400, "Bebas Neue") * 1.05)))));
  const bar = (v: number | null, c: string) => <span className="dm-b"><i style={{ width: `${((v ?? 0) / top) * 100}%`, background: c }} /></span>;
  return (
    <div className="dms" ref={box} data-chart style={{ gridTemplateColumns: `repeat(${rows.length}, minmax(0, 1fr))` }}>
      {rows.map((r) => { const head = under(col[r.state]); return (
        <div className={`dm ${r.state}`} key={r.label} style={{ ["--c" as string]: col[r.state], ["--c-t" as string]: r.state === "early" ? "var(--ink)" : asWords(t, col[r.state]) }}>
          <div className="dm-h" style={{ background: head, color: inkOn(head), fontSize: px }}>{SAYS[r.state]}</div>
          <div className="dm-o">{r.key ? "★ " : ""}Out for {r.label}</div>
          <div className="dm-n">{r.me == null ? "–" : `${rnd(r.me)}%`}</div>
          {bar(r.me, r.state === "early" ? t.led : col[r.state])}{bar(r.all, t.grey)}
          <div className="dm-t"><b>every batter: {r.all == null ? "–" : `${rnd(r.all)}%`}</b><br />{r.note ?? plural(0, "dismissal")}</div>
        </div>); })}
    </div>
  );
}
