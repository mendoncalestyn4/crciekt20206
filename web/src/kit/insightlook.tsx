// The picked charts of Insights, Analytics and Stories (the owner's picks of 23 December, design/chart-ideas/README.md): three totals to aim for (49F),
// home against away (50D, 50E, 50F), the trends (51A, 51C), the wearing pitch (52A), what can be chased (52C), what wins in every format (53D),
// above par (53F), three questions (53G), the four kinds of batter and bowler (54A, 54C) and the one each side leans on (55D, 55F). Every number and
// every word comes from the server (server/insightlook.py); this only draws it.
import { useMemo, type CSSProperties, type ReactNode } from "react";
import type { AnswersT, ChasedT, FamiliesT, GoalsT, HomeBoardsT, HomeSidesT, LeansT, OwnHomeT, ParT, ThenT, WallT, WDL, WDLT, WearT, WinsT } from "../api";
import { cap, f0, f1, fmtOf, fx, onUsual, ord, plural, rnd, wdl } from "../format";
import { Cut, PName } from "./base";
import { Board, Flip, useInks } from "./boards";
import { useWidth } from "./charts";
import { fl, floor } from "./look";
import { useFonts, wide } from "./measure";
import { Disc } from "./teamlook";

const short = (s: string) => (s.length > 12 ? fmtOf(s) : s);
const rec = (r: WDL) => wdl(r[0], r[1], r[2]);
/** A record with its ties said apart: they're in no percentage. */
const recT = (r: WDLT) => rec([r[0], r[1], r[2]]) + (r[3] ? ` (${r[3]} tied)` : "");

// ------------------------------------------------------------------ 49F · three totals to aim for
export function ThreeTotals({ g }: { g: GoalsT }) {
  const ink = useInks(), one = g.boards[0]!.rows.length === 1;
  return (
    <div data-chart className="bds three gl3" style={ink}>{g.boards.map((b) => (
      <Board key={b.key} title={b.name}>{one ? <Flip v={b.rows[0]!.text} px={66} /> : <div className="gl3-r">{b.rows.map((r) => <span key={r.section} className={`kf-${r.kind}`}><b className="pn">{short(r.section)}</b><Flip v={r.text} px={b.rows.length > 4 ? 25 : 34} /></span>)}</div>}
        <span className={`gl3-p k-${b.key}`}>{b.says}</span>
        {b.others.length > 0 && <><hr /><div className="gl3-o">{b.others.map((o) => <span key={o.section}>{o.section} <b className="nm">{o.text}</b></span>)}</div></>}</Board>))}</div>
  );
}

// ------------------------------------------------------------------ 50D · home against away, on the scoreboard
export function HomeBoards({ h }: { h: HomeBoardsT }) {
  const ink = useInks();
  return (
    <div data-chart style={ink}><div className={`bds hmb ${h.boards.length === 1 ? "one" : h.boards.length === 2 ? "pair" : "three"}`}>{h.boards.map((b) => { const px = Math.max(b.home, b.away) > 999 ? 32 : 42; return (
      <Board key={b.name} legs={false} title={short(b.name)}><div className="hmb-s"><span><small className="h_">Home</small><Flip v={b.home} px={px} /></span><i>–</i><span><small className="a_">Away</small><Flip v={b.away} px={px} /></span></div>
        <span className={`hmb-p t-${b.tone || "none"}`}>{b.says}</span><hr /><dl><dt>runs a wicket</dt><dd>{b.rpw}</dd><dt>{b.drawn ? "drawn or tied" : "tied"}</dt><dd>{b.level}</dd></dl></Board>); })}</div>
      {h.lines.length > 0 && <div className="hmb-l">{h.lines.map((x) => <div key={x.name}><span className="pn">{x.name}</span><b className="nm">{x.home.toLocaleString("en-GB")}–{x.away.toLocaleString("en-GB")}</b><span className={`hmb-p t-${x.tone || "none"}`}>{x.says}</span></div>)}</div>}</div>
  );
}

// ------------------------------------------------------------------ 50E · who's hard to beat at home?
export function HomeSides({ d }: { d: HomeSidesT }) {
  const ink = useInks(), most = Math.max(1, ...d.rows.map((r) => Math.max(r.home, r.away))), own = d.rows.findIndex((r) => r.mine);
  const Row = ({ r }: { r: HomeSidesT["rows"][number] }) => (
    <div className={`hms-r${r.mine ? " own_" : ""}`}><Disc team={r.team} px={38} /><span className="pn">{r.team}</span><span className="hms-t"><Bar v={r.home} c="h_" /><Bar v={r.away} c="a_" /></span>
      <small>{rec(r.hr)} at home<br />{rec(r.ar)} away</small><em className={`t-${r.tone || "none"}${r.sure ? "" : " pale"}`}>{r.says}</em></div>);
  const Bar = ({ v, c }: { v: number; c: string }) => <span className={`hms-b ${c}`}><i style={{ width: `${(v / most) * 86}%` }} /><b className="nm">{rnd(v)}%</b></span>;
  return (
    <div data-chart className="hms" style={ink}><div className="hms-k"><span><i className="h_" />at home</span><span><i className="a_" />away</span></div>
      <Cut rows={d.rows} wide={[14, 12]} part={[14, 12]}>{(rows) => <>{rows.map((r) => <Row key={r.team} r={r} />)}{own >= rows.length && <><div className="hms-g">{ord(own + 1)} of {d.rows.length}</div><Row r={d.rows[own]!} /></>}</>}</Cut></div>
  );
}

// ------------------------------------------------------------------ 50F · your side, home and away
export function OwnHome({ o }: { o: OwnHomeT }) {
  const ink = useInks(), most = Math.max(1, ...o.rows.flatMap((r) => [r.h, r.a]).map((v) => v[0] + v[1] + v[2] + v[3]));
  const Side = ({ v, left }: { v: WDLT; left?: boolean }) => { const n = v[0] + v[1] + v[2] + v[3], tone = v[0] > v[2] ? "good_" : v[2] > v[0] ? "bad_" : "";
    return <span className={`hmo-s${left ? " l_" : ""}`}><span style={{ width: `${(n / most) * 100}%` }}>{([["w", v[0]], ["l", v[2]], ["d", v[1] + v[3]]] as const).map(([k, x]) => (x ? <i key={k} className={k} style={{ flexGrow: x }} /> : null))}</span><b className={`nm ${tone}`}>{n ? recT(v) : "–"}</b></span>; };
  useFonts();
  if (!o.home || !o.away) return <div className="plain">{o.none}</div>;
  // (as much room beside the bars as the longest of the figures needs: "28–12 (1 tied)" was squeezed small, 31 December)
  const room = Math.ceil(Math.max(...o.rows.flatMap((r) => [r.h, r.a]).map((v) => wide(recT(v), 18, 700, "Space Grotesk")))) + 12;
  return (
    <div data-chart className="hmo" style={{ ...ink, "--room": `${Math.max(66, room)}px` } as CSSProperties}><div className="hmo-h"><span><b className="nm">{recT(o.home)}</b><small>{o.home_pct} won</small></span><span><b className="pn h_">At home</b><Disc team={o.team} px={42} /><b className="pn a_">Away</b></span><span><small>{o.away_pct} won</small><b className="nm">{recT(o.away)}</b></span></div>
      <Cut rows={o.rows} wide={[16, 13]} part={[16, 13]}>{(rows) => <>{rows.map((r) => <div key={r.opp} className="hmo-r"><Side v={r.h} left /><span className="hmo-n"><Disc team={r.opp} px={38} /><span className={`pn${r.opp.length > 14 ? " long" : ""}`}>{r.opp}</span></span><Side v={r.a} /></div>)}</>}</Cut></div>
  );
}

// ------------------------------------------------------------------ 51A · six trends on one wall
function Spark({ c }: { c: WallT["cards"][number] }) {
  const [box, W0] = useWidth(), W = Math.max(160, W0 || 300), H = 96, v = c.points.map((p) => p.v), lo = Math.min(c.low, ...v), hi = Math.max(c.high, ...v), last = c.points[c.points.length - 1]!, room = wide(last.text, 27, 700, "Space Grotesk") + 26;
  const X = (i: number) => 8 + (i / Math.max(1, v.length - 1)) * (W - room - 8), Y = (x: number) => 8 + (1 - (x - lo) / (hi - lo || 1)) * (H - 16);
  return (
    <div ref={box}><svg className="twl-s" width={W} height={H} role="img" aria-label={`${c.label}, season by season: ${c.points.map((p) => `${p.season} ${p.text}`).join(", ")}`}>
      <rect x={0} width={W - room + 8} y={Y(c.high)} height={Math.max(2, Y(c.low) - Y(c.high))} rx={5} /><path d={v.map((x, i) => `${i ? "L" : "M"} ${X(i)} ${Y(x)}`).join(" ")} />
      {c.points.map((p, i) => <g key={p.season}><title>{`${p.season}: ${p.text} (${plural(p.matches, "match")})`}</title><circle className="hit" cx={X(i)} cy={Y(p.v)} r={12} />{i === v.length - 1 && <circle className="now" cx={X(i)} cy={Y(p.v)} r={6.5} />}</g>)}
      <text x={W - room + 14} y={Math.min(H - 8, Math.max(27, Y(last.v) + 9))}>{last.text}</text></svg></div>
  );
}
export function TrendWall({ w }: { w: WallT }) {
  const ink = useInks();
  return (
    <div data-chart className="twl" style={ink}>{w.cards.map((c) => (
      <div key={c.id}><div className="twl-h"><b className="pn">{c.label}</b><em className={c.way ? "on_" : ""}>{c.way > 0 ? "▲ " : c.way < 0 ? "▼ " : ""}{c.says}</em></div><Spark c={c} />
        <div className="twl-f"><small>{c.points[0]!.season}: {c.points[0]!.text}</small><small>{c.points[c.points.length - 1]!.season}</small></div></div>))}</div>
  );
}

// ------------------------------------------------------------------ 51C · then and now
export function ThenNow({ t }: { t: ThenT }) {
  const ink = useInks();
  return (
    <div data-chart className="tnw" style={ink}>{t.cards.map((c) => (
      <div key={c.id}><b className="tnw-t">{c.label}</b><span className="tnw-v"><b className="nm">{c.a}</b><i>→</i><b className="nm now_">{c.b}</b></span><span className="tnw-d"><small>{c.was}</small><small>{c.now}</small></span>
        <b className={`nm tnw-c${c.way ? " on_" : ""}`}>{c.change}</b><small>{c.says}</small></div>))}</div>
  );
}

// ------------------------------------------------------------------ 52A · watch the pitch wear
const rand = (n: number) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
/** One crack: a crooked line near one of the ends, where bowlers land and batters stand; the same every time it's drawn. */
function crack(k: number, w: number, h: number): string {
  const end = rand(k * 7 + 1) < 0.5, x0 = w * (0.12 + 0.76 * rand(k * 7 + 2)), y0 = end ? h * (0.16 + 0.24 * rand(k * 7 + 3)) : h * (0.6 + 0.24 * rand(k * 7 + 3));
  let d = `M ${x0.toFixed(1)} ${y0.toFixed(1)}`, x = x0, y = y0;
  for (let i = 0; i < 4; i++) { x = Math.min(w - 3, Math.max(3, x + (rand(k * 13 + i) - 0.5) * w * 0.26)); y = Math.min(h - 4, Math.max(4, y + (rand(k * 17 + i) - 0.35) * h * 0.085)); d += ` L ${x.toFixed(1)} ${y.toFixed(1)}`; }
  return d;
}
export function PitchWear({ w }: { w: WearT }) {
  const ink = useInks(), worst = Math.min(...w.rows.map((r) => r.change)), W = 128, H = 236;
  return (
    <div data-chart className="ptw" style={ink}>{w.rows.map((r) => { const hard = Math.max(0, -r.change), n = 2 + Math.round(hard * 2.2), dark = Math.min(1, hard / 14); return (
      <div key={r.no} title={`${ord(r.no)} innings: average total ${r.total}, all out ${r.out}% of the time`}><div className="ptw-g"><svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${ord(r.no)} innings: ${r.value} a wicket`}>
        <rect width={W} height={H} rx={4} style={{ fill: `color-mix(in srgb, #b98a4d ${rnd(dark * 100)}%, #ead3a2)` }} />
        {[26, H - 26].map((y) => <g key={y}><line x1={10} x2={W - 10} y1={y} y2={y} className="cr" />{[-9, 0, 9].map((dx) => <line key={dx} x1={W / 2 + dx} x2={W / 2 + dx} y1={y < H / 2 ? 9 : H - 21} y2={y < H / 2 ? 21 : H - 9} className="st" />)}</g>)}
        {Array.from({ length: n }, (_, k) => <path key={k} d={crack(k + r.no * 40, W, H)} />)}</svg><b className={`nm${r.change === worst && r.change < 0 ? " bad_" : ""}`}>{r.value}</b></div>
        <b className="pn">{ord(r.no)} innings</b><em className={r.change < 0 ? "bad_" : r.change > 0 ? "good_" : ""}>{r.no === w.rows[0]!.no ? (w.several ? "of the usual a wicket" : "runs a wicket") : r.change ? `${onUsual(r.change)}${r.change >= 149.5 ? "" : " on"} the first` : "level with the first"}</em><small>{plural(r.n, "innings")}</small></div>); })}</div>
  );
}

// ------------------------------------------------------------------ 52C · what can be chased?
export function Chased({ c }: { c: ChasedT }) {
  const ink = useInks();
  return (
    <div data-chart className="chd" style={ink}>{c.rows.map((r) => { const tone = r.pct >= 60 ? "good_" : r.pct >= 40 ? "mid_" : "bad_"; return (
      <div key={r.band} title={`${r.band}: ${r.won} got there, ${r.other ? `${r.other} drawn, ` : ""}${r.lost} fell short`}><b className={`nm ${tone}`}>{rnd(r.pct)}%</b><span>{r.lost > 0 && <i className="l" style={{ flexGrow: r.lost }} />}{r.other > 0 && <i className="d" style={{ flexGrow: r.other }} />}{r.won > 0 && <i className="w" style={{ flexGrow: r.won }} />}</span>
        <b className="pn">{r.band}</b><small>{r.won} of {r.played}{r.played < 5 ? ", few" : " won"}</small></div>); })}</div>
  );
}

// ------------------------------------------------------------------ 53D · what wins, in every format
const shade = (v: number) => (v >= 88 ? "g4" : v >= 80 ? "g3" : v >= 70 ? "g2" : v >= 60 ? "g1" : v > 45 ? "g0" : "g-");
export function WinsGrid({ w }: { w: WinsT }) {
  const ink = useInks(), one = w.cols.length === 1;
  if (one) { const c = w.cols[0]!; return (
    <div data-chart className="wg1" style={ink}>{w.names.filter((n) => c.cells[n] != null).map((n) => { const v = c.cells[n]!; return <div key={n}><span className="pn">{n}</span><span className="wg1-b"><i className={shade(v)} style={{ width: `${v}%` }}>{v >= 57 && <b className="nm">{rnd(v)}</b>}</i><u style={{ left: "50%" }} />{v < 57 && <b className="nm out_" style={{ left: `${Math.max(v, 50)}%` }}>{rnd(v)}</b>}</span></div>; })}<div className="wg1-k"><span /><span><small style={{ left: "50%" }}>a coin toss</small></span></div></div>); }
  return (
    <div className="scrollx"><div data-chart className="wgr" style={{ ...ink, gridTemplateColumns: `minmax(170px, 1.1fr) repeat(${w.cols.length}, minmax(104px, 1fr))` }}><span />{w.cols.map((c) => <b key={c.name} className={`pn wgr-h ${c.section ? `kf-${c.kind}` : "all_"}`} title={c.name}>{c.section ? short(c.name) : c.name}</b>)}
      {w.names.map((n) => [<b key={n} className="pn wgr-n">{n}</b>, ...w.cols.map((c) => { const v = c.cells[n]; return <span key={n + c.name} className={`wgr-c ${v == null ? "no_" : shade(v)}`}>{v == null ? "not on the cards" : <><b className="nm">{rnd(v)}</b>{c.best === n && <i title={`What decides most${c.section ? ` in ${c.name}` : ""}`}>★</i>}</>}</span>; })])}</div></div>
  );
}

// ------------------------------------------------------------------ 53F · above par: the honours boards
export function ParBoards({ p }: { p: ParT }) {
  const Rows = ({ rows, from = 0 }: { rows: ParT["boards"][number]["rows"]; from?: number }) => <>{rows.map((r, i) => (
    <div key={r.player} className={`apb-r${r.twice ? " twice" : ""}`}><b className="hob-p">{from + i + 1}</b><Disc team={r.team} px={38} title={r.team} /><span className="hob-n"><PName p={r.player} px={18} /><small><i>{r.pct > 0 ? `${r.pct}% more` : `${-r.pct}% fewer`}</i> <i>{plural(r.runs, "run")}</i></small></span><Flip v={f0(r.above)} px={r.above > 9999 ? 24 : 29} /></div>))}</>;
  const head = (b: ParT["boards"][number], s: string) => <div className={`apb-h kf-${b.kind}`}><b className="pn">{short(b.section)}</b><small>{s}</small></div>;
  if (p.boards.length === 1) { const b = p.boards[0]!, half = Math.ceil(b.rows.length / 2); return (
    <div data-chart className="bds pair apb"><Board legs={false}>{head(b, "runs above par")}<Rows rows={b.rows.slice(0, half)} /></Board>{b.rows.length > half && <Board legs={false}>{head(b, "runs above par")}<Rows rows={b.rows.slice(half)} from={half} /></Board>}</div>); }
  return <Cut rows={p.boards} wide={[6, 6]} part={[6, 6]}>{(boards) => <div data-chart className={`bds apb ${boards.length === 2 ? "pair" : "three"}`}>{boards.map((b) => <Board key={b.section} legs={false}>{head(b, "runs above par")}<Rows rows={b.rows} /></Board>)}</div>}</Cut>;
}

// ------------------------------------------------------------------ 53G · three questions, three answers
export function ThreeAnswers({ a }: { a: AnswersT }) {
  const ink = useInks(), Card = ({ c, title, children }: { c: string; title: string; children: ReactNode }) => <div className={`q3-c ${c}`}><b className="pn q3-h">{title}</b><div>{children}</div></div>;
  return (
    <div data-chart className="q3" style={ink}>
      <Card c="w_" title="What wins?">{a.wins.map((x, i) => <div key={x.name} className="q3-w"><b className="pn">{x.name}</b><small>{i ? "" : "in 100"}</small><span><i style={{ width: `${x.value}%` }} /></span><b className="nm">{rnd(x.value)}</b></div>)}</Card>
      <Card c="l_" title="Who's been lucky?">{a.luck.length ? a.luck.map((x, i) => <div key={x.team} className={`q3-r${i && x.luck < 0 && a.luck[i - 1]!.luck >= 0 ? " cut_" : ""}`}><Disc team={x.team} px={40} /><span><b className="pn">{x.team}</b><small>won {x.won}, deserved {f1(x.due)}</small></span><b className={`nm ${x.luck > 0 ? "good_" : "bad_"}`}>{x.luck > 0 ? "+" : "−"}{f1(Math.abs(x.luck))}</b></div>) : <div className="plain">Nobody: every side has won about what its runs deserved.</div>}</Card>
      <Card c="p_" title="Who beats par?">{a.par.map((x) => <div key={x.player} className="q3-r"><Disc team={x.team} px={40} title={x.team} /><span><PName p={x.player} px={17} /><small>{plural(x.runs, "run")}, par {f0(x.due)}</small></span><span className="q3-v"><b className="nm blue_">{rnd(x.above) === 0 ? "0" : `${x.above < 0 ? "−" : "+"}${f0(Math.abs(x.above))}`}</b>{a.several ? <small>average innings</small> : null}</span></div>)}</Card></div>
  );
}

// ------------------------------------------------------------------ 54A, 54C · four kinds of batter, four kinds of bowler
type Spot = { x: number; y: number; w: number; h: number };
const over = (a: Spot, b: Spot) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
/** The style map with its four families named, counted and in their own colours; the best is always at the top right. A few players are named. */
export function Families({ q }: { q: FamiliesT }) {
  const [box, W0] = useWidth(), ink = useInks(), ready = useFonts(), W = Math.max(560, W0 || 1200), H = Math.round(Math.max(480, Math.min(620, W * 0.47))), B = 46, gap = 5;
  const under_ = (b: FamiliesT["boxes"][number]) => `${b.count ? plural(b.count, q.noun.slice(0, -1)) : "nobody"}: ${b.says}`;          // (the words under a corner's name, as drawn: their whole width keeps the players' names off them)
  const v = useMemo(() => {
    const cutOff = (list: number[], ref: number) => { const s = [...list].sort((a, b) => a - b), at = (p: number) => s[Math.min(s.length - 1, Math.max(0, Math.round(p * (s.length - 1))))]!; const lo = Math.min(at(0.015), ref), hi = Math.max(at(0.985), ref), pad = (hi - lo || 1) * 0.05; return [lo - pad, hi + pad] as const; };
    const [x0, x1] = cutOff(q.points.map((p) => p.x), q.x_ref), [y0, y1] = cutOff(q.points.map((p) => p.y), q.y_ref), within = (x: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, x));
    // the four kinds meet where the average is, but never so near an edge that a kind has no room for its own name (one batter far ahead of everybody, and the two kinds on the left
    // were a strip with their names written over the players beside them, 25 December): then each side of the average has its own scale, its numbers on the axis at their own places
    const nice = (lo: number, hi: number) => { const raw = (hi - lo) / 6, mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map((m) => m * mag).find((m) => m >= raw)!; const out: number[] = []; for (let t = Math.ceil(lo / step) * step; t <= hi; t += step) out.push(+t.toFixed(6)); return out; };
    // the axis's name up the side, then its numbers, whatever size they're drawn at (at a small page size "200" lay on the name, 29 December)
    const ys = nice(y0, y1), L = Math.max(62, Math.ceil(fl(14) * 1.25 + 8 + Math.max(...ys.map((t) => wide(String(t), fl(14), 600))) + 9));
    const need = (left: boolean) => (Math.max(...q.boxes.map((b, i) => (Boolean((q.x_low ? [0, 1, 0, 1] : [1, 0, 1, 0])[i]) !== left ? wide(b.name.toUpperCase(), 29, 400, "Bebas Neue") * 1.12 : 0))) + 36) / (W - L), tall = 86;
    const meet = (ref: number, lo: number, hi: number, low: number, up: number) => within((ref - lo) / (hi - lo), low, 1 - up);
    const mx = meet(q.x_ref, x0, x1, need(!q.x_low), need(Boolean(q.x_low)));
    const k = (a: number, lo: number, hi: number, ref: number, m: number) => within(a <= ref ? (ref > lo ? (m * (a - lo)) / (ref - lo) : m) : m + ((1 - m) * (a - ref)) / (hi - ref), 0, 1);
    const kx = (a: number) => k(a, x0, x1, q.x_ref, mx), X = (a: number) => L + 10 + (q.x_low ? 1 - kx(a) : kx(a)) * (W - L - 20), cx = X(q.x_ref);
    const places = [[1, 0], [0, 0], [1, 1], [0, 1]] as const, at = (fam: number) => (q.x_low ? [places[3], places[2], places[1], places[0]] : places)[fam]!;          // (right?, bottom?) of each family
    // a corner's name has a line of its own, along the top or the foot: nobody's dot is ever drawn on it (the best bowlers' stood on "The match-winners", 29 December)
    const room = q.boxes.map((b, i) => { const r = at(i)[0], w = (r ? W - cx : cx - L) - gap; return Math.max(wide(b.name.toUpperCase(), 29, 400, "Bebas Neue") * 1.12, wide(under_(b), fl(14.5), 600)) + 18 > Math.max(120, w - 20) ? 78 : 56; });
    const band = Math.max(...room) + 14, my = meet(q.y_ref, y0, y1, tall / (H - B - 2 * band), tall / (H - B - 2 * band)), ky = (a: number) => k(a, y0, y1, q.y_ref, my);
    const Y = (a: number) => band + (q.y_low ? ky(a) : 1 - ky(a)) * (H - B - 2 * band), cy = Y(q.y_ref);
    const boxes = q.boxes.map((b, i) => { const [r, d] = at(i); return { ...b, r, d, x: r ? cx + gap : L, y: d ? cy + gap : 0, w: r ? W - cx - gap : cx - L - gap, h: d ? H - B - cy - gap : cy - gap }; });
    // the titles' own places, then each name where nothing else is: right, left, above, below its dot, a little further each time
    const busy: Spot[] = boxes.map((b, i) => { const w = Math.max(wide(b.name.toUpperCase(), 29, 400, "Bebas Neue") * 1.12, wide(under_(b), fl(14.5), 600)) + 18, has = Math.max(120, b.w - 20), h = room[i]!; const kept = Math.min(w, has + 18);
      return { x: b.r ? b.x + b.w - kept - 12 : b.x + 8, y: b.d ? b.y + b.h - h - 6 : b.y + 6, w: kept + 8, h }; });
    const named = q.points.filter((p) => p.named).map((p) => ({ ...p, px: X(p.x), py: Y(p.y) })).sort((a, b) => a.py - b.py);
    named.forEach((p) => busy.push({ x: p.px - 9, y: p.py - 9, w: 18, h: 18 }));
    // (and off everybody else's small dots too, wherever there's a place that is: "T Kulkarni" was written over two of them, 29 December)
    const small = q.points.filter((p) => !p.named).map((p) => ({ x: X(p.x) - 6, y: Y(p.y) - 6, w: 12, h: 12 }));
    const names = named.map((p) => { const w = wide(p.player.toUpperCase(), 23, 400, "Bebas Neue") * 1.12 + 6, h = 22;
      const tries: [number, number][] = []; for (const far of [13, 20, 28, 36, 46, 58, 72, 88, 108, 130, 156]) tries.push([far, -h / 2], [-far - w, -h / 2], [-w / 2, -far - h + 4], [-w / 2, far - 4], [far * 0.8, -far - h / 2], [far * 0.8, far - h / 2], [-far * 0.8 - w, -far - h / 2], [-far * 0.8 - w, far - h / 2]);
      const free = tries.map(([dx, dy]) => ({ x: p.px + dx, y: p.py + dy, w, h })).filter((s) => s.x > L + 2 && s.x + w < W - 2 && s.y > 2 && s.y + h < H - B - 2 && !busy.some((b) => over(s, b)));
      const on = free.map((s) => { const ink = { x: s.x, y: s.y + 3, w: s.w - 4, h: s.h - 6 }; return small.reduce((n, d) => n + (over(ink, d) ? 1 : 0), 0); });
      const spot = free[on.indexOf(Math.min(...on))] ?? { x: Math.min(W - w - 4, p.px + 13), y: p.py - h / 2, w, h };
      busy.push(spot); return { ...p, spot }; });
    return { X, Y, L, boxes, names, xs: nice(x0, x1), ys };
  }, [q, W, H, ready]);
  const said = (p: FamiliesT["points"][number]) => `${p.player} (${p.team}): ${q.x_label.toLowerCase()} ${fx(p.x, q.x_low && !q.x_label.includes("%") ? 2 : 1)}, ${q.y_label.toLowerCase()} ${f1(p.y)}`;
  return (
    <div ref={box}><div data-chart className="fam" style={{ ...ink, height: H }}><svg width={W} height={H} role="img" aria-label={`${cap(q.noun)}: ${q.boxes.map((b) => `${b.name} ${b.count}`).join(", ")}`}>
      {v.boxes.map((b) => <rect key={b.name} className={`fam-b c-${b.tone}`} x={b.x} y={b.y} width={Math.max(0, b.w)} height={Math.max(0, b.h)} rx={12} />)}
      {q.points.filter((p) => !p.named).map((p) => <circle key={p.player} className={`fam-d c-${q.boxes[p.fam]!.tone}${p.mine ? " own_" : ""}`} cx={v.X(p.x)} cy={v.Y(p.y)} r={5.4}><title>{said(p)}</title></circle>)}
      {v.names.map((p) => { const nx = Math.max(p.spot.x, Math.min(p.px, p.spot.x + p.spot.w)), ny = Math.max(p.spot.y, Math.min(p.py, p.spot.y + p.spot.h)); return Math.hypot(nx - p.px, ny - p.py) > 20 ? <line key={p.player} className="fam-l" x1={p.px} y1={p.py} x2={nx} y2={ny} /> : null; })}
      {v.names.map((p) => <circle key={p.player} className={`fam-d top_ c-${q.boxes[p.fam]!.tone}${p.mine ? " own_" : ""}`} cx={p.px} cy={p.py} r={8}><title>{said(p)}</title></circle>)}
      {v.xs.filter((t) => v.X(t) + wide(String(t), fl(14), 600) / 2 < W - 3).map((t) => <text key={`x${t}`} x={v.X(t)} y={H - B + 19} textAnchor="middle">{t}</text>)}{v.ys.filter((t) => v.Y(t) > 13 && v.Y(t) < H - B - 3).map((t) => <text key={`y${t}`} x={v.L - 9} y={v.Y(t) + 5} textAnchor="end">{t}</text>)}
      <text className="fam-a" x={W - 2} y={H - 5} textAnchor="end">{q.x_low ? `${q.x_label}: cheaper →` : `${q.x_label} →`}</text><text className="fam-a" transform={`rotate(-90) translate(${-(H - B)}, ${Math.ceil(Math.max(14, floor()) * 0.95)})`}>{q.y_low ? `${q.y_label}: fewer →` : `${q.y_label} →`}</text></svg>
      {v.boxes.map((b) => <span key={b.name} className={`fam-t c-${b.tone}${b.r ? " r_" : ""}`} style={{ [b.r ? "right" : "left"]: b.r ? 14 : v.L + 14, [b.d ? "bottom" : "top"]: b.d ? B + 10 : 10, maxWidth: Math.max(120, b.w - 20) } as CSSProperties}><b className="pn">{b.name}</b><small>{under_(b)}</small></span>)}
      {v.names.map((p) => <span key={p.player} className={`fam-n${p.mine ? " own_" : ""}`} style={{ left: p.spot.x, top: p.spot.y }}><PName p={p.player} px={15.8} /></span>)}</div></div>
  );
}

// ------------------------------------------------------------------ 55D · the one each side leans on
export function LeansOn({ l }: { l: LeansT }) {
  const ink = useInks();
  return (<Cut rows={l.cards ?? []} wide={[12, 12]} part={[12, 12]}>{(cards) => <div data-chart className="lno" style={ink}>{cards.map((c) => (
    <div key={c.team} className={c.mine ? "own_" : ""}><div className="lno-h"><Disc team={c.team} px={46} /><span><PName p={c.player} px={18} /><small>{c.team}</small></span><span><b className="nm">{rnd(c.share)}%</b><small>of the runs</small></span></div>
      <div className="lno-b"><span><small>{l.fires}</small><b className="nm good_">{c.good ?? "–"}</b><small>{c.goods ? plural(c.goods, "time") : "not yet"}</small></span><span><small>{l.fails}</small><b className="nm bad_">{c.bad ?? "–"}</b><small>{c.bads ? plural(c.bads, "time") : "never"}</small></span></div></div>))}</div>}</Cut>);
}

// ------------------------------------------------------------------ 55F · who carries your side?
export function CarrySide({ s }: { s: NonNullable<LeansT["side"]> }) {
  const most = Math.max(20, ...s.cols.flatMap((c) => c.rows.map((r) => r.share))) * 1.12;
  return (<div data-chart className={`cys${s.cols.length === 1 ? " one_" : ""}`} style={{ ["--n" as string]: Math.min(3, s.cols.length) }}>{s.cols.map((c) => (<div key={c.section} className={`cys-c kf-${c.kind}`}><b className="pn cys-h">{short(c.section)}</b>{c.rows.map((r) => (
    <div key={r.player} className="cys-r" title={plural(r.innings, "innings")}><PName p={r.player} px={17} /><b className="nm">{rnd(r.share)}<small>in 100</small></b><span><i style={{ width: `${(r.share / most) * 100}%` }} /><u style={{ left: `${(s.even / most) * 100}%` }} /></span><small>{r.says}</small></div>))}</div>))}</div>);
}

