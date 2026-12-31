// A bowler's picked charts (the owner's picks of 30 December, design/chart-ideas/README.md): now against their usual (61E), series by series (61F), four ways against the usual (62A) and a
// card for each season (70A) on the player page; what kind of spell was it (61G), what a spell brings (61H), who they get and how (62D) and against the season's usual (70B) in Insights,
// A player up close. Every number and word comes from the server (server/bowlerlook.py).
import { useState, type ReactNode } from "react";
import type { BowlKindsT, BowlNowT, BowlReachT, BowlSeasonsT, BowlSeriesT, BowlWaysT, BowlWhoseT } from "../api";
import { ab, day, dayY, fx as printed, plural, rnd as nearest } from "../format";
import { T } from "../shell/names";
import { Logo, MatchLink } from "./base";
import { useInks } from "./boards";
import { useWidth } from "./charts";
import { WayPic, wayOf } from "./howout";
import { wide } from "./measure";
import { Disc } from "./teamlook";

const fx = (v: number | null, d = 1) => (v == null ? "–" : printed(v, d)), rnd = (v: number) => (v > 0 && v < 1 ? printed(v, 1) : String(nearest(v)));      // (halves as the server's sentences write them)
const Balls = ({ n, px, gold, max = 10 }: { n: number; px: number; gold?: boolean; max?: number }) => <>{Array.from({ length: Math.min(n, max) }, (_, i) => <i key={i} className={`bll${gold ? " g_" : ""}`} style={{ width: px, height: px }} />)}</>;
/** A long list that starts with its latest: [the ones shown, their button]. */
function useLatest<R>(rows: R[], n: number, what: string): [R[], ReactNode] {
  const [all, setAll] = useState(false);
  if (rows.length <= n) return [rows, null];
  return [all ? rows : rows.slice(-n), <div className="field cutline" key="cut"><button className="btn quiet sm" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${rows.length}`}</button>{!all && <span className="note">{`the latest ${n} ${what} are shown`}</span>}</div>];
}

// ------------------------------------------------------------------ 61E · now against their usual
const FACE = { hot: "🔥", well: "👍", same: "", quiet: "", cold: "❄️", early: "" };
export function NowUsual({ n, whole }: { n: BowlNowT; whole: string }) {
  const tone = n.state === "hot" || n.state === "well" ? "up_" : n.state === "cold" || n.state === "quiet" ? "dn_" : "";
  return (
    <div data-chart className="bwn"><div className="bwn-l"><div className="bwn-s">{FACE[n.state] && <span aria-hidden>{FACE[n.state]}</span>}<div><b className={`pn ${tone}`}>{n.word}</b><small>{n.n > 5 ? "over the last five" : `from ${plural(n.n, "innings", "innings")}`}</small></div></div>
      {n.last.map((q, i) => <MatchLink key={i} id={q.id} className="bwn-m" title={`${q.w}/${q.runs} v ${q.opp}, ${dayY(q.date)}`}><b className={`nm${q.w > 3 ? " g_" : ""}`}>{`${q.w}/${q.runs}`}</b><Disc team={q.opp} px={38} /><span className="bwn-o">{q.opp}</span><small>{q.date.slice(0, 4)}</small></MatchLink>)}</div>
      <div className="bwn-r">{n.rows.map((r) => { const at = (v: number) => Math.max(0, Math.min(100, (100 * (v - r.lo)) / (r.hi - r.lo))), M = (v: number, cls: string, word: string) => <span className={`bwn-k ${cls}`} style={{ left: `${at(v)}%` }}><i /><small style={{ transform: `translateX(-${at(v)}%)` }}>{word}</small></span>;
        const close = r.own != null && r.usual != null && Math.abs(at(r.own) - at(r.usual)) < 26;
        return <div className="bwn-b" key={r.key}><div><b className="pn">{r.name}</b><small>{`${r.better} is better`}</small></div>
          <div className="bwn-x"><i className="bwn-g" />{r.usual != null && M(r.usual, close ? "us_ low_" : "us_", `usual ${fx(r.usual, r.dec)}`)}{r.own != null && M(r.own, "own_", `${whole} ${fx(r.own, r.dec)}`)}{r.now != null && M(r.now, "now_", "now")}</div>
          <b className={`nm ${r.good == null ? "" : r.good ? "up_" : "dn_"}`}>{r.now == null ? "none" : fx(r.now, r.dec)}</b></div>; })}</div></div>
  );
}

// ------------------------------------------------------------------ 61F · series by series
export function SeriesBalls({ s }: { s: BowlSeriesT }) {
  const [box, W0] = useWidth(), W = W0 || 1200, room = W >= 900 ? 44 : 24;
  let n = 0, k = 0;                         // as many of the latest series as fill about a row and a half, two at the least
  for (const r of [...s.rows].reverse()) { if (k >= 2 && n + r.innings.length > room * 1.4) break; n += r.innings.length; k += 1; }
  const [rows, rest] = useLatest(s.rows, k, "series"), most = Math.max(1, ...rows.flatMap((r) => r.innings.map((q) => q.w)));
  const total = rows.reduce((a, r) => a + r.innings.length, 0), unit = Math.max(24, Math.min(40, (W - rows.length * 34) / Math.min(total, room))), px = Math.round(Math.min(26, unit - 4)), step = Math.min(px + 4, 158 / most);
  return (
    <div ref={box} data-chart><div className="bws">{rows.map((r, i) => { const w = Math.max(r.innings.length * unit + 24, 84), long = (t: string) => wide(t, 14.5, 600, "Inter"), fits = (t: string) => long(t) < w - 14, name = fits(r.name) || (r.comp && r.name.split(" ").every(fits) && long(r.name) < 3 * (w - 30)) ? r.name : r.team && fits(ab(r.team)) ? ab(r.team) : "";
      return <div key={i} className={`bws-s ${r.good == null ? "" : r.good ? "up_" : "dn_"}`} style={{ flex: `${r.innings.length} 1 ${w}px`, maxWidth: Math.round(w * 1.6) }} title={`${r.name}, ${r.year}${r.section ? `, ${r.section}` : ""}`}>
        <div className="bws-h">{r.team ? <Disc team={r.team} px={44} /> : <span className="dsc" style={{ width: 44, height: 44 }}><Logo comp={r.comp} size={34} on="light" fallback /></span>}<span>{name}{name && r.section ? <small>{r.section}</small> : null}</span><b>{r.year}</b></div>
        <div className="bws-c" style={{ height: most * step + 14 }}>{r.innings.map((q, j) => <MatchLink key={j} id={q.id} className="bws-i" title={`${q.w}/${q.runs} v ${q.opp}`}><span style={{ ["--up" as string]: `${step - px}px` }}>{q.w ? <Balls n={q.w} px={px} gold={q.w > 3} /> : <em>0</em>}</span></MatchLink>)}</div>
        <div className="bws-f"><b className="nm">{r.wickets}</b><small>{r.average == null ? `0 for ${r.runs}` : `${fx(r.average)} each`}</small></div></div>; })}</div>{rest}</div>
  );
}

// ------------------------------------------------------------------ 62A · four ways, against the usual
const LEAN = (r: BowlWaysT["rows"][number]) => (r.state === "same" ? "" : r.state.endsWith("more") ? "up_" : "dn_");
export function FourWays({ h }: { h: BowlWaysT }) {
  const top = Math.max(...h.rows.map((r) => Math.max(r.share, r.usual)), 1), more = h.rows.slice(4);
  return (
    <div data-chart><div className="bwy">{h.rows.slice(0, 4).map((r) => <div key={r.way} className="bwy-c" style={{ ["--c" as string]: wayOf(r.way).c }}><WayPic way={r.way} px={92} />
      <div><b className="pn">{wayOf(r.way).name}</b><span className="bwy-n"><b className="nm">{r.n}</b><b className="nm sm_">{`${rnd(r.share)}%`}</b></span><small className={LEAN(r)}>{r.state === "same" ? "as usual" : `usual ${rnd(r.usual)}%`}</small></div>
      <div className="bwy-b" title={`${rnd(r.share)}%, usually ${rnd(r.usual)}%`}><i style={{ width: `${(92 * r.share) / top}%` }} /><u style={{ left: `${(92 * r.usual) / top}%` }} /></div></div>)}</div>
      {more.length > 0 && <div className="note">{`And ${more.map((r) => `${r.n} ${r.way}`).join(", ")}.`}</div>}</div>
  );
}

// ------------------------------------------------------------------ 70A · a card for each season
export function BowlSeasons({ s }: { s: BowlSeasonsT }) {
  const [rows, rest] = useLatest(s.rows, 6, "seasons"), most = Math.max(1, ...rows.map((r) => r.wickets)), per = most > 60 ? 14 : most > 32 ? 11 : 8;
  return (
    <div data-chart><div className="bwc">{rows.map((r) => <div key={r.season} className="bwc-c"><div className="bwc-t"><b className="pn">{r.season}</b><small>{plural(r.matches, "match", "matches")}</small></div>
      <div className="bwc-b" style={{ ["--per" as string]: per, aspectRatio: `${per} / ${Math.max(1, Math.ceil(most / per))}` }}>{Array.from({ length: r.wickets }, (_, i) => <i key={i} className="bll" />)}</div>
      <div className="bwc-n"><b className="nm">{r.wickets}</b><small>{r.wickets === 1 ? "wicket" : "wickets"}</small></div>
      <div className={`bwc-a ${r.off == null || !r.off ? "" : r.off < 0 ? "up_" : "dn_"}`}><b className="nm">{fx(r.average)}</b><small>each</small></div><small className="bwc-u">{`the usual bowler ${fx(r.usual)}`}</small>
      <MatchLink id={r.best.id} className={`bwc-f ${r.off == null || !r.off ? "" : r.off < 0 ? "up_" : "dn_"}`} title={`${r.text} v ${r.best.opp}`}><b>{r.said}</b><span>{`best ${r.text} v ${ab(r.best.opp)}`}</span></MatchLink></div>)}</div>{rest}</div>
  );
}

// ------------------------------------------------------------------ 70B · against the season's usual
export function BowlAgainst({ s }: { s: BowlSeasonsT }) {
  const most = Math.max(1, ...s.rows.map((r) => Math.max(r.average ?? 0, r.usual ?? 0)));
  return (
    <div data-chart className="bwa">{s.rows.map((r) => <div key={r.season} className="bwa-r"><div><b className="pn">{r.season}</b><small>{plural(r.wickets, "wicket")}</small></div>
      <div className="bwa-b"><i className={!r.off ? "" : r.off < 0 ? "up_" : "dn_"} style={{ width: `${(100 * r.average!) / most}%` }}><b>{fx(r.average)}</b></i><i className="us_" style={{ width: `${(100 * r.usual!) / most}%` }}><b>{fx(r.usual)}</b></i></div>
      <div className="bwa-o"><b className={`nm ${!r.off ? "" : r.off < 0 ? "up_" : "dn_"}`}>{!r.off ? "level" : r.off >= 150 ? `${printed(r.off / 100 + 1, 1)}×` : `${r.off > 0 ? "+" : "−"}${Math.abs(r.off)}%`}</b><small>a wicket</small></div></div>)}</div>
  );
}

// ------------------------------------------------------------------ 61G · what kind of spell was it?
const BACK = { winner: "#17614f", dear: "#5a4a1c", quiet: "#23407c", bad: "#6a2b3c" };
export function SpellKinds({ k }: { k: BowlKindsT }) {
  const [box, W0] = useWidth(), W = W0 || 1200, small = W < 700, gap = small ? 38 : k.rows.length > 90 ? 58 : 50, x0 = k.need == null ? 6 : 46, x1 = W - 6, mid = x0 + (x1 - x0) * 0.44;
  const up = Math.max(1, ...k.rows.map((r) => r.up + 1)), down = Math.max(1, ...k.rows.map((r) => -r.up)), HEAD = 74, cy = HEAD + up * gap, bot = cy + down * gap + HEAD - 12, H = bot + 34;
  const X = (c: number) => (c <= 1 ? mid - ((1 - Math.max(0.3, c)) / 0.7) * (mid - x0 - 24) : mid + ((Math.min(1.95, c) - 1) / 0.95) * (x1 - mid - 24)), Y = (u: number) => (u >= 0 ? cy - (u + 0.5) * gap : cy + (-u - 0.5) * gap);
  const many = k.rows.length > 90, at: [number, number, number][] = [];
  // (the newest last, over the others; one on top of another moves up or down a little)
  const dots = k.rows.map((r, i) => { const nw = i >= k.rows.length - 5, R = nw ? 15 : many ? 7 : 10, x = X(r.cost ?? 1), y0 = Y(r.up); let y = y0, j = 0; const most = Math.max(0, gap / 2 - R + 2); while (Math.ceil((j + 1) / 2) * 4 <= most && at.some(([a, b, c]) => Math.hypot(a - x, b - y) < c + R)) { j += 1; y = y0 + (j % 2 ? 1 : -1) * Math.ceil(j / 2) * 4; }
    // (one of the last five on another of them: the nearest place clear of both numbers, a ball's width to the side at the most)
    let X1 = x; const over = (a: number, b: number) => at.some(([p, q, c]) => c === 15 && Math.hypot(p - a, q - b) < 27);
    if (nw && over(x, y)) { const free = Array.from({ length: 63 }, (_, q) => [(q % 9 - 4) * 7, (Math.floor(q / 9) - 3) * 4] as const).map(([a, b]) => [Math.max(x0 + R, Math.min(x1 - R, x + a)), y0 + b] as const).filter(([a, b]) => !over(a, b)).sort((a, b) => Math.hypot(a[0] - x, a[1] - y0) - Math.hypot(b[0] - x, b[1] - y0))[0]; if (free) [X1, y] = free; }
    at.push([X1, y, R]); return { r, x: X1, y, R, no: nw ? k.rows.length - i : 0 }; });
  const ticks = k.economy ? Array.from({ length: 30 }, (_, i) => (k.economy! > 5.5 ? i + 1 : (i + 1) * 0.5 + 0.5)).filter((v) => v / k.economy! > 0.32 && v / k.economy! < 1.93 && (k.economy! > 5.5 ? (small ? v % 3 === 0 : v % 2 === 0) : Number.isInteger(v))) : [0.5, 0.75, 1, 1.25, 1.5, 1.75];
  const Q = ({ i, x, y, w, h, end }: { i: number; x: number; y: number; w: number; h: number; end: boolean }) => { const q = k.kinds[i]!, tx = end ? x + w - 16 : x + 16, a = end ? "end" : "start", low = i > 1; return <g><rect x={x + 2} y={y + 2} width={w - 4} height={h - 4} rx="13" fill={BACK[q.key]} />
    <text x={tx} y={low ? y + h - 34 : y + 34} textAnchor={a} fontFamily="'Bebas Neue'" fontSize={small ? 22 : 28} letterSpacing=".03em" fill="#fff">{q.name}</text><text x={tx} y={low ? y + h - 14 : y + 56} textAnchor={a} fontFamily="Inter" fontWeight="600" fontSize={small ? 13 : 15} fill="#dbe4f7">{small ? `${q.n} of ${k.n}` : `${q.n} of ${k.n}: ${q.what}`}</text></g>; };
  return (
    <div ref={box} data-chart><svg className="bwk" width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Every innings bowled, by wickets and runs an over">
      <Q i={0} x={x0} y={0} w={mid - x0} h={cy} end={false} /><Q i={1} x={mid} y={0} w={x1 - mid} h={cy} end /><Q i={2} x={x0} y={cy} w={mid - x0} h={bot - cy} end={false} /><Q i={3} x={mid} y={cy} w={x1 - mid} h={bot - cy} end />
      {k.need != null && Array.from({ length: up + down }, (_, i) => up - 1 - i).map((u) => u + k.need! >= 0 ? <text key={u} x={x0 - 12} y={Y(u) + 6} textAnchor="end" className="bwk-n">{u + k.need!}</text> : null)}
      {ticks.map((v) => <text key={v} x={X(k.economy ? v / k.economy : v)} y={H - 10} textAnchor="middle" className="bwk-t">{k.economy ? v : v === 1 ? "usual cost" : `${v < 1 ? "−" : "+"}${Math.round(Math.abs(v - 1) * 100)}%`}</text>)}
      {dots.map((d, i) => <MatchLink key={i} id={d.r.id} className=""><title>{`${d.r.w}/${d.r.runs} v ${d.r.opp}, ${day(d.r.date)} ${d.r.date.slice(0, 4)}: ${d.r.economy.toFixed(2)} an over`}</title><circle cx={d.x} cy={d.y} r={d.R} fill={d.no ? "#ffd76a" : "#e8edf8"} opacity={d.no ? 1 : 0.68} stroke={d.no ? "#0b1630" : "none"} strokeWidth="2.5" />
        {d.no > 0 && <text x={d.x} y={d.y + 6} textAnchor="middle" fontFamily="'Space Grotesk'" fontWeight="700" fontSize="17" fill="#0b1630">{d.no}</text>}</MatchLink>)}</svg><div className="bwk-u">{k.economy ? "runs an over" : "runs an over against the usual"}</div></div>
  );
}

// ------------------------------------------------------------------ 61H · what a spell brings
export function SpellBrings({ b }: { b: BowlReachT }) {
  const top = Math.max(20, ...b.rows.map((r) => Math.max(r.share, r.usual)));
  return (
    <div data-chart className="bwz">{b.rows.map((r) => <div key={r.at} className="bwz-c"><div className="bwz-x"><div className="bwz-b" style={{ height: `${(80 * r.share) / top}%` }}><b className="nm">{`${rnd(r.share)}%`}</b>{r.n > 0 && <i className={r.share + 0.5 < r.usual ? "dn_" : r.at > 3 ? "g_" : "up_"} />}</div><u style={{ bottom: `${(80 * r.usual) / top}%` }} /></div>
      <small className="bwz-u">{`usual ${rnd(r.usual)}%`}</small><span className="bwz-w"><Balls n={r.at} px={20} /></span><b className="bwz-k">{`${r.at} or more`}</b><small>{b.n > 10 ? `${r.last} of the last ten` : `${r.n} of ${b.n}`}</small></div>)}</div>
  );
}

// ------------------------------------------------------------------ 62D · who they get, and how
export function WhoAndHow({ w }: { w: BowlWhoseT }) {
  const most = Math.max(1, ...w.rows.flatMap((r) => r.cells));
  return (
    <div data-chart className="bww" style={{ ["--n" as string]: w.ways.length }}><span />{w.ways.map((h) => <span key={h} className="bww-h"><WayPic way={h} px={62} /><b className="pn">{wayOf(h).name}</b></span>)}<b className="pn bww-a">All</b>
      {w.rows.map((r) => <div key={r.key} className="bww-r"><span><b className="pn">{r.name}</b><small>{r.where}</small></span>{r.cells.map((v, i) => <span key={i} className={`bww-c nm${v ? "" : " none_"}`} style={{ ["--c" as string]: wayOf(w.ways[i]!).c, ["--a" as string]: v ? 0.3 + (0.7 * v) / most : 0 }}>{v || "–"}</span>)}<b className="nm bww-t">{r.n}</b></div>)}
      <div className="bww-r all_"><span><small>in all</small></span>{w.all.map((v, i) => <b key={i} className="nm bww-t">{v}</b>)}<b className="nm bww-t">{w.n}</b></div></div>
  );
}

/** The words under one of them. */
export const Tell = ({ x }: { x: { tell: string } }) => { const ink = useInks(); return x.tell ? <div className="plain" style={ink}><T>{x.tell}</T></div> : null; };
