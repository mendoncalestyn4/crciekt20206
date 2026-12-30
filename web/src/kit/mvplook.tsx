// The most valuable players of a season (the owner's picks of 30 December, design/chart-ideas/README.md): the MVP board (64A) and the best with the bat, with the ball and with both (64B), in
// Seasons, Season review. Every number and word comes from the server (server/mvplook.py).
import type { MvpBoardT, MvpRow, MvpThreeT } from "../api";
import { ab, f0, plural } from "../format";
import { PName, useCut } from "./base";
import { useWidth } from "./charts";
import { fl, ts } from "./look";
import { nameWide, wide } from "./measure";
import { Disc } from "./teamlook";

/** What a player's points are made of. Bowling that cost more than it gave takes points off: the piece it took is hatched, past the end of what is left. */
function Made({ r, most }: { r: MvpRow; most: number }) {
  const w = (v: number) => `${(100 * Math.max(0, v)) / most}%`, off = Math.max(0, -Math.min(r.batting, r.bowling));
  return <span className="mv-b">{r.batting > 0 && <i className="b_" style={{ width: w(r.batting - (r.bowling < 0 ? off : 0)) }} />}{r.bowling > 0 && <i className="w_" style={{ width: w(r.bowling - (r.batting < 0 ? off : 0)) }} />}{off >= 0.5 && <i className="off_" style={{ width: w(off) }} />}</span>;
}
const made = (r: MvpRow) => `${r.player}, ${r.team}: ${f0(r.batting)} with the bat, ${f0(r.bowling)} with the ball, ${plural(r.matches, "match")}`;

// ------------------------------------------------------------------ 64A · the MVP board
export function MvpBoard({ d, mine }: { d: MvpBoardT; mine: string | null }) {
  const [box, W0] = useWidth(), W = W0 || 1100, [rows, rest] = useCut(d.rows, { wide: [11, 10], part: [11, 10] });
  const most = Math.max(1, ...d.rows.map((r) => Math.max(r.batting, 0) + Math.max(r.bowling, 0)));
  const name = Math.ceil(Math.max(...d.rows.map((r) => nameWide(r.player, ts(23))))) + 6, teams = Math.ceil(Math.max(...d.rows.map((r) => wide(r.team, fl(15), 500, "Inter")))) + 4;
  const full = W - 24 - 34 - 38 - name - 62 * 2 - 74 - 62 - 9 * 10 > teams + 170 + 62, small = W < 620, tiny = W < 470;
  const cols = ["34px", "38px", `minmax(0, ${name}px)`, full ? `${teams}px` : "", full ? "62px" : "", tiny ? "" : "minmax(60px, 1fr)", small ? "" : "62px", small ? "" : "62px", tiny ? "1fr" : "74px", "62px"].filter(Boolean).join(" ");
  return (
    <div ref={box} data-chart className="mv" style={{ ["--cols" as string]: cols }}>
      <div className="mv-h"><span /><span /><span />{full && <span />}{full && <span className="n_">matches</span>}{!tiny && <span className="mv-k"><span><i className="b_" />with the bat</span><span><i className="w_" />with the ball</span></span>}
        {!small && <><span className="n_">bat</span><span className="n_">ball</span></>}<span className="n_">points</span><span className="n_">a match</span></div>
      {rows.map((r, i) => (
        <div key={r.player + r.team} className={`mv-r${i ? "" : " first_"}${mine && r.team === mine ? " mine_" : ""}`} title={made(r)}>
          <b className={`nm${i < 3 ? " top_" : ""}`}>{i + 1}</b><Disc team={r.team} px={38} /><PName p={r.player} px={23} />{full && <small>{r.team}</small>}{full && <span className="nm n_">{r.matches}</span>}
          {!tiny && <Made r={r} most={most} />}{!small && <><span className="nm n_">{f0(r.batting)}</span><span className="nm n_">{f0(r.bowling)}</span></>}<b className="nm n_ p_">{f0(r.points)}</b><span className="nm n_">{f0(r.per)}</span></div>))}
      {rest}
    </div>
  );
}

// ------------------------------------------------------------------ 64B · the best with the bat, the ball and both
export function MvpThree({ d }: { d: MvpThreeT }) {
  const [box, W0] = useWidth(), W = W0 || 1100, across = W < 720 ? 1 : 3, w = (W - 16 * (across - 1)) / across;
  const lists: [string, string, MvpRow[], (r: MvpRow) => number, string][] = [["bat_", "With the bat", d.bat, (r) => r.batting, "Nobody has points with the bat yet."], ["ball_", "With the ball", d.ball, (r) => r.bowling, "Nobody has points with the ball yet."],
    ["both_", "With both", d.both, (r) => r.points, "Nobody got a third of their points from each yet."]];
  const most = Math.max(1, ...lists.flatMap(([, , l, v]) => l.map(v))), all = lists.flatMap(([, , l, v]) => l.map((r) => [r, wide(f0(v(r)), 24, 700, "Space Grotesk")] as const));
  // one size for every name, small enough for the longest, and the team's letters only where they fit beside all of them
  const room = w - 12 - 30 - 10 - 42 - 10 - 18 - 10, longest = Math.max(1, ...all.map(([r, n]) => nameWide(r.player, ts(24)) / Math.max(1, room - n))), px = Math.max(17, Math.floor(24 / Math.max(1, longest)));
  const letters = all.every(([r, n]) => nameWide(r.player, ts(px)) + 8 + wide(ab(r.team), fl(14), 500, "Inter") + n <= room);
  return (
    <div ref={box} data-chart className="m3" style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))` }}>{lists.map(([k, title, l, v, none]) => (
      <div key={k} className={`m3-l ${k}`}><b className="pn m3-t">{title}</b>{l.length ? l.map((r, i) => (
        <div key={r.player + r.team} className="m3-r" title={made(r)}><b className="nm k_">{i + 1}</b><Disc team={r.team} px={42} /><span className="m3-n"><span><PName p={r.player} px={px} />{letters && <small title={r.team}>{ab(r.team)}</small>}</span><b className="nm">{f0(v(r))}</b></span>
          {k === "both_" ? <Made r={r} most={most} /> : <span className="mv-b"><i className={k === "bat_" ? "b_" : "w_"} style={{ width: `${(100 * v(r)) / most}%` }} /></span>}</div>)) : <div className="m3-e">{none}</div>}</div>))}</div>
  );
}
