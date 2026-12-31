// How deep the batting goes, and the free runs given away (the owner's picks of 30 December, design/chart-ideas/README.md): man by man (69E), when the first three fail (69F), whose batting
// goes deepest (69G) and every side's wides and no-balls (71A) on the team page; given and got, game by game (71B) in Insights, A side up close. Every number and word comes from the server
// (server/deepbat.py).
import { useState, type ReactNode } from "react";
import type { DeepestT, DeepFailT, DeepOrderT, FreeRunsT, GivenT } from "../api";
import { ab, dayY, f0, f1, plural, sgn } from "../format";
import { Cut, MatchLink, PName } from "./base";
import { useWidth } from "./charts";
import { fl, ts } from "./look";
import { clearSpot, nameRoom, numWide, wide } from "./measure";
import { Disc } from "./teamlook";

const O: Record<string, string> = { W: "won", L: "lost", D: "drawn", T: "tied", NR: "no result" };
/** A long list of sides that starts with the first `n`, this side always among them: [the ones shown, their button]. */
function useSides<R extends { mine: boolean }>(rows: R[], n = 10): [R[], ReactNode] {
  const [all, setAll] = useState(false), at = rows.findIndex((r) => r.mine);
  if (rows.length <= n + 1) return [rows, null];
  return [all ? rows : at < n ? rows.slice(0, n) : [...rows.slice(0, n - 1), rows[at]!],
    <div className="field cutline" key="cut"><button className="btn quiet sm" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${rows.length}`}</button>{!all && <span className="note">{at < n ? `the first ${n} are shown` : `the first ${n - 1} and your side are shown`}</span>}</div>];
}

// ------------------------------------------------------------------ 69E · how deep does it go, man by man
export function ManByMan({ d }: { d: DeepOrderT }) {
  const [box, W0] = useWidth(), W = W0 || 640, small = W < 480, name = nameRoom(d.rows.map((r) => r.player), ts(20), W * 0.4), most = Math.max(1, ...d.rows.map((r) => Math.max(r.runs ?? 0, r.usual))) * 1.03;
  const yet = wide("hasn't batted yet", fl(14), 500), bar = Math.max(40, W - 24 - 30 - name - (small ? 0 : 52) - 58 - (small ? 3 : 4) * 10), x = (v: number) => (v / most) * bar;
  return (
    <div ref={box} data-chart className="dpo" style={{ ["--cols" as string]: `30px ${name}px minmax(0, 1fr) ${small ? "" : "52px "}58px` }}>
      <div className="dpo-h"><span /><span /><span>runs an innings</span>{!small && <span>usual</span>}<span /></div>
      {d.rows.map((r) => {
        const at = Math.max(r.runs ?? 0, r.usual), own = x(r.runs ?? 0), u = x(r.usual), need = numWide(f0(r.runs ?? 0), 18) + 2;
        const spot = clearSpot([...(own > need + 14 ? [9] : []), ...(own > u + need + 16 ? [u + 8] : []), own + 9, x(at) + 9], need, [u], bar), inside = r.runs != null && spot + need < own; return (
        <div key={r.place} className="dpo-w"><div className={`dpo-r${r.place > d.deep ? " low_" : ""}`} title={r.runs == null ? undefined : `${r.player}: ${plural(r.n, "innings", "innings")} here`}>
          <b className="nm">{r.place}</b><PName p={r.player} px={20} />
          <span className="dpo-b">{r.runs != null && <i className={`${r.state}_`} style={{ width: Math.max(5, x(r.runs)) }}>{inside && <b style={{ paddingLeft: spot }}>{f0(r.runs)}</b>}</i>}
            {r.runs == null ? <small title="hasn't batted yet" style={x(at) + 13 + yet <= bar ? { left: x(at) + 9 } : x(at) - 9 >= yet || x(at) > bar / 2 ? { right: bar - x(at) + 9 } : { left: x(at) + 9 }}>{Math.max(bar - x(at) - 13, x(at) - 9) >= yet ? "hasn't batted yet" : "not yet"}</small> : !inside && <b style={{ left: spot }}>{f0(r.runs)}</b>}<u style={{ left: x(r.usual) }} /></span>
          {!small && <span className="nm us_">{f0(r.usual)}</span>}<b className={`nm df_ ${r.state}_`}>{r.diff == null ? "" : r.diff === 0 ? "level" : sgn(r.diff)}</b></div>
          {r.place === d.deep && r.place < d.rows[d.rows.length - 1]!.place && <div className="dpo-l"><span>{`the batting goes down to no. ${d.deep}`}</span></div>}</div>); })}</div>
  );
}

// ------------------------------------------------------------------ 69F · when the first three fail
export function TopThree({ d }: { d: DeepFailT }) {
  return (
    <div data-chart className="dpf">{d.rows.map((g) => (
      <div key={g.key} className={`dpf-g ${g.key}_`}><div><b className="pn">{g.name}</b><small>{g.word}</small>
        <span className="dpf-w">{g.innings.map((q, i) => <MatchLink key={i} id={q.id} className={`wl ${q.o}`} title={`${q.first} from the first three, ${q.total} all told, v ${q.opp}, ${dayY(q.date)}: ${O[q.o]}`}>{q.o}</MatchLink>)}</span>
        {g.n > g.innings.length && <small>{`the latest ${g.innings.length} of ${g.n}`}</small>}</div>
        <div className="dpf-m">{g.n ? <span><b className="nm">{`${g.won} of ${g.n}`}</b> <small>won</small></span> : <span><b className="pn">not once yet</b></span>}
          <span className="dpf-b">{g.n > 0 && <i style={{ width: `${(100 * g.won) / g.n}%` }} />}{g.usual_win != null && <u style={{ left: `${g.usual_win}%` }} />}</span>
          {g.usual_win != null && <small>{`the usual side wins ${f0(g.usual_win)}%`}</small>}</div>
        <div className="dpf-t"><b className="nm">{f0(g.total)}</b><small>their total</small>{g.usual_total != null && <small>{`usual ${f0(g.usual_total)}`}</small>}</div></div>))}</div>
  );
}

// ------------------------------------------------------------------ 69G · whose batting goes deepest
export function Deepest({ d }: { d: DeepestT }) {
  const [box, W0] = useWidth(), W = W0 || 640, full = nameRoom(d.rows.map((r) => r.team), 22, 999), small = full > W * 0.36, [rows, rest] = useSides(d.rows), name = small ? nameRoom(d.rows.map((r) => ab(r.team)), 22, W * 0.3) : full, most = Math.max(1, ...d.rows.map((r) => r.after)), per = d.one ? "" : "%";
  return (
    <div ref={box} data-chart className="dpd" style={{ ["--cols" as string]: `28px 38px ${name}px minmax(0, 1fr) 62px 56px` }}>
      <div className="dpd-h"><span className="dpd-k"><span><i className="m_" />nos 4 to 7</span><span><i className="t_" />8 to 11</span></span><span>{d.one ? "after the first 3" : "of the usual"}</span><span>first 3</span></div>
      {rows.map((r) => <div key={r.team} className={`dpd-r${r.mine ? " mine_" : ""}`} title={`${r.team}, ${plural(r.n, "innings", "innings")}: ${f0(r.mid)}${per} from nos 4 to 7 and ${f0(r.tail)}${per} from 8 to 11`}>
        <b className="nm">{r.place}</b><Disc team={r.team} px={38} /><b className="pn">{small ? ab(r.team) : r.team}</b>
        <span className="dpd-b"><i className="m_" style={{ width: `${(100 * r.mid) / most}%` }} />{r.tail > 0 && <i className="t_" style={{ width: `max(3px, ${(100 * r.tail) / most}% - 2px)` }} />}</span>
        <b className="nm v_">{f0(r.after) + per}</b><span className="nm">{r.first == null ? "–" : f0(r.first) + per}</span></div>)}{rest}</div>
  );
}

// ------------------------------------------------------------------ 71A · free runs given away
export function FreeRuns({ d }: { d: FreeRunsT }) {
  const [box, W0] = useWidth(), W = W0 || 560, full = nameRoom(d.rows.map((r) => r.team), 22, 999), small = full > W * 0.4, [rows, rest] = useSides(d.rows, 8), name = small ? nameRoom(d.rows.map((r) => ab(r.team)), 22, W * 0.3) : full, most = Math.max(0.1, d.usual, ...d.rows.map((r) => r.value)) * 1.02, per = d.one ? "" : "%";
  if (!d.rows.length) return null;
  return (
    <div ref={box} data-chart className="dpx" style={{ ["--cols" as string]: `38px ${name}px minmax(0, 1fr) 58px`, ["--us" as string]: d.usual / most }}>
      <div className="dpx-h"><span><i className="w_" />wides</span><span><i className="n_" />no-balls</span><span><i className="u_" />{d.one ? `usual ${f1(d.usual)} a match` : "the usual"}</span></div>
      {rows.map((r) => <div key={r.team} className={`dpx-r${r.mine ? " mine_" : ""}`} title={`${r.team}: ${r.note}`}><Disc team={r.team} px={38} /><b className="pn">{small ? ab(r.team) : r.team}</b>
        <span className="dpx-b">{r.wides > 0 && <i className="w_" style={{ width: `${(100 * r.wides) / most}%` }} />}{r.no_balls > 0 && <i className="n_" style={{ width: `max(3px, ${(100 * r.no_balls) / most}% - 2px)` }} />}<u /></span>
        <b className="nm">{(d.one ? f1(r.value) : f0(r.value)) + per}</b></div>)}{rest}</div>
  );
}

// ------------------------------------------------------------------ 71B · given and got, game by game
export function GivenGot({ d, several }: { d: GivenT; several: boolean }) {
  const most = Math.max(1, ...d.rows.flatMap((r) => [r.gave, r.got])), by = d.got - d.gave;
  const Bar = ({ v, side }: { v: number; side: "l_" | "g_" }) => <span className={`dpg-b ${side}`}><b className="nm">{v}</b>{v > 0 && <i style={{ width: `calc(${v / most} * (100% - 44px))` }} />}</span>;
  return (
    <div data-chart className="dpg"><div className="dpg-r head_"><span className="dpg-s l_"><b className="nm">{d.gave.toLocaleString("en-GB")}</b><small>gave away</small></span>
      <span className="dpg-c"><b className="pn">{by === 0 ? "level" : plural(Math.abs(by), "free run")}</b>{by !== 0 && <small>{by > 0 ? "to the good" : "to the bad"}</small>}</span>
      <span className="dpg-s g_"><b className="nm">{d.got.toLocaleString("en-GB")}</b><small>were given</small></span></div>
      <Cut rows={d.rows} wide={[15, 12]} part={[15, 12]}>{(rows) => <>{rows.map((r) => <div key={r.id} className="dpg-r"><Bar v={r.gave} side="l_" />
        <MatchLink id={r.id} className="dpg-m" title={`v ${r.opp}, ${dayY(r.date)}: ${O[r.o]}`}><span className={`wl ${r.o}`}>{r.o}</span><Disc team={r.opp} px={38} /><b className="pn">{r.opp}</b>{several && <small>{r.section}</small>}</MatchLink><Bar v={r.got} side="g_" /></div>)}</>}</Cut></div>
  );
}
