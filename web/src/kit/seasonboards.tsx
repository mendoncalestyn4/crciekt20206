// The season's boards and the road ahead (the owner's picks of 30 December, design/chart-ideas/README.md): a scoreboard for each format (57C), every match a
// ball (57A), every series left, month by month (58A), and easy, even and hard (58D). Every number and word comes from the server (server/seasonboards.py).
import type { BallsT, BoardsT, LeftT, RoadT, RoadSeries } from "../api";
import { ab, dayY, fmtOf, plural, rnd } from "../format";
import { MatchLink } from "./base";
import { useWidth } from "./charts";
import { fl } from "./look";
import { nameWide, wide } from "./measure";
import { Cup, Disc } from "./teamlook";

const short = (s: string) => (s.length > 12 ? fmtOf(s) : s);
const share = (p: number | null | undefined) => (p == null ? "–" : `${rnd(p)}%`);

// ------------------------------------------------------------------ 57C · a scoreboard for each format
/** Won, drawn and lost on a board for each competition, how many are left, the share won, and a mark where last season ended. */
export function SeasonBoards({ b }: { b: BoardsT }) {
  return (
    <div data-chart className="sbd">{b.rows.map((r) => { const last = r.last?.pct, right = last != null && last > 50; return (
      <div key={r.section} className={`sbd-r${r.played ? "" : " none_"}`}>
        <span className="sbd-t"><b className="pn">{short(r.section)}</b><small>{[r.left ? `${r.left} left` : "", r.tied ? `${r.tied} tied` : "", r.no_result ? `${r.no_result} no result` : ""].filter(Boolean).join(" · ") || (r.played ? plural(r.played, "match") : "")}</small></span>
        <span className="sbd-c">{([[r.won, "won", "w_"], [r.drawn, "drawn", ""], [r.lost, "lost", "l_"]] as const).map(([n, w, c]) => <span key={w}><b className={`nm ${c}`}>{n}</b><small>{w}</small></span>)}</span>
        <span className="sbd-b"><span className="sbd-k"><i style={{ width: `${r.pct ?? 0}%` }} />{last != null && <u style={{ left: `${last}%` }} />}</span><b className="nm">{share(r.pct)}</b>
          <small style={last == null ? undefined : right ? { textAlign: "right", paddingRight: `calc(${100 - last}% - 4px)` } : { paddingLeft: `calc(${last}% - 4px)` }}>{last != null ? `last season ${share(last)}` : "not played last season"}</small></span></div>); })}</div>
  );
}

// ------------------------------------------------------------------ 57A · every match a ball
const LETTER = { W: "won", L: "lost", D: "drew", T: "tied", NR: "no result" } as Record<string, string>;
export function EveryBall({ b }: { b: BallsT }) {
  return (
    <div data-chart className="evb"><div className="evb-h"><span><small>{b.every ? `now, ${b.now.name}` : "the season"}</small><b className="nm">{b.now.said}</b><small>{b.now.played ? `${plural(b.now.played, "match")}, won ${share(b.now.pct)}` : "nothing played yet"}</small></span>
      {b.head && <span className="to_"><small>heading for</small><b className="nm">{b.head.said}</b><small>with {b.left === 1 ? "the one match left" : `the ${b.left} matches left`}</small></span>}</div>
      {b.rows.map((r) => <div key={r.name} className="evb-r"><span className="evb-t"><b className="pn">{short(r.name)}</b><small>{r.played ? r.said : "to come"}</small></span>
        <span className="evb-b">{r.balls.map((x, i) => x.o ? <MatchLink key={x.id} id={x.id!} className={`evb-o o${x.o}`} title={`${LETTER[x.o]![0]!.toUpperCase()}${LETTER[x.o]!.slice(1)} v ${x.opp}, ${fmtOf(x.section)}, ${dayY(x.date!)}`}><b>{x.o}</b><small>{ab(x.opp)}</small></MatchLink>
          : <span key={`n${i}`} className="evb-o next_" title={x.opp ? `To come: ${x.opp}, ${fmtOf(x.section)}, ${rnd(x.win!)}% to win` : `To come: ${fmtOf(x.section)}, the opponent isn't known yet`}><b /><small>{x.opp ? ab(x.opp) : "?"}</small></span>)}</span></div>)}
      {b.more > 0 && <div className="note">The latest {b.rows.length} seasons; {plural(b.more, "earlier one")} not drawn (pick a season above to see it).</div>}</div>
  );
}

// ------------------------------------------------------------------ 58A · the road ahead
function SeriesCard({ s }: { s: RoadSeries }) {
  const many = s.n > 8;
  return (
    <div className={`rda-c ${s.level}_`} title={`${s.name}, ${s.games}: win ${rnd(s.win)}%${s.draw >= 0.5 ? `, draw ${rnd(s.draw)}%` : ""}, lose ${rnd(s.lose)}%${s.n > 1 ? " each" : ""}`}>
      <span className="rda-w">{s.opponent ? <Disc team={s.opponent} px={42} /> : <span className="dsc q_" style={{ width: 42, height: 42 }}>?</span>}<span><b className="pn">{s.name}</b><small>{s.games}{s.when ? ` · ${s.when}` : ""}</small></span></span>
      <span className="rda-n">{many ? <span className="rda-m"><i />×{s.n}</span> : <span>{Array.from({ length: s.n }, (_, i) => <i key={i} />)}</span>}<b className="nm">{rnd(s.win)}%</b></span></div>
  );
}
export function RoadAhead({ r, team }: { r: RoadT; team: string }) {
  return (
    <div data-chart className="rda"><div className="rda-e"><small>now</small><Disc team={team} px={96} /><b className="nm">{r.now}</b><small>{r.drawn ? "won–drawn–lost" : "won–lost"}{r.other ? `, ${plural(r.other, "more")} without a winner` : ""}</small></div>
      <div className="rda-g">{r.months.map((m) => (m.series.length ? <div key={m.key || "none"} className="rda-o"><span className="rda-t"><b className="pn">{m.name}</b>{m.year > 0 && <small>{m.year}</small>}</span>{m.series.map((s) => <SeriesCard key={s.name + s.format + s.when} s={s} />)}</div>
        : <div key={m.key} className="rda-o none_"><span className="rda-t"><b className="pn">{m.name}</b>{m.year > 0 && <small>{m.year}</small>}</span><span className="rda-0">{m.games ? `${plural(m.games, "match")} of the series before` : "no matches"}</span></div>))}</div>
      <div className="rda-e to_"><small>heading for</small><Cup px={92} /><b className="nm">{r.heading}</b><small>likely wins</small><b className="nm two_">{r.low === r.high ? r.low : `${r.low} to ${r.high}`}</b></div></div>
  );
}

// ------------------------------------------------------------------ 58D · easy, even, hard
export function EasyHard({ l }: { l: LeftT }) {
  // the longest word of a name whole: the games beside it where there's room, else under it; one box under another where even that is too tight
  const [box, W0] = useWidth(), W = W0 || 1100, rows = l.boxes.flatMap((b) => b.rows), word = Math.max(0, ...rows.flatMap((s) => s.name.split(" ").map((x) => nameWide(x, 23)))) + 2, games = Math.max(0, ...rows.map((s) => wide(s.games, fl(14.5), 500)));
  const room = (W - 24) / 3 - 30 - 20 - 38 - 56 - 20, tight = room - 10 - games < word, one = room < word;
  return (
    <div ref={box} data-chart className={`ehd${one ? " one_" : tight ? " tight_" : ""}`}>{l.boxes.map((b) => <div key={b.level} className={`ehd-b ${b.level}_`}><div className="ehd-h"><b className="nm">{b.n}</b><span><b className="pn">{b.name} {b.n === 1 ? "match" : "matches"}</b><small>{b.what}</small></span></div>
      {b.rows.map((s) => <div key={s.name + s.format + s.month} className="ehd-r">{s.opponent ? <Disc team={s.opponent} px={38} /> : <span className="dsc q_" style={{ width: 38, height: 38 }}>?</span>}<b className="pn">{s.name}</b><small>{s.games}</small><b className="nm">{rnd(s.win)}%</b></div>)}
      <div className="ehd-f">{b.n ? (rnd(b.expect) ? `Expect about ${plural(rnd(b.expect), "win")} from ${b.n === 1 ? "it" : "these"}` : `Don't count on a win from ${b.n === 1 ? "it" : "these"}`) : b.level === "hard" ? "Nobody left on the schedule is a clear favourite against you." : b.level === "easy" ? "Nobody left on the schedule you're a clear favourite against." : "No match left that could go either way."}</div></div>)}</div>
  );
}
