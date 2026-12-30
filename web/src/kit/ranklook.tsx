// The rankings' picked charts (the owner's picks of 30 December, design/chart-ideas/README.md): the board with everyone's best ever (59B), your players among the best (59D),
// the race for number one (67A), a card each (67B), who sat on top (67C), the strength board (68A), your chance against each side (68C), best ever and today (73B) and
// the podium of the highest ever (73D). Every number and word comes from the server (server/ranklook.py).
import type { AmongT, CardsT, ChanceT, PeaksT, RankTen, RaceT, StrengthT, ThronesT } from "../api";
import { ab, day, dayY, elo, fmtOf, ord, plural, rnd } from "../format";
import { Cut, Lamps, MatchLink, PName } from "./base";
import { useInks } from "./boards";
import { useWidth } from "./charts";
import { ts } from "./look";
import { numWide, wide } from "./measure";
import { Disc } from "./teamlook";

/** One colour for each player followed, on the dark panels; told apart by every eye (checked with the others: tests/test_seen_by_all.py). */
export const LINES = ["#ffd76a", "#7ba6ff", "#5fd3a2", "#f2a7d8", "#ff9a4d", "#c3ccdd"];
const move = (m: string) => (m.startsWith("▲") ? "up_" : m.startsWith("▼") ? "dn_" : m === "new" ? "new_" : "");
/** Where a mark out of 10 stands on a bar that begins at `lo`. */
const on = (v: number, lo: number, hi = 10) => `${Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100))}%`;
const floor = (vs: number[]) => Math.max(0, Math.min(5, Math.floor(Math.min(...vs)) - 1));

// ------------------------------------------------------------------ 59B · the board
export function RankingsBoard({ b }: { b: RankTen }) {
  const lo = floor(b.rows.map((r) => r.value));
  return (
    <div data-chart className="rkb"><div className="rkb-h"><span>place</span><span>mark out of 10, and their best ever</span></div>{b.rows.map((r) => (
      <div key={r.player} className={`rkb-r${r.rank === 1 ? " top_" : ""}${r.mine ? " mine_" : ""}`} title={`${r.player}, ${r.team}: ${r.text} now, ${r.peak_text} at their best on ${r.when}`}>
        <b className="nm">{r.rank}</b><span className={`rkb-m ${move(r.move)}`}>{r.move}</span><Disc team={r.team} px={38} /><PName p={r.player} px={24} />
        <span className="rkb-k">{!r.at_best && <u style={{ left: on(r.value, lo), width: `calc(${on(r.peak, lo)} - ${on(r.value, lo)})` }} />}<i style={{ width: on(r.value, lo) }} /><em className={r.at_best ? "" : "fell_"} style={{ left: on(r.peak, lo) }} /></span><b className="nm v_">{r.text}</b></div>))}</div>
  );
}

// ------------------------------------------------------------------ 59D · your players among the best
export function OursAmong({ a }: { a: AmongT }) {
  return (
    <div data-chart className="oam">{a.halves.map((h) => { const lo = floor(h.rows.map((r) => r.value)); return (
      <div key={h.what} className="oam-h"><b className="pn">{h.name}</b>{h.rows.map((r) => (
        <div key={r.player} className={`oam-r${r.mine ? " mine_" : ""}${r.needs ? " near_" : ""}`}><b className="nm">{r.rank ?? ""}</b><Disc team={r.team} px={38} /><PName p={r.player} px={23} />
          {r.needs ? <small>{`would be ${ord(r.would!)}: needs ${r.needs}`}</small> : <span className="rkb-k"><i style={{ width: on(r.value, lo) }} /></span>}<b className="nm v_">{r.text}</b></div>))}</div>); })}</div>
  );
}

// ------------------------------------------------------------------ 67A · the race for number one
export function PlaceRace({ r }: { r: RaceT }) {
  const [box, W0] = useWidth(), W = Math.max(520, W0 || 1200), LANE = 46, GAP = 5, T = 4, L = 44, lanes = r.lanes + (r.more ? 1 : 0), H = T + lanes * (LANE + GAP) + 26;
  const names = r.players.map((p) => wide(p.player.toUpperCase(), ts(22), 400, "Bebas Neue") + p.player.length * ts(22) * 0.05), R = Math.max(150, Math.min(W * 0.36, 48 + Math.max(0, ...names) + 10 + numWide("8.88", 23) + 26)), n = r.days.length, x0 = L + 20, x1 = W - R - 18;
  const X = (i: number) => (n < 2 ? (x0 + x1) / 2 : x0 + (i / (n - 1)) * (x1 - x0)), Y = (k: number) => T + (Math.min(k, r.lanes + 1) - 0.5) * (LANE + GAP) - GAP / 2;
  const years = r.days[0]?.slice(0, 4) !== r.days[n - 1]?.slice(0, 4), say = (d: string) => (years ? `${day(d)} ’${d.slice(2, 4)}` : day(d)), room = Math.max(...r.days.map((d) => wide(say(d), 14, 600))) + 16;
  const every = Math.max(1, Math.ceil(room / Math.max(1, (x1 - x0) / Math.max(1, n - 1))));
  return (
    <div ref={box} data-chart className="rce" style={{ height: H }}><svg width={W} height={H} role="img" aria-label={r.tell || r.is_}>
      {Array.from({ length: lanes }, (_, i) => <g key={i}><rect x={L} y={T + i * (LANE + GAP)} width={W - L} height={LANE} rx="9" className={i === 0 ? "one_" : r.more && i === r.lanes ? "low_" : ""} />
        <text x={L - 12} y={T + i * (LANE + GAP) + LANE / 2 + 7} textAnchor="end" className={i === 0 ? "k one_" : "k"}>{r.more && i === r.lanes ? `${i + 1}+` : i + 1}</text></g>)}
      {r.players.map((p, k) => { const c = LINES[k % LINES.length], pts = p.ranks.map((v, i) => (v == null ? null : ([X(i), Y(v), v] as const))); let d = "", up: readonly [number, number, number] | null = null;
        pts.forEach((q) => { if (!q) { up = null; return; } d += up ? ` C ${(up[0] + q[0]) / 2} ${up[1]} ${(up[0] + q[0]) / 2} ${q[1]} ${q[0]} ${q[1]}` : ` M ${q[0]} ${q[1]}`; up = q; });
        return <g key={p.player}><path d={d} fill="none" stroke={c} strokeWidth="4.5" strokeLinecap="round" />
          {pts.map((q, i) => { const a = pts[i - 1], z = pts[i + 1]; return q && (!a || !z || a[2] !== q[2] || z[2] !== q[2]) ? <circle key={i} cx={q[0]} cy={q[1]} r="6.5" fill={c}><title>{`${p.player}, ${dayY(r.days[i]!)}: ${ord(q[2])}`}</title></circle> : null; })}</g>; })}
      {r.days.map((d, i) => (i === n - 1 || (i % every === 0 && n - 1 - i >= every * 0.7) ? <text key={d} x={X(i)} y={H - 6} textAnchor="middle" className="d">{say(d)}</text> : null))}</svg>
      {r.players.filter((p) => p.now != null && p.now <= r.lanes).map((p) => <div key={p.player} className="rce-n" style={{ top: Y(p.now!) - 19, width: R, color: LINES[r.players.indexOf(p) % LINES.length] }}><Disc team={p.team} px={38} /><PName p={p.player} px={22} /><b className="nm">{p.rating}</b></div>)}</div>
  );
}
/** Those followed who aren't among the lanes at the end: said under the race, so nobody is lost. */
export function RaceRest({ r }: { r: RaceT }) {
  const rest = r.players.filter((p) => p.now == null || p.now > r.lanes);
  return rest.length ? <div className="rce-k">{rest.map((p) => <span key={p.player}><i style={{ background: LINES[r.players.indexOf(p) % LINES.length] }} /><PName p={p.player} px={20} /><small>{p.now ? `${ord(p.now)} now, ${p.rating}` : "not ranked now"}</small></span>)}</div> : null;
}

// ------------------------------------------------------------------ 67B · a card each
export function RankCards({ c }: { c: CardsT }) {
  const vs = c.rows.flatMap((r) => r.points.map((p) => p[1])), lo = Math.min(...vs) - 0.25, hi = Math.max(...vs, lo + 0.5), W = 220, H = 96;
  return (
    <div data-chart className="rcs">{c.rows.map((r) => { const t0 = +new Date(r.points[0]![0]), t1 = Math.max(t0 + 1, +new Date(r.points[r.points.length - 1]![0])), X = (d: string) => 6 + ((+new Date(d) - t0) / (t1 - t0)) * (W - 14), Y = (v: number) => H - ((v - lo) / (hi - lo)) * (H - 12) - 2;
      const line = r.points.map(([d, v], i) => (i ? `H ${X(d).toFixed(1)} V ${Y(v).toFixed(1)}` : `M ${X(d).toFixed(1)} ${Y(v).toFixed(1)}`)).join(" "), b = r.points[r.best_at]!;
      return (<div key={r.player} className={`rcs-c${r.rank === 1 ? " top_" : ""}`}><span className="rcs-h"><b className="pn">{r.rank ? ord(r.rank) : "off the list"}</b><Disc team={r.team} px={42} /></span><PName p={r.player} px={23} /><b className="nm">{r.rating}</b>
        <small className={r.change > 0 ? "up_" : r.change < 0 ? "dn_" : ""}>{r.rank == null ? `last on it ${r.last}` : r.single ? "just come on the list" : r.change === 0 ? `the same as in ${r.since}` : `${r.change > 0 ? "+" : "−"}${Math.abs(r.change).toFixed(2)} since ${r.since}`}</small>
        <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`${r.player}: ${r.points[0]![1].toFixed(2)} to ${r.rating}, best ${r.best}`}>{!r.single && <><path d={`${line} V ${H} H ${X(r.points[0]![0]).toFixed(1)} Z`} className="a" /><path d={line} className="l" /></>}<line x1="0" x2={W} y1={H - 0.5} y2={H - 0.5} /><circle cx={r.single ? W / 2 : X(b[0])} cy={Y(b[1])} r="6.5" /></svg>
        <small>{`best ${r.best}, ${r.best_now ? "now" : r.best_day}`}</small></div>); })}</div>
  );
}

// ------------------------------------------------------------------ 67C · who sat on top, and for how long
const HUE = ["#ffd76a", "#7ba6ff", "#5fd3a2", "#f2a7d8", "#ff9a4d", "#b79bff", "#8fd4e8", "#d9c27a"];
export function Thrones({ t }: { t: ThronesT }) {
  const [box, W0] = useWidth(), W = Math.max(400, W0 || 1200), gap = t.reigns.length > 30 ? 1.5 : 4, hue = (p: string) => HUE[t.people.findIndex((x) => x.player === p)] ?? "#93a2bf";
  const least = 4, free = W - gap * (t.reigns.length - 1) - least * t.reigns.length;
  return (
    <div data-chart className="rgn" ref={box}><div className="rgn-b" style={{ gap }}>{t.reigns.map((r, i) => { const w = least + Math.max(0, free) * (r.matches / t.total), who = r.players.join(" & "), num = r.matches.toLocaleString("en-GB"), dates = r.start === r.to ? dayY(r.start) : `${dayY(r.start)} to ${dayY(r.to)}`;
      const long = w > Math.max(wide(who, 18, 700) + 74, wide(dates, 14, 600) + 24), mid = !long && w > Math.max(48, numWide(num, 21) + 14);
      return <span key={i} style={{ width: w, background: hue(r.players[0]!) }} title={`${who}: ${plural(r.matches, "match")}, ${dates}`}>{long ? <><span className="rgn-w"><Disc team={r.team} px={42} /><span><b className="rgn-n">{who}</b><small>{plural(r.matches, "match")}</small></span></span><small>{dates}</small></> : mid ? <><Disc team={r.team} px={38} /><b className="nm">{num}</b></> : w > numWide(num, 21) + 8 ? <b className="nm">{num}</b> : null}</span>; })}</div>
      <div className="rgn-e"><span>{dayY(t.reigns[0]!.start)}</span><span>{t.held ? `now: ${t.reigns[t.reigns.length - 1]!.players.join(" and ")}` : "now: nobody ranked"}</span></div>
      <Cut rows={t.people} wide={[9, 6]} part={[9, 6]}>{(people) => <div className="rgn-p">{people.map((p) => <div key={p.player} style={{ ["--o" as string]: hue(p.player) }}><Disc team={p.team} px={48} /><span><PName p={p.player} px={24} /><small>{plural(p.reigns, "reign")} · {p.now ? `${ord(p.now)} now` : "not ranked now"}</small></span><b className="nm">{p.matches.toLocaleString("en-GB")}</b>
        <i><u style={{ width: `${(100 * p.matches) / t.total}%` }} /></i></div>)}</div>}</Cut></div>
  );
}

// ------------------------------------------------------------------ 73B · best ever, and where they are today
export function BestEver({ p }: { p: PeaksT }) {
  const lo = floor(p.rows.flatMap((r) => [r.value, r.now ?? r.value]));
  return (
    <div data-chart className="bev"><div className="bev-h"><span /><span>the bar their best, the white mark today</span><span>reached</span></div>{p.rows.map((r) => (
      <div key={r.player} className={`bev-r${r.rank === 1 ? " top_" : ""}`} title={`${r.player}, ${r.team}: ${r.text} on ${r.when}, ${r.now == null ? "not ranked today" : `${r.now_text} today`}`}><b className="nm">{r.rank}</b><Disc team={r.team} px={38} /><PName p={r.player} px={23} />
        <span className="bev-k"><i style={{ width: on(r.value, lo), ...(r.now != null && r.now - lo < (10 - lo) * 0.42 && r.value - r.now > (10 - lo) * 0.3 ? { paddingLeft: `calc(${on(r.now, lo)} + 12px)` } : {}) }}><b className="nm">{r.text}</b></i>{r.now != null && <u style={{ left: on(r.now, lo) }} />}</span><small>{r.when}{r.now == null ? <em>not ranked now</em> : null}</small></div>))}</div>
  );
}

// ------------------------------------------------------------------ 73D · the three highest on a podium
export function RatingPodium({ p }: { p: PeaksT }) {
  const three = p.rows.slice(0, 3), order = [three[1], three[0], three[2]], rest = p.rows.slice(3);
  return (
    <div data-chart className="pdm"><div className="pdm-t">{order.map((r, i) => (r ? <div key={r.player} className={`pdm-c p${[2, 1, 3][i]}`}><Disc team={r.team} px={i === 1 ? 76 : 62} /><PName p={r.player} px={26} /><span className="pdm-b"><b className="nm">{r.text}</b><small>{r.when}</small><small className="pdm-p">{ord(r.rank)}</small></span></div> : <span key={i} />))}</div>
      {rest.length > 0 && <div className="pdm-r">{rest.map((r) => <div key={r.player}><b className="nm">{r.rank}</b><Disc team={r.team} px={38} /><PName p={r.player} px={22} /><b className="nm v_">{r.text}</b></div>)}</div>}</div>
  );
}

// ------------------------------------------------------------------ 68A · the strength board
export function StrengthBoard({ s }: { s: StrengthT }) {
  const lo = s.low, hi = s.high, W = 190, H = 34, X = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`;
  const first = s.rows.filter((r) => r.rank <= 10 || r.mine || r.follow), rows = first.length < s.rows.length - 2 ? [...first, ...s.rows.filter((r) => !first.includes(r))] : s.rows;
  return (
    <div data-chart className="stb"><div className="stb-h"><span /><span>rating</span><span>its last {s.games} matches</span><span>last five</span><span>highest</span></div>
      <Cut rows={rows} wide={[first.length + 3, first.length]} part={[first.length + 3, first.length]}>{(show) => <>{[...show].sort((a, b) => a.rank - b.rank).map((r) => { const n = r.road.length, x = (i: number) => 5 + (i / Math.max(1, n - 1)) * (W - 12), y = (v: number) => H - 4 - ((v - lo) / (hi - lo)) * (H - 8);
        return (<div key={r.team} className={`stb-r${r.mine ? " mine_" : ""}`} title={`${r.team}: ${rnd(r.elo)}, ${plural(r.played, "match")}`}><span className="stb-t"><b className="nm">{r.rank}</b><Disc team={r.team} px={38} /><b className="pn">{r.team}</b></span>
          <span className="stb-k"><span><i style={{ width: X(r.elo) }} /><u style={{ left: X(1500) }} /></span><b className="nm">{elo(r.elo)}</b></span>
          <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${r.team}: ${r.road.map((v) => rnd(v)).join(", ")}`}><line x1="0" x2={W} y1={y(1500)} y2={y(1500)} /><path d={r.road.map((v, i) => `${i ? "L" : "M"} ${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(" ")} /><circle cx={x(n - 1)} cy={y(r.road[n - 1]!)} r="4.5" /></svg>
          <span className="stb-l">{r.last.length ? r.last.map((o, i) => <MatchLink key={r.ids[i]} id={r.ids[i]} className={`wl ${o}`}>{o}</MatchLink>) : <Lamps seq={[]} />}</span><b className={`nm h_${r.at_peak ? " now_" : ""}`} title={r.at_peak ? "Now: as high as they've ever been" : undefined}>{elo(r.peak)}</b></div>); })}</>}</Cut></div>
  );
}

// ------------------------------------------------------------------ 68C · your chance against each of them
function Scale({ rows, named }: { rows: ChanceT["sections"][number]["rows"]; named: boolean }) {
  const [box, W0] = useWidth(), W = Math.max(480, W0 || 1200), CELL = 66, UP = 88, lo = Math.min(40, Math.floor((rows[0]!.pct - 3) / 10) * 10), hi = Math.max(60, Math.ceil((rows[rows.length - 1]!.pct + 3) / 10) * 10), pad = CELL / 2 + 2;
  const X = (v: number) => pad + ((v - lo) / (hi - lo)) * (W - 2 * pad), stacks: number[][] = [], at = rows.map((r) => { const x = X(r.pct); let k = 0; while ((stacks[k] ??= []).some((q) => Math.abs(q - x) < CELL)) k++; stacks[k]!.push(x); return { ...r, x, k }; }), H = stacks.length * UP + 34;
  const ticks = Array.from({ length: Math.round((hi - lo) / 10) + 1 }, (_, i) => lo + i * 10);
  return (
    <div ref={box} className="chn-s" style={{ height: H }}><i className="chn-b" style={{ top: H - 34, left: 0, right: 0, ["--half" as string]: `${X(50)}px` }} /><i className="chn-m" style={{ left: X(50), height: H - 34 }} />
      {ticks.map((v) => <span key={v} className={`chn-t${v === 50 ? " mid_" : ""}`} style={{ left: X(v), top: H - 19 }}>{v}%</span>)}
      {named && <><span className="chn-w bad_" style={{ right: W - X(50) + 10, top: 0 }}>harder than a coin toss</span><span className="chn-w good_" style={{ left: X(50) + 10, top: 0 }}>easier</span></>}
      {at.map((r) => <span key={r.team} className="chn-c" style={{ left: r.x - CELL / 2, top: H - 34 - (r.k + 1) * UP + 2, width: CELL }} title={`${r.team}, ${ord(r.rank)} on ${r.elo}: ${r.pct.toFixed(0)}% to beat them`}><Disc team={r.team} px={40} /><small>{ab(r.team)}</small><b className={`nm ${rnd(r.pct) < 50 ? "bad_" : rnd(r.pct) > 50 ? "good_" : ""}`}>{rnd(r.pct)}</b></span>)}</div>
  );
}
export function ChanceLine({ c }: { c: ChanceT }) {
  return <div data-chart className="chn" style={useInks()}>{c.sections.map((s) => <div key={s.section}>{c.sections.length > 1 && <div className="chn-h"><b className="pn">{s.section.length > 12 ? fmtOf(s.section) : s.section}</b><small>{ord(s.rank)} of {s.of}, rated {s.elo}</small></div>}<Scale rows={s.rows} named={s.rows.length > 1} /></div>)}</div>;
}
