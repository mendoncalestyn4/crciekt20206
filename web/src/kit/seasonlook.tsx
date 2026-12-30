// The season's picked charts (the owner's picks of 23 December, design/chart-ideas/README.md): the calendar remade (42E), a series in scenes (43B),
// the poster of a season (44D, 44E), when it says 70%, is it 70%? (45A) and the biggest surprises (45C). Every number comes from the server.
import { useRef, useState } from "react";
import { Link } from "react-router";
import type { CalBar, CalMonth, HowSureT, PosterT, Result, Series } from "../api";
import { ab, day, dayY, f1, fmtOf, plural, rnd, wdl } from "../format";
import { Logo, MatchLink, Name, PName } from "./base";
import { Flip, useInks } from "./boards";
import { useWidth } from "./charts";
import { fl } from "./look";
import { numWide, wide } from "./measure";
import { savePicture, slugOf } from "./savepic";
import { Disc, Plate } from "./teamlook";

const short = (s: string) => (s.length > 12 ? fmtOf(s) : s);

// ------------------------------------------------------------------ 42E · the season calendar
const DAYS = ["M", "T", "W", "T", "F", "S", "S"];
/** The bar over the calendar: what was played, and each competition's own record. */
export function SeasonBar({ bar, team }: { bar: CalBar; team: string }) {
  const all = bar.won == null;
  return (
    <div className="csb"><span className="csb-t">{!all && <Disc team={team} px={46} />}<span className="pn">{all ? "Every team" : team} {bar.when}</span></span>
      <span className="csb-n">{(bar.played > 0 || !bar.left) && <><b className="nm">{bar.played}</b> played</>}{!all && bar.played > 0 && <><b className="nm good_">{bar.won}</b> won{bar.drawn ? <><b className="nm">{bar.drawn}</b> drawn</> : null}{bar.other ? <><b className="nm">{bar.other}</b> tied or no result</> : null}<b className="nm bad_">{bar.lost}</b> lost</>}{bar.left ? <><b className="nm next_">{bar.left}</b> to come</> : null}</span>
      <span className="csb-p">{bar.sections.map((x) => <span key={x.section} className={`kf-${x.kind}`} title={x.section}>{short(x.section)} <b className="nm">{x.won == null ? x.played : wdl(x.won, x.drawn ?? 0, x.lost ?? 0)}</b></span>)}</span></div>
  );
}
/** One month of it: its heading the colour of its record, each match on its day (the opponent's badge and the format), and its series added up at the foot. */
export function MonthCard({ mo, keep, today, all }: { mo: CalMonth; keep: string; today?: string; all?: boolean }) {
  const coming = mo.coming ?? [], left = Object.values(mo.days).flat().filter((c) => c.kind === "UP").length + coming.reduce((a, c) => a + c.n, 0), tone = all ? (mo.played ? "every" : "none_") : mo.played ? (mo.won > mo.lost ? "good_" : mo.lost > mo.won ? "bad_" : "even_") : left || coming.length ? "next_" : "none_";
  const rec = (w: number, d: number, l: number) => wdl(w, d, l), chip = (c: CalMonth["days"][string][number], i: number) => {
    const inner = c.kind === "N" ? <b>{c.text}</b> : <>{c.opp ? <Plate team={c.opp} /> : null}<b>{c.code}</b></>, cls = `mc-c o-${c.kind}`;
    return c.id ? <Link key={i} to={`/matches/${c.id}${keep}`} className={cls} title={c.tip}>{inner}</Link> : <span key={i} className={cls} title={c.tip}>{inner}</span>; };
  return (
    <div className={`mc ${tone}`}><div className="mc-h"><span className="pn">{mo.name}</span><small>{mo.year}</small>{mo.best && <i title="The best month: most wins over defeats">★ best</i>}{mo.mark && <i title="Part of this season's tournament, played just outside its months">{mo.mark}</i>}
      <b className="nm">{all ? (mo.played ? plural(mo.played, "match") : "no cricket") : mo.played ? rec(mo.won, mo.drawn ?? 0, mo.lost) : left ? `${left} to come` : tone === "next_" ? "to come" : "no cricket"}</b></div>
      {mo.extra && mo.extra.length > 0 && <div className="mc-x">{mo.extra.map((c) => <Link key={c.id} to={`/matches/${c.id}${keep}`} className={`mc-c o-${c.kind}`} title={c.tip}>{c.text}</Link>)}</div>}
      <div className="mc-g">{DAYS.map((d, i) => <span key={i} className="mc-w">{d}</span>)}{Array.from({ length: mo.first }, (_, k) => <span key={`e${k}`} />)}
        {Array.from({ length: mo.days_in }, (_, k) => { const d = k + 1, chips = mo.days[String(d)] ?? [], iso = `${mo.key}-${String(d).padStart(2, "0")}`; return <span key={d} className={`mc-d${iso === today ? " now_" : ""}`} title={iso === today ? "The latest match in your career" : undefined}>{chips.length ? chips.map(chip) : d}</span>; })}</div>
      {mo.foot?.length || coming.length ? <div className="mc-f">{(mo.foot ?? []).map((f) => (
        <span key={f.opp + f.name} className={f.won > f.lost ? "good_" : f.lost > f.won ? "bad_" : "even_"} title={`${f.opp ? `v ${f.opp}: ` : ""}${f.name} ${rec(f.won, f.drawn, f.lost)}${f.other ? `, ${f.other} tied or no result` : ""}`}>{f.opp ? <Plate team={f.opp} /> : <Logo comp={f.comp} size={28} />}<span>{(mo.foot?.length ?? 0) > 2 ? f.code : short(f.name)}</span><b className="nm">{rec(f.won, f.drawn, f.lost)}</b></span>))}
        {coming.map((c) => <span key={c.text} className="next_" title={c.text}>{c.opp ? <Plate team={c.opp} /> : null}<span>{c.name}</span><small>{c.where}</small></span>)}</div> : null}</div>
  );
}

// ------------------------------------------------------------------ 43B · the series in scenes
const inns = (list: Result["ours"]) => list.map((i) => `${i.runs}${i.all_out ? "" : `/${i.wkts}`}${i.declared ? "d" : ""}`).join(" & ") || "–";
/** A panel for every match of a series, the winner's colour on it: both scores, who won and by how much, the player who did it, and the series score after it. */
export function SeriesScenes({ s, team, keep }: { s: Pick<Series, "opp" | "matches" | "progress" | "stars" | "story">; team: string; keep: string }) {
  const ink = useInks(), of = Math.max(s.matches.length, ...s.matches.map((m) => m.of ?? 0)), n = s.matches.length, wide_ = of <= 5;
  const after = (i: number) => { const p = s.progress[i]!, lead = p.won > p.lost ? team : p.won < p.lost ? s.opp : "", last = i === n - 1 && s.story.complete; return lead ? `${lead} ${last ? "win the series" : "lead"}` : last ? "the series is drawn" : "level"; };
  return (
    <div data-chart className={`scn${wide_ ? " line_" : ""}`} style={{ ...ink, ["--n" as string]: wide_ ? of : 4 }}>
      {s.matches.map((m, i) => { const w = m.counts ?? (m.outcome === "W" || m.outcome === "L" ? m.outcome : ""), p = s.progress[i]!, drawn = s.matches.slice(0, i + 1).filter((x) => !(x.counts ?? (x.outcome === "W" || x.outcome === "L"))).length, star = s.stars?.[i]; return (
        <Link key={m.id} to={`/matches/${m.id}${keep}`} className={`scn-c ${w === "W" ? "mine_" : w === "L" ? "theirs_" : "none_"}`} title="Open the match"><span className="scn-h"><span className="pn">Match {m.no ?? i + 1}</span><small>{day(m.date)}</small></span>
          <span className="scn-b">{([[team, m.ours, w === "W"], [s.opp, m.theirs, w === "L"]] as const).map(([t, list, won]) => <span key={t} className={`scn-s${won ? " won_" : ""}`}><Disc team={t} px={38} /><b className={`nm${list.length > 1 ? " two2" : ""}`}>{inns(list)}</b>{won && <em>won</em>}</span>)}
            <b className="scn-r">{m.result}</b>{star && <small>Player of the match: {star.player.replace(" ", "\u00a0")}{star.text ? `, ${star.text}` : ""}</small>}</span>
          <span className="scn-f"><b className="nm">{p.won}–{p.lost}</b><small>{after(i)}{drawn ? ` (${drawn} drawn)` : ""}</small></span></Link>); })}
      {Array.from({ length: of - n }, (_, i) => <span key={`n${i}`} className="scn-c next_"><span className="scn-h"><span className="pn">Match {n + i + 1}</span></span><span className="scn-b"><span className="scn-0">to come</span></span></span>)}</div>
  );
}

// ------------------------------------------------------------------ 44D, 44E · the poster
const Star = () => <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden><path d="M12 1.6 15 8.9l7.8.6-6 5.1 1.9 7.6L12 18l-6.7 4.2 1.9-7.6-6-5.1 7.8-.6Z" fill="#ffd76a" /></svg>;
/** The same scatter on every drawing: colour, place and turn of each piece of confetti. */
const BITS = Array.from({ length: 34 }, (_, i) => ({ x: (i * 37.7 + 11) % 100, y: (i * 23.3 + 5) % 96, r: (i * 47) % 180, c: ["#ffd76a", "#9db8ff", "#ffffff"][i % 3]!, s: 5 + (i % 4) }));
export function Poster({ p }: { p: PosterT }) {
  const box = useRef<HTMLDivElement>(null), [saving, setSaving] = useState(false), many = p.panels.length > 0, r = p.record, cards = p.cards.filter((c) => many || !c.foot), foot = many ? [] : p.cards.filter((c) => c.foot), half = Math.ceil(cards.length / 2);
  const save = () => { if (!box.current || saving) return; setSaving(true); savePicture(box.current, slugOf(`${p.team} ${p.title} poster`)).catch(() => null).finally(() => setSaving(false)); };
  const Record = ({ x, px }: { x: PosterT["record"]; px: number }) => <span className="po-r">{([["Won", x.won], ...(x.drawn ? [["Drawn", x.drawn]] : []), ["Lost", x.lost], ...(x.tied ? [["Tied", x.tied]] : []), ...(x.no_result ? [["No result", x.no_result]] : [])] as [string, number][]).map(([k, v]) => <span key={k}><Flip v={v} px={px} /><small>{k}</small></span>)}</span>;
  const Card = ({ c }: { c: PosterT["cards"][number] }) => { const body = <><small className="po-k">{c.name}</small><b className="nm" style={{ fontSize: Math.min(35, (35 * 176) / numWide(c.big, 35)) }}>{c.big}</b>{c.who && (c.player ? <PName p={c.who} px={18} /> : <Name p={c.who} px={18} />)}<small>{c.sub}</small></>; return c.id && !c.player ? <MatchLink id={c.id} className="po-c">{body}</MatchLink> : <span className="po-c">{body}</span>; };
  const fit = (s: string, room: number, px: number) => Math.min(px, room / (wide(s.toUpperCase(), 100, 400, "Bebas Neue") / 100 + s.length * 0.05));
  return (<>
    <div ref={box} data-chart className="po"><span className="po-x" aria-hidden>{BITS.map((b, i) => <i key={i} style={{ left: `${b.x}%`, top: `${b.y}%`, width: b.s * 1.4, height: b.s, background: b.c, transform: `rotate(${b.r}deg)` }} />)}</span>
      <div className="po-in">
        {many ? <><div className="po-top"><Disc team={p.team} px={78} /><span className="pn po-t" style={{ fontSize: fit(p.title, 900, 84) }}>{p.title}</span><b>{[plural(r.played, "match"), `${r.won} won`, r.drawn ? `${r.drawn} drawn` : "", r.tied ? `${r.tied} tied` : "", `${r.lost} lost`, r.no_result ? `${r.no_result} no result` : ""].filter(Boolean).join(", ")}</b></div>
          <div className="po-ps">{p.panels.map((x) => (<div key={x.section} className={`po-p kf-${x.kind}`}><span className="po-ph pn">{short(x.section)}</span><Record x={x.record} px={43} />{x.player && <><span className="po-st"><Star /> {p.star_name} <Star /></span><PName p={x.player} px={36} /><b className="po-l">{x.line}</b></>}
            <span className="po-rows">{x.rows.map((q) => <span key={q.name}><span><small>{q.name}</small><PName p={q.player} px={16} /></span><b className="nm">{q.big}</b></span>)}</span></div>))}</div>
          <div className="po-cs">{cards.filter((c) => !["runs", "wickets", "score", "bowling"].includes(c.key)).map((c) => <Card key={c.key} c={c} />)}{p.star && <span className="po-c"><small className="po-k">{p.star_name}, all together</small><PName p={p.star.player} px={24} /><small>{p.star.line}</small></span>}</div></>
          : <div className="po-one"><div className="po-side">{cards.slice(0, half).map((c) => <Card key={c.key} c={c} />)}</div>
            <div className="po-mid"><Disc team={p.team} px={84} /><span className="pn po-t" style={{ fontSize: fit(p.title, 440, 76) }}>{p.title}</span><Record x={r} px={54} /><small>{r.win_pct == null ? `played ${r.played}` : `won ${r.won + r.lost + r.drawn < 5 ? r.won : `${rnd(r.win_pct)}%`} of ${r.won + r.lost + r.drawn}${r.tied + r.no_result ? " with a result" : ""}`}</small>
              {p.star && <><span className="po-st"><Star /> {p.star_name} <Star /></span><PName p={p.star.player} px={Math.min(64, fit(p.star.player, 440, 96) / 1.45)} style={{ whiteSpace: "nowrap" }} /><b className="po-l">{p.star.line}</b><small>{p.star.more}</small><small>{p.star.points}</small></>}</div>
            <div className="po-side">{cards.slice(half).map((c) => <Card key={c.key} c={c} />)}</div></div>}
        {foot.length > 0 && <div className="po-cs">{foot.map((c) => <Card key={c.key} c={c} />)}</div>}
        {p.matches.length > 0 && !many && <div className="po-m">{p.matches.map((m) => <MatchLink key={m.id} id={m.id} title={`v ${m.opp}, ${dayY(m.date)}`}><Disc team={m.opp} px={38} /><i className={`o-${m.o}`}>{m.o}</i></MatchLink>)}</div>}
        {p.sides.length > 0 && !many && <div className="po-m">{p.sides.slice(0, 14).map((s) => <span key={s.opp} title={`v ${s.opp}: won ${s.won} of ${s.played}`}><Disc team={s.opp} px={38} /><small>{ab(s.opp)}</small><b className="nm">{s.won} of {s.played}</b></span>)}</div>}
        {p.game && <MatchLink id={p.game.id} className="po-g"><span><small className="po-k">{p.game_name}</small><span className="pn">{p.game.title}</span></span><span className="po-w"><b>{p.game.why}</b><small>{p.game.rank}</small></span><span className="po-10"><b className="nm">{p.game.rating}</b><small>out of 10</small></span></MatchLink>}
      </div></div>
    <div className="field" style={{ marginTop: 10 }}><button className="btn sm" onClick={save}>{saving ? "Saving…" : "Save the poster as a picture"}</button></div>
  </>);
}

// ------------------------------------------------------------------ 45A · when it says 70%, is it 70%?
/** Where each dot's number stands: in the dot when it fits there, or else beside, over or under it, wherever it touches the fewest other dots, their stems and the numbers placed before.
 *  ("100%" was cut at both sides of a small dot, and the one next to it had its own on the line down to the dashes: 30 December.) `at`: its middle, null for in the dot. */
export function dotWords<D extends { x: number; y: number; r: number; w: number; from: number }>(dots: D[], [x0, y0, x1, y1]: [number, number, number, number]): (D & { at: [number, number] | null })[] {
  type Box = [number, number, number, number];
  const apart = (a: Box, b: Box) => a[2] <= b[0] || b[2] <= a[0] || a[3] <= b[1] || b[3] <= a[1], said: Box[] = [];
  return dots.map((d) => {
    if (d.w + 8 <= 2 * d.r) return { ...d, at: null };
    const box = ([x, y]: [number, number]): Box => [x - d.w / 2 - 2, y - 8, x + d.w / 2 + 2, y + 8];
    const all: [number, number][] = [[d.x + d.r + 6 + d.w / 2, d.y], [d.x - d.r - 6 - d.w / 2, d.y], [d.x, d.y - d.r - 12], [d.x, d.y + d.r + 13]];
    const bad = (p: [number, number]) => { const b = box(p); return dots.reduce((n, o) => n + (apart(b, [o.x - o.r - 1, o.y - o.r - 1, o.x + o.r + 1, o.y + o.r + 1]) ? 0 : 3)
      + (apart(b, [o.x - 3, Math.min(o.y, o.from), o.x + 3, Math.max(o.y, o.from)]) ? 0 : 1), 0) + said.reduce((n, q) => n + (apart(b, q) ? 0 : 3), 0) + (b[0] < x0 || b[1] < y0 || b[2] > x1 || b[3] > y1 ? 2 : 0); };
    const at = all.reduce((a, b) => (bad(b) < bad(a) ? b : a));
    said.push(box(at));
    return { ...d, at };
  });
}

export function HowSure({ h }: { h: HowSureT }) {
  const [box, W0] = useWidth(), ink = useInks(), W = Math.max(320, W0 || 760), H = 420, L = 62, B = 58, T = 30, top = Math.max(1, ...h.groups.map((g) => g.games));
  const lo = Math.min(50, ...h.groups.map((g) => Math.floor(g.did / 10) * 10)), hi = Math.min(100, Math.max(90, ...h.groups.map((g) => Math.ceil(Math.max(g.said, g.did) / 10) * 10)));
  // (the chart's own box has room for the biggest dot at 0%, 100% and 50%: they lay on the numbers under it and on the words above it, 29 December)
  const P = 34, R = W - 16, sx = (R - L - 2 * P) / (hi - 50), sy = (H - T - B - 2 * P) / (hi - lo), X = (v: number) => L + P + (v - 50) * sx, Y = (v: number) => H - B - P - (v - lo) * sy;
  const ticks = Array.from({ length: (hi - lo) / 10 + 1 }, (_, i) => lo + i * 10), yL = Y(50 - P / sx), yR = Y(hi + P / sx);          // (where the dashed line meets the box's two sides)
  const placed = dotWords(h.groups.map((g, i) => {
    const x = X(g.said), y = Y(g.did), gap = Math.min(...h.groups.map((o, k) => (k === i ? 1e9 : Math.hypot(X(o.said) - x, Y(o.did) - y))));
    return { g, x, y, from: Y(g.said), r: Math.max(9, Math.min(17 + 13 * Math.sqrt(g.games / top), gap / 2 - 1)), w: numWide(`${rnd(g.did)}%`, 15.5) };          // (two that are close never lie over each other)
  }), [L, T, R, H - B]);
  return (
    <div className="hs" data-chart style={ink}><div ref={box} className="hs-c"><svg width={W} height={H} role="img" aria-label="How sure the site was, and how often it was right">
      <path className="hs-up" d={`M ${L} ${yL} L ${R} ${yR} V ${T} H ${L} Z`} /><path className="hs-dn" d={`M ${L} ${yL} L ${R} ${yR} V ${H - B} H ${L} Z`} />
      {ticks.map((v) => <g key={v}><line className="hs-l" x1={L} x2={R} y1={Y(v)} y2={Y(v)} /><text x={L - 12} y={Y(v) + 5} textAnchor="end">{v}%</text></g>)}
      {Array.from({ length: (hi - 50) / 10 + 1 }, (_, i) => 50 + i * 10).map((v) => <text key={v} x={X(v)} y={H - B + 24} textAnchor="middle">{v}%</text>)}
      <line className="hs-e" x1={L} y1={yL} x2={R} y2={yR} />
      <text className="hs-g" x={L} y={T - 12}>▲ above the line: won more than it said</text><text className="hs-b" x={R} y={T - 12} textAnchor="end">▼ below it: won less</text><text className="hs-a" x={(L + W) / 2} y={H - 8} textAnchor="middle">how sure the site was →</text>
      {placed.map(({ g, x, y, r }) => <g key={g.name} className={`g-${g.tone}`}><title>{`It said ${g.name} (${f1(g.said)}% on average) in ${plural(g.games, "game")}: the favourite won ${g.right}, ${f1(g.did)}%`}</title>
        <line x1={x} x2={x} y1={Y(g.said)} y2={y} /><circle cx={x} cy={y} r={r} /></g>)}
      {placed.map(({ g, x, y, at }) => <g key={g.name} className={`g-${g.tone}`}><text x={at ? at[0] : x} y={(at ? at[1] : y) + 5.5} textAnchor="middle" style={at ? { fill: "var(--ink)" } : undefined}>{rnd(g.did)}%</text></g>)}
    </svg></div>
    <div className="hs-t"><div><b>It said</b><b>It happened</b><span /></div>{h.groups.map((g) => <div key={g.name} className={`g-${g.tone}`}><b className="nm">{g.name}</b><b className="nm hs-v">{rnd(g.did)}%</b><small>{g.right} of {g.games}</small></div>)}</div>
    <div className="legend hs-k">{([["fair", "as often as it said, give or take luck"], ["off", "a little out: luck can still do that"], ["wrong", "too sure or not sure enough"]] as const)
      .filter(([k]) => h.groups.some((g) => g.tone === k)).map(([k, w]) => <span key={k} className={`g-${k}`}><i className="dot" style={{ background: "var(--g)" }} />{w}</span>)}</div></div>
  );
}

// ------------------------------------------------------------------ 45C · the biggest surprises
export function Surprises({ h }: { h: HowSureT }) {
  // (the last column as wide as its longest: "New South Wales lost" ran back over the bar; the letters where the name would take too much)
  const ink = useInks(), end = (t: string) => Math.ceil(Math.max(wide(`${t} won`, fl(14), 700), wide(`${t} lost`, fl(14), 700))) + 30, me = end(h.team) <= 190 ? h.team : ab(h.team);
  return (<div data-chart className="su" style={{ ...ink, ["--end" as string]: `${end(me)}px` }}>{h.wrong.map((x, i) => { const them = 100 - x.mine, fav = x.mine >= 50; return (
    <MatchLink key={x.id} id={x.id} className="su-r"><b className="nm su-n">{i + 1}</b><Disc team={x.opp} px={44} /><span><span className="pn">{fmtOf(x.section).replace(/s$/, "")} v {x.opp}</span><small>{dayY(x.date)}</small></span>
      <span className="su-b"><i style={{ flexGrow: x.mine }} className={fav ? "mine_" : "dim_"}>{fav ? `${h.team} ${rnd(x.mine)}%` : `${rnd(x.mine)}%`}</i><i style={{ flexGrow: them }} className={fav ? "dim_" : "theirs_"}>{fav ? `${rnd(them)}%` : `${x.opp} ${rnd(them)}%`}</i></span>
      <em className={x.won ? "good_" : "bad_"}>{me} {x.won ? "won" : "lost"}</em></MatchLink>); })}</div>);
}
