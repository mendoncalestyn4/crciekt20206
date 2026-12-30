// The best of the best (the owner's picks of 30 December, design/chart-ideas/README.md): the medal shelf (74A, Hall of fame), what a player did to win their awards (74C, the player page's
// Story), the runs table and the wickets table (78E, Rankings), the match-winners on a podium (82E, Player stories), the breakouts of the season and the most improved (83B, 83D, Insights).
// Every number and word comes from the server (server/winnerslook.py).
import type { AwardsT, ImprovedRow, ImprovedT, PodiumRow, PodiumT, ShelfT, StarsT, TotalRow, TwoTablesT } from "../api";
import { ab, dayY, plural } from "../format";
import { MatchLink, PName, useCut } from "./base";
import { useWidth } from "./charts";
import { fl, ts } from "./look";
import { nameRoom, nameWide, numWide, wide } from "./measure";
import { Disc } from "./teamlook";

/** A gold medal on its ribbon. */
export function Medal({ px }: { px: number }) {
  return <svg className="medal" viewBox="0 0 48 64" width={px * 0.75} height={px} aria-hidden>
    <path d="M9 2 H21 L28 27 L20 32 Z" fill="#c8323c" stroke="#3a1a12" strokeWidth="2.6" strokeLinejoin="round" /><path d="M39 2 H27 L20 27 L28 32 Z" fill="#2f63c9" stroke="#3a1a12" strokeWidth="2.6" strokeLinejoin="round" />
    <circle cx="24" cy="45" r="16.5" fill="#f3b93a" stroke="#3a1a12" strokeWidth="2.8" /><circle cx="24" cy="45" r="11" fill="none" stroke="#b67d12" strokeWidth="2" />
    <path d="M24 36.5 l2.7 5.4 6 .9 -4.3 4.2 1 6 -5.4 -2.8 -5.4 2.8 1 -6 -4.3 -4.2 6 -.9 Z" fill="#fff0b8" stroke="#b67d12" strokeWidth="1.4" strokeLinejoin="round" /></svg>;
}

// ------------------------------------------------------------------ 74A · the medal shelf
export function MedalShelf({ d }: { d: ShelfT }) {
  const [box, W0] = useWidth(), W = W0 || 700, [rows, rest] = useCut(d.rows, { wide: [12, 10], part: [12, 10] });
  const tiny = W < 470, of = (r: ShelfT["rows"][number]) => `${r.awards} in ${r.matches}`;
  const name = nameRoom(d.rows.map((r) => r.player), ts(23), W * 0.45), n = tiny ? 0 : Math.ceil(Math.max(...d.rows.map((r) => wide(of(r), fl(16), 600)))) + 4, pc = Math.ceil(numWide("100%", fl(19))) + 2;
  const room = W - 24 - 32 - 38 - name - n - pc - 10 * (tiny ? 4 : 5), most = Math.max(1, ...d.rows.map((r) => r.awards)), m = 25;
  // as many medals as there are awards, closer together where there are many; past that, one and how many
  const step = most > 1 ? Math.min(m + 4, (room - m) / (most - 1)) : m, each = step >= 9;
  return (
    <div ref={box} data-chart className="msh" style={{ ["--cols" as string]: `32px 38px ${name}px minmax(0, 1fr) ${tiny ? "" : `${n}px `}${pc}px` }}>
      {rows.map((r) => (
        <div key={r.player + r.team} className={`msh-r${r.place === 1 ? " first_" : ""}${r.mine ? " mine_" : ""}`} title={`${r.player}, ${r.team}: ${plural(r.awards, "award")} in ${plural(r.matches, "match")}`}>
          <b className="nm k_">{r.place}</b><Disc team={r.team} px={38} /><PName p={r.player} px={23} />
          {each ? <span className="msh-m">{Array.from({ length: r.awards }, (_, i) => <i key={i} style={{ marginLeft: i ? step - m : 0, width: m }}><Medal px={34} /></i>)}</span>
            : <span className="msh-m"><i style={{ width: m }}><Medal px={34} /></i><b className="nm">× {r.awards}</b></span>}
          {!tiny && <span className="n_">{of(r)}</span>}<b className="nm p_">{r.rate == null ? "–" : `${r.rate}%`}</b></div>))}
      {rest}
    </div>
  );
}

// ------------------------------------------------------------------ 74C · what they did to win them
const COLOUR = { bat: "bat_", ball: "ball_", both: "both_", "": "" } as const;
export function AwardCards({ d, several }: { d: AwardsT; several: boolean }) {
  const [box, W0] = useWidth(), W = W0 || 1100, [rows, rest] = useCut(d.rows, { wide: [15, 12], part: [10, 8] });
  // as many in a line as there's room for, fewer where that would leave one card alone in the last
  const n = rows.length, most = Math.max(1, Math.min(n, Math.floor((W + 12) / 200))), full = (c: number) => (n % c || c) >= c / 2;
  const across = Array.from({ length: Math.max(1, most - 2) }, (_, i) => most - i).find(full) ?? most;
  return (
    <div ref={box} data-chart className="awc"><div className="awc-g" style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))` }}>{rows.map((r) => {
      const did = r.how === "bat" ? [r.bat] : r.how === "ball" ? [r.ball] : [r.bat, r.ball].filter(Boolean);
      return <MatchLink key={r.id} id={r.id} className={`awc-c ${COLOUR[r.how]}`} title={`v ${r.opp}, ${dayY(r.date)}: ${[r.bat, r.ball].filter(Boolean).join(" and ") || "named player of the match"} (open the match)`}>
        <span className="awc-d">{(did.length ? did : ["–"]).map((x, i) => <b key={i} className="nm">{x}</b>)}</span><span className="awc-v"><Disc team={r.opp} px={30} /><b className="pn">v {r.opp}</b></span><small>{several ? `${r.section}, ` : ""}{dayY(r.date)}</small></MatchLink>; })}</div>{rest}</div>
  );
}

// ------------------------------------------------------------------ 78E · the runs table and the wickets table
const PLACE = ["", "p1_", "p2_", "p3_"];
export function RunsAndWickets({ d }: { d: TwoTablesT }) {
  const [box, W0] = useWidth(), W = W0 || 1100, across = W < 760 ? 1 : 2, w = (W - 16 * (across - 1)) / across;
  const both = d.runs.map((r, i): [TotalRow, TotalRow] => [r, d.wickets[i]!]), [cut, rest] = useCut(both, { wide: [12, 10], part: [12, 10] });
  const px = fl(17), names = d.runs.map((r) => r.team), per = Math.ceil(Math.max(wide(d.several ? "v usual" : "a match", fl(13)), ...[...d.runs, ...d.wickets].map((r) => wide(r.per, fl(15))))) + 4;
  const n = Math.ceil(Math.max(...[...d.runs, ...d.wickets].map((r) => numWide(r.value.toLocaleString("en-GB"), 21)))) + 4, room = w - 22 - 30 - 36 - n - per - 5 * 9;
  const longest = Math.max(...names.map((t) => wide(t, px))) + 4, full = longest <= room - 70, name = full ? longest : Math.max(...names.map((t) => wide(ab(t), px))) + 6;
  return (
    <div ref={box} data-chart className="rwt" style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))`, ["--cols" as string]: `30px 36px ${Math.ceil(name)}px minmax(0, 1fr) ${n}px ${per}px` }}>
      {([["bat_", "Runs", 0], ["ball_", "Wickets", 1]] as const).map(([k, title, at]) => {
        const all = both.map((x) => x[at]!), shown = cut.map((x) => x[at]!), most = Math.max(1, ...all.map((r) => r.value)), own = all.filter((r) => r.mine && !shown.includes(r));
        return <div key={k} className={`rwt-l ${k}`}><div className="rwt-h"><b className="pn">{title}</b><span>{d.several ? "v usual" : "a match"}</span></div>
          {[...shown, ...own].map((r) => <div key={r.team} className={`rwt-r${r.mine ? " mine_" : ""}`} title={`${r.team}: ${r.value.toLocaleString("en-GB")} ${title.toLowerCase()} in ${plural(r.matches, "match")}`}>
            <b className={`nm k_ ${PLACE[r.place] ?? ""}`}>{r.place}</b><Disc team={r.team} px={36} /><span className="t_">{full ? r.team : ab(r.team)}</span>
            <span className="b_"><i style={{ width: `${(100 * r.value) / most}%` }} /></span><b className="nm">{r.value.toLocaleString("en-GB")}</b><span className="n_">{r.per}</span></div>)}</div>; })}
      {rest && <div style={{ gridColumn: "1 / -1" }}>{rest}</div>}
    </div>
  );
}

// ------------------------------------------------------------------ 82E · the podium, and the next seven
const said = (r: PodiumRow) => `${r.player}, ${r.team}: ${r.text} a match over ${plural(r.matches, "match")}, ${r.how}`;
export function MatchWinners({ d }: { d: PodiumT }) {
  const [box, W0] = useWidth(), W = W0 || 1100, top = d.rows.slice(0, 3), next = d.rows.slice(3);
  const tight = Math.max(...top.map((r) => nameWide(r.player, ts(15)))) > (W * 0.47 - 20) / 3 - 18, wide_ = W >= 980 && !tight, left = wide_ && next.length ? W * 0.47 : W, order = [top[1], top[0], top[2]].filter((r): r is PodiumRow => !!r), col = (Math.min(left, 640) - 20) / 3;
  const longest = Math.max(1, ...top.map((r) => nameWide(r.player, ts(28)) / (col - 18))), px = Math.max(14, Math.floor(28 / longest));
  const most = Math.max(1e-6, ...next.map((r) => Math.max(r.bat, 0) + Math.max(r.ball, 0))), name = nameRoom(next.map((r) => r.player), ts(22), 260), nw = Math.ceil(Math.max(0, ...next.map((r) => numWide(r.text, 22)))) + 4;
  const under = Math.max(name, ...next.map((r) => wide(`${r.how} · ${plural(r.matches, "match")}`, fl(14), 500))) + 4;
  return (
    <div ref={box} data-chart className={`pdx${wide_ && next.length ? " side_" : ""}`} style={{ gridTemplateColumns: wide_ && next.length ? "47fr 53fr" : "minmax(0, 1fr)" }}>
      <div className="pdx-p">{order.map((r) => (
        <div key={r.player} className={`pdx-s s${r.place}${r.mine ? " mine_" : ""}`} title={said(r)}><Disc team={r.team} px={r.place === 1 ? 74 : 62} />
          <div className="pdx-b"><b className="nm">{r.text}</b><PName p={r.player} px={px} />{!d.several && r.times && <small>{r.times}× the usual</small>}<small>{r.how}</small><small>{plural(r.matches, "match")}</small></div></div>))}</div>
      {next.length > 0 && <div className="pdx-n" style={{ ["--cols" as string]: `30px 38px ${Math.ceil(under)}px minmax(0, 1fr) ${nw}px` }}>{next.map((r) => {
        const off = Math.max(0, -Math.min(r.bat, r.ball)), w = (v: number) => `${(100 * Math.max(0, v)) / most}%`;
        return <div key={r.player} className={`pdx-r${r.mine ? " mine_" : ""}`} title={said(r)}><b className="nm k_">{r.place}</b><Disc team={r.team} px={38} /><span className="pdx-w"><PName p={r.player} px={22} /><small>{r.how} · {plural(r.matches, "match")}</small></span>
          <span className="mv-b">{r.bat > 0 && <i className="b_" style={{ width: w(r.bat - (r.ball < 0 ? off : 0)) }} />}{r.ball > 0 && <i className="w_" style={{ width: w(r.ball - (r.bat < 0 ? off : 0)) }} />}{off / most > 0.01 && <i className="off_" style={{ width: w(off) }} />}</span>
          <b className="nm">{r.text}</b></div>; })}</div>}
    </div>
  );
}

// ------------------------------------------------------------------ 83B · the breakouts of the season
const was = (r: ImprovedRow) => `${r.player}, ${r.teams}: ${r.before} before (${plural(r.before_n, "innings", "innings")}), ${r.now} now (${plural(r.now_n, "innings", "innings")})${r.sure ? "" : "; luck alone could do this"}`;
export function Breakouts({ d }: { d: StarsT }) {
  const [box, W0] = useWidth(), W = W0 || 700, across = W < 430 ? 1 : W < 1000 ? 2 : 4, w = (W - 14 * (across - 1)) / across;
  const top = Math.max(1e-6, ...d.cards.flatMap((c) => [Math.abs(c.before_v), Math.abs(c.now_v)])), H = 46, num = ts(14), jump = Math.max(...d.cards.map((c) => numWide(c.jump, ts(20))));
  const tight = w < 260, longest = Math.max(1, ...d.cards.map((c) => nameWide(c.player, ts(25)) / (w - 28 - 44 - (tight ? 12 : 20 + jump)))), px = Math.max(15, Math.floor(25 / longest)), x = (i: number) => w * (i ? 0.7 : 0.3), bw = Math.min(76, w * 0.24), mid = H + num + 6;
  return (
    <div ref={box} data-chart className="bkc" style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))` }}>{d.cards.map((c) => (
      <div key={c.job + c.player} className={`bkc-c ${c.job === "batter" ? "bat_" : "ball_"}${c.mine ? " mine_" : ""}`} title={was(c)}>
        <div className={`bkc-h${tight ? " tight_" : ""}`}><Disc team={c.team} px={44} /><PName p={c.player} px={px} /><small>{c.job}</small><b className="nm" style={{ fontSize: ts(20) }}>{c.jump}</b></div>
        <svg width={w} height={mid + H + num + 8} aria-hidden style={{ maxWidth: "none" }}><line x1={12} x2={w - 12} y1={mid} y2={mid} stroke="#c0cce6" strokeWidth={1.6} strokeDasharray="6 5" />
          {([[c.before_v, c.before], [c.now_v, c.now]] as const).map(([v, t], i) => { const h = Math.max(3, (H * Math.abs(v)) / top), up = v >= 0;
            return <g key={i}><rect x={x(i) - bw / 2} y={up ? mid - h : mid} width={bw} height={h} rx={5} fill={up ? "#4cc3a0" : "#ff7d7d"} opacity={i ? 1 : 0.62} />
              <text x={x(i)} y={up ? mid - h - 6 : mid + h + num * 0.72 + 7} textAnchor="middle" fontFamily="Space Grotesk" fontWeight={700} fontSize={num} fill={up ? "#7fdcae" : "#ff9c96"}>{t}</text></g>; })}</svg>
        <div className="bkc-f"><small>before<br />{plural(c.before_n, "innings", "innings")}</small><small>now<br />{plural(c.now_n, "innings", "innings")}</small></div></div>))}</div>
  );
}

// ------------------------------------------------------------------ 83D · the most improved
export function Improved({ d }: { d: ImprovedT }) {
  const [box, W0] = useWidth(), W = W0 || 700, across = W < 560 ? 1 : 2, w = (W - 16 * (across - 1)) / across, n = Math.max(d.bat.length, d.ball.length);
  const [cut, rest] = useCut(Array.from({ length: n }, (_, i) => i), { wide: [5, 5], part: [5, 5] }), most = Math.max(1e-6, ...d.bat.concat(d.ball).map((r) => r.value));
  const jump = Math.max(...d.bat.concat(d.ball).map((r) => numWide(r.jump, ts(18)))), range = across > 1 ? 0 : Math.max(...d.bat.concat(d.ball).map((r) => wide(`${r.before} to ${r.now}`, fl(15), 500))) + 12;
  const longest = Math.max(1, ...d.bat.concat(d.ball).map((r) => nameWide(r.player, ts(23)) / (w - 24 - 40 - 22 - jump - range))), px = Math.max(15, Math.floor(23 / longest));
  return (
    <div ref={box} data-chart className={`imx${across > 1 ? "" : " one_"}`} style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))` }}>{([["bat_", "Batters", d.bat], ["ball_", "Bowlers", d.ball]] as const).map(([k, title, l]) => (
      <div key={k} className={`imx-l ${k}`}><b className="pn imx-t">{title}</b>{!l.length && <div className="imx-e">Nobody has come on.</div>}{cut.map((i) => l[i] && (
        <div key={l[i].player} className={`imx-r${l[i].mine ? " mine_" : ""}`} title={was(l[i])}><Disc team={l[i].team} px={40} /><span><PName p={l[i].player} px={px} /><small>{l[i].before} to {l[i].now}</small></span><b className="nm" style={{ fontSize: ts(18) }}>{l[i].jump}</b>
          <i style={{ width: `${(100 * l[i].value) / most}%` }} /></div>))}</div>))}
      {rest && <div style={{ gridColumn: "1 / -1" }}>{rest}</div>}
    </div>
  );
}
