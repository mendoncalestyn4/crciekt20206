// Insights: a side up close (the owner's picks of 23 December for analysis, design/chart-ideas/README.md): who broke each run (17B), what happens next (17D),
// one player or the whole team (19C), the rank season by season (20D), this season against last (21H) and batting depth's eleven steps (22E).
// Every number and every word comes from the server (server/upclose.py); this only draws it.
import type { ChainsT, HeroesT, NextT, OneMatch, PlacesT, StepsT, TwoSeasonsT } from "../api";
import { day, dayY, f0, fmtOf, fx, ord, plural, rnd } from "../format";
import { useTheme } from "../theme";
import { Cut, MatchLink, PName } from "./base";
import { useInks } from "./boards";
import { useWidth } from "./charts";
import { numWide, under } from "./measure";
import { Disc } from "./teamlook";

const short = (s: string) => (s.length > 12 ? fmtOf(s) : s);
const tone = (o: string) => (o === "W" ? "w_" : o === "L" ? "l_" : "d_");
const said = (m: OneMatch) => `${m.o === "W" ? "Won" : m.o === "L" ? "Lost" : m.o === "T" ? "Tied" : "Drawn"} v ${m.opp}, ${fmtOf(m.section)}, ${dayY(m.date)}`;

// ------------------------------------------------------------------ 17B · who broke each run?
/** A chain for every run: a link for each match, and the broken one is the match that ended it, with who did it. */
export function RunChains({ c }: { c: ChainsT }) {
  const ink = useInks();
  return (
    <div data-chart className="rch" style={ink}>{c.rows.map((r) => { const show = r.matches.length > 9 ? r.matches.slice(-8) : r.matches, cut = r.matches.length - show.length; return (
      <div key={r.start + r.o} className={`rch-r ${tone(r.o)}`}><b className="nm">{r.n}</b><span className="rch-w"><b>{r.o === "W" ? "wins" : "defeats"} in a row</b><small>{r.start.slice(0, 4) === r.end.slice(0, 4) ? day(r.start) : dayY(r.start)} – {dayY(r.end)}</small></span>
        <span className="rch-c" data-shelf>{cut > 0 && <em>+{cut}</em>}{show.map((m) => <MatchLink key={m.id} id={m.id} className={`rch-l ${tone(m.o)}`} title={said(m)}><Disc team={m.opp} px={38} /></MatchLink>)}
          {r.by && <><svg className="rch-x" width="14" height="40" viewBox="0 0 14 40" aria-hidden><path d="M9 3 L3 14 L11 20 L4 28 L8 37" /></svg><MatchLink id={r.by.id} className={`rch-l broken ${tone(r.by.o)}`} title={said(r.by)}><Disc team={r.by.opp} px={38} /></MatchLink></>}</span>
        <span className="rch-e">{r.by ? <><b>{r.by.headline || r.by.result}</b><small>{fmtOf(r.by.section)} v {r.by.opp}, {dayY(r.by.date)}</small></> : <><b>Still going</b><small>the latest match is part of it</small></>}</span></div>); })}</div>
  );
}

// ------------------------------------------------------------------ 17D · what happens next?
export function NextOne({ n }: { n: NextT }) {
  const ink = useInks();
  return (
    <div data-chart className="nxt" style={ink}>{n.sides.map((s) => { const most = Math.max(1, ...s.lasted), all = Math.max(1, s.tally[0] + s.tally[1] + s.tally[2]); return (
      <div key={s.o} className={`nxt-s ${tone(s.o)}`}><b className="pn">{s.title}</b><div className="nxt-h"><b className="nm">{s.pct == null ? "–" : `${rnd(s.pct)}%`}</b><span>{s.n + s.tied > 0 ? <><b>{s.says}</b><small>{s.same} of {plural(s.n, "time")}{s.tied ? `, ${s.tied} tied` : ""}</small></>
        : <><b>{s.lasted.some((v) => v > 0) ? "nothing after it yet" : `no ${s.o === "W" ? "win" : "defeat"} yet`}</b><small>{s.lasted.some((v) => v > 0) ? `the latest match is their first ${s.o === "W" ? "win" : "defeat"}` : "so nothing to go by"}</small></>}</span></div>
        {s.matches.length > 0 ? <div className="nxt-m">{s.matches.map((m) => <MatchLink key={m.id} id={m.id} className={`nxt-o ${tone(m.o)}`} title={said(m)}><Disc team={m.opp} px={38} /></MatchLink>)}</div>
          : s.n > 0 && <div className="nxt-b">{([["w_", s.tally[0], "won"], ["d_", s.tally[1], "drawn or tied"], ["l_", s.tally[2], "lost"]] as const).map(([c, v, w]) => (v ? <i key={w} className={c} style={{ flexGrow: v }} title={`${v} ${w}`}>{v / all > 0.07 ? `${v} ${v / all > 0.2 ? w : ""}` : ""}</i> : null))}</div>}
        {s.lasted.some((v) => v > 0) && <><small className="nxt-t">how long the runs lasted</small><div className="nxt-l">{s.lasted.map((v, i) => <span key={i}><b className="nm">{v ? `${v}×` : "–"}</b><i style={{ height: v ? Math.max(5, (v / most) * 62) : 0 }} /><small>{i === s.lasted.length - 1 ? `${i + 1} or more` : plural(i + 1, "match")}</small></span>)}</div></>}</div>); })}</div>
  );
}

// ------------------------------------------------------------------ 19C · one player, or the whole team?
/** The colours of the slices: your side's gold and blue first, then ones that tell apart. */
const HUES = ["#1f9e8f", "#c2536b", "#7b5cc4", "#d17a1f", "#5e8a34", "#4a6ea9", "#a3622a", "#8a5a94"];
export function HeroRing({ h }: { h: HeroesT }) {
  const t = useTheme(), ink = useInks(), hues = [under(t.led), under(t.blue), ...HUES], R0 = 128, r0 = 76, c = 140;
  const slices = [...h.players.flatMap((p, i) => (h.each ? Array.from({ length: p.n }, () => ({ n: 1, who: p.player, c: hues[i]! })) : [{ n: p.n, who: p.player, c: hues[i]! }])), ...(h.rest ? [{ n: h.rest, who: `${h.more} more players`, c: "#8b97ad" }] : []), ...(h.others ? (h.each ? Array.from({ length: h.others }, () => ({ n: 1, who: "not one of theirs", c: "" })) : [{ n: h.others, who: "not one of theirs", c: "" }]) : [])];
  const all = slices.reduce((a, s) => a + s.n, 0), at = (r: number, a: number) => `${(c + r * Math.sin(a)).toFixed(2)} ${(c - r * Math.cos(a)).toFixed(2)}`;
  let from = 0;
  const label = `the top one won ${rnd(h.top)}%`, spot = Math.max(0, Math.min(1, h.even));
  return (
    <div data-chart className="hro" style={ink}><svg viewBox={`0 0 ${2 * c} ${2 * c}`} role="img" aria-label={h.tell}>
      {slices.map((s, i) => { const a0 = (from / all) * Math.PI * 2, a1 = ((from += s.n) / all) * Math.PI * 2, gap = all > 1 ? 0.012 : 0, b0 = a0 + gap, b1 = Math.max(b0 + 0.004, a1 - gap), big = b1 - b0 > Math.PI ? 1 : 0;
        return slices.length === 1 ? <circle key={i} cx={c} cy={c} r={(R0 + r0) / 2} fill="none" stroke={s.c} strokeWidth={R0 - r0} /> : <path key={i} className={s.c ? undefined : "none_"} style={s.c ? { fill: s.c } : undefined} d={`M ${at(R0, b0)} A ${R0} ${R0} 0 ${big} 1 ${at(R0, b1)} L ${at(r0, b1)} A ${r0} ${r0} 0 ${big} 0 ${at(r0, b0)} Z`}><title>{`${s.who}${s.n > 1 ? `: ${s.n}` : ""}`}</title></path>; })}
      <text x={c} y={c + 4} textAnchor="middle" className="hro-n">{h.heroes}</text><text x={c} y={c + 27} textAnchor="middle" className="hro-s">different heroes</text><text x={c} y={c + 45} textAnchor="middle" className="hro-s">in {plural(h.wins, "win")}</text></svg>
      <div className="hro-l">{h.players.map((p, i) => <div key={p.player}><i style={{ background: hues[i] }} /><PName p={p.player} px={16} /><b className="nm">{p.n}</b><small>{p.did.filter(Boolean).join(" · ")}{p.n > p.did.length ? " (the latest)" : ""}</small></div>)}
        {h.more > 0 && <div><i style={{ background: "#8b97ad" }} /><span className="pn">{plural(h.more, "more player")}</span><b className="nm">{h.rest}</b><small /></div>}
        {h.others > 0 && <div className="dim_"><i className="none_" /><span className="pn">Not one of theirs</span><b className="nm">{h.others}</b><small>the award went to the other side, or wasn't given</small></div>}
        <div className="hro-g"><span className="hro-k" style={{ left: `${spot * 100}%`, transform: `translateX(-${spot * 100}%)` }}>{label}</span><span className="hro-b"><u style={{ left: `${spot * 100}%` }} /></span><span className="hro-e"><small>one player wins them all</small><small>the whole team</small></span></div></div></div>
  );
}

// ------------------------------------------------------------------ 20D · the rank, season by season
function PlaceCard({ c }: { c: PlacesT["cards"][number] }) {
  const [box, W0] = useWidth(), W = Math.max(240, W0 || 360), H = 176, L = 46, B = 24, T = 20, of = Math.max(8, ...c.rows.map((r) => r.place ?? 0)), w = Math.min(104, (W - L) / c.rows.length), Y = (p: number) => T + ((p - 1) / of) * (H - T - B), foot = H - B, every = Math.ceil(c.rows.length / Math.max(1, Math.floor((W - L) / 42)));
  const col = c.place <= Math.ceil(c.of / 4) ? "good_" : c.place <= Math.ceil(c.of / 2) ? "mid_" : "bad_", marks = [1, Math.round(of / 2), of].filter((v, i, a) => a.indexOf(v) === i);
  return (
    <div className="plc-c"><div className="plc-h"><span><b className="pn">{short(c.section)}</b><span className={`plc-n ${col}`}><b className="nm">{c.place}</b><span><small>{ord(c.place).replace(/\d+/, "")}</small><small>of {c.of}</small></span></span></span>
      <span className="plc-w">{c.above ? <span className="bad_"><Disc team={c.above.team} px={38} /><span><b>{c.above.team}</b><small>▲ {plural(c.above.points, "point")} to catch</small></span></span> : <span className="good_"><span><b>Nobody above</b><small>top of the table</small></span></span>}
        {c.below && <span className="good_"><Disc team={c.below.team} px={38} /><span><b>{c.below.team}</b><small>▼ {plural(c.below.points, "point")} behind</small></span></span>}</span></div>
      <div ref={box}><svg width={W} height={H} role="img" aria-label={`${c.section}: ${c.rows.map((r) => `${r.season} ${r.place ?? "–"}`).join(", ")}`}>
        {marks.map((v) => <g key={v}><line x1={L} x2={W} y1={Y(v)} y2={Y(v)} /><text x={L - 7} y={Y(v) + 5} textAnchor="end">{ord(v)}</text></g>)}
        {c.rows.map((r, i) => { const last = i === c.rows.length - 1, x = L + i * w + 1.5; return r.place == null ? null : <g key={r.season}><title>{`${r.season}: ${ord(r.place)} of ${r.of}${last ? " now" : ""}`}</title><rect x={x} width={Math.max(2, w - 3)} y={Y(r.place)} height={Math.max(4, foot - Y(r.place))} rx={4} className={last ? "now_" : r.place === 1 ? "one_" : undefined} />
          {(r.place === 1 || last) && w > 15 && <text x={x + (w - 3) / 2} y={Y(r.place) - 5} textAnchor="middle" className={`v${last ? " now_" : ""}`}>{r.place}</text>}</g>; })}
        {c.rows.map((r, i) => (i % every === 0 && (i === 0 || c.rows.length - 1 - i >= every * 0.6) || i === c.rows.length - 1 ? <text key={r.season} x={L + (i + 0.5) * w} y={H - 5} textAnchor="middle">’{r.season.slice(2, 4)}</text> : null))}</svg></div></div>
  );
}
export function PlaceCards({ p }: { p: PlacesT }) {
  const ink = useInks();
  return <Cut rows={p.cards} wide={[6, 6]} part={[6, 6]}>{(cards) => <div data-chart className="plc" style={{ ...ink, ["--n" as string]: Math.min(3, cards.length) }}>{cards.map((c) => <PlaceCard key={c.section} c={c} />)}</div>}</Cut>;
}

// ------------------------------------------------------------------ 21H · this season against last
export function SeasonPairs({ p }: { p: TwoSeasonsT }) {
  const ink = useInks();
  return (
    <div data-chart className="spr" style={ink}>{p.parts.map((x) => { const most = Math.max(1, ...x.rows.flatMap((r) => [r.now, r.before])); return (
      <div key={x.what} className={x.what === "runs" ? "one_" : "two_"}><div className="spr-h"><b className="pn">{x.what === "runs" ? "Runs" : "Wickets"}</b><span><i />{p.now}</span><span><i className="was" />{p.before}</span></div>
        {x.rows.length === 0 && <div className="plain">Nobody yet.</div>}{x.rows.map((r) => (
          <div key={r.player} className="spr-r" title={`${r.player}: ${f0(r.now)} in ${plural(r.innings, "innings")} (${p.now}), ${f0(r.before)} in ${plural(r.innings_before, "innings")} (${p.before})`}><PName p={r.player} px={16} style={{ textAlign: "right" }} />
            <span className="spr-b"><span><i style={{ width: `${(r.now / most) * 78}%` }} /><b className="nm">{f0(r.now)}</b></span><span className="was"><i style={{ width: `${(r.before / most) * 78}%` }} /><b className="nm">{f0(r.before)}</b></span></span>
            <em className={r.new ? "" : r.change > 0 ? "good_" : r.change < 0 ? "bad_" : ""}>{r.new ? "new" : r.change ? `${r.change > 0 ? "▲" : "▼"} ${f0(Math.abs(r.change))}` : "same"}</em></div>))}</div>); })}</div>
  );
}

// ------------------------------------------------------------------ 22E · batting depth: the eleven steps
export function ElevenSteps({ s }: { s: StepsT }) {
  const ink = useInks(), t = useTheme(), [box, W0] = useWidth(), W = Math.max(640, W0 || 1200), H = 330, B = 56, T = 74, gap = 6, w = (W - gap * 2) / 11, top = Math.max(...s.rows.map((r) => Math.max(r.share, r.usual))) * 1.1, Y = (v: number) => T + (1 - v / top) * (H - T - B), foot = H - B;
  const x = (p: number) => (p - 1) * w + (p > 3 ? gap : 0) + (p > 7 ? gap : 0), good = under(t.win), bad = under(t.loss);
  return (
    <div ref={box}><svg data-chart className="stp" style={ink} width={W} height={H} role="img" aria-label={s.rows.map((r) => `No. ${r.position}: ${fx(r.share, 1)}%, usually ${fx(r.usual, 1)}%`).join("; ")}>
      {s.groups.map((g) => { const a = x(g.start), z = x(g.end) + w; return <g key={g.name}><rect x={a} width={z - a} y={0} height={foot} rx={13} className="stp-g" /><text x={a + 13} y={34} className="stp-n">{g.name}</text><text x={z - 13} y={33} textAnchor="end" className="stp-v">{rnd(g.share)}%</text><text x={z - 13} y={53} textAnchor="end" className="stp-s">average side {rnd(g.usual)}%</text></g>; })}
      {s.rows.map((r) => { const more = r.share >= r.usual, c = more ? good : bad, a = x(r.position), h = Math.max(3, foot - Y(r.share)), lab = `${fx(r.share, 1)}%`, up = Math.min(Y(r.share), Y(r.usual)) - 8, pw = numWide(lab, 17) + 10; return (
        <g key={r.position}><title>{`No. ${r.position}: ${fx(r.share, 1)}% of the runs in ${plural(r.innings, "innings")}, the average side ${fx(r.usual, 1)}%`}</title><rect x={a + w * 0.1} width={w * 0.8} y={foot - h} height={h} rx={8} fill={c} /><line x1={a + w * 0.03} x2={a + w * 0.97} y1={Y(r.usual)} y2={Y(r.usual)} className="stp-u" />
          <rect x={a + w / 2 - pw / 2} y={up - 16} width={pw} height={21} rx={5} className="stp-k" /><text x={a + w / 2} y={up} textAnchor="middle" className="stp-p" style={{ fill: t.dark ? (more ? t.win : t.loss) : c }}>{lab}</text>
          <text x={a + w / 2} y={foot + 26} textAnchor="middle" className="stp-o">No. {r.position}</text><text x={a + w / 2} y={foot + 46} textAnchor="middle" className="stp-s">{r.says}</text></g>); })}</svg></div>
  );
}
