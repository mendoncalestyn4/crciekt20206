// The picked charts about a side (the owner's picks of 23 December, design/chart-ideas/README.md): the ladder of the X-ray (16B), home
// against away, format by format (18C), the trophy cabinet (19A), a ladder for each format's ratings (20A) and the honours board (21E).
// Every number comes from the server; this only draws it.
import type { CSSProperties } from "react";
import { Link } from "react-router";
import type { BannerTile, HonoursT, Record_, Venues, Winners, XRayT } from "../api";
import { ab, day, dayY, elo, f0, f1, f2, fmtOf, ord, plural, rnd, wdl, wonPct } from "../format";
import { Cut, Logo, MatchLink, Name, PName } from "./base";
import { Board, Flip, useInks } from "./boards";
import { useWidth } from "./charts";
import { useFonts, wide } from "./measure";
import { ROW } from "./sizes";

const th = (n: number) => rnd(n).toLocaleString("en-GB");

/** A side's badge on a white disc, as every picked chart has it: 38px or more, so the badge on it is never under 28 (tests/layout_rules.js). */
export function Disc({ team, px, ring, title, style }: { team: string; px: number; ring?: boolean; title?: string; style?: CSSProperties }) {
  return <span className={`dsc${ring ? " ring" : ""}`} title={title} style={{ width: px, height: px, ...style }}><Logo team={team} size={Math.round(px * 0.74)} on="light" fallback /></span>;
}
/** The same where there's little room (a day of the calendar, a step of a ladder): the badge on a white plate hardly bigger than it. */
export function Plate({ team }: { team: string }) {
  return <span className="plq"><Logo team={team} size={28} on="light" fallback /></span>;
}

// ------------------------------------------------------------------ 16B · the ladder
/** Every job a column and every place a step, the best on the top one: each side's badge, this side's own ticket, and a line through its
 *  places; under each job the figures and who does it. */
export function JobLadder({ x, team, door }: { x: XRayT; team: string; door: string }) {
  const [box, W0] = useWidth(), ink = useInks();
  useFonts();
  const W = Math.max(620, W0 || 1200), rows = x.rows, bats = rows.filter((r) => r.side === "bat").length, n = Math.max(...rows.map((r) => r.dots.length));
  const x0 = 44, split = bats && bats < rows.length ? 22 : 0, cw = (W - x0 - split) / rows.length, sh = 42, px = 38, at = (j: number) => x0 + cw * (j + 0.5) + (j >= bats ? split : 0);
  const own = rows.map((r) => r.dots.findIndex((d) => d.team === team));
  // every step up to 14 sides; of more, the first ten, the ones this side stands on and the last
  const steps: { i: number; y: number }[] = [], gaps: number[] = [];
  let y = 0;
  for (let i = 0; i < n; i++) {
    if (n > 14 && i >= 10 && i < n - 1 && !own.includes(i)) continue;
    if (steps.length && i > steps[steps.length - 1]!.i + 1) { gaps.push(y + 9); y += 20; }
    steps.push({ i, y }); y += sh;
  }
  const mid = (i: number) => steps.find((s) => s.i === i)!.y + sh / 2 - 2, zone = (i: number) => (i < n / 3 ? "top" : i + 1 > (n * 2) / 3 ? "low" : "mid");
  const tw = Math.min(116, cw * 0.88), groups = [[0, bats], [bats, rows.length]].filter(([a, b]) => b! > a!) as [number, number][];
  const line = groups.map(([a, b]) => Array.from({ length: b - a }, (_, k) => k + a).filter((j) => own[j]! >= 0).map((j, k, all) => {
    const X = at(j), Y = mid(own[j]!); if (!k) return `M ${X} ${Y}`; const p = all[k - 1]!, X0 = at(p), Y0 = mid(own[p]!), m = (X0 + X) / 2; return `C ${m} ${Y0} ${m} ${Y} ${X} ${Y}`; }).join(" ")).filter(Boolean);
  const per = x.several, fig = (v: number | null) => (v == null ? "–" : per ? `${rnd(v)}%` : f1(v)), rate = (r: XRayT["rows"][number], v: number | null) => (v == null ? "–" : per ? `${rnd(v)}%` : r.side === "bat" ? f0(v) : f2(v));
  const cols = { gridTemplateColumns: `${x0}px repeat(${bats}, ${cw}px)${split ? ` ${split}px` : ""}${bats < rows.length ? ` repeat(${rows.length - bats}, ${cw}px)` : ""}` };
  const jobPx = Math.max(17, Math.min(28, (cw - 6) / (Math.max(...rows.map((r) => wide(r.job.toUpperCase(), 100, 400, "Bebas Neue"))) / 100)));
  return (
    <div ref={box} data-chart style={ink} className="jl">
      <div className="jl-g" style={cols}><span />{groups.map(([a, b], i) => [i > 0 && <span key="s" />, <b key={a} style={{ gridColumn: `span ${b - a}` }}>{a < bats ? "Batting" : "Bowling"}</b>])}</div>
      <div className="jl-g" style={cols}><span />{rows.map((r, j) => [j === bats && split ? <span key="s" /> : null, <span key={r.job} className="pn jl-j" style={{ fontSize: jobPx }}>{r.job}</span>])}</div>
      <div className="jl-l" style={{ height: y - 4 }}>
        {steps.map((s) => <span key={s.i} className={`jl-p ${zone(s.i)}`} style={{ top: s.y, width: x0 - 12, height: sh - 4 }}>{s.i + 1}</span>)}
        {steps.map((s) => groups.map(([a, b]) => <i key={`${s.i}${a}`} className={`jl-b ${zone(s.i)}`} style={{ top: s.y, height: sh - 4, left: at(a) - cw / 2, width: (b - a) * cw }} />))}
        {gaps.map((g) => <span key={g} className="jl-dots" style={{ top: g - 8 }}>· · ·</span>)}
        <svg width={W} height={y} aria-hidden>{line.map((d, i) => <path key={i} d={d} />)}</svg>
        {rows.map((r, j) => r.dots.map((d, i) => (d.team === team || !steps.some((s) => s.i === i) ? null
          : <Disc key={`${r.job}${d.team}`} team={d.team} px={px} ring={i === 0} title={`${d.team}: ${ord(i + 1)} of ${r.of} at ${r.job.toLowerCase()}`} style={{ position: "absolute", left: at(j) - px / 2, top: mid(i) - px / 2 }} />)))}
        {rows.map((r, j) => (own[j]! < 0 ? null : <span key={r.job} className={`jl-t${r.weak ? " weak" : ""}`} title={`${team}: ${ord(r.place)} of ${r.of} at ${r.job.toLowerCase()}`} style={{ left: at(j) - tw / 2, top: mid(own[j]!) - sh / 2, width: tw, height: sh }}>
          {tw >= 94 && <Disc team={team} px={38} />}<b>{ord(r.place)}</b></span>))}</div>
      <div className="jl-g jl-f" style={cols}><span className="jl-k">avg</span>{rows.map((r, j) => [j === bats && split ? <span key="s" /> : null, (
        <div key={r.job}><b className={`nm${r.weak ? " weak" : ""}`}>{fig(r.average)}</b><small>{per ? "of the usual average" : `usual ${fig(r.usual_average)}`}</small><small title={r.best_team}>best {fig(r.best_average)}</small>
          {r.rate != null && <small className="jl-r"><b>{r.side === "bat" ? "SR" : "econ"} {rate(r, r.rate)}</b>{per ? "" : `, usual ${rate(r, r.usual_rate)}`}</small>}
          <span className="jl-w">{r.who.map((p) => <PName key={p.player} p={p.player} px={17} />)}</span>
          {r.weak && <Link className="lk" to={door}>Who could do it →</Link>}</div>)])}</div>
    </div>
  );
}

// ------------------------------------------------------------------ 18C · home against away, format by format
type Cell = Venues["rows"][number]["home"];
const pctOf = (r: Record_) => wonPct(r.won, r.lost, r.drawn);
const tone = (r: Record_) => (r.won > r.lost ? "up" : r.won < r.lost ? "down" : "");
export function HomeAway({ v }: { v: Venues }) {
  const ink = useInks(), rows = v.rows, most = Math.max(1, ...rows.flatMap((r) => [r.home.played, r.away.played])), blocks = rows.some((r) => r.home.matches.length || r.away.matches.length);
  const Side = ({ c, end }: { c: Cell; end?: boolean }) => (<div className={`ha-r ${tone(c)}${end ? " end" : ""}`}>{c.played ? <><b className="nm">{wdl(c.won, c.drawn, c.lost)}</b><small>{pctOf(c) == null ? "no result" : `won ${rnd(pctOf(c)!)}%`}</small></> : <small>none</small>}</div>);
  const Row = ({ c, home }: { c: Cell; home?: boolean }) => (blocks
    ? <div className={`ha-m${home ? " home" : ""}`} data-each="">{c.matches.map((m) => <MatchLink key={m.id} id={m.id} className={`ha-b ${m.outcome}`} title={`v ${m.opp}, ${dayY(m.date)}: ${m.result} (open the match)`}><Disc team={m.opp} px={39} /></MatchLink>)}</div>
    : <div className={`ha-m long${home ? " home" : ""}`}><span style={{ width: `${(c.played / most) * 100}%` }}>{([["W", c.won, "won"], ["D", c.drawn + c.other, c.other ? "drawn, tied or no result" : "drawn"], ["L", c.lost, "lost"]] as const).map(([k, n, w]) => (n ? <i key={k} className={k} style={{ flexGrow: n }} title={`${n} ${w}`}>{n >= most * 0.07 ? n : ""}</i> : null))}</span></div>);
  const h = pctOf(v.home), a = pctOf(v.away), away = rows.filter((r) => r.neutral.played);
  return (
    <div data-chart style={ink} className="ha">
      {rows.every((r) => !r.home.played && !r.away.played) ? <div className="plain">No match at home or away yet.</div> : <><div className="ha-h"><span /><b>Home</b><span /><b>Away</b><span /></div>
      {rows.map((r) => (<div className="ha-l" key={r.section}><Side c={r.home} /><Row c={r.home} home /><span className="pn ha-n">{rows.length > 1 || r.section.length < 12 ? (r.section.length > 12 ? fmtOf(r.section) : r.section) : fmtOf(r.section)}</span><Row c={r.away} /><Side c={r.away} end /></div>))}
      {rows.length > 1 && h != null && a != null && <div className="ha-o"><b className="nm">{rnd(h)}%</b><span className="ha-x home"><i style={{ width: `${h}%` }} /></span><span className="pn ha-n">Overall</span><span className="ha-x"><i style={{ width: `${a}%` }} /></span><b className="nm end">{rnd(a)}%</b></div>}</>}
      {v.neutral.played > 0 && <div className="note">On neutral grounds (World Cups, finals and the like): {wdl(v.neutral.won, v.neutral.drawn, v.neutral.lost)}{pctOf(v.neutral) == null ? "" : `, won ${rnd(pctOf(v.neutral)!)}%`}{away.length > 1 ? ` (${away.map((r) => `${fmtOf(r.section)} ${wdl(r.neutral.won, r.neutral.drawn, r.neutral.lost)}`).join(", ")})` : ""}.</div>}
    </div>
  );
}

/** Under it, host by host (by country for a national side): every result there in order. */
export function Hosts({ v, team }: { v: Venues; team: string }) {
  const top = Math.max(...v.hosts.map((h) => h.played), 1), name = (h: Venues["hosts"][number]) => (h.venue === "neutral" ? "Neutral grounds" : h.venue === "home" ? (v.nation ? `In ${team} (home)` : "At home") : `${v.nation ? "In" : "At"} ${h.host}`);
  const slot = v.hosts.map((h) => h.host).filter(Boolean);
  return <Cut rows={v.hosts} part={[9, 8]} wide={[12, 10]}>{(hosts) => <div className="ctys duo" data-chart style={{ marginTop: 14 }}>{hosts.map((h) => (
    <div className="cty" key={h.host || "neutral"}><span className="row2" style={{ gap: 10 }}><span className="slot">{h.host ? <Logo team={h.host} size={ROW} room={slot} /> : null}</span><Name p={name(h)} px={17} /></span>
      <div><div className="stack" style={{ width: `${(h.played / top) * 100}%` }}>{v.each ? h.outcomes.map((o, i) => <i key={i} className={`o${o}`} />)
        : ([["W", h.won], ["D", h.drawn + h.other], ["L", h.lost]] as const).map(([o, n]) => (n ? <i key={o} className={`o${o} many`} style={{ flexGrow: n }}>{n >= top * 0.12 ? n : ""}</i> : null))}</div></div>
      <span className="r">{wdl(h.won, h.drawn, h.lost)}<small>{h.played}</small></span></div>))}</div>}</Cut>;
}

// ------------------------------------------------------------------ 19A · the trophy cabinet
export function Cup({ opp, px }: { opp?: string; px: number }) {
  return (<span className="cup" style={{ width: px, height: px * 0.94 }}><svg viewBox="0 0 120 113" width={px} height={px * 0.94} aria-hidden>
    <path d="M22 8 H4 C4 42 14 58 36 60 M98 8 h18 C116 42 106 58 84 60" fill="none" stroke="#a87a13" strokeWidth="8" />
    <path d="M22 2 H98 V44 C98 66 84 76 67 80 V94 H86 V111 H34 V94 H53 V80 C36 76 22 66 22 44 Z" fill="#dda92e" stroke="#a87a13" strokeWidth="4" /><path d="M33 9 h7 c0 24 4 40 14 49 l-6 7 C36 54 33 34 33 9 Z" fill="#ffe08a" opacity=".85" /></svg>
    {opp && <Disc team={opp} px={38} />}</span>);
}
const CUPS = 3, SHELVES = 26;      // cups shown for one player (the rest are said), and in the cabinet before "Show all"
export function Cabinet({ w }: { w: Winners }) {
  if (!w.players.length) return <div className="plain">{w.others > 0 ? `${plural(w.others, "win")}, and the player of the match was on the other side each time, or none was named.` : "No win yet: the first one puts a cup here."}</div>;
  const shown = (p: Winners["players"][number]) => p.matches.slice(0, CUPS);
  const over = w.players.findIndex((_, i) => w.players.slice(0, i + 1).reduce((a, p) => a + shown(p).length, 0) > SHELVES), room = over < 0 ? w.players.length : Math.max(1, over);
  return (
    <div data-chart>
      <Cut rows={w.players} part={[room, room]} wide={[room, room]}>{(players) => <div className="cab"><div className="cab-in">{players.map((p) => { const cups = shown(p), more = p.matches.length - cups.length; return (
        <div className="cab-n" key={p.player} style={{ flexGrow: cups.length, flexBasis: 158 * cups.length }}><span className="cab-t"><PName p={p.player} px={cups.length > 1 ? 32 : 26} /></span><small className="cab-k">{plural(p.matches.length, "win")}</small>
          <div className="cab-c">{cups.map((m) => (
            <MatchLink key={m.id} id={m.id} className="cab-m" title={`${m.headline} (open the match)`}><Cup opp={m.opp} px={cups.length > 1 ? 92 : 86} /><b className="nm">{m.did || "–"}</b><small>{fmtOf(m.section)} v {ab(m.opp)}<br />{day(m.date)}{w.years ? ` ${m.date.slice(0, 4)}` : ""}</small></MatchLink>))}</div>
          {more > 0 && <small className="cab-k">and {plural(more, "more win")}</small>}</div>); })}</div></div>}</Cut>
      {w.others > 0 && <div className="note">{plural(w.others, "other win")}: the player of the match was on the other side, or none was named.</div>}
      <details className="more"><summary>Every win, match by match</summary>{w.players.map((p) => (
        <div className="cab-l" key={p.player}><PName p={p.player} px={20} /><span>{p.matches.map((m) => <MatchLink key={m.id} id={m.id} className="lkrow"><b>{fmtOf(m.section)} v {ab(m.opp)} · {dayY(m.date)}</b>{m.headline}</MatchLink>)}</span></div>))}</details>
    </div>
  );
}

// ------------------------------------------------------------------ 20A · a ladder for each format
const RUNGS = 12, RUNG = 46;
type Rung = { team: string; elo: number; place: number; note?: string };
/** The ladder itself: each side a rung, the space between two as big as the gap in their ratings. `room`: how much taller it is than its rungs. */
export function Rungs({ list, team, room = 96 }: { list: Rung[]; team: string; room?: number }) {
  const drop = list.map((s, i) => (i && s.place === list[i - 1]!.place + 1 ? Math.max(0, list[i - 1]!.elo - s.elo) : 0)), sum = drop.reduce((a, b) => a + b, 0) || 1;
  let y = 14; const ys = list.map((_, i) => { if (i) y += RUNG + (drop[i]! / sum) * room; return y; });
  return (<div className="rl-l" style={{ height: Math.max(...ys) + RUNG + 8 }}><i className="rl-r" /><i className="rl-r two" />{list.map((s, i) => (
    <div key={s.team} className={`rl-o${s.team === team ? " me" : ""}`} style={{ top: ys[i] }} title={s.note}><span className="rl-p">{s.place}</span><span className="rl-b"><Disc team={s.team} px={38} /><span className={`rl-n${s.team.length > 13 ? " long" : ""}`}>{s.team}</span></span><b className="nm">{elo(s.elo)}</b></div>))}</div>);
}
/** How tall a ladder of `n` rungs is. */
export const rungsHeight = (n: number, room = 96) => 14 + RUNG * n + (n > 1 ? room : 0) + 8;
export function RatingLadders({ tiles, team }: { tiles: BannerTile[]; team: string }) {
  const rows = tiles.filter((t) => t.rank != null && t.ladder?.some((s) => s.team === team));
  return (
    <div className="rls" data-chart>{rows.map((t) => {
      const all = t.ladder.map((s, i) => ({ ...s, place: i + 1 })), me = all.find((s) => s.team === team)!, list = me.place <= RUNGS ? all.slice(0, RUNGS) : [...all.slice(0, RUNGS - 2), all[me.place - 1]!, ...(all[me.place] ? [all[me.place]!] : [])];
      const up = all[me.place - 2], down = all[me.place], best = me.place <= Math.ceil(all.length / 4);
      return (<div className="rl" key={t.section}><div className="rl-h"><span className="pn">{t.section.length > 12 ? fmtOf(t.section) : t.section}</span><span className={`tag${best ? " good" : ""}`}>{ord(me.place)} of {t.teams}</span></div>
        <div className="rl-s">{up ? <span>▲ {plural(rnd(up.elo) - rnd(me.elo), "point")} to catch {up.team}</span> : <span>▲ nobody above</span>}{down ? <span>▼ {plural(rnd(me.elo) - rnd(down.elo), "point")} ahead of {down.team}</span> : <span>▼ nobody below</span>}</div>
        <Rungs list={list} team={team} /></div>); })}</div>
  );
}

// ------------------------------------------------------------------ 21E · the honours board
export function HonoursBoard({ h }: { h: HonoursT }) {
  const Rows = ({ rows, ball }: { rows: HonoursT["bat"]; ball?: boolean }) => { const word = ball ? h.haul : h.star, most = Math.max(1, ...rows.map((r) => th(ball ? r.wickets ?? 0 : r.runs ?? 0).length)); return (
    <>{rows.map((r, i) => (<div className="hob-r" key={r.player}><b className="hob-p">{i + 1}</b><span className="hob-n"><PName p={r.player} px={24} /><small>avg {r.average == null ? "–" : f1(r.average)}{ball ? (h.white ? ` · econ ${f2(r.rate)}` : "") : h.white ? ` · SR ${rnd(r.rate ?? 0)}` : ""}{r.big ? " · " : ""}{r.big ? <span style={{ whiteSpace: "nowrap" }}>{plural(r.big, word[0], word[1])}</span> : null}</small></span>
      <span className="hob-5">{r.last.map(([v, no, mark], k) => <i key={k} className={`m${mark}`} style={{ gridColumn: 6 - r.last.length + k }}>{v}{no ? "*" : ""}</i>)}</span><Flip v={th(ball ? r.wickets ?? 0 : r.runs ?? 0)} px={most > 4 ? 32 : 38} /></div>))}</>); };
  const head = (t: string, unit: string) => <div className="hob-h"><span>{t}</span><small>last five</small><small>{unit}</small></div>;
  return (
    <div data-chart className="bds pair hob">
      <Board legs={false}>{head("Runs", "runs")}{h.bat.length ? <Rows rows={h.bat} /> : <div className="bd-none">No runs yet</div>}</Board>
      <Board legs={false}>{head("Wickets", "wickets")}{h.bowl.length ? <Rows rows={h.bowl} ball /> : <div className="bd-none">No wickets yet</div>}</Board>
    </div>
  );
}
/** What the colours on it are. */
export const honoursKey = (h: HonoursT) => <div className="legend hob-key"><span><i className="m2" />{h.gold_bat}, or {h.gold_bowl}</span><span><i className="m1" />{h.blue_bat}, or three wickets</span><span>last five: the latest on the right</span></div>;
