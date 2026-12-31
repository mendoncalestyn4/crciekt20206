// The team page's picked charts (the owner's picks of 23 December, design/chart-ideas/README.md): a side against the average side (33E, F, G, H),
// wins to expect and wins that came (34B), the innings stand by stand (35E), who did the side's work (36F) and how they play (37E, F, G).
// Every number and every word comes from the server (server/teamlook.py); this only draws it.
import { useState } from "react";
import type { AverageT, ExpectedT, IdentityT, InningsT, ShelvesT, TeamBody } from "../api";
import { aAn, ab, dayY, f1, fmtOf, fx, ord, plural, rnd, thou } from "../format";
import { Cut, Logo, MatchLink, PName } from "./base";
import { useInks } from "./boards";
import { useWidth } from "./charts";
import { fl, ts } from "./look";
import { numWide, useFonts, wide } from "./measure";
import { Disc, Plate } from "./teamlook";

/** The two of a pair, each on one line in `room` pixels and both the same size: at `px`, smaller when a name is long. */
/** How long a name is on the board's letters, in times their size. */
const nameEm = (p: string) => wide(p.toUpperCase(), 100, 400, "Bebas Neue") / 100 + p.length * 0.045 + 0.08;
function PairNames({ a, b, px, room }: { a: string; b: string; px: number; room: number }) {
  const full = Math.max(nameEm(a), nameEm(b)), k = ts(100) / 100, size = Math.min(px, room / full / k);
  return <><PName p={a} px={size} style={{ whiteSpace: "nowrap" }} /><PName p={b} px={size} style={{ whiteSpace: "nowrap" }} /></>;
}
/** "Seven": the ladders' title counts them. */
export const numberWord = (n: number) => ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight"][n] ?? String(n);
/** A competition's name where there's little room: "Tests", "ODIs", "IPL". */
const short = (s: string) => (s.length > 12 ? fmtOf(s) : s);

// ------------------------------------------------------------------ 33E · a fight in seven rounds
export function AverageFight({ d, team }: { d: AverageT; team: string }) {
  const ink = useInks();
  return (
    <div data-chart className="sf" style={ink}>
      <div className="sf-h"><span className="sf-p"><Disc team={team} px={62} /><span className="pn" style={{ fontSize: Math.min(46, 330 / (wide(team.toUpperCase(), 100, 400, "Bebas Neue") / 100)) }}>{team}</span></span><b className="nm">{d.score[0]}</b><b className="nm sf-b">{d.score[1]}</b><span className="pn sf-e">The average side</span></div>
      {d.rows.map((r) => (<div className="sf-r" key={r.id}>
        <span className="sf-w" data-z={r.zone}>{ord(r.place)} of {r.of}</span><b className={`nm sf-v${r.won === "mine" ? " win" : ""}`}>{r.mine}</b>
        <span className="sf-n"><b>{r.label}</b><small data-w={r.won}>{r.says}</small></span><b className={`nm sf-v${r.won === "usual" ? " win avg" : ""}`}>{r.usual}</b>
        <span className="sf-t"><Disc team={r.best.team} px={38} title={r.best.team} /><span>best: <b>{r.best.text}</b></span></span></div>))}
    </div>
  );
}

// ------------------------------------------------------------------ 33F · a ladder for each measure
const STEPS = 12;
/** The steps shown of a long ladder: the first ones, those round this side's, and the last. */
function stepsOf(n: number, me: number): number[] {
  if (n <= STEPS) return Array.from({ length: n }, (_, i) => i);
  const keep = new Set([me - 1, me, me + 1, n - 1].filter((i) => i >= 0 && i < n));
  for (let i = 0; keep.size < STEPS; i++) keep.add(i);
  return [...keep].sort((a, b) => a - b);
}
export function SevenLadders({ d, team }: { d: AverageT; team: string }) {
  const ink = useInks();
  return (
    <div data-chart className="ld7" style={{ ...ink, ["--n" as string]: d.rows.length }}>{d.rows.map((r) => {
      const me = r.sides.findIndex(([t]) => t === team), list = stepsOf(r.sides.length, me), cut = list.length < r.sides.length;
      return (<div className="ld7-c" key={r.id}><b className="ld7-n">{r.label}</b><b className="nm">{d.one ? r.mine : r.mine_step}</b><small data-z={r.zone}>{ord(r.place)} of {r.of}</small>
        <div className="ld7-l">{list.map((i, k) => { const [t, v] = r.sides[i]!, own = i === me, line = i >= r.above && (k === 0 ? 0 : list[k - 1]! + 1) <= r.above && r.above > 0; return (
          <div key={t} className={`ld7-s${own ? " own" : ""}${line ? " line" : ""}${k && i > list[k - 1]! + 1 ? " jump" : ""}`} title={`${t}: ${ord(i + 1)} of ${r.of} for ${r.word} (${v})`}>
            {cut && <i>{i + 1}</i>}<Plate team={t} /><span>{ab(t)}</span><b>{v}</b></div>); })}</div></div>); })}</div>
  );
}

// ------------------------------------------------------------------ 33G · strong, middling, weak
const ZONES = [["strong", "Strong"], ["middle", "In the middle"], ["weak", "Weak"]] as const;
export function StrongWeak({ d }: { d: AverageT }) {
  const cols = ZONES.map(([z, name]) => ({ z, name, list: d.tickets.filter((q) => q.zone === z) })), most = Math.max(...cols.map((c) => c.list.length)), many = d.formats.length > 1;
  const kind = Object.fromEntries(d.formats.map((f) => [f.section, f.kind]));
  return (<Cut rows={Array.from({ length: most }, (_, i) => i)} part={[14, 11]} wide={[14, 11]}>{(shown) => (
    <div data-chart className="talk"><div className="talk-in sw">{cols.map((c) => (<div key={c.z} className={`tt-c z-${c.z}`}><div className="sw-h"><span className="pn tt-h">{c.name}</span><small>{d.limits[c.z]}</small></div>
      <svg className="tt-u" viewBox="0 0 280 12" preserveAspectRatio="none" aria-hidden><path d="M2 5 Q 140 12 278 3" /></svg>
      {c.list.slice(0, shown.length).map((q) => (<div key={q.section + q.label} className={`sw-t kf-${many ? kind[q.section] : "none"}`} title={`${q.label} in ${q.section}: ${q.text}, ${ord(q.place)} of ${q.of}`}>{many && <i>{short(q.section)}</i>}<span>{q.label}</span><b>{q.text}</b><b className="sw-p">{ord(q.place)}</b></div>))}
      {!c.list.length && <p>{c.z === "strong" ? "Nothing yet." : c.z === "weak" ? "Nothing here: good." : "Nothing here."}</p>}</div>))}</div>
      <div className="tt-pens" aria-hidden><i /><i /><i /></div></div>)}</Cut>);
}

// ------------------------------------------------------------------ 33H · the same measures in every format
const ACROSS = 5;
export function EveryFormat({ d }: { d: AverageT }) {
  const ink = useInks(), sets = Array.from({ length: Math.ceil(d.formats.length / ACROSS) }, (_, i) => d.formats.slice(i * ACROSS, (i + 1) * ACROSS));
  return (<div data-chart className="efs" style={ink}>{sets.map((fs) => (<div key={fs[0]!.section} className="ef" style={{ ["--n" as string]: fs.length }}><span />{fs.map((f) => <span key={f.section} className="ef-h"><span className="pn">{short(f.section)}</span><small>{plural(f.matches, "match")}</small></span>)}
    {d.rows.map((r) => [<b key={r.id} className="ef-n">{r.label}</b>, ...fs.map((f) => { const c = f.cells[r.id]; if (!c) return <span key={r.id + f.section} className="ef-c none">–</span>;
      const s = c.of > 1 ? 1 - (2 * (c.place - 1)) / (c.of - 1) : 0; return (
        <span key={r.id + f.section} className="ef-c" title={`${r.label} in ${f.section}: ${c.text}, ${c.says}, ${ord(c.place)} of ${c.of}`} style={{ background: `color-mix(in srgb, var(--${s >= 0 ? "win" : "loss"}) ${rnd(10 + 36 * Math.abs(s))}%, var(--tile))` }}>
          <b className="nm">{c.text}</b><small data-w={c.says === "level" ? "" : c.pct > 0 ? "mine" : "usual"}>{c.says}</small><i data-z={c.zone}>{ord(c.place)}</i></span>); })])}</div>))}</div>);
}

// ------------------------------------------------------------------ 34B · what should have happened, and what did
const wonOf = (o: string) => ({ W: "won", L: "lost", D: "drawn", T: "tied" })[o] ?? "no result";
export function WinsExpected({ x }: { x: ExpectedT }) {
  const ink = useInks(), step = x.most <= 14 ? 1 : x.most <= 40 ? 5 : x.most <= 100 ? 10 : x.most <= 250 ? 25 : 50;
  const Bar = ({ v, of, say, kind }: { v: number; of: number; say: string; kind: string }) => <div className="we-b" style={{ width: `${(of / x.most) * 100}%` }}><i className={kind} style={{ width: `${of ? (v / of) * 100 : 0}%` }} /><b className={`nm ${kind}`} style={{ left: `calc(${of ? (v / of) * 100 : 0}% + 12px)` }}>{say}</b></div>;
  return (
    <div data-chart className="we" style={ink}>{x.groups.map((g) => { const gap = g.won - g.expect, tone = Math.abs(gap) < 0.5 ? "par" : gap > 0 ? "over" : "short"; return (
      <div className="we-g" key={g.key}><div className="we-l"><span className="pn">{g.label}</span><small>{g.played ? `${plural(g.played, "match")}: ${([[g.won, "won"], [g.drawn, "drawn"], [g.other, "tied"], [g.lost, "lost"]] as [number, string][]).filter(([n]) => n).map(([n, w]) => `${n} ${w}`).join(", ")}` : "None yet"}</small>
        <div className="we-m">{g.matches.map((m) => <MatchLink key={m.id} id={m.id} className={`we-d o-${m.outcome}`} title={`v ${m.opp}, ${dayY(m.date)}: ${wonOf(m.outcome)} (${aAn(rnd(m.win))} ${rnd(m.win)}% chance to win; ${m.gap ? `${Math.abs(m.gap)} points ${m.gap > 0 ? "stronger" : "weaker"}` : "level"}). Open the match`}><Disc team={m.opp} px={38} /></MatchLink>)}
          {g.sides.slice(0, 10).map((s) => <span key={s.opp} className="we-o" title={`v ${s.opp}: won ${s.won} of ${s.played}, ${f1(s.expect)} to expect`}><Disc team={s.opp} px={38} /><small>{s.won} of {s.played}</small></span>)}
          {g.sides.length > 10 && <small className="we-x">and {plural(g.sides.length - 10, "other side")}</small>}</div></div>
        <div className="we-r">{g.played > 0 && <><Bar v={g.expect} of={g.played} say={`${f1(g.expect)} to expect`} kind="pale" /><Bar v={g.won} of={g.played} say={`${g.won} won`} kind={tone} />
          <div className="we-a">{Array.from({ length: Math.floor(g.played / step) }, (_, i) => (i + 1) * step).map((v) => <span key={v} style={{ left: `${(v / x.most) * 100}%` }}>{v}</span>)}</div>
          {g.by.length > 1 && <div className="we-s">{g.by.map((b) => <span key={b.section}><b>{short(b.section)}</b> {b.won} of {b.played}, {f1(b.expect)} to expect</span>)}</div>}</>}</div></div>); })}</div>
  );
}
/** Under it: the worst defeat by the ratings (the best win is one of its three lines). */
export const WorstDefeat = ({ x }: { x: ExpectedT }) => (x.worst ? <div className="plain">Worst defeat: <MatchLink id={x.worst.id}>{x.worst.text}</MatchLink>.</div> : null);

// ------------------------------------------------------------------ 35E · the innings, stand by stand
export function StandByStand({ s, team }: { s: InningsT; team: string }) {
  const [box, W0] = useWidth(), ink = useInks();
  useFonts();
  const W = Math.max(560, W0 || 1200), end = 124, mine = s.rows.reduce((a, r) => a + r.average, 0), usual = s.rows.reduce((a, r) => a + r.usual, 0), k = (W - end) / Math.max(mine, usual, 1);
  let x = 0, z = 0, sum = 0;
  const cells = s.rows.map((r) => { const c = { r, x, w: r.average * k, z, u: r.usual * k, at: (sum += r.average) }; x += c.w; z += c.u; return c; });
  const say = (r: InningsT["rows"][number]) => (r.gap ? `${r.gap > 0 ? "+" : "−"}${Math.abs(r.gap)}` : "level"), tone = (r: InningsT["rows"][number]) => r.tone || "same";
  // the foot's cards: ten in a line, or five where the tile is narrow or somebody's name wouldn't fit in a tenth of it at the smallest size it may be written in
  const longest = Math.max(0, ...s.rows.flatMap((r) => (r.pair ? [nameEm(r.pair.a), nameEm(r.pair.b)] : []))), ten = W > 1120 && longest * fl(0) <= (W - 63) / 10 - 14, room = (W - (ten ? 63 : 28)) / (ten ? 10 : 5) - 14;
  // (the score at each wicket where there's room for it, from the first on)
  let free = -99;
  const marks = cells.slice(0, -1).filter((c) => { const at = c.x + c.w, w = numWide(`${rnd(c.at)}/${c.r.wicket}`, fl(15)) / 2 + 5; if (at - w < free || at + w > W - end + 40) return false; free = at + w; return true; });
  // (the biggest gaps first: the stand the sentence calls the hole is never the one left without its label because its bar is short; 30 December)
  const gaps: { r: InningsT["rows"][number]; at: number; w: number }[] = [];
  for (const c of [...cells].sort((a, b) => Math.abs(b.r.gap) - Math.abs(a.r.gap))) {
    const w = numWide(say(c.r), fl(14.5)) + 22, at = Math.max(w / 2, (c.x + c.w / 2 + c.z + c.u / 2) / 2);
    if ((c.r.gap || Math.min(c.w, c.u) > 48) && gaps.every((g) => Math.abs(g.at - at) > (g.w + w) / 2 + 5)) gaps.push({ r: c.r, at, w });
  }
  return (
    <div ref={box} data-chart style={ink} className="ss">
      <div className="ss-m">{marks.map((c) => <span key={c.r.wicket} style={{ left: c.x + c.w }}>{rnd(c.at)}/{c.r.wicket}</span>)}</div>
      <div className="ss-b" style={{ height: 230 }}>
        <svg width={W} height={230} aria-hidden>{cells.map((c) => <path key={c.r.wicket} className={`t-${tone(c.r)}`} d={`M ${c.x + 1} 100 H ${c.x + c.w - 1} C ${c.x + c.w - 1} 136 ${c.z + c.u - 1} 136 ${c.z + c.u - 1} 170 H ${c.z + 1} C ${c.z + 1} 136 ${c.x + 1} 136 ${c.x + 1} 100 Z`} />)}</svg>
        {cells.map((c) => (<div key={c.r.wicket} className={`ss-i t-${tone(c.r)}`} title={`${ord(c.r.wicket)} wicket: ${f1(c.r.average)} on average over ${plural(c.r.stands, "stand")} (usual ${f1(c.r.usual)}), best ${c.r.best}`} style={{ left: c.x + 1.5, width: Math.max(2, c.w - 3) }}>
          {c.w > 42 && <small>{ord(c.r.wicket)}</small>}{c.w > 24 && <b style={{ fontSize: c.w > 96 ? 40 : c.w > 56 ? 29 : 18 }}>{rnd(c.r.average)}</b>}</div>))}
        {cells.map((c) => <div key={c.r.wicket} className="ss-u" style={{ left: c.z + 1.5, width: Math.max(2, c.u - 3) }}>{c.u > 28 && <b style={{ fontSize: c.u > 58 ? 24 : 16 }}>{rnd(c.r.usual)}</b>}</div>)}
        {gaps.map((g) => <span key={g.r.wicket} className={`ss-g t-${tone(g.r)}`} style={{ left: g.at }}>{say(g.r)}</span>)}
        <div className="ss-e" style={{ left: x + 13 }}><b className="nm">{s.total}</b><span className="pn" title={team}>{wide(team.toUpperCase(), 24, 400, "Bebas Neue") > end - 14 ? ab(team) : team}</span></div>
        <div className="ss-e low" style={{ left: z + 13 }}><b className="nm">{s.usual}</b><span className="pn">usual</span></div></div>
      <div className={`ss-p${ten ? "" : " five"}`}>{s.rows.map((r) => (<div key={r.wicket} className={`t-${tone(r)}${Math.abs(r.gap) >= 10 ? " far" : ""}`}><span className="pn ss-w" style={{ fontSize: Math.min(22, (22 * room) / Math.max(1, wide(`${ord(r.wicket)} wicket`.toUpperCase(), 22, 400, "Bebas Neue"))) }}>{ord(r.wicket)} wicket</span><small className="ss-v">{say(r) === "level" ? "as usual" : `${Math.abs(r.gap)} ${r.gap > 0 ? "better" : "short"}`}</small>
        {r.pair ? <><PairNames a={r.pair.a} b={r.pair.b} px={18} room={room} /><small>{plural(r.pair.runs, "run")}</small><small>in {plural(r.pair.stands, "stand")}</small><small>best {r.pair.best}</small></> : <small className="ss-0">the cards don't say who</small>}</div>))}</div>
    </div>
  );
}

// ------------------------------------------------------------------ 36F · carried it, helped, hardly seen
const SHELF = [["carried", "Carried it"], ["helped", "Helped"], ["seen", "Hardly seen"]] as const;
export function Shelves({ s }: { s: ShelvesT }) {
  const [all, setAll] = useState(false), some = { carried: 12, helped: 16, seen: 15 };
  const long = SHELF.some(([k]) => s.rows.filter((r) => r.shelf === k).length > some[k]);
  return (<>
    <div data-chart className="shs">{SHELF.map(([k, name], i) => { const list = s.rows.filter((r) => r.shelf === k), shown = all ? list : list.slice(0, some[k]); return (
      <div key={k} className={`sh sh-${k}`}><div className="sh-n"><span className="pn">{name}</span><small>{s.limits[i]}</small></div><div className={`sh-l${i === 2 ? " low" : ""}`}>
        {shown.map((r) => (<div key={r.player} className={`sh-t${r.bat ? "" : " ball"}`} title={`${r.player}: ${fx(r.share, 1)}% of the side's work, ${r.did} in ${plural(r.matches, "match")}`}>{i < 2 ? <><b className="nm">{rnd(r.share)}%</b><span><PName p={r.player} px={20} /><small>{[...r.did.split(" · "), plural(r.matches, "match")].map((x) => x.replace(/ /g, "\u00a0")).join(" · ")}</small></span></> : <><PName p={r.player} px={17} /><small>{fx(r.share, 1)}% · {r.matches}</small></>}</div>))}
        {shown.length < list.length && <small className="sh-x">and {plural(list.length - shown.length, "other")}</small>}{!list.length && <small className="sh-x">Nobody.</small>}</div></div>); })}</div>
    <div className="legend sh-key"><span><i />mostly with the bat</span><span><i className="ball" />mostly with the ball</span><span>hardly seen: the share of the work, and the matches they played</span></div>
    {long && <div className="field cutline"><button className="btn quiet sm" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${s.rows.length}`}</button></div>}
  </>);
}

/** Under it, a click away: everybody's matches, runs and wickets with their shares of each, sorted by a click on a column. */
export function AllShares({ c }: { c: NonNullable<TeamBody["contribution"]> }) {
  const [key, setKey] = useState<"runs" | "wickets" | "matches" | "player">("runs");
  const rows = [...c.shares].sort((a, b) => (key === "player" ? a.player.localeCompare(b.player) : b[key] - a[key] || (key === "runs" ? b.wickets - a.wickets : b.runs - a.runs) || a.player.localeCompare(b.player)));
  const head = (k: typeof key, label: string, right = true) => <th className={`${right ? "r " : ""}sortable${key === k ? " on" : ""}`} tabIndex={0} aria-sort={key === k ? (k === "player" ? "ascending" : "descending") : undefined} onClick={() => setKey(k)}
    onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setKey(k); } }} title={`Sort by ${label.toLowerCase()}`}>{label}{key === k ? " ▾" : ""}</th>;
  return (<details className="more"><summary>Every player, all the figures</summary><Cut rows={rows}>{(shown) => (
    <table className="c"><thead><tr>{head("player", "Player", false)}{head("matches", "Mat")}{head("runs", "Runs")}<th className="r">Of the runs</th>{head("wickets", "Wkts")}<th className="r">Of the wickets</th></tr></thead>
      <tbody>{shown.map((r) => <tr key={r.player}><td><PName p={r.player} px={15} /></td><td className="r"><span className="tn dimn">{r.matches}</span></td><td className="r"><span className="tn">{thou(r.runs)}</span></td><td className="r"><span className="tn dimn">{fx(r.run_share, 1)}%</span></td>
        <td className="r"><span className="tn">{thou(r.wickets)}</span></td><td className="r"><span className="tn dimn">{fx(r.wicket_share, 1)}%</span></td></tr>)}</tbody></table>)}</Cut></details>);
}

// ------------------------------------------------------------------ 37E · the identity card
/** On one line while it's 26px or more there, else on two or three, as big as its longest word lets it ("TRINIDAD & TOBAGO STARS" ran over both sides of its card, 30 December). */
const nameSize = (team: string) => { const px = (x: string, room: number) => room / ((wide(x.toUpperCase(), 100, 400, "Bebas Neue") / 100) * 1.08), one = px(team, 176); return one >= 26 ? Math.min(38, one) : Math.min(29, ...team.split(" ").map((x) => px(x, 150))); };
export function IdentityCard({ d, team, scope }: { d: IdentityT; team: string; scope: string }) {
  const top = d.card.slice(0, 2), rest = d.card.slice(2);
  return (
    <div data-chart className="id"><div className="id-h"><span className="pn">Identity card</span><b>{scope}</b></div>
      <div className="id-b"><div className="id-f"><div className="id-c"><Logo team={team} size={124} on="light" fallback /><span className="pn" style={{ fontSize: nameSize(team) }}>{team}</span></div><div className="id-m"><small>{d.matches === 1 ? "match" : "matches"}</small><b className="nm">{d.matches}</b></div></div>
        <div className="id-r">{top.map((w, i) => (<div key={w.id} className="id-w"><span><small>{i ? "and" : "first of all"}</small><span className="pn">{w.called}</span></span><span className="id-s"><b className="nm">{w.mine}</b><small>{w.word}, the average side {w.usual} · {w.place}</small></span></div>))}
          <div className="id-o">{rest.map((w) => <div key={w.id}><small>{w.label}</small><b className="nm">{w.mine}</b><small>average {w.usual}</small><b className={w.plain ? "" : "odd"}>{w.called}</b></div>)}</div></div></div></div>
  );
}

// ------------------------------------------------------------------ 37F · one side, a style for each format
export function WaysByFormat({ d }: { d: IdentityT }) {
  return (<div data-chart className="wf">{d.formats.map((f) => (<div key={f.section} className={`wf-c kf-${f.kind}`}><div className="wf-h"><span className="pn">{short(f.section)}</span><b>{plural(f.matches, "match")}</b></div>
    {f.ways.map((w) => <div key={w.id} className="wf-w"><span className="pn">{w.called}</span><b className="nm">{w.mine}</b><span><b>{w.word}</b><small>{w.place}, average {w.usual}</small></span></div>)}
    {f.rest.length > 0 && <div className="wf-w rest"><span className="pn">{f.ways.length ? "Otherwise like most sides" : "Like most sides"}</span>{f.rest.map((w) => <span key={w.id}><b>{w.mine} {w.word}</b><small>average {w.usual}</small></span>)}</div>}</div>))}</div>);
}

// ------------------------------------------------------------------ 37G · more or less than the others
export function MoreOrLess({ d, team }: { d: IdentityT; team: string }) {
  const ink = useInks(), level = 1.5;
  return (<div data-chart className="ml" style={ink}>{d.ways.map((w) => { const top = Math.max(w.value, w.average, 1e-9), far = Math.abs(w.pct) >= 8, says = Math.abs(w.pct) < level ? "the same" : `${rnd(Math.abs(w.pct))}% ${w.pct > 0 ? "more" : "fewer"}`; return (
    <div key={w.id} className={`ml-r${far ? " far" : ""}`} title={`${w.label}: ${team} ${w.mine}, the average side ${w.usual}`}><span className="ml-n">{w.label}</span>
      <div className="ml-b"><span><i style={{ width: `calc((100% - 66px) * ${w.value / top})` }} /><b className="nm">{w.mine}</b></span><span className="avg"><i style={{ width: `calc((100% - 66px) * ${w.average / top})` }} /><b className="nm">{w.usual}</b></span></div>
      <span className="pn ml-s">{says}</span></div>); })}</div>);
}
