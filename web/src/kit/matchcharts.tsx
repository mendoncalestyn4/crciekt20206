// The match page's charts, the owner's picks of 22 December (NEW_SITE_PLAN.md section 30): the tug of war told in
// chapters (1A and 1C in one), partnerships face to face (2B), the race wicket by wicket (3A), the excitement meter (5A)
// and the two-ring donut (6A). Your team is gold, the other side blue; with neither of yours playing, the side batting
// first is gold.
import { useMemo } from "react";
import type { Card, Chapter, Excitement, Stand, WicketStep, Wickets, WinChance } from "../api";
import { ab, cap, f1, ord, rnd, plural } from "../format";
import { asWords, useTheme } from "../theme";
import { T } from "../shell/names";
import { alpha, useWidth } from "./charts";
import { EChart, type Option } from "./EChart";
import { look, NUMF, sc } from "./look";
import { inkOn, numWide, shortNames, shortWho, twoLines, under, useFonts, whoParts, wide } from "./measure";
import type { Theme } from "../api";
import { opens } from "../opens";

/** The colour of each side: mine gold, theirs blue; neither (or both) mine: the side batting first gold. */
export const sideColours = (t: Theme, first: string, second: string, mine: string[]) => {
  const gold = !mine.includes(second) || mine.includes(first) ? first : second;
  return (team: string) => (team === gold ? t.led : t.blue);
};
const fade = (c: string, a: number, b: number, down = true) => ({ type: "linear", x: 0, y: down ? 0 : 1, x2: 0, y2: down ? 1 : 0,
  colorStops: [{ offset: 0, color: alpha(c, a) }, { offset: 1, color: alpha(c, b) }] });
/** A chapter's title: the team's full name, or its short one when a word of it is too long for a card. */
const CARD = 108;   // the room for a word of the title in the narrowest card, in pixels
const longest = (words: string) => Math.max(...words.split(" ").map((x) => wide(x.toUpperCase(), 24, 400, "Bebas Neue") * 1.07));
const short = (team: string) => (longest(team) > CARD * 1.3 ? ab(team) : team);
const said = (c: Chapter) => c.title.replaceAll("{t}", short(c.team)).replaceAll("{x}", short(c.batting));
const titleSize = (words: string) => Math.max(17, Math.min(24, Math.floor((24 * CARD) / Math.max(1, longest(words)))));

/** From these places along a chart, the ones whose words fit: the important ones first, the others where there's room. */
function fitting(at: number[], first: Set<number>, room: number): Set<number> {
  const kept: number[] = [];
  const add = (i: number) => { if (kept.every((k) => Math.abs(at[k]! - at[i]!) >= room)) kept.push(i); };
  [...first].sort((a, b) => a - b).forEach(add);
  at.forEach((_, i) => { if (!first.has(i)) add(i); });
  return new Set(kept);
}

/** Over several days: whether a draw was ever likely enough (1 in 10) for its own strip under the tug of war. */
export const hasDrawStrip = (win: WinChance) => win.multi && Math.max(0, ...win.points.map((p) => (p.note === "the result" ? 0 : p.D ?? 0))) >= 10;

/** Chart 1: the win chance as a tug of war (gold above the middle: the side batting first ahead), cut into numbered
 *  chapters, each shaded in the colour of the side that won it, with a card below for what happened. */
/** How many chapter cards stand in a line: every line as full as the others (eight: four and four, never seven and one). */
const inLines = (n: number, w: number): number => Math.ceil(n / Math.ceil(n / Math.max(1, Math.floor(((w || 1100) + 10) / 182))));

export function ChapterChart({ win, mine }: { win: WinChance; mine: string[] }) {
  const t = useTheme();
  const [box, w] = useWidth();
  const chs = useMemo(() => win.chapters ?? [], [win]);
  const colour = useMemo(() => sideColours(t, win.team1, win.team2, mine), [t, win, mine]);
  const sideOf = (c: Chapter) => (c.side === 1 ? colour(win.team1) : c.side === 2 ? colour(win.team2) : t.grey);
  const strip = hasDrawStrip(win), height = strip ? 520 : 452;
  const option = useMemo<Option>(() => {
    const L = look(t), pts = win.points, n = pts.length, v = pts.map((p) => p.v ?? p.W ?? 50), c1 = colour(win.team1), c2 = colour(win.team2);
    const px = sc(13), left = Math.ceil(numWide("100%", px)) + 16, right = left, plot = Math.max(1, w - left - right);
    const at = pts.map((_, i) => (plot * i) / Math.max(1, n - 1));
    const starts = [0, ...win.starts], edges = new Set(chs.flatMap((c) => [c.a, c.b]));
    const words = fitting(at, edges, 52 * (px / 14)), marks = fitting(at, edges, 42 * (px / 14));
    // (a start near even is written beside its point, clear of the scale: nothing else in its room)
    const beside = Math.abs((v[0] ?? 0) - 50) < 13;
    at.forEach((x, i) => { if (i > 0 && i < n - 1 && x < numWide("58%", px) * 1.5 + (beside ? 21 : 8)) marks.delete(i); });
    // the area between the line and the middle: gold above it, blue below, split exactly where the line crosses
    const half = (keep: (x: number) => number) => {
      const out: [number, number][] = [];
      v.forEach((y, i) => {
        out.push([i, keep(y)]);
        const next = v[i + 1];
        if (next != null && (y - 50) * (next - 50) < 0) out.push([i + (50 - y) / (next - y), 50]);
      });
      return out;
    };
    const batted = new Map<string, number>();
    const names = starts.map((s, k) => {
      const team = /\((.+)\)$/.exec(pts[s]?.label ?? "")?.[1] ?? "", again = batted.get(team) ?? 0;
      batted.set(team, again + 1);
      const end = starts[k + 1] ?? n - 1, room = (at[end] ?? 0) - (at[s] ?? 0) - 8, big = sc(24);
      const full = `${team} bat${again ? " again" : ""}`, less = `${ab(team)} bat${again ? " again" : ""}`;
      const say = [full, less, ab(team)].find((x) => wide(x.toUpperCase(), big, 400, "Bebas Neue") * 1.03 <= room) ?? "";
      return [{ xAxis: s, name: say, itemStyle: { color: "transparent" }, label: { color: colour(team), fontFamily: "Bebas Neue", fontSize: big, position: "top", distance: 46 } }, { xAxis: end }];
    });
    const base = 66 + sc(24), axis = { type: "value", min: 0, max: Math.max(1, n - 1), interval: 1, ...L.AX, splitLine: { show: false } };
    const main = { left, right, top: base, bottom: strip ? 126 : 34 };
    const plotH = height - base - main.bottom;
    const tip = (i: number) => {
      const p = pts[i];
      if (!p) return "";
      const c = chs.find((x) => x.a < i && i <= x.b) ?? chs[0];
      const one = (what: string, x: number | null | undefined) => `${what} <b>${x == null ? "–" : `${rnd(x)}%`}</b>`;
      return `${p.label}<br/>${win.multi ? [one(`${win.team1} win`, p.W), one("draw", p.D), one(`${win.team2} win`, p.L)].join(" · ") : one(`${win.team1} win`, p.W)}`
        + `<br/><span style="opacity:.7">${p.note}${c ? ` · chapter ${chs.indexOf(c) + 1}: ${said(c)}` : ""}</span>`;
    };
    return {
      grid: strip ? [main, { left, right, height: 46, bottom: 34 }] : [main],
      tooltip: { ...L.TT, trigger: "axis", axisPointer: { type: "line", lineStyle: { color: t.dim } }, confine: true,
        formatter: (ps: { seriesName: string; dataIndex: number }[]) => { const p = ps.find((x) => x.seriesName === "chance") ?? ps.find((x) => x.seriesName === "draw"); return p ? tip(p.dataIndex) : ""; } },
      axisPointer: { link: [{ xAxisIndex: "all" }] },
      xAxis: [
        { ...axis, gridIndex: 0, axisLabel: { ...L.AX.axisLabel, show: !strip, fontFamily: NUMF, fontSize: px, color: t.ink, formatter: (x: number) => (words.has(x) ? pts[x]?.at ?? "" : "") } },
        ...(strip ? [{ ...axis, gridIndex: 1, axisLabel: { ...L.AX.axisLabel, fontFamily: NUMF, fontSize: px, color: t.ink, formatter: (x: number) => (words.has(x) ? pts[x]?.at ?? "" : "") } }] : [])],
      yAxis: [
        { type: "value", min: 0, max: 100, interval: 25, ...L.AX, gridIndex: 0, axisLine: { show: false }, axisLabel: { ...L.AX.axisLabel, fontSize: px, formatter: (x: number) => (x === 50 ? "even" : `${x}%`) } },
        ...(strip ? [{ type: "value", min: 0, max: 100, interval: 100, ...L.AX, gridIndex: 1, axisLine: { show: false }, axisLabel: { show: false } }] : [])],
      series: [
        { type: "line", name: "chapters", data: [], silent: true, markArea: { silent: true, data: [
          ...chs.map((c, k) => { const col = c.side === 1 ? c1 : c.side === 2 ? c2 : t.grey; return [
            { xAxis: c.a, name: String(k + 1), itemStyle: { color: alpha(col, c.swing ? 0.2 : 0.09) }, label: { position: "top", distance: 9, fontFamily: NUMF, fontWeight: 700, fontSize: sc(14), color: inkOn(col), backgroundColor: col, borderRadius: 13, padding: [5, 8] } },
            { xAxis: c.b }]; }),
          ...names] } },
        { type: "line", name: "gold", data: half((x) => Math.max(x, 50)), symbol: "none", silent: true, lineStyle: { width: 0 }, areaStyle: { origin: 50, color: fade(c1, 0.72, 0.18) }, tooltip: { show: false } },
        { type: "line", name: "blue", data: half((x) => Math.min(x, 50)), symbol: "none", silent: true, lineStyle: { width: 0 }, areaStyle: { origin: 50, color: fade(c2, 0.18, 0.72) }, tooltip: { show: false } },
        { type: "line", name: "chance", z: 5, symbol: "circle", symbolSize: at.length > 24 ? 9 : 12, lineStyle: { color: t.ink, width: 2.5 },
          data: v.map((y, i) => {
            const low = i > 0 && i < n - 1 && y <= v[i - 1]! && y <= v[i + 1]!;   // (a dip, or right under the chapters' numbers: the number goes below)
            const under = (low && y >= 9) || ((100 - y) / 100) * plotH < px * 1.2 + 9, first = i === 0 && !beside;
            // (the first one starts at its point, never over the scale to its left, and on the side the line doesn't go: "19%" lay on the scale's "25%", 25 December)
            return { value: [i, y], itemStyle: { color: y >= 49.5 ? c1 : c2, borderColor: t.tile, borderWidth: 2.5 },
              label: { show: marks.has(i), position: i === n - 1 || (i === 0 && beside) ? "right" : first ? ((v[1] ?? y) >= y ? y >= 9 : under) ? "bottom" : "top" : under ? "bottom" : "top", ...(first ? { align: "left", offset: [-5, 0] } : {}) } };
          }),
          label: { show: true, distance: 7, fontFamily: NUMF, fontWeight: 700, fontSize: px, color: t.ink, textBorderColor: t.tile, textBorderWidth: 4, formatter: (p: { value: number[] }) => `${rnd(p.value[1]!)}%` },
          markLine: { silent: true, symbol: "none", label: { show: false }, data: [{ yAxis: 50, lineStyle: { color: t.dim, type: "dashed", width: 1.5 } },
            ...win.starts.map((s) => ({ xAxis: s, lineStyle: { color: t.dim, type: "dotted", width: 2 } }))] } },
        ...(strip ? [{ type: "line", name: "draw", xAxisIndex: 1, yAxisIndex: 1, symbol: "none", data: pts.map((p, i) => [i, p.D ?? 0]), lineStyle: { color: t.grey, width: 2 }, areaStyle: { color: alpha(t.grey, 0.35) },
          markLine: { silent: true, symbol: "none", label: { show: false }, data: win.starts.map((s) => ({ xAxis: s, lineStyle: { color: t.dim, type: "dotted", width: 2 } })) } }] : [])],
      ...(strip ? { graphic: [{ type: "text", left, bottom: 84, style: { text: `chance of a draw (at most ${rnd(Math.max(...pts.map((p) => (p.note === "the result" ? 0 : p.D ?? 0))))}%)`, fill: t.dim, font: `600 ${sc(12)}px Inter` } }] } : {}),
    };
  }, [t, win, chs, colour, w, strip]);
  return (
    <div ref={box} className="tug">
      <EChart option={option} height={height} label="Win chance through the match, in chapters" />
      {chs.length > 0 && <div className="chaps" style={{ gridTemplateColumns: `repeat(${inLines(chs.length, w)}, minmax(0, 1fr))` }}>{chs.map((c, k) => { const col = sideOf(c), up = c.after >= c.before; return (
        <div className={`chap${c.swing ? " big" : ""}`} key={k} style={{ borderTopColor: col, ...(c.swing ? { borderColor: col, background: alpha(col, 0.1) } : {}) }}>
          {c.swing && <span className="chip" style={{ color: inkOn(t.gold) }}>Biggest swing</span>}
          <div className="h"><span className="n" style={{ background: under(col), color: inkOn(under(col)) }}>{k + 1}</span><span className="ti" style={{ fontSize: titleSize(said(c)) }}>{said(c)}</span></div>
          <div className="w"><T>{c.words}</T></div>
          <div className="m" style={{ color: asWords(t, col) }}>{c.side ? (up ? "▲" : "▼") : "="} {rnd(c.before)}% → {rnd(c.after)}%</div>
        </div>); })}</div>}
    </div>
  );
}

type Side = { team: string; stands: Stand[]; card: Card };

/** The innings of both sides in one round (their 1st, or their 2nd), the side that batted first in the match on the left;
 *  an innings that never began (an abandoned game lists "0/0, 0 overs") is no side. */
export function round(cards: Card[], stands: Stand[], n: number): Side[] {
  const first = cards[0]?.team;
  return cards.filter((c) => (c.team_innings ?? 1) === n && (c.balls > 0 || c.runs > 0 || c.wickets > 0)).sort((a, b) => Number(a.team !== first) - Number(b.team !== first))
    .map((c) => ({ team: c.team, card: c, stands: stands.filter((s) => s.innings_no === c.innings_no) }));
}

/** A stand's batters inside a drawing: each name opens the player menu; "≈" is the most likely pair. */
function Who({ who, say }: { who: string; say: (n: string) => string }) {
  if (!who) return <>can't tell who</>;
  return <>{whoParts(who).map(({ x, name }, i) => (name ? <tspan key={i} {...opens(x)} className="svgname">{say(x)}</tspan> : x))}</>;
}
const whoOf = (s: Stand) => s.who || (s.batter1 && s.batter2 ? `${s.batter1} & ${s.batter2}` : "");

/** Chart 2: each wicket's partnership side by side, the bigger one of the two bright with a ★, and the stands won. */
export function FaceToFace({ sides, mine, first, second }: { sides: Side[]; mine: string[]; first: string; second: string }) {
  const t = useTheme();
  const [box, w] = useWidth();
  useFonts();
  const colour = sideColours(t, first, second, mine), [a, b] = sides;
  const say = useMemo(() => shortNames(sides.flatMap((s) => s.card.bat.map((x) => x.player))), [sides]);
  const of = (s: Side | undefined) => new Map((s?.stands ?? []).map((x) => [x.wicket, x]));
  const A = of(a), B = of(b), n = Math.max(0, ...A.keys(), ...B.keys()), max = Math.max(1, ...[...A.values(), ...B.values()].map((s) => s.runs));
  const won = [0, 0];
  for (let k = 1; k <= n; k++) { const x = A.get(k), y = B.get(k); if (x && y && x.runs !== y.runs) won[x.runs > y.runs ? 0 : 1]!++; }
  const row = 44, bar = 34, top = b ? 88 : 50, H = top + n * row + 4, mid = w / 2, gut = w < 640 ? 42 : 56, side = Math.max(60, mid - gut - 4);
  const pn = sc(14), pv = sc(19), sm = sc(12.5);
  type Lab = { s: Stand; words: string; num: string; nw: number; lw: number; two: [string, string] | null; tw: number };
  const lab = (s: Stand, star: boolean): Lab => {
    const who = whoOf(s), words = who ? shortWho(who, say) : "can't tell who", num = `${s.runs}${s.unbroken ? "*" : ""}`, two = twoLines(who);
    return { s, words, num, nw: numWide(num, pv) + (star ? pv * 1.15 : 0), lw: wide(words, pn), two, tw: two ? Math.max(...two.map((x) => wide(shortWho(x, say), sm))) : 1e9 };
  };
  const starred = (k: number, left: boolean) => { const x = A.get(k), y = B.get(k); return Boolean(x && y && (left ? x.runs > y.runs : y.runs > x.runs)); };
  const all = [...A.values()].map((s) => lab(s, starred(s.wicket, true))).concat([...B.values()].map((s) => lab(s, starred(s.wicket, false))));
  // how long the biggest bar can be so that every stand's words fit, inside the bar or beside it (on two lines if they must)
  const place = (l: Lab, M: number): "in" | "out" | "in2" | "out2" | null => {
    const len = Math.max(5, (l.s.runs / max) * M);
    if (len >= l.lw + l.nw + 40) return "in";
    if (len + l.nw + l.lw + 26 <= side) return "out";
    if (len >= l.tw + l.nw + 36) return "in2";
    return len + l.nw + l.tw + 24 <= side ? "out2" : null;
  };
  let M = side;
  while (M > side * 0.3 && all.some((l) => place(l, M) === null)) M -= side * 0.02;
  const draw = (s: Stand | undefined, left: boolean) => {
    if (!s) return null;
    const star = starred(s.wicket, left), other = left ? B.get(s.wicket) : A.get(s.wicket), bright = !other || star || other.runs === s.runs;
    const l = lab(s, star), how = place(l, M) ?? "out2", len = Math.max(5, (s.runs / max) * M), y = top + (s.wicket - 1) * row + 5, col = colour(left ? first : second);
    const x0 = left ? mid - gut - len : mid + gut, inside = how.startsWith("in"), cy = y + bar / 2;
    const ink = inside && bright ? inkOn(col) : inside ? t.ink : t.dim, vc = inside && bright ? inkOn(col) : inside ? t.ink : bright ? asWords(t, col) : t.dim, faint = bright ? 1 : 0.38;
    const numX = left ? (inside ? x0 + 12 : x0 - 10) : inside ? x0 + len - 12 : x0 + len + 10, numA = left === inside ? "start" : "end";
    const wx = left ? (inside ? x0 + len - 12 : x0 - 18 - l.nw) : inside ? x0 + 12 : x0 + len + 18 + l.nw, wa = left ? "end" : "start";
    const onTwo = how.endsWith("2") && l.two;
    const tip = `${s.who || "the scorecard can't tell who"}: ${s.runs}${s.unbroken ? "*" : ""} for the ${ord(s.wicket)} wicket${s.why ? ` (${s.why})` : ""}`;
    return (
      <g key={`${left}${s.wicket}`}><title>{tip}</title>
        <rect x={x0} y={y} width={len} height={bar} rx={Math.min(8, len / 2)} fill={col} opacity={faint} />
        <text x={numX} y={cy} dominantBaseline="central" textAnchor={numA} fontFamily={NUMF} fontWeight={700} fontSize={pv} fill={vc}>{l.num}{star ? " ★" : ""}</text>
        {onTwo ? l.two!.map((x, i) => <text key={i} x={wx} y={cy + (i ? 1 : -1) * sm * 0.6} dominantBaseline="central" textAnchor={wa} fontFamily="Inter" fontWeight={600} fontSize={sm} fill={ink}><Who who={x} say={say} /></text>)
          : <text x={wx} y={cy} dominantBaseline="central" textAnchor={wa} fontFamily="Inter" fontWeight={600} fontSize={pn} fill={ink}><Who who={whoOf(s)} say={say} /></text>}
      </g>);
  };
  const big = sc(34), fit = (team: string) => (wide(team.toUpperCase(), big, 400, "Bebas Neue") <= mid - 80 ? team : ab(team));
  return (
    <div ref={box} data-chart className="drawn" style={{ minHeight: H }}>
      {w > 0 && a && <svg width={w} height={H} role="img" aria-label="Partnerships face to face">
        <text x={b ? mid - 76 : mid} y={34} dominantBaseline="central" textAnchor={b ? "end" : "middle"} fontFamily="Bebas Neue" fontSize={big} fill={asWords(t, colour(a.team))}>{fit(a.team).toUpperCase()}</text>
        {b && <><text x={mid + 76} y={34} dominantBaseline="central" fontFamily="Bebas Neue" fontSize={big} fill={asWords(t, colour(b.team))}>{fit(b.team).toUpperCase()}</text>
          <rect x={mid - 62} y={6} width={124} height={54} rx={15} fill={t.gold} />
          <text x={mid} y={34} dominantBaseline="central" textAnchor="middle" fontFamily={NUMF} fontWeight={700} fontSize={sc(28)} fill={inkOn(t.gold)}>{won[0]} – {won[1]}</text>
          <text x={mid} y={73} dominantBaseline="central" textAnchor="middle" fontFamily="Inter" fontWeight={600} fontSize={sm} fill={t.dim}>stands won</text></>}
        {Array.from({ length: n }, (_, i) => i + 1).map((k) => (
          <g key={k}><rect x={mid - gut + 14} y={top + (k - 1) * row + 5} width={2 * gut - 28} height={bar} rx={10} fill={t.tile2} stroke={t.edge} />
            <text x={mid} y={top + (k - 1) * row + 5 + bar / 2 + 1} dominantBaseline="central" textAnchor="middle" fontFamily="Bebas Neue" fontSize={sc(20)} fill={t.ink}>{ord(k).toUpperCase()}</text></g>))}
        {[...A.values()].map((s) => draw(s, a.team === first))}{[...B.values()].map((s) => draw(s, false))}
      </svg>}
    </div>
  );
}

/** Chart 3: both sides' score at the fall of each wicket on one chart (the card has no overs, so wickets are the clock),
 *  the widest gap marked, and the usual score at each wicket dashed. */
export function RaceChart({ inns, par, mine, first, second }: { inns: Wickets["innings"]; par: Wickets["par"]; mine: string[]; first: string; second: string }) {
  const t = useTheme();
  const [box, w] = useWidth();
  const option = useMemo<Option>(() => {
    const L = look(t), colour = sideColours(t, first, second, mine), px = sc(14.5);
    const pts = inns.map((i) => [{ x: 0, y: 0, s: null as WicketStep | null }, ...i.steps.map((s) => ({ x: s.unbroken ? s.wicket - 0.5 : s.wicket, y: s.score, s: s as WicketStep | null }))]);
    const usual = new Map((par ?? []).map((p) => [p.wicket, p.par]));
    const most = Math.max(10, ...pts.flat().map((p) => p.y), ...usual.values()), step = most > 400 ? 100 : most > 200 ? 50 : most > 90 ? 30 : most > 40 ? 20 : 10;
    const top = Math.ceil((most * 1.1) / step) * step, H = 300;
    const at = (k: number, x: number) => pts[k]?.find((p) => p.s && !p.s.unbroken && p.x === x)?.y;
    let gap: { x: number; hi: number; lo: number } | null = null;
    for (let x = 1; x <= 10; x++) {
      const a = at(0, x), b = at(1, x);
      if (a != null && b != null && a !== b && (!gap || Math.abs(a - b) > gap.hi - gap.lo)) gap = { x, hi: Math.max(a, b), lo: Math.min(a, b) };
    }
    const show = gap && ((gap.hi - gap.lo) / top) * H >= 44 ? gap : null;
    const words = show ? `${plural(show.hi - show.lo, "run")} apart at ${show.x} down` : "", pill = wide(words, sc(13.5), 700) * 1.03 + 32;
    const plot = Math.max(1, w - 100), X = (x: number) => (plot * x) / 10, Y = (y: number) => (y / top) * H;
    const near = (k: number, x: number, y: number) => {   // the other side's line at this place (between its own points)
      const o = pts[1 - k];
      if (!o || !o.length) return null;
      const i = o.findIndex((p) => p.x >= x);
      if (i < 0) return null;
      const q = o[i]!, p = o[Math.max(0, i - 1)]!;
      return q.x === p.x ? q.y : p.y + ((x - p.x) / (q.x - p.x)) * (q.y - p.y) - y;
    };
    // where a point's score is written: above it, or under when the other side's line is above, or beside when there's no room under
    const sits = (k: number, p: { x: number; y: number }) => {
      const other = near(k, p.x, p.y), under = other != null && (other > 0 || (other === 0 && k === 1)), low = Y(p.y) < 27, tight = other != null && (Math.abs(other) / top) * H < 40;
      return under && low && tight ? (p.x > 9 ? "left" : "right") : under && !low ? "bottom" : "top";
    };
    // where the note goes: beside the gap's line, on the side and at the height where it covers none of the lines
    const lines = [...pts.map((p) => p.map((q) => [q.x, q.y] as const)), [[0, 0] as const, ...[...usual].map(([x, y]) => [x, y] as const)]];
    type Spot = { side: "left" | "right" | "top" | "bottom"; y: number };
    const covered = ({ side, y }: Spot) => {   // (y: the height of its middle, in pixels from the bottom)
      const mid = X(show!.x), a = side === "left" ? mid - 12 - pill : side === "right" ? mid + 12 : mid - pill / 2, b = a + pill;
      if (a < 0 || b > plot + 20 || y > H - 14 || y < 14) return 1e9;
      let hits = 0;
      lines.forEach((l) => l.slice(1).forEach((q, i) => {
        const p = l[i]!;
        for (let k = 0; k <= 12; k++) { const x = X(p[0] + ((q[0] - p[0]) * k) / 12), v = Y(p[1] + ((q[1] - p[1]) * k) / 12); if (x > a - 6 && x < b + 6 && Math.abs(v - y) < 24) hits++; }
      }));
      // (nor any of the scores written over and under the points)
      pts.forEach((o, k) => o.forEach((p) => {
        if (!p.s) return;
        const at = sits(k, p), half = numWide(`${p.y}*`, px) / 2, cx = X(p.x) + (at === "left" ? -half - 14 : at === "right" ? half + 14 : 0), cy = Y(p.y) + (at === "top" ? 18 : at === "bottom" ? -18 : -9);
        if (cx + half > a - 4 && cx - half < b + 4 && Math.abs(cy - y) < 27) hits += 12;       // (words over words are worse than words over a line)
      }));
      return hits;
    };
    const spots: Spot[] = show ? [...[0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8].flatMap((f) => (["left", "right"] as const).map((side) => ({ side, y: Y(show.lo + (show.hi - show.lo) * f) }))),
      // (or past either end of it, further out where a gap at the first wicket has no room to its left and the lines on its right: a note once lay on the scores there, 25 December)
      ...[18, 34, 50, 66, 84, 104, 126, 150].flatMap((d) => (["left", "right"] as const).flatMap((side) => [{ side, y: Y(show.lo) - d }, { side, y: Y(show.hi) + d }])),
      ...[50, 66, 84, 104, 126, 150].flatMap((d) => [{ side: "top" as const, y: Y(show.hi) + d }, { side: "bottom" as const, y: Y(show.lo) - d }]), { side: "top" as const, y: H - 14 },
      // (and where every one of those covers something: any height there is, the nearest to the gap first)
      ...Array.from({ length: 28 }, (_, i) => 14 + ((H - 28) * i) / 27).sort((a, b) => Math.abs(a - Y((show.lo + show.hi) / 2)) - Math.abs(b - Y((show.lo + show.hi) / 2)))
        .flatMap((y) => (["left", "right", ...(y > Y(show.hi) + 40 || y < Y(show.lo) - 40 ? ["top" as const] : [])] as const).map((side) => ({ side, y })))] : [];
    const spot = spots.map((s) => ({ ...s, n: covered(s) })).sort((a, b) => a.n - b.n)[0];
    const beside = spot?.side === "left" || spot?.side === "right", toLeft = spot?.side !== "right", noteY = spot ? (spot.y / H) * top : 0;
    return {
      grid: { left: 10, right: 24, top: 52, bottom: 30 },
      legend: { top: 0, right: 6, textStyle: { color: t.ink, fontFamily: "Bebas Neue", fontSize: sc(22) }, itemWidth: 28, itemGap: 22, data: [...inns.map((i) => i.label),   // (the usual line's key: dashes, as it's drawn)
        ...(usual.size ? [{ name: "usual", icon: "path://M0 0h7v2.4h-7zM10.5 0h7v2.4h-7zM21 0h7v2.4h-7z" }] : [])] },
      tooltip: { ...L.TT, trigger: "item", formatter: (p: { data: { tip?: string } }) => p.data?.tip ?? "" },
      xAxis: { type: "value", min: 0, max: 10, interval: 1, name: "wickets down", nameLocation: "middle", nameGap: 26, nameTextStyle: { color: t.dim, fontFamily: "Inter", fontSize: sc(13) }, ...L.AX, axisLabel: { ...L.AX.axisLabel, fontSize: sc(14) } },
      yAxis: { type: "value", min: 0, max: top, interval: step, ...L.AX, axisLine: { show: false }, axisLabel: { ...L.AX.axisLabel, fontSize: sc(14) } },
      series: [
        ...(usual.size ? [{ type: "line", name: "usual", silent: true, symbol: "none", z: 3, data: [[0, 0], ...[...usual].map(([x, y]) => [x, rnd(y)])], lineStyle: { color: t.dim, type: "dashed", width: 2 }, itemStyle: { color: t.dim } }] : []),
        ...inns.map((i, k) => { const col = colour(i.team); return { type: "line", name: i.label, smooth: 0.18, smoothMonotone: "x", symbol: "circle", symbolSize: 13, z: 5,
          data: pts[k]!.map((p) => {
            const at = sits(k, p), side = at === "left" || at === "right", s = p.s, u = s && !s.unbroken ? usual.get(s.wicket) : undefined;
            return { value: [p.x, p.y], end: s?.unbroken, label: { show: Boolean(s), position: at, ...(side ? { offset: [0, 9] } : show && beside && p.x === show.x && p.y === show.lo ? { offset: [p.x > 9.4 ? 0 : toLeft ? 26 : -26, 0] } : {}) },
              tip: s ? `${i.label}: <b>${s.score}${s.unbroken ? "*" : `/${s.wicket}`}</b><br/>${s.who || "the stand"} added ${s.stand}${s.unbroken ? ", unbroken" : ""}${u != null ? `<br/><span style="opacity:.7">usual at ${s.wicket} down: ${rnd(u)}</span>` : ""}` : "" };
          }),
          lineStyle: { width: 4.5, color: col, ...L.glow(alpha(col, 0.35)) }, itemStyle: { color: col, borderColor: t.tile, borderWidth: 2.5 }, areaStyle: { color: fade(col, 0.2, 0) },
          label: { show: true, distance: 9, fontFamily: NUMF, fontWeight: 700, fontSize: px, color: asWords(t, col), textBorderColor: t.tile, textBorderWidth: 3,
            formatter: (p: { value: number[]; data: { end?: boolean } }) => `${p.value[1]}${p.data.end ? "*" : ""}` } }; }),
        // (a line from the point to its note, unless the note sits right by it)
        ...(show && (!beside || noteY > show.hi || noteY < show.lo) && (Math.abs(noteY - (noteY > show.hi ? show.hi : show.lo)) / top) * H > 56 ? [{ type: "line", name: "to the note", silent: true, symbol: "none", z: 6, data: [[show.x, noteY > show.hi ? show.hi + (32 / H) * top : show.lo - (32 / H) * top], [show.x, noteY]], lineStyle: { color: t.gold, width: 1.5, type: "dotted" } }] : []),
        ...(show ? [{ type: "line", name: "gap", silent: true, symbol: "none", z: 6, data: [[show.x, show.lo], [show.x, show.hi]], lineStyle: { color: t.gold, width: 3 },
          markPoint: { silent: true, symbol: "circle", symbolSize: 1, itemStyle: { color: "transparent" }, data: [{ coord: [show.x, noteY] }],
            label: { show: true, position: beside ? (toLeft ? "left" : "right") : "inside", distance: 12, color: inkOn(t.gold), backgroundColor: t.gold, borderRadius: 15, padding: [8, 14], fontFamily: "Inter", fontWeight: 700, fontSize: sc(13.5), formatter: words } } }] : [])],
    };
  }, [t, inns, par, mine, first, second, w]);
  return <div ref={box}><EChart option={option} height={430} label="The race, wicket by wicket" /></div>;
}

/** (the first three share up to 9 between them, any one of them most of it: only the last three have a most of their own) */
const PARTS: [string, keyof Excitement, string][] = [["The finish", "finish", ""], ["Twists and turns", "twists", ""], ["A comeback", "comeback", ""],
  ["The stakes", "stakes", "1"], ["Big moments", "show", "½"], ["A shock result", "shock", "½"]];

/** The parts said in tenths that add up to the rating as it's said: 1.0, 2.7, 0.8 and 1.0 make 5.6 (they were 1.0, 2.7, 0.82 and 1.0: 5.5, 30 December). A rating held at 10 has more in its parts. */
function tenths(v: number[], total: number): number[] {
  const want = Math.round(total * 10), low = v.map((x) => Math.floor(x * 10 + 1e-9)), left = want - low.reduce((a, x) => a + x, 0);
  if (left < 0 || left > v.length) return v;
  const up = new Set(v.map((x, i) => [x * 10 - low[i]!, i] as const).sort((a, b) => b[0] - a[0]).slice(0, left).map(([, i]) => i));
  return low.map((x, i) => (x + (up.has(i) ? 1 : 0)) / 10);
}

/** Chart 5: the rating out of 10 on a dial, the coloured arc made of what earned it (after the 1 every match starts at), a notch at the usual rating
 *  here, and beside it each part with its points and why. */
export function ExcitementMeter({ ex, what }: { ex: Excitement; what: string }) {
  const t = useTheme();
  const [box, w] = useWidth();
  const cols = [t.led, t.blue, t.win, t.warm, t.violet, t.teal];
  // (its name isn't said twice: "A shock result / a shock result (the winners had a 32% chance before it)")
  const said = (name: string, why: string) => (why.toLowerCase().startsWith(`${name.toLowerCase()} (`) && why.endsWith(")") ? why.slice(name.length + 2, -1) : why);
  const parts = [{ name: "Every match starts at", most: "", v: Number(ex.start ?? 0), col: t.grey, why: "" },
    ...PARTS.map(([name, key, most], i) => ({ name, most, v: Number(ex[key] ?? 0), col: cols[i]!, why: said(name, ex.whys?.[i] ?? "") }))];
  const tenth = tenths(parts.map((p) => p.v), ex.rating);
  const size = Math.min(w, 430), r = Math.max(80, size / 2 - 58), th = Math.max(26, r * 0.2), cx = size / 2, cy = r + 46, big = Math.round(r * 0.4), H = cy + 26 + Math.ceil(big * 1.22);
  const ang = (v: number) => Math.PI - (Math.min(v, 10) / 10) * Math.PI, pt = (v: number, rr: number): [number, number] => [cx + rr * Math.cos(ang(v)), cy - rr * Math.sin(ang(v))];
  const arc = (a: number, b: number, r1: number, r2: number) => { const [x1, y1] = pt(a, r1), [x2, y2] = pt(b, r1), [x3, y3] = pt(b, r2), [x4, y4] = pt(a, r2); return `M${x1} ${y1} A${r1} ${r1} 0 0 1 ${x2} ${y2} L${x3} ${y3} A${r2} ${r2} 0 0 0 ${x4} ${y4} Z`; };
  let from = 0;
  const arcs = parts.filter((p) => p.v > 0).map((p) => { const a = Math.min(10, from), b = Math.min(10, from + p.v); from += p.v; return { ...p, a, b }; }).filter((p) => p.b > p.a);
  const usual = ex.usual ?? null, [ux, uy] = pt(usual ?? 0, r - th - 5), [ux2, uy2] = pt(usual ?? 0, r + 4), [nx, ny] = pt(ex.rating, r - th - 12);
  const f = sc(13);
  return (
    <div ref={box} className="meter" data-chart>
      {w > 0 && <svg width={size} height={H} role="img" aria-label={`Excitement ${f1(ex.rating)} out of 10`}>
        <path d={arc(0, 10, r, r - th)} fill={t.track} />
        {arcs.map((p) => <path key={p.name} d={arc(p.a, p.b, r, r - th)} fill={p.col} stroke={t.tile} strokeWidth={2}><title>{`${p.name}: ${f1(p.v)}`}</title></path>)}
        {Array.from({ length: 11 }, (_, v) => { const [x1, y1] = pt(v, r + 5), [x2, y2] = pt(v, r + 12), [x3, y3] = pt(v, r + 25); return <g key={v}><line x1={x1} y1={y1} x2={x2} y2={y2} stroke={t.dim} strokeWidth={2} />
          <text x={x3} y={y3} dominantBaseline="central" textAnchor="middle" fontFamily="Inter" fontWeight={600} fontSize={f} fill={t.dim}>{v}</text></g>; })}
        {usual != null && <line x1={ux} y1={uy} x2={ux2} y2={uy2} stroke={t.ink} strokeWidth={4} strokeLinecap="round"><title>{`a usual ${what}: ${f1(usual)}`}</title></line>}
        <line x1={cx} y1={cy} x2={nx} y2={ny} stroke={t.gold} strokeWidth={7} strokeLinecap="round" /><circle cx={cx} cy={cy} r={13} fill={t.gold} stroke={t.tile} strokeWidth={4} />
        {/* (under the needle's hub, where no needle can ever cross it, whatever the rating) */}
        <text x={cx} y={cy + 20 + big * 0.86} textAnchor="middle"><tspan fontFamily={NUMF} fontWeight={700} fontSize={big} fill={t.led}>{f1(ex.rating)}</tspan>{" "}
          <tspan dx={3} fontFamily="Inter" fontWeight={600} fontSize={sc(15)} fill={t.dim}>out of 10</tspan></text>
      </svg>}
      <div className="earned"><div className="k3">What earned it</div>
        {parts.map((p, i) => (
          <div className={`er${p.v > 0 ? "" : " none"}`} key={p.name}><i style={{ background: p.v > 0 ? p.col : t.track }} />
            <span className="what">{p.name}{p.v > 0 && p.why ? <small><T>{p.why}</T></small> : null}</span>
            <span className="v" style={{ color: p.v > 0 ? asWords(t, p.col) : t.dim }}>{p.v > 0 ? tenth[i]! < 0.05 ? "under 0.1" : `${i ? "+" : ""}${f1(tenth[i]!)}` : "–"}{p.most ? <small> of {p.most}</small> : null}</span></div>))}
        {usual != null && <div className="note">The notch on the dial: a usual {what}, {f1(usual)}.</div>}
      </div>
    </div>
  );
}

/** Chart 6: how each side's wickets fell inside, and outside every batter who got out, reaching out as far as the runs
 *  they had made, with who got them (no fielders are ever named). */
export function TwoRings({ sides, mine, first, second }: { sides: Side[]; mine: string[]; first: string; second: string }) {
  const [box, w] = useWidth();
  useFonts();
  const px = sc(14), widest = Math.max(60, ...sides.flatMap((s) => { const say = shortNames(s.card.bat.map((x) => x.player)); return s.card.bat.filter((x) => x.out).map((x) => Math.max(wide(say(x.player), px, 700) + 8 + numWide(String(x.runs), px), wide(byWhom(x), sc(12.5)))); }));
  const need = 2 * (widest + 34) + 210, cols = sides.length > 1 && w >= 2 * need ? 2 : 1, each = w ? w / cols : 0;
  return (
    <div ref={box} className="rings2" style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}>
      {w > 0 && sides.map((s) => <OneRing key={s.team} side={s} width={each} label={widest} mine={mine} first={first} second={second} />)}
    </div>
  );
}

/** each kind of dismissal in its own colour, as on the player pages */
const KINDS = (t: Theme): Record<string, string> => ({ caught: t.led, bowled: t.warm, lbw: t.cream, "run out": t.win, stumped: t.grey });
const bowlerOf = (dismissal: string) => /(?:^| )b (.+)$/.exec(dismissal ?? "")?.[1] ?? "";
const byWhom = (x: { how_out: string; dismissal: string }) => { const b = bowlerOf(x.dismissal); return x.how_out === "run out" ? "run out" : b ? `b ${b}` : x.how_out; };

function OneRing({ side, width, label, mine, first, second }: { side: Side; width: number; label: number; mine: string[]; first: string; second: string }) {
  const t = useTheme();
  const c = side.card, col = sideColours(t, first, second, mine)(side.team), room = Math.max(78, Math.min(166, width / 2 - label - 40)), H = Math.round(2 * room + 84);
  const fell = Object.entries(c.bat.filter((x) => x.out).reduce<Record<string, number>>((s, x) => ({ ...s, [x.how_out]: (s[x.how_out] ?? 0) + 1 }), {})).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const option = useMemo<Option>(() => {
    const L = look(t), KC = KINDS(t);
    const outs = c.bat.filter((x) => x.out), say = shortNames(c.bat.map((x) => x.player));
    const kinds = [...new Set(outs.map((x) => x.how_out))].map((k) => ({ k, n: outs.filter((x) => x.how_out === k).length })).sort((a, b) => b.n - a.n || a.k.localeCompare(b.k));
    const colourOf = (k: string) => KC[k] ?? t.dim, big = Math.max(...outs.map((x) => x.runs), 0);
    const R = room, hole = R * 0.25, mid = R * 0.61, px = sc(14), words = hole >= 34;
    const outer = kinds.flatMap(({ k }) => outs.filter((x) => x.how_out === k).sort((a, b) => b.runs - a.runs).map((x) => ({ name: x.player, value: Math.max(x.runs, Math.max(6, big * 0.06)), x,
      itemStyle: { color: x.runs === big && big > 0 ? colourOf(k) : alpha(colourOf(k), 0.6), borderColor: x.runs === big && big > 0 ? t.ink : t.tile, borderWidth: x.runs === big && big > 0 ? 3 : 2 } })));
    return {
      asDrawn: true,
      title: { text: String(outs.length), subtext: words ? (outs.length === 1 ? "wicket" : "wickets") : "", left: "center", top: "middle", itemGap: 0, textStyle: { color: asWords(t, col), fontFamily: NUMF, fontWeight: 700, fontSize: Math.round(hole * (words ? 0.76 : 0.95)) },
        subtextStyle: { color: t.dim, fontFamily: "Bebas Neue", fontWeight: 400, fontSize: Math.max(sc(13), Math.round(hole * 0.34)) } },
      tooltip: { ...L.TT, formatter: (p: { data: { x?: { player: string; runs: number; balls: number; how_out: string; dismissal: string }; name: string; value: number } }) => {
        const x = p.data.x;
        return x ? `${x.player} <b>${x.runs}</b> (${x.balls})<br/>${x.how_out === "caught" ? `caught, ${byWhom(x)}` : x.how_out === "bowled" ? byWhom(x) : `${x.how_out}${bowlerOf(x.dismissal) && x.how_out !== "run out" ? `, ${byWhom(x)}` : ""}`}` : `${cap(p.data.name)}: <b>${p.data.value}</b> of ${outs.length}`; } },
      series: [
        { type: "pie", radius: [hole, mid], center: ["50%", "50%"], padAngle: outs.length > 1 ? 1 : 0, startAngle: 100, data: kinds.map(({ k, n }) => { const on = inkOn(colourOf(k)), size = { fontFamily: "Inter", fontWeight: 700, align: "center" };
          return { name: k, value: n, itemStyle: { color: colourOf(k) }, label: { rich: { a: { ...size, color: on, fontSize: sc(12), lineHeight: sc(15) }, b: { ...size, color: on, fontFamily: NUMF, fontSize: sc(17) } } } }; }), itemStyle: { borderRadius: 5 },
          label: { position: "inside", formatter: (p: { name: string; value: number }) => (Math.min(mid - hole, Math.min(1.75, 2 * Math.PI * (p.value / outs.length)) * ((hole + mid) / 2)) > wide(cap(p.name), sc(12), 700) + 4 ? `{a|${cap(p.name)}}\n{b|${p.value}}` : `{b|${p.value}}`) } },
        { type: "pie", roseType: "area", radius: [mid + R * 0.04, R], center: ["50%", "50%"], padAngle: outs.length > 1 ? 1 : 0, startAngle: 100, itemStyle: { borderRadius: 5 }, data: outer, minShowLabelAngle: 0,
          labelLine: { length: 17, length2: 8, lineStyle: { color: t.dim } }, labelLayout: { hideOverlap: false },
          label: { overflow: "none", formatter: (p: { name: string; data: { x: { runs: number; how_out: string; dismissal: string } } }) => `{n|${say(p.name)}} {r|${p.data.x.runs}}\n{h|${byWhom(p.data.x)}}`,
            rich: { n: { fontFamily: "Inter", fontWeight: 700, fontSize: px, color: t.ink }, r: { fontFamily: NUMF, fontWeight: 700, fontSize: px, color: asWords(t, col) }, h: { fontFamily: "Inter", fontSize: sc(12.5), color: t.dim, lineHeight: sc(17) } } } }],
    };
  }, [t, c, col, room]);
  return (
    <div className="ring1"><div className="rh" style={{ color: asWords(t, col) }}>{side.team} {c.total_text}</div>
      <div className="rkey">{fell.map(([k, n]) => <span key={k}><i style={{ background: KINDS(t)[k] ?? t.dim }} />{cap(k)} <b>{n}</b></span>)}</div>
      {c.bat.some((x) => x.out) ? <EChart option={option} height={H} label={`How ${side.team} got out`} />
        : <div className="note" style={{ padding: "90px 0", textAlign: "center" }}>No wickets fell.</div>}</div>
  );
}
