// The picked charts of Leaders and Records (the owner's picks of 23 December, design/chart-ideas/README.md): how many and how good (46D), four boxes
// (46E), the figure from every innings (46F), who held the throne (47A) and what it would take (48B). Every number comes from the server.
import type { CSSProperties } from "react";
import type { EachT, FourT, LookRow, TakesT, ThroneT, TwoListsT } from "../api";
import { dayY, f0, f1, plural } from "../format";
import { MatchLink, PName } from "./base";
import { useInks } from "./boards";
import { useWidth } from "./charts";
import { fl } from "./look";
import { numWide, useFonts, wide } from "./measure";
import { Sym } from "./sym";
import { Disc } from "./teamlook";

const side = (r: { mine: boolean; find?: boolean }) => `${r.mine ? " own_" : ""}${r.find ? " find_" : ""}`;

// ------------------------------------------------------------------ 46D · how many, and how good
const STEP = 50, TALL = 42;
/** Two lists of ten: the most on the left, the best on the right, and a line to anybody who's on both. */
export function TwoLists({ d }: { d: TwoListsT }) {
  const ink = useInks(), both = new Set(d.both), n = Math.max(d.left.rows.length, d.right.rows.length), at = (rows: LookRow[], p: string) => rows.findIndex((r) => r.player === p) * STEP + TALL / 2;
  const List = ({ x, right }: { x: TwoListsT["left"]; right?: boolean }) => (
    <div className={`tl2l${right ? " good2" : ""}`}><b className="pn">{x.name}</b>{x.rows.map((r, i) => (
      <div key={r.player} className={`tl2r${both.has(r.player) ? " both_" : ""}${side(r)}`} style={{ height: TALL }}><i>{i + 1}</i><Disc team={r.team} px={38} title={r.team} /><PName p={r.player} px={17} />
        <small>{right || d.innings ? plural(r.innings, "innings") : ""}</small><b className="nm">{right ? r.good : r.many}</b></div>))}</div>);
  return (
    <div data-chart className="tl2x" style={ink}><List x={d.left} />
      <svg className="tl2m" viewBox={`0 0 100 ${n * STEP}`} preserveAspectRatio="none" style={{ height: n * STEP }} aria-hidden>{d.both.map((p) => { const a = at(d.left.rows, p), b = at(d.right.rows, p); return <path key={p} d={`M 0 ${a} C 50 ${a} 50 ${b} 100 ${b}`} />; })}</svg>
      <List x={d.right} right /></div>
  );
}

// ------------------------------------------------------------------ 46E · four boxes
/** Played a lot or not yet, better than average or not: how many are in each box, and four names from it. */
export function FourBoxes({ d }: { d: FourT }) {
  const ink = useInks();
  return (
    <div data-chart className="fbx" style={ink}>{d.boxes.map((b) => (
      <div key={b.key} className={`fbx-b b-${b.key}`}><div className="fbx-h"><span><b className="pn">{b.name}</b><small>{b.said}</small></span><span><b className="nm">{b.count.toLocaleString("en-GB")}</b><small>{d.noun}</small></span></div>
        <div className="fbx-n">{b.rows.map((r) => <span key={r.player} className={side(r).trim() || undefined}><Disc team={r.team} px={38} title={r.team} /><span><PName p={r.player} px={15} /><small>{r.line}</small></span></span>)}
          {b.rows.length === 0 && <small className="fbx-0">nobody yet</small>}</div></div>))}</div>
  );
}

// ------------------------------------------------------------------ 46F · the figure from every innings
/** The best who have played a lot, each a bar to the figure from every innings, the average as a dashed line. Figures round nought (runs added, % better
 *  than the usual) go right of the line when better and left when worse. */
export function EachBars({ d }: { d: EachT }) {
  const [box, W0] = useWidth(), ink = useInks(), said = Math.max(60, ...d.rows.map((r) => wide(r.said ?? "", fl(15), 500))) + 16, W = Math.max(200, (W0 || 800) - said);
  const v = d.rows.map((r) => r.value ?? 0), lo = Math.min(0, ...v), hi = Math.max(0, ...v, d.average ?? 0), X = (x: number) => ((x - lo) / (hi - lo || 1)) * W, mid = d.average != null ? X(d.average) : null, zero = X(0), word = wide(d.average_text, fl(15), 600);
  return (
    <div data-chart className="eab" style={ink}><div className="eab-r eab-h"><i /><span /><span /><div ref={box}>{mid != null && <b style={{ left: Math.max(0, Math.min(mid - word / 2, W + said - word)) }}>{d.average_text}</b>}</div></div>
      {d.rows.map((r, i) => { const val = r.value ?? 0, a = Math.min(zero, X(val)), w = Math.max(3, Math.abs(X(val) - zero)), px = 19, fits = numWide(r.good, px) + 18 < w, left = val < 0, end = Math.max(zero, a + w), tail = (fits ? 0 : numWide(r.good, px) + 8) + wide(r.said ?? "", fl(15), 500), from = mid != null && mid > end && mid < end + 16 + tail ? mid : end; return (
        <div key={r.player} className={`eab-r${side(r)}`}><i>{i + 1}</i><Disc team={r.team} px={38} title={r.team} /><PName p={r.player} px={17} />
          <div className="eab-t"><span className={`eab-b${left ? " less_" : ""}`} style={{ left: a, width: w }}>{fits && <b className="nm" style={{ fontSize: px }}>{r.good}</b>}</span>{mid != null && <i className="eab-m" style={{ left: mid }} />}
            <small style={{ left: from + 12 }}>{!fits && <b className="nm" style={{ fontSize: px }}>{r.good}</b>}{r.said}</small></div></div>); })}</div>
  );
}

// ------------------------------------------------------------------ 47A · who held the throne
const DAY = 86_400_000, MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], BAND = 92, PIN = 52, STACK = 3;
type Pin = { n: string; key: number; id: string | null; title: string; x0: number; x1: number; big: string; more: string; now: boolean };
const Crown = ({ w, style }: { w: number; style?: CSSProperties }) => <Sym s="crown" px={w} className="thr-c" style={style} title="Stands now" />;
/** Time as a band, each colour a reign: who held the record, with what, and for how long. A reign too short for its words gets a pin above it, with its number
 *  in the table underneath (a crowd of them share one); the crown is on the one that stands. */
export function Throne({ t }: { t: ThroneT }) {
  const [box, W0] = useWidth(), ink = useInks();
  useFonts();
  const W = Math.max(520, W0 || 1200), from = Date.parse(t.start), to = Math.max(Date.parse(t.end), from + 30 * DAY), X = (d: string | number) => ((typeof d === "number" ? d : Date.parse(d)) - from) / (to - from) * W, last = t.reigns.length - 1;
  const bars = t.reigns.map((r, i) => { const x = X(r.start), w = Math.max(3, X(r.until ?? t.end) - x), who = `${r.holder}, ${r.long}`, num = numWide(r.value, 30), need = Math.max(num, wide(who, fl(15), 600)), shortly = Math.max(num, wide(r.long, fl(15), 600));
    return { ...r, i, x, w, who, say: w > need + 96 ? 3 : w > shortly + 88 ? 2 : w > shortly + 28 ? 1 : 0, tone: r.mine ? "own_" : i % 2 ? "b_" : "a_",
      tip: `${r.value}${r.more ? ` ${r.more}` : ""}: ${r.holder}${r.player ? ` (${r.team})` : ""}, set on ${dayY(r.start)}, ${r.until ? `beaten after ${r.long}` : `${r.long} so far`}` }; });
  const roomOf = (p: Pin) => 26 + Math.max(16, wide(p.n, fl(15), 700)) + Math.max(numWide(p.big, 21), wide(p.more, fl(14), 600)) + (p.now ? 46 : 0) + 12, at = (p: Pin) => Math.max(0, Math.min((p.x0 + p.x1) / 2 - 15, W - roomOf(p)));
  // the pins stand over their reigns; from the right, each goes above the ones its words would cover, so no line down ever crosses any words
  const stack = (list: Pin[]) => { const rows: number[] = []; for (let i = list.length - 1; i >= 0; i--) rows[i] = Math.max(0, ...list.slice(i + 1).map((q, k) => (at(q) < at(list[i]!) + roomOf(list[i]!) ? rows[i + 1 + k]! + 1 : 0))); return rows; };
  let pins: Pin[] = bars.filter((b) => !b.say).map((b) => ({ n: String(b.n), key: b.n, id: b.id, title: b.tip, x0: b.x, x1: b.x + b.w, big: b.value, more: b.i === last ? `${b.holder}, ${b.long} so far` : `${b.holder}, ${b.long}`, now: b.i === last }));
  // a crowd higher than three shares one pin: "1–6"
  for (let rows = stack(pins); Math.max(0, ...rows) >= STACK; rows = stack(pins)) {
    const top = rows.indexOf(Math.max(...rows)); let end = top; while (end + 1 < pins.length && at(pins[end + 1]!) < at(pins[end]!) + roomOf(pins[end]!)) end++;
    const crowd = pins.slice(top, end + 1), a = bars.find((b) => b.n === crowd[0]!.key)!, z = bars.find((b) => b.n === Number(crowd[crowd.length - 1]!.n.split("–").pop()))!, most = bars.filter((b) => b.n >= a.n && b.n <= z.n).reduce((p, q) => (q.days > p.days ? q : p));
    pins = [...pins.slice(0, top), { n: `${a.n}–${z.n}`, key: a.n, id: null, title: bars.filter((b) => b.n >= a.n && b.n <= z.n).map((b) => `${b.n}. ${b.tip}`).join("\n"), x0: a.x, x1: z.x + z.w, big: `${a.value} to ${z.value}`, more: `${z.n - a.n + 1} reigns, none over ${most.long}`, now: z.i === last }, ...pins.slice(end + 1)];
  }
  const row = stack(pins), rows = pins.length ? Math.max(...row) + 1 : 0, now = bars[last]!, over = Math.max(0, ...pins.map((p, i) => (row[i] ? 0 : at(p) + roomOf(p))));
  const cx = Math.min(W - 30, Math.max(now.x + now.w / 2, Math.min(over + 34, now.x + now.w - 30)));
  // (no room beside the words for the crown, on a last reign that is short: the words go one row up, 31 December)
  const up = now.say > 0 && over > cx - 29 ? 1 : 0, H = Math.max(now.say ? 50 : 12, (rows + up) * PIN + 12);
  // the scale: years, or months when the whole of it is shorter than two years
  const months = to - from < 730 * DAY, ticks: [number, string][] = [], a = new Date(from), z = new Date(to);
  if (months) for (let y = a.getUTCFullYear(), m = a.getUTCMonth() + 1; Date.UTC(y, m, 1) <= +z; m++) ticks.push([Date.UTC(y, m, 1), MONTH[m % 12]!]);
  else for (let y = a.getUTCFullYear() + 1; y <= z.getUTCFullYear(); y++) ticks.push([Date.UTC(y, 0, 1), String(y)]);
  const each = Math.ceil((ticks.length * 46) / W);
  return (
    <div ref={box}><div data-chart className="thr" style={{ ...ink, height: H + BAND + 40, width: W }}>
      {pins.map((p, i) => { const y = (rows - 1 - row[i]!) * PIN, inner = <><b className="thr-n">{p.n}</b><span><b className="nm">{p.big}</b><small>{p.more}</small></span>{p.now && <Crown w={38} />}</>; return (
        <span key={p.key}>{p.id ? <i className="thr-l" style={{ left: (p.x0 + p.x1) / 2, top: y + 34, height: H - y - 34 }} /> : <><i className="thr-l" style={{ left: at(p) + 15, top: y + 34, height: H - y - 43 }} /><i className="thr-k" style={{ left: p.x0, width: p.x1 - p.x0, top: H - 9 }} /></>}
          {p.id ? <MatchLink id={p.id} className="thr-p" title={p.title} style={{ left: at(p), top: y }}>{inner}</MatchLink> : <span className="thr-p" title={p.title} style={{ left: at(p), top: y }}>{inner}</span>}</span>); })}
      {now.say > 0 && <Crown w={50} style={{ position: "absolute", left: cx - 25, top: H - 48 }} />}
      {bars.map((b) => (
        <MatchLink key={b.n} id={b.id} className={`thr-b ${b.tone}`} title={b.tip} style={{ left: b.x, top: H, width: Math.max(2, b.w - (b.w > 8 ? 3 : 1)), height: BAND, ...(b.say ? {} : { padding: 0 }) }}>
          {b.say > 1 && <Disc team={b.team} px={b.say === 3 ? 56 : 48} />}{b.say > 0 && <span><b className="nm">{b.value}</b><small>{b.say === 3 ? b.who : b.long}</small></span>}</MatchLink>))}
      {ticks.filter((_, i) => i % each === 0).map(([d, s]) => <span key={d} className="thr-t" style={{ left: X(d), top: H + BAND + 5 }}>{s}</span>)}</div></div>
  );
}

// ------------------------------------------------------------------ 48B · what it would take
/** For each player: what they usually do in a match (the bar) inside what they'd need in every one still to come (the outline), and the chance of it in words. */
export function WhatItTakes({ p }: { p: TakesT }) {
  const ink = useInks(), dec = p.dec ?? 0, say = (v: number) => (dec ? f1(v) : f0(v)), top = Math.max(1, ...p.rows.map((r) => Math.max(r.usual, r.need))) * 1.02, runs = p.what === "runs";
  return (
    <div data-chart className="tak" style={ink}><div className="tak-r tak-h"><span /><span /><span><b className="u_">usually {runs ? "makes" : "takes"}</b><b className="n_">needs in every match left</b></span><span>the chance</span></div>
      {p.rows.map((r) => (<div key={r.player} className="tak-r" title={`${r.player}: ${f0(r.now)} so far in ${plural(r.matches, "match")}, ${r.left} left; on course for ${f0(r.projected)}. The record is ${f0(p.record)}.`}><Disc team={r.team} px={38} title={r.team} />
        <span className="tak-w"><PName p={r.player} px={16} /><small>{f0(r.now)} now, {r.left} left</small></span>
        <span className="tak-b"><i style={{ width: `${(100 * Math.max(r.need, 0)) / top}%` }} /><u style={{ width: `${(100 * r.usual) / top}%` }}><b className="nm">{say(r.usual)}</b></u><b className="nm" style={{ left: `max(${(100 * Math.max(r.need, r.usual)) / top}%, 44px)` }}>{r.need > 0 ? say(r.need) : "done"}</b></span>
        <em className={`t-${r.tone}`}>{r.word}<small>{r.says}</small></em></div>))}</div>
  );
}
export const recordLine = (p: TakesT) => <div className="tak-t"><b className="pn">{p.what === "runs" ? "Runs" : "Wickets"}</b><span>the record: <b className="nm">{f0(p.record)}</b> {p.what}, {p.holder}</span></div>;

