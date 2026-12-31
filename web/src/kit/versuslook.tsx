// Team against team, the picked charts (the owner's picks of 23 December, design/chart-ideas/README.md): bat or bowl, format by format (38C),
// bat against bat and ball against ball (39D), the two honours boards (39E), the best and the worst (40D) and bat and ball added up (40E).
// Every number and every word comes from the server (server/versuslook.py); this only draws it.
import { useState, type CSSProperties } from "react";
import type { AddedT, DuelsT, TossT } from "../api";
import { dayY, fmtOf, rnd, sgn } from "../format";
import { PName } from "./base";
import { Board, Flip, useInks } from "./boards";
import { useWidth } from "./charts";
import { floor, ts } from "./look";
import { clearSpot, numWide, useFonts, wide } from "./measure";
import { Disc } from "./teamlook";
import { poss } from "../notes/common";

const th = (n: number) => rnd(n).toLocaleString("en-GB");
/** "+1,044", "−128", "0". */
const plus = (v: number) => { const n = rnd(Math.abs(v)); return n ? `${v > 0 ? "+" : "−"}${n.toLocaleString("en-GB")}` : sgn(0); };

// ------------------------------------------------------------------ 38C · bat or bowl? format by format
export function TossRows({ t }: { t: TossT }) {
  const ink = useInks(), pc = (v: number | null) => (v == null ? "–" : `${rnd(v)}%`);
  // the middle is as wide as its longest name ("Mushtaq Ali" ran under the bars), in smaller letters where the box is narrow
  const [box, w] = useWidth(), boxW = w || 700, px = w && w < 560 ? 24 : 32, name = (x: string) => (x.length > 12 ? fmtOf(x) : x);
  const mid = Math.min(Math.round(boxW * 0.42), Math.max(128, ...t.rows.map((r) => Math.ceil(wide(name(r.section).toUpperCase(), px, 400, "Bebas Neue") * 1.02) + 16)));
  const Way = ({ w, left, best }: { w: TossT["rows"][number]["first"]; left?: boolean; best: boolean }) => {
    // (in the bar's end, or after it; past the mark, or before it, when the mark would run through the number)
    const v = w.pct ?? 0, long = Math.max(80, (boxW - mid) / 2 - 12), own = (v / 100) * long, u = w.every == null ? -99 : (w.every / 100) * long, need = numWide(pc(w.pct), 24) + 2, end = own - need - 9;
    const spot = clearSpot([...(v > 68 ? [end, u - need - 8] : [own + 9, u + 9, ...(end > 6 ? [end] : [])])], need, [u], long), inside = spot + need < own; return (
    <div className={`to-w${left ? " left" : ""}${best ? " best" : ""}`}><div className="to-t"><i style={{ width: `${v}%` }} />{w.every != null && <u style={{ [left ? "right" : "left"]: `${w.every}%` }} title={`Every side there: ${pc(w.every)}`} />}
      <b className={`nm${inside ? " in" : ""}`} style={{ [left ? "right" : "left"]: spot }}>{pc(w.pct)}</b></div><small>{w.decided ? `won ${w.won} of ${w.decided}` : "none yet"}</small></div>); };
  return (
    <div ref={box} data-chart className="to" style={{ ...ink, "--mid": `${mid}px`, "--mpx": `${px}px` } as CSSProperties}><div className="to-h"><b>Batting first</b><b>Batting second</b></div>
      {t.rows.map((r) => (<div className="to-r" key={r.section}><Way w={r.first} left best={r.call === "first"} />
        <div className="to-m"><span className="pn">{name(r.section)}</span><span className={`to-c ${r.call || "same"}`}>{r.call === "first" ? "◀ bat first" : r.call === "second" ? "bowl first ▶" : r.call === "few" ? "too few games" : "no difference"}</span></div>
        <Way w={r.second} best={r.call === "second"} /></div>))}
      {t.rows.some((r) => r.facts.length > 0) && <details className="more"><summary>The totals that decided them</summary><div className="to-f">{t.rows.filter((r) => r.facts.length).map((r) => (
        <div key={r.section}><b>{r.section}</b>{r.facts.map((f) => <span key={f.label}>{f.label} <b className="nm">{f.score}</b>{f.opp && <small> v {f.opp}, {dayY(f.date!)}</small>}</span>)}</div>))}</div></details>}
    </div>
  );
}

// ------------------------------------------------------------------ 39D · bat against bat, ball against ball
type Man = NonNullable<DuelsT["bat"][number][0]>;
export function Duels({ d, a, b }: { d: DuelsT; a: string; b: string }) {
  const ink = useInks();
  useFonts();
  // the bars get the room left by the average, the widest words beside a bar and the gaps, so no words ever reach past the edge
  const words = Math.max(0, ...[...d.bat, ...d.ball].flat().map((p) => (p ? Math.max(ts(20) * (wide(p.player.toUpperCase(), 100, 400, "Bebas Neue") / 100 + p.player.length * 0.045 + 0.08), wide(p.sub, Math.max(floor(), 13.5), 500)) : 0))), kept = Math.ceil(words) + 150;
  const Side = ({ p, top, right }: { p: Man | null; top: number; right?: boolean }) => (<div className={`bvb-s${right ? " right" : ""}${p?.avg_won ? " win" : ""}`}>{p && <>
    <b className="bvb-a nm" title="average">{p.avg}</b><i style={{ width: `calc((100% - ${kept}px) * ${p.value / top} + 46px)` }}><b className="nm">{th(p.value)}</b></i><span><PName p={p.player} px={20} /><small>{p.sub}</small></span></>}</div>);
  const Part = ({ rows, score, words }: { rows: DuelsT["bat"]; score: [number, number]; words: string }) => { const top = Math.max(1, ...rows.flat().map((p) => p?.value ?? 0)); return (<>
    <div className="bvb-h"><span><Disc team={a} px={40} /><span className="pn sideA">{a}</span></span><b className={`nm${score[0] > score[1] ? " sideA" : ""}`}>{score[0]}</b><span className="pn bvb-w">{words}</span><b className={`nm${score[1] > score[0] ? " sideB" : ""}`}>{score[1]}</b><span className="end"><span className="pn sideB">{b}</span><Disc team={b} px={40} /></span></div>
    <div className="bvb-k">{d.one ? "average" : "average, against the usual"}</div>
    {rows.map(([p, q], i) => <div className="bvb-r" key={i}><Side p={p} top={top} /><Side p={q} top={top} right /></div>)}</>); };
  return (<div data-chart className="bvb" style={ink}>{d.bat.length > 0 && <Part rows={d.bat} score={d.score_bat} words="batters won" />}{d.ball.length > 0 && <Part rows={d.ball} score={d.score_ball} words="bowlers won" />}</div>);
}

// ------------------------------------------------------------------ 39E · the two honours boards
export function TwoBoards({ d, a, b }: { d: DuelsT; a: string; b: string }) {
  const long = Math.max(4, ...d.bat.flat().map((p) => th(p?.value ?? 0).length));
  const Rows = ({ rows, k }: { rows: (Man | null)[]; k: "bat" | "ball" }) => (<><div className="vb-h"><span />{d.heads[k].map((h) => <small key={h}>{h}</small>)}</div>
    {rows.map((p, i) => (p ? <div className="vb-r" key={p.player}><b className="vb-p">{i + 1}</b><PName p={p.player} px={22} /><i className={p.rate_won ? "up_" : ""}>{p.rate}</i><i className={p.avg_won ? "up_" : ""}>{p.avg}</i><Flip v={th(p.value)} px={long > 5 ? 29 : 34} /></div> : <div className="vb-r none" key={i} />))}</>);
  return (<div data-chart className="bds pair vb">{[a, b].map((t, i) => (<Board key={t} legs={false}><div className="vb-t"><Disc team={t} px={46} /><span className="pn">{t}</span></div>
    {d.bat.length > 0 && <Rows rows={d.bat.slice(0, 6).map((q) => q[i as 0 | 1])} k="bat" />}{d.ball.length > 0 && <Rows rows={d.ball.map((q) => q[i as 0 | 1])} k="ball" />}</Board>))}</div>);
}

// ------------------------------------------------------------------ 40D · the best and the worst, with bat and ball
const UP = 5, DOWN = 3;
export function BestWorst({ d, a }: { d: AddedT; a: string }) {
  const ink = useInks(), [open, setOpen] = useState<Record<string, boolean>>({});
  const reach = (k: "bat" | "ball") => { const v = d.panels.filter((p) => p.kind === k).flatMap((p) => p.rows.map((r) => r.value)); return [Math.max(1, ...v), Math.max(1, ...v.map((x) => -x))] as const; };
  const far = { bat: reach("bat"), ball: reach("ball") };
  return (<div data-chart className="bv" style={ink}>{d.panels.map((p) => { const key = p.kind + p.team, [hi, lo] = far[p.kind], zero = lo / (hi + lo), whole = open[key] || p.rows.length <= UP + DOWN + 1;
    const line = (r: AddedT["panels"][number]["rows"][number]) => { const up = r.value >= 0, w = Math.abs(r.value) / (hi + lo); return (
      <div className="bv-r" key={r.player}><PName p={r.player} px={18} /><div className="bv-x" style={{ ["--z" as string]: zero } as CSSProperties}><i className={up ? "" : "low"} style={{ left: `calc((100% - 74px) * ${up ? zero : zero - w})`, width: `max(3px, calc((100% - 74px) * ${w}))` }} /><b className={`nm${up ? "" : " low"}`} style={{ left: `calc((100% - 74px) * ${up ? zero + w : zero} + 9px)` }}>{plus(r.value)}</b></div></div>); };
    return (<div className={`bv-p${p.team === a ? "" : " other"}`} key={key}><div className="bv-h"><Disc team={p.team} px={38} title={p.team} /><span className="pn">{p.name}</span><span className={`bv-t${p.total < 0 ? " low" : ""}`} title={`All ${poss(p.team)} players together`}>{plus(p.total)} in all</span></div>
      {whole ? p.rows.map(line) : <>{p.rows.slice(0, UP).map(line)}<button className="bv-m" onClick={() => setOpen({ ...open, [key]: true })}>{p.rows.length - UP - DOWN} more between: show them</button>{p.rows.slice(-DOWN).map(line)}</>}
      {open[key] && <button className="bv-m" onClick={() => setOpen({ ...open, [key]: false })}>Show fewer</button>}{!p.rows.length && <small className="bv-0">Nobody yet.</small>}</div>); })}</div>);
}

// ------------------------------------------------------------------ 40E · bat and ball added up
const FIRST = 10, LAST = 4;
export function AddedUp({ d, a, b }: { d: AddedT; a: string; b: string }) {
  const ink = useInks(), [all, setAll] = useState(false), list = d.together, hi = Math.max(1, ...list.map((r) => r.both)), lo = Math.max(1, ...list.map((r) => -r.both)), zero = lo / (hi + lo), cut = !all && list.length > FIRST + LAST + 1;
  const line = (r: AddedT["together"][number], n: number) => { const up = r.both >= 0, w = Math.abs(r.both) / (hi + lo), side = r.team === a ? "sideA" : "sideB"; return (
    <div className="au-r" key={r.team + r.player}><b className="au-n">{n}</b><Disc team={r.team} px={38} /><PName p={r.player} px={20} /><div className="au-x"><u style={{ left: `${zero * 100}%` }} /><i className={up ? side : "low"} style={{ left: `${(up ? zero : zero - w) * 100}%`, width: `max(3px, ${w * 100}%)` }} /></div>
      <span className="nm">{r.bat == null ? "–" : plus(r.bat)}</span><span className="nm">{r.ball == null ? "–" : plus(r.ball)}</span><b className={`nm ${up ? side : "low"}`}>{plus(r.both)}</b></div>); };
  return (<div data-chart className="au" style={ink}><div className="au-h"><span className="au-l"><span><i className="sideA" />{a}</span><span><i className="sideB" />{b}</span></span><small>with the bat</small><small>with the ball</small><small>together</small></div>
    {cut ? <>{list.slice(0, FIRST).map((r, i) => line(r, i + 1))}<button className="bv-m" onClick={() => setAll(true)}>{list.length - FIRST - LAST} more in between: show them</button>{list.slice(-LAST).map((r, i) => line(r, list.length - LAST + i + 1))}</> : list.map((r, i) => line(r, i + 1))}
    {all && <button className="bv-m" onClick={() => setAll(false)}>Show fewer</button>}</div>);
}
