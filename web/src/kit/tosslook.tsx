// The toss, and who they beat (the owner's picks of 30 December, design/chart-ideas/README.md): win the toss, bat or bowl (80A) and giants, equals and small fry (79C) in Insights, Score to aim
// for; you and the usual side (80D) in Analytics, Bat or bowl first; did they do what they should (79B) in Rankings, Team ratings. Every number and word comes from the server (server/tosslook.py).
import { useState } from "react";
import type { BesideT, GroupsT, ShouldT, TossHalf, TossRingsT } from "../api";
import { aAn, ab, dayY, f0 } from "../format";
import { Lamp, MatchLink } from "./base";
import { useWidth } from "./charts";
import { fl, lampPx } from "./look";
import { nameWide, numWide, wide } from "./measure";
import { Disc } from "./teamlook";

const GOLD = "#ffcf5a", BLUE = "#6f9dff";
/** The button under lists that start short. */
const All = ({ whole, set, n, said }: { whole: boolean; set: (v: boolean) => void; n: number; said: string }) =>
  <div className="field cutline"><button className="btn quiet sm" onClick={() => set(!whole)}>{whole ? "Show fewer" : `Show all ${n.toLocaleString("en-GB")} matches`}</button>{!whole && <span className="note">{said}</span>}</div>;
/** Whether every one of these sides' names has room; if not, all of them go by their letters. */
const fits = (names: string[], px: number, room: number) => Math.max(0, ...names.map((t) => wide(t, px, 700))) <= room;

// ------------------------------------------------------------------ 80A · win the toss: bat or bowl?
function Ring({ h, who, multi, flat }: { h: TossHalf; who: string; multi: boolean; flat: boolean }) {
  const R = 74, D = 200, c = D / 2, colour = h.key === "first" ? GOLD : BLUE, at = (p: number, r: number): [number, number] => { const a = -Math.PI / 2 + (p / 100) * 2 * Math.PI; return [c + r * Math.cos(a), c + r * Math.sin(a)]; };
  const p = h.pct ?? 0, [x1, y1] = at(0, R), [x2, y2] = at(p, R), u = h.usual;
  return (
    <div className={`trx-w${flat ? " flat_" : ""}`}><svg width={D} height={D} style={{ maxWidth: "none" }} role="img" aria-label={`${who} ${h.name.toLowerCase()}: ${h.pct == null ? "no match yet" : `${f0(h.pct)}% won`}`}>
      <circle cx={c} cy={c} r={R} fill="none" stroke="#24386f" strokeWidth={20} />
      {p >= 99.95 ? <circle cx={c} cy={c} r={R} fill="none" stroke={colour} strokeWidth={20} /> : p > 0 && <path d={`M${x1} ${y1} A${R} ${R} 0 ${p > 50 ? 1 : 0} 1 ${x2} ${y2}`} fill="none" stroke={colour} strokeWidth={20} />}
      {u != null && <line x1={at(u, 58)[0]} y1={at(u, 58)[1]} x2={at(u, 91)[0]} y2={at(u, 91)[1]} stroke="#fff" strokeWidth={5} />}
      <text x={c} y={c + 12} textAnchor="middle" fontFamily="Space Grotesk" fontWeight={700} fontSize={34} fill="#fff">{h.pct == null ? "–" : `${f0(h.pct)}%`}</text></svg>
      <span><b className="pn" style={{ color: h.key === "first" ? GOLD : "#9dbcff" }}>{h.name}</b><b className="nm">{h.record}</b>{multi && <small>won–drawn–lost</small>}{u != null && <small>usual side {f0(u)}%</small>}</span></div>
  );
}
export function TossRings({ d }: { d: TossRingsT }) {
  const [box, W0] = useWidth(), W = W0 || 1100, [whole, setWhole] = useState(false), rows = d.halves.flatMap((h) => h.rows), px = fl(16), num = 25, small = fl(13.5);
  const t = Math.ceil(Math.max(0, ...rows.flatMap((r) => [numWide(r.total == null ? "–" : String(r.total), num), wide(r.word, small, 500)]))) + 4, lamp = lampPx(), fixed = lamp + 38 + 30 + t + 20;
  const across = W >= 820 ? 2 : 1, w = (W - 16 * (across - 1)) / across - 32, least = Math.max(...rows.map((r) => wide(ab(r.opp), px, 700)), wide("lost by 10 wickets", small, 500)), side = w - 214 - fixed >= least, room = (side ? w - 214 : w) - fixed, full = fits(rows.map((r) => r.opp), px, room), n = 5;
  const cut = d.halves.some((h) => h.rows.length > n);
  return (
    <div ref={box} data-chart className="trx"><div className="trx-g" style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))` }}>{d.halves.map((h) => (
      <div key={h.key} className="trx-p"><div className={`trx-t${side ? "" : " under_"}`}><Ring h={h} who={d.who} multi={d.multi} flat={!side} />
        <div className="trx-l" style={{ ["--cols" as string]: `${lamp}px 38px minmax(0, 1fr) ${t}px` }}>{(whole ? h.rows : h.rows.slice(0, n)).map((r) => (
          <MatchLink key={r.id} id={r.id} className="trx-r" title={`${r.opp}, ${dayY(r.date)}: ${r.how}${r.total == null ? "" : `, ${r.total} ${r.word}`}. Open the match`}>
            <Lamp o={r.o} /><Disc team={r.opp} px={38} /><span><b className="t_">{full ? r.opp : ab(r.opp)}</b><small>{r.how}</small></span><span className={`trx-n ${r.o}_`}><b className="nm">{r.total ?? "–"}</b><small>{r.word}</small></span></MatchLink>))}
          {!h.rows.length && <div className="trx-e">No match {h.key === "first" ? "batting first" : d.multi ? "batting second" : "chasing"} yet.</div>}</div></div>
        {(h.facts.length > 0 || (h.key === "first" && d.avg != null)) && <div className="trx-f">{h.facts.map((f) => <div key={f.label}><span>{f.label} <small>v {ab(f.opp)}, {dayY(f.date)}</small></span><b className="nm">{f.score}</b></div>)}
          {h.key === "first" && d.avg != null && <div><span>Average score batting first</span><b className="nm">{d.avg}</b></div>}</div>}</div>))}</div>
      {cut && <All whole={whole} set={setWhole} n={rows.length} said="The last five each way are shown." />}</div>
  );
}

// ------------------------------------------------------------------ 80D · you and the usual side
export function BesideUsual({ d }: { d: BesideT }) {
  const [box, W0] = useWidth(), W = W0 || 1100, wide_ = W >= 900, f = fl(16), them = "usual", me = fits([d.team], f, 150) ? d.team : ab(d.team), end = Math.ceil(Math.max(wide(me, f, 700), wide(them, f, 600))) + 10;
  const name = Math.ceil(Math.max(...d.halves.map((h) => nameWide(h.name, 27)))) + 16, V = d.verdict;
  const bar = (v: number | null, c: string, k: string, px: number) => { const text = v == null ? "no match yet" : `${f0(v)}%`, inside = (v ?? 0) >= 22; return <span className={`bux-b ${k}`}><i style={{ width: `${v ?? 0}%`, background: c }}>{inside && <b className="nm" style={{ fontSize: fl(px) }}>{text}</b>}</i>{!inside && <b className="nm out_" style={{ fontSize: fl(px) }}>{text}</b>}</span>; };
  return (
    <div ref={box} data-chart className={`bux${wide_ ? "" : " under_"}`}><div className="bux-g">{d.halves.map((h, i) => (
      <div key={h.name} className="bux-h" style={{ ["--cols" as string]: `${name}px minmax(0, 1fr) ${end}px` }} title={`${h.name}: ${d.team} ${h.of ? `won ${h.won} of ${h.of} (${f0(h.pct ?? 0)}%)` : "no match yet"}${h.usual == null ? "" : `, the usual side ${f0(h.usual)}%`}`}>
        <span className="bux-n"><b className="pn" style={{ color: i ? "#9dbcff" : GOLD }}>{h.name}</b><small>{h.of ? `${h.won} of ${h.of}` : "not once"}</small></span>
        {bar(h.pct, i ? BLUE : GOLD, "big_", 25)}<b className="bux-w">{me}</b>{h.usual != null && <>{bar(h.usual, "#8d99bd", "low_", 18)}<span className="bux-w">{them}</span></>}</div>))}</div>
      <div className={`bux-v${V.way ? "" : " calm_"}`}><small>if {fits([d.team], 14, 180) ? d.team : ab(d.team)} win the toss</small><b className="pn">{V.do}</b>{V.line && <span>{V.line}</span>}<small>{V.sure}</small></div></div>
  );
}

// ------------------------------------------------------------------ 79C · giants, equals and small fry
export function Groups({ d }: { d: GroupsT }) {
  const [box, W0] = useWidth(), W = W0 || 1100, [whole, setWhole] = useState(false), rows = d.groups.flatMap((g) => g.rows), px = fl(16), small = fl(14.5), how = Math.ceil(Math.max(0, ...rows.map((r) => wide(r.how, small, 500)))) + 4, n = 6, lamp = lampPx();
  const room = (k: number) => (W - 14 * (k - 1)) / k - 24 - 20 - lamp - 38 - 30, long = Math.max(0, ...rows.map((r) => wide(r.opp, px, 700)));
  const across = W >= 720 ? 3 : 1, one = room(across) >= long + how, full = room(across) >= long, cut = d.groups.some((g) => g.n > n);
  return (
    <div ref={box} data-chart className="gfx"><div className="gfx-g" style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))`, ["--cols" as string]: `${lamp}px 38px minmax(0, 1fr)${one ? ` ${how}px` : ""}` }}>{d.groups.map((g) => (
      <div key={g.key} className={`gfx-b ${g.key}_`}><div className="gfx-h"><span><b className="pn">{g.name}</b><small>{g.says}</small></span><b className={`nm ${g.won > g.lost ? "up_" : g.won < g.lost ? "down_" : ""}`} title={g.drawn ? "won–drawn–lost" : "won–lost"}>{g.record}</b></div>
        {(whole ? g.rows : g.rows.slice(0, n)).map((r) => <MatchLink key={r.id} id={r.id} className="gfx-r" title={`${r.opp}, ${dayY(r.date)}: ${r.gap === 0 ? "level with them" : `rated ${Math.abs(r.gap)} ${r.gap > 0 ? "above" : "below"} them`}. Open the match`}>
          <Lamp o={r.o} /><Disc team={r.opp} px={38} /><span><b className="t_">{full ? r.opp : ab(r.opp)}</b>{!one && <small>{r.how}</small>}</span>{one && <small>{r.how}</small>}</MatchLink>)}
        {!g.n && <div className="gfx-e">{g.key === "even" ? "Nobody about as good met yet." : `Nobody ${g.key === "strong" ? "clearly stronger" : "clearly weaker"} met yet.`}</div>}</div>))}</div>
      {cut && <All whole={whole} set={setWhole} n={rows.length} said="The last six in each group are shown." />}</div>
  );
}

// ------------------------------------------------------------------ 79B · did they do what they should?
export function Should({ d }: { d: ShouldT }) {
  const [box, W0] = useWidth(), W = (W0 || 1100) - 24, [whole, setWhole] = useState(false), n = 10, lamp = lampPx(), rows = whole ? d.rows : d.rows.slice(0, n), px = fl(17), small = fl(14);
  const when = Math.ceil(Math.max(...d.rows.map((r) => wide(dayY(r.date), small, 500)))) + 4, long = Math.max(...d.rows.map((r) => wide(r.opp, px, 700))), short = Math.max(...d.rows.map((r) => wide(ab(r.opp), px, 700)));
  const how = Math.ceil(Math.max(wide("what happened", small, 500), ...d.rows.map((r) => wide(r.how, fl(15), 600)))) + 4, tag = Math.ceil(Math.max(0, ...d.rows.map((r) => (r.tag ? wide(r.tag, small, 700) : 0)))) + 4;
  // the date and the words beside each other where the bar keeps at least 260 pixels; under each other where it doesn't
  const flat = W - (38 + long + when + lamp + how + tag + 12 * 6) >= 260, full = flat || W - (38 + Math.max(long, when) + lamp + Math.max(how, tag) + 12 * 4) >= 180, name = Math.ceil(flat ? long : Math.max(full ? long : short, when)) + 4, end = flat ? how : Math.max(how, tag);
  const cols = flat ? `38px ${name}px ${when}px minmax(0, 1fr) ${lamp}px ${how}px ${tag}px` : `38px ${name}px minmax(0, 1fr) ${lamp}px ${end}px`;
  return (
    <div ref={box} data-chart className="shx" style={{ ["--cols" as string]: cols }}><div className="shx-r head_"><i /><i />{flat && <i />}<small>chance of winning before the match</small><i /><small style={flat ? { gridColumn: "span 2" } : undefined}>what happened</small></div>
      {rows.map((r) => { const inside = r.win >= 16; return <MatchLink key={r.id} id={r.id} className="shx-r" title={`${r.opp}, ${dayY(r.date)}: ${aAn(r.text)} ${r.text} chance of winning${d.multi ? ` and ${f0(r.draw)}% of a draw` : ""} before it; ${r.how}. Open the match`}>
        <Disc team={r.opp} px={38} /><span className="shx-n"><b className="t_">{full ? r.opp : ab(r.opp)}</b>{!flat && <small>{dayY(r.date)}</small>}</span>{flat && <small>{dayY(r.date)}</small>}
        <span className="shx-b"><i className={`${r.o}_`} style={{ width: `${r.win}%` }}>{inside && <b className="nm">{r.text}</b>}</i>{r.draw > 0 && <i className="draw_" style={{ width: `${r.draw}%` }} />}{!inside && <b className="nm out_">{r.text}</b>}<em style={{ left: "50%" }} /></span>
        <Lamp o={r.o} /><span className="shx-w"><b>{r.how}</b>{!flat && r.tag && <small className={r.o === "W" ? "up_" : "down_"}>{r.tag}</small>}</span>{flat && <small className={r.o === "W" ? "up_" : "down_"}>{r.tag}</small>}</MatchLink>; })}
      {d.rows.length > n && <All whole={whole} set={setWhole} n={d.rows.length} said={`The last ${n} are shown.`} />}</div>
  );
}
