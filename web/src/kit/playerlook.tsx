// The player page's picked charts (the owner's picks of 23 December, design/chart-ideas/README.md): the ground (22A), five ways
// to go (23A), runs, average and hundreds in one (24B), four questions about every innings (25E) and who finishes the job
// (25H), head to head, four times (26D), where they batted, and how it went (27B), four scoreboards (28E), favourites and
// nightmares (29A); in Insights the bowler's plan (23D), every situation (28G) and the wheel of opponents (29D). Every number
// comes from the server (server/playerlook.py); this only draws it.
import type { AgainstT, Batting, ConvertT, MatchUp, PlaceYear, PlanT, SeasonRow, SituationsT, WalkInT, WaysOutT } from "../api";
import { ab, f1, fmtOf, fmtsOf, fx, plural, rnd, sgn } from "../format";
import { useTheme } from "../theme";
import { Logo, Luck, MatchLink, PName } from "./base";
import { Board, Flip, Gap, useInks } from "./boards";
import { useWidth } from "./charts";
import { WayPic, wayOf } from "./howout";
import { fl, sc } from "./look";
import { inkOn, numWide, under, useFonts, wide } from "./measure";

const th = (n: number) => rnd(n).toLocaleString("en-GB");

// ------------------------------------------------------------------ 22A · the ground
/** All of their runs as a cricket ground: the middle is what they ran, the outfield fours, beyond the rope sixes, each part as
 *  big as its share; beside it each share against the usual batter's in the same places. */
export function Ground({ r }: { r: Batting["runs_from"] }) {
  const [box, W0] = useWidth();
  useFonts();
  const s = r.share, u = r.usual, w8 = r.whole;
  if (!s || !w8) return null;
  const W = Math.max(520, W0 || 640), wideOne = W >= 870, R0 = wideOne ? 178 : 132, cx = R0 + 8, cy = R0 + 12, H = cy * 2;
  const r1 = R0 * Math.sqrt(Math.max(0.02, s.run / 100)), r2 = R0 * Math.sqrt(Math.min(0.995, (s.run + s.four) / 100));
  const X = cx * 2 + 26, bx = wideOne ? X + 330 : X, most = Math.max(s.six, s.four, s.run, u?.six ?? 0, u?.four ?? 0, u?.run ?? 0);
  const rows: [string, number, number, number, string, string, number, number][] = [
    ["Sixes", r.sixes, s.six, w8.six, `${th(r.sixes)} runs, ${plural(r.n6, "six", "sixes")}`, "var(--g6)", cx + (r2 + R0) / 2 * Math.cos(-0.78), cy + (r2 + R0) / 2 * Math.sin(-0.78)],
    ["Fours", r.fours, s.four, w8.four, `${th(r.fours)} runs, ${plural(r.n4, "four")}`, "var(--g4)", cx + (r1 + r2) / 2, cy],
    ["Ran", r.running, s.run, w8.run, `${th(r.running)} ${r.running === 1 ? "run" : "runs"}${wideOne ? " between the wickets" : ""}`, "var(--g1)", cx + r1 * 0.62, cy + r1 * 0.5]];
  const us = [u?.six, u?.four, u?.run], rh = H / 3, small = (v: number) => (v > 0 && v < 10 ? `${f1(v)}%` : `${rnd(v)}%`), usualSaid = (v: number) => (wideOne ? small(v) : `usual ${small(v)}`);
  const bw = Math.max(80, W - bx - 14 - Math.max(numWide(small(most), sc(16)), ...us.map((v) => (v == null ? 0 : numWide(usualSaid(v), sc(16))))));
  return (
    <div ref={box} data-chart><svg className="gnd" width="100%" height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Where their runs come from, as a cricket ground">
      <defs><clipPath id="gnd-o"><circle cx={cx} cy={cy} r={r2} /></clipPath></defs>
      <circle cx={cx} cy={cy} r={R0} fill="#e2b84e" /><circle cx={cx} cy={cy} r={r2} fill="#5fae6d" />
      {Array.from({ length: 5 }, (_, i) => <rect key={i} clipPath="url(#gnd-o)" x={cx - R0 + (i * 2 + 1) * (R0 / 5.5)} y={cy - R0} width={R0 / 5.5} height={R0 * 2} fill="#fff" opacity=".08" />)}
      <circle cx={cx} cy={cy} r={r2} fill="none" stroke="#fff" strokeWidth="3.5" /><circle cx={cx} cy={cy} r={r1} fill="#9ad0a0" stroke="#fff" strokeWidth="2.2" />
      <rect x={cx - 13} y={cy - 46} width="26" height="92" rx="3" fill="#e8d3a4" /><path d={`M ${cx - 10} ${cy - 37} h 20 M ${cx - 10} ${cy + 37} h 20`} stroke="#fff" strokeWidth="2" />
      {rows.map(([name, , sh, whole, said, c, px, py], i) => { const y = rh * (i + 0.5), k = bw / most, v = us[i];
        return (<g key={name}>
          <path d={`M ${px} ${py} L ${X - 30} ${y - 8} H ${X - 8}`} fill="none" stroke={c} strokeWidth="2.2" /><circle cx={px} cy={py} r="4.5" fill={c} stroke="#fff" strokeWidth="2" />
          <text x={X} y={y - (wideOne ? 6 : 14)} className="gnd-n" fill={c}>{name}</text><text x={X} y={y + (wideOne ? 17 : 6)} className="gnd-s">{said}</text>
          <text x={wideOne ? X + 306 : W} y={y + (wideOne ? 8 : -9)} textAnchor="end" className="gnd-p" fill={c}>{whole}%</text>
          <rect x={bx} y={y + (wideOne ? -21 : 15)} width={Math.max(2, sh * k)} height={wideOne ? 18 : 11} rx="4" fill={c} />
          {wideOne && <text x={bx + Math.max(2, sh * k) + 8} y={y - 6} className="gnd-v" fill={c}>{small(sh)}</text>}
          {v != null && <><rect x={bx} y={y + (wideOne ? 2 : 29)} width={Math.max(2, v * k)} height={wideOne ? 18 : 11} rx="4" className="gnd-u" />
            <text x={bx + Math.max(2, v * k) + 8} y={y + (wideOne ? 17 : 39)} className="gnd-v dim">{usualSaid(v)}</text></>}
        </g>); })}
    </svg>
      <div className="legend"><span><i style={{ background: "var(--g4)" }} />their share</span>{u && <span><i className="gnd-ui" />the usual batter in the same places</span>}</div>
      {r.tell && <div className="plain">{r.tell}</div>}</div>
  );
}

// ------------------------------------------------------------------ 23A · five ways to go
const SAID: Record<WaysOutT["rows"][number]["state"], string> = { more: "▲ more, usually", less: "▼ less, usually", bit_more: "▲ a bit more, usually", bit_less: "▼ a bit less, usually", same: "as usual," };
/** A card for each way of getting out: how many times, what share, and whether that's more or less than usual; all of them in
 *  one strip underneath. */
export function WaysOut({ h }: { h: WaysOutT }) {
  const main = h.rows.slice(0, 5), more = h.rows.slice(5), ink = useInks();
  return (
    <div data-chart style={ink}>
      <div className="ways">{main.map((r) => { const k = wayOf(r.way); return (
        <div className={`way${r.n ? "" : " none"}`} key={r.way} style={{ ["--c" as string]: k.c }}><div className="pn way-n">{k.name}</div><WayPic way={r.way} px={104} />
          <b className="nm">{r.n}</b><div className="way-s">{r.n ? `${rnd(r.share)}% of them` : "never"}</div>
          {r.usual != null && <span className={`way-u ${r.state}`}>{SAID[r.state]} {rnd(r.usual)}%</span>}</div>); })}</div>
      <div className="way-b" title={h.rows.filter((r) => r.n).map((r) => `${wayOf(r.way).name}: ${r.n}`).join(" · ")}>{h.rows.filter((r) => r.n).map((r) => (
        <i key={r.way} style={{ flexGrow: r.n, background: wayOf(r.way).c, color: inkOn(wayOf(r.way).c) }}>{r.share >= 6 ? `${rnd(r.share)}%` : ""}</i>))}</div>
      <div className="note">All {plural(h.n, "dismissal")}{more.length ? `, ${more.map((r) => `${r.n} ${r.way}`).join(", ")} among them` : ""}.</div>
      <div className="plain">{h.tell}</div></div>
  );
}

// ------------------------------------------------------------------ 24B · runs, average and hundreds in one
/** Every season: the runs as a bar with a star for each big score, the average above it against the usual batter's that season. */
export function SeasonStack({ rows, star }: { rows: SeasonRow[]; star: string }) {
  const t = useTheme(), [box, W0] = useWidth();
  useFonts();
  const W = Math.max(420, W0 || 900), n = rows.length, x0 = 58, cw = (W - x0 - 6) / Math.max(1, n), bar = Math.min(76, cw * 0.72), topH = 172, barH = 176, starPx = Math.max(12, Math.min(18, cw / 5)), per = Math.max(1, Math.min(3, Math.floor((cw - 4) / starPx)));
  // the bars start low enough that no season's stars reach the average's panel above them
  const tops = Math.max(1, ...rows.map((r) => r.runs)), over = (r: SeasonRow) => { const k = Math.ceil(r.stars / per); return (k > 3 ? 1 : k) * (starPx + 1) + 12 - (1 - r.runs / tops) * barH; };
  const y0 = topH + Math.max(34, 14 + Math.max(...rows.map(over))), H = y0 + barH + 44;
  const most = tops, avgs = rows.flatMap((r) => [r.average ?? 0, r.usual ?? 0]), aMax = Math.max(20, ...avgs) * 1.16;
  const best = rows.reduce((a, r) => (r.runs > a.runs ? r : a), rows[0]!), at = (i: number) => x0 + cw * (i + 0.5), ay = (v: number) => 24 + (1 - v / aMax) * (topH - 62), step = [10, 20, 40, 50, 100, 200, 500, 1000].find((s) => aMax / s < 4.6) ?? 2000;
  const good = under(t.win), bad = under(t.loss), name = sc(Math.max(12, Math.min(20, (cw - 4) / (Math.max(...rows.map((r) => r.season.length)) * 0.44)))), num = sc(Math.max(12, Math.min(17, cw / 3.4))), every = Math.ceil((wide("2033–34", name, 400, "Bebas Neue") + 6) / cw);
  const line = rows.map((r, i) => (r.average == null ? null : `${at(i)} ${ay(r.average)}`)).filter(Boolean).join(" L ");
  const starsOf = (r: SeasonRow, i: number) => { const px = starPx, top = y0 + barH - (r.runs / most) * barH - 8; const rowsOf = Math.ceil(r.stars / per);
    return rowsOf > 3 ? <text key={i} x={at(i)} y={top} textAnchor="middle" className="ss-star" style={{ fontSize: px }}>★ {r.stars}</text>
      : Array.from({ length: rowsOf }, (_, k) => <text key={k} x={at(i)} y={top - k * (px + 1)} textAnchor="middle" className="ss-star" style={{ fontSize: px }}>{"★".repeat(Math.min(per, r.stars - k * per))}</text>); };
  return (
    <div ref={box} data-chart><svg className="ss" width="100%" height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Runs, average and big scores, season by season">
      <rect x="0" y="0" width={W} height={topH} rx="14" className="ss-bg" /><text x="12" y="26" className="ss-t">Average</text><text x="12" y={y0 - 6} className="ss-t">Runs</text>
      {Array.from({ length: Math.floor(aMax / step) }, (_, i) => (i + 1) * step).filter((v) => ay(v) > 44).map((v) => <g key={v}><line x1={x0} x2={W - 6} y1={ay(v)} y2={ay(v)} className="ss-gl" /><text x={x0 - 8} y={ay(v) + 5} textAnchor="end" className="ss-a">{v}</text></g>)}
      {line.includes("L") && <path d={`M ${line}`} className="ss-l" />}
      {rows.map((r, i) => { const up = r.average != null && (r.usual == null || r.average >= r.usual), c = up ? good : bad, h = Math.max(3, (r.runs / most) * barH), y = y0 + barH - h, inside = h > 30 && numWide(th(r.runs), num) < bar - 4;
        const tip = `${r.season}: ${plural(r.runs, "run")} in ${plural(r.innings, "innings", "innings")}, average ${f1(r.average)}${r.usual == null ? "" : ` (the usual batter ${f1(r.usual)})`}, ${plural(r.hundreds, "hundred")} and ${plural(r.fifties, "fifty", "fifties")}`;
        const above = r.average == null || r.usual == null || r.average >= r.usual;
        return (<g key={r.season}><title>{tip}</title>
          {r.average != null && <>{r.usual != null && <><line x1={at(i)} x2={at(i)} y1={ay(r.average)} y2={ay(r.usual)} stroke={c} strokeWidth="6" opacity=".45" /><line x1={at(i) - Math.min(18, cw * 0.32)} x2={at(i) + Math.min(18, cw * 0.32)} y1={ay(r.usual)} y2={ay(r.usual)} className="ss-us" /></>}
            <circle cx={at(i)} cy={ay(r.average)} r="8" fill={c} stroke="var(--tile)" strokeWidth="2" /><text x={at(i)} y={above ? ay(r.average) - 14 : ay(r.average) + 13 + 0.71 * num} textAnchor="middle" className="ss-n" fill={up ? t.win_t : t.loss_t} style={{ fontSize: num }}>{f1(r.average)}</text></>}
          <rect x={at(i) - bar / 2} y={y} width={bar} height={h} rx="6" fill={r === best && n > 1 ? "var(--led)" : "color-mix(in srgb, var(--led) 38%, var(--tile))"} />
          <text x={at(i)} y={inside ? y0 + barH - 10 : y - 8 - (r.stars ? 20 : 0)} textAnchor="middle" className="ss-n" style={{ fontSize: num }} fill={inside ? (r === best && n > 1 ? "var(--led-ink)" : "var(--ink)") : "var(--ink)"}>{th(r.runs)}</text>{starsOf(r, i)}
          {i % every === 0 && <text x={at(i)} y={y0 + barH + 32} textAnchor="middle" className="ss-s" style={{ fontSize: name }}>{r.season}</text>}<rect x={x0 + cw * i} y="0" width={cw} height={H} fill="transparent" /></g>); })}
    </svg>
      <div className="legend"><span><b className="ss-star">★</b> a {star}</span><span><i style={{ background: good }} />average above the usual batter's</span><span><i style={{ background: bad }} />below it</span><span><i className="ln" style={{ background: "var(--ink)" }} />the usual batter that season</span></div></div>
  );
}

// ------------------------------------------------------------------ 25E · four questions about every innings
export function FourQuestions({ c }: { c: ConvertT }) {
  return (
    <div className="bds four" data-chart>{c.rows.map((r) => (
      <Board key={r.ask} title={r.ask} sub={<>{r.what}{c.rows.some((x) => x.t20) && <span className="bd-2">{r.t20 || " "}</span>}</>} foot={r.could ? `${th(r.did)} of ${plural(r.could, "time")}` : "never had the chance yet"}>
        {r.share == null ? <div className="bd-none">–</div> : <Flip v={rnd(r.share)} px={74} label={`${rnd(r.share)} times in 100`} />}
        <div className="bd-s">times in 100</div><hr /><div className="bd-u">{r.usual == null ? "too few to compare with" : `usual ${rnd(r.usual)}`}</div>
        {r.share != null && r.usual != null && <Gap v={rnd(r.share) - rnd(r.usual)} words={["more", "fewer"]} least={r.least ?? undefined} n={r.could} />}</Board>))}</div>
  );
}

// ------------------------------------------------------------------ 25H · who finishes the job?
export function Finishers({ f, player }: { f: NonNullable<ConvertT["finish"]>; player: string }) {
  const most = Math.max(1, ...f.rows.map((r) => r.chances)), teams = f.rows.map((r) => r.team), rows = f.rows;
  const cut = rows.findIndex((r, i) => i > 0 && r.place > rows[i - 1]!.place + 1);     // where the list jumps to its foot
  const usualAt = rows.findIndex((r) => r.share < r.usual), over = (r: (typeof rows)[number]) => sgn(rnd(r.share) - rnd(r.usual));
  const Row = (r: (typeof rows)[number]) => (
    <div className={`fj${r.me ? " me" : ""}`} key={r.place}><span className="fj-p">{r.place}</span><span className="fj-l"><Logo team={r.team} size={28} room={teams} /></span><PName p={r.player} px={18} />
      <span className="fj-b" title={`${r.player}: ${r.done} of ${plural(r.chances, `score of ${f.start}`, `scores of ${f.start}`)} went on to ${f.end}`}><i style={{ width: `${(r.chances / most) * 100}%` }}><u style={{ width: `${(r.done / r.chances) * 100}%` }}>{r.done > most * 0.03 ? r.done : ""}</u></i><small>of {r.chances}</small></span>
      {f.single ? <b className="nm">{rnd(r.share)}%</b> : <span className="fj-o"><b className="nm">{over(r)}</b><small>{rnd(r.share)}%, usual {rnd(r.usual)}%</small></span>}</div>);
  return (
    <div data-chart className={f.single ? undefined : "fjs"}>{rows.map((r, i) => [
      i === usualAt && <div className="fj usual" key="usual"><span /><span /><span className="fj-un">{f.single ? "the usual top-order batter" : "above this line: more often than the usual top-order batter in the same competitions"}</span><span />{f.single ? <b className="nm">{rnd(f.usual)}%</b> : <b className="nm">0</b>}</div>,
      i === cut && i > 0 && <div className="fj-gap" key="gap">…</div>, Row(r)])}
      {f.mine && <div className="note">{player} has had {plural(f.mine.chances, "chance")} here ({f.mine.done} finished): the list starts at {f.least}.</div>}</div>
  );
}

/** Every mark, as the old chart had it: how often they reach 10, 20, 30... beside every batter here. */
export function EveryMark({ rows, extra, name }: { rows: NonNullable<Batting["funnel"]>["rows"]; extra?: string; name?: string }) {
  return (<div className="marks"><div className="glabel">Every mark{name ? ` · ${name}` : ""}: how often an innings gets there</div>
    <div className="mrk" style={{ gridTemplateColumns: `max-content repeat(${rows.length}, minmax(0, 1fr))` }}>
      <span />{rows.map((r) => <b key={r.mark} className={r.highlight ? "on" : ""}>{r.mark}</b>)}
      <small>Them</small>{rows.map((r) => <span key={r.mark} className="tn">{r.pct == null ? "–" : `${rnd(r.pct)}%`}</span>)}
      <small>Everyone</small>{rows.map((r) => <span key={r.mark} className="tn dimn">{r.all_pct == null ? "–" : `${rnd(r.all_pct)}%`}</span>)}</div>
    {extra && <div className="note">{extra}</div>}</div>);
}

// ------------------------------------------------------------------ 26D · head to head, four times
const ASK: Record<MatchUp["by"], string> = { first: "Set it or chase it?", venue: "Home or away?", strength: "Strong or weak sides?", outcome: "Win or lose?" };
const NAME: Record<string, string> = { "Batting first": "Batting first", Chasing: "Chasing", Home: "Home", Away: "Away", "Stronger half": "Stronger sides", "Weaker half": "Weaker sides", Won: "In wins", Lost: "In defeats" };
export function HeadToHeads({ rows }: { rows: MatchUp[] }) {
  const ink = useInks();
  return (
    <div className="hhs" data-chart style={ink}>{rows.map((m) => {
      const of = (l: string) => m.rows.find((r) => r.label === l), order = m.by === "outcome" ? m.pair : m.ahead === m.pair[1] ? [m.pair[1], m.pair[0]] : m.pair;
      const [a, b] = [of(order[0]!), of(order[1]!)], va = a?.value ?? null, vb = b?.value ?? null, rest = m.rows.filter((r) => !m.pair.includes(r.label));
      const share = va == null || vb == null || va + vb === 0 ? 50 : Math.min(72, Math.max(28, (va / (va + vb)) * 100));
      const side = (r: typeof a, l: string, end: boolean) => (<div className={`hh-s${end ? " end" : ""}`}><b className="nm">{r?.value == null ? "–" : f1(r.value)}</b><span><span className="pn">{NAME[l] ?? l}</span><small>{plural(r?.n ?? 0, "innings", "innings")}</small></span></div>);
      return (<div key={m.by} className="hh-w"><div className={`hh ${m.by}`} style={{ ["--at" as string]: `${share}%` }} title={m.rows.map((r) => `${r.label}: ${f1(r.value)} (${r.note})`).join("\n")}>
        <div className="hh-a" />{side(a, order[0]!, false)}<div className="hh-m"><span className="hh-q">{ASK[m.by]}</span>{m.luck && m.ahead ? <Luck m={m.luck} /> : null}</div>{side(b, order[1]!, true)}</div>
        {rest.length > 0 && <div className="note">{rest.map((r) => `${r.label === "Neutral" ? "On neutral ground" : r.label === "Drawn" ? "In draws" : r.label === "Tied" ? "In ties" : r.label}: ${f1(r.value)} in ${plural(r.n ?? 0, "innings", "innings")}`).join(" · ")}</div>}</div>); })}</div>
  );
}

// ------------------------------------------------------------------ 27B · where they batted, and how it went
export function PlaceMap({ years, few }: { years: PlaceYear[]; few: number }) {
  const t = useTheme(), [box, W0] = useWidth();
  useFonts();
  const all = [...new Set(years.flatMap((y) => y.dots.map((d) => d.position)))].sort((a, b) => a - b), W = Math.max(420, W0 || 900), x0 = 84, cw = (W - x0 - 8) / years.length, rh = Math.max(58, Math.min(74, 380 / all.length)), H = all.length * rh + 40;
  const most = Math.max(1, ...years.flatMap((y) => y.dots.map((d) => d.innings))), rMax = Math.min(rh / 2 - 4, cw / 2 - 3, 33), rad = (n: number) => Math.max(12, Math.min(rMax, 13 + (rMax - 13) * Math.sqrt(n / most)));
  const at = (i: number) => x0 + cw * (i + 0.5), py = (p: number) => rh * (all.indexOf(p) + 0.5), good = under(t.win), bad = under(t.loss), grey = under(t.grey);
  const name = sc(Math.max(12, Math.min(20, (cw - 4) / (Math.max(...years.map((y) => y.season.length)) * 0.44)))), every = Math.ceil((wide(years[0]!.season, name, 400, "Bebas Neue") + 6) / cw);
  return (
    <div ref={box} data-chart><svg className="pm" width="100%" height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Where they batted each season, and their average there">
      {all.map((p, i) => <g key={p}><rect x="0" y={i * rh + 2} width={W} height={rh - 4} rx="12" className={i % 2 ? "pm-b alt" : "pm-b"} /><text x="14" y={py(p) + 8} className="pm-p">No. {p}</text></g>)}
      {years.length > 1 && <path d={`M ${years.map((y, i) => `${at(i)} ${py(y.usual)}`).join(" L ")}`} className="pm-l" />}
      {years.map((y, i) => (<g key={y.season}>{y.dots.map((d) => { const r = rad(d.innings), small = d.innings < few || d.average == null || d.usual == null, c = small ? grey : d.average! >= d.usual! ? good : bad, s = d.average == null ? "–" : String(rnd(d.average));
        // the average and, under it, how many innings: both in the middle of the disc with air between them, or the average alone where the disc is too small for two (a figure is 0.71 of its size high)
        const px = Math.max(sc(12), Math.min(sc(18), r * 0.78)), few_ = fl(12), tall = 0.71 * (px + few_) + 4, big = Math.hypot(tall / 2, numWide(s, px) / 2) < r - 1.5, top = py(d.position) - (big ? tall : 0.71 * px) / 2;
        return (<g key={d.position}><title>{`${y.season}, no. ${d.position}: ${plural(d.runs, "run")} in ${plural(d.innings, "innings", "innings")}, ${d.average == null ? "never out" : `average ${f1(d.average)}`}${d.usual == null ? "" : `, the usual batter there ${f1(d.usual)}`}`}</title>
          <circle cx={at(i)} cy={py(d.position)} r={r} fill={c} stroke="var(--tile)" strokeWidth="2.5" /><text x={at(i)} y={top + 0.71 * px} textAnchor="middle" className="pm-n" fill={inkOn(c)} style={{ fontSize: px }}>{s}</text>
          {big && <text x={at(i)} y={top + tall} textAnchor="middle" className="pm-i" fill={inkOn(c)}>{d.innings}</text>}</g>); })}
        {i % every === 0 && <text x={at(i)} y={H - 12} textAnchor="middle" className="ss-s" style={{ fontSize: name }}>{y.season}</text>}</g>))}
    </svg>
      <div className="legend"><span><i style={{ background: good }} />above the usual batter there</span><span><i style={{ background: bad }} />below</span><span><i style={{ background: grey }} />under {few} innings</span><span><i className="ln pm-li" />their usual place</span></div></div>
  );
}

// ------------------------------------------------------------------ 28E · four scoreboards
const NAMES = ["In trouble", "Behind", "Ahead", "On top"], mood = (name: string) => `wk-m wkm${NAMES.indexOf(name)}`;
export function WalkIn({ w, team }: { w: WalkInT; team: string }) {
  const op = w.opening, most = Math.max(0, ...w.boards.map((b) => b?.n ?? 0)), opens = op != null && op.n >= Math.max(5, most), boards = w.boards.some(Boolean);
  const Figures = ({ avg, usual, least, n }: { avg: number | null; usual: number | null; least?: number | null; n: number }) => (<><div className="bd-s">from there they average</div>{avg == null ? <div className="bd-none">not out</div> : <Flip v={f1(avg)} px={62} />}
    <div className="bd-u">{usual == null ? "too few others" : `others ${f1(usual)}`}</div>{avg != null && usual != null && <Gap v={avg - usual} least={Math.max(0.5, least ?? 0)} n={n} />}<hr /></>);
  return (
    <div data-chart>
      <div className={`bds ${!boards && opens ? "one" : opens ? "four five" : "four"}`}>
        {opens && <Board className="wk" foot={<span>nothing on the board</span>}><div className="wk-h"><Logo team={team} size={40} on="dark" fallback /><span><small>opens at</small><b className="nm">0/0</b></span><em className="wk-m">Opening</em></div>
          <Figures avg={op.average} usual={op.usual} least={op.least} n={op.n} /><dl><dt>innings</dt><dd>{op.n}</dd><dt>runs</dt><dd>{th(op.runs)}</dd></dl></Board>}
        {(boards || !opens) && w.boards.map((b, i) => (b == null ? <Board key={i} className="wk none" foot={w.boards.some((x) => x?.means.length) ? <span>{"\u00a0"}</span> : undefined}><div className="wk-h"><em className={mood(NAMES[i]!)}>{NAMES[i]}</em></div><div className="bd-none">never yet</div></Board>
          : <Board key={b.name} className="wk" foot={b.means.map((m) => <span key={m.section}>{b.means.length > 1 ? `${fmtsOf(m.section)} ` : ""}{m.words}</span>)}>
            <div className="wk-h"><Logo team={team} size={40} on="dark" fallback /><span><small>comes in at</small><b className="nm">{b.at}</b></span><em className={mood(b.name)}>{b.name}</em></div>
            <Figures avg={b.average} usual={b.usual} least={b.least} n={b.n} />
            <dl><dt>innings</dt><dd>{b.n}</dd><dt>{w.stars}</dt><dd>{b.stars}</dd><dt>best</dt><dd className="gold"><MatchLink id={b.best.id} className="lk" title={`v ${b.best.opp} (open the match)`}>{b.best.score} from {b.best.at}</MatchLink></dd></dl></Board>))}
      </div>
      {op && !opens && <div className="note">Opening: {op.average == null ? `never out in ${plural(op.n, "innings", "innings")}` : `${f1(op.average)} in ${plural(op.n, "innings", "innings")}`}{op.usual == null ? "" : ` (others who open ${f1(op.usual)})`}.</div>}
      {w.unknown > 0 && <div className="note">{plural(w.unknown, "innings", "innings")} left out: the score when they came in isn't known, or too few sides have been that far down here to say what's good.</div>}
      {w.tell && <div className="plain">{w.tell}</div>}</div>
  );
}

// ------------------------------------------------------------------ 29A · favourites and nightmares
export function Shelves({ a }: { a: AgainstT }) {
  const ink = useInks(), on = (i: number) => a.rows.filter((r) => r.shelf === i).sort((x, y) => (y.ratio ?? 0) - (x.ratio ?? 0)), out = a.rows.filter((r) => r.shelf == null);
  return (
    <div className="ags" data-chart style={ink}>{a.shelves.map((s, i) => (
      <div className={`ag s${i}`} key={s.name}><div className="ag-n"><span className="pn">{s.name}</span><small>{s.says}</small></div>
        <div className="ag-r" data-shelf>{on(i).length ? on(i).map((r) => (
          <div className={`shc${r.innings < a.few ? " pale" : ""}`} key={r.team} title={`${r.team}: ${plural(r.runs, "run")} in ${plural(r.innings, "innings", "innings")}, best ${r.high}, ${plural(r.hundreds, "hundred")} and ${plural(r.fifties, "fifty", "fifties")}; their usual here ${fx(r.own, a.dec)}`}>
            <span className="disc"><Logo team={r.team} size={34} on="light" fallback /></span><span className="shc-t"><span className="pn">{wide(r.team.toUpperCase(), 24, 400, "Bebas Neue") > 150 ? ab(r.team) : r.team}</span><b className="nm">{fx(r.average!, a.dec)}</b></span>
            <small>{plural(r.runs, "run")}, {plural(r.innings, "inns", "inns")}<br />{r.hundreds || !r.fifties ? plural(r.hundreds, "hundred") : plural(r.fifties, "fifty", "fifties")}</small></div>)) : <span className="ag-0">nobody</span>}</div></div>))}
      {out.length > 0 && <div className="note">Never out against: {out.map((r) => `${r.team} (${plural(r.runs, "run")} in ${plural(r.innings, "innings", "innings")})`).join(", ")}.</div>}
      {a.tell && <div className="plain">{a.tell}</div>}</div>
  );
}

// ------------------------------------------------------------------ in Insights
/** 23D: three cards for the three stages of an innings, each with the way out that works on them more than on others. */
export function BowlersPlan({ p }: { p: PlanT }) {
  return (
    <div data-chart><div className="bpl">{p.cards.map((c, i) => (
      <div className="bpc" key={c.name}><div className={`bpc-h h${i}`}><span className="pn">{c.name}</span><small>{c.span}</small></div>
        {c.way ? <><WayPic way={c.way.way} px={118} /><div className="pn bpc-w" style={{ ["--w" as string]: wayOf(c.way.way).c }}>{wayOf(c.way.way).name}</div>
          <div className="bpc-v" style={{ ["--w" as string]: wayOf(c.way.way).c }}><b className="nm">{rnd(c.way.share)}%</b><small>of their wickets here<br />usually {rnd(c.way.usual)}%</small></div>
          <span className={`luck ${c.way.real ? "real" : "luck"}`}>{c.way.real ? "✔ Real" : "could be luck"}</span></> : <div className="bd-none">{c.out ? "no way out stands out" : c.reached ? "never out here yet" : "never got here yet"}</div>}
        <div className="bpc-f">got here {plural(c.reached, "time")}, out here {c.out}{c.way ? <><br />{c.way.n} of {c.out} {c.way.way}</> : null}
          {c.past != null && c.past_usual != null && i < 2 ? <><br />{i ? "goes on to be well set" : "gets past it"} {rnd(c.past * 100)}% of the time, usually {rnd(c.past_usual * 100)}%</> : null}</div></div>))}</div>
      <div className="plain">{p.tell}</div></div>
  );
}

/** 28G: a row of three small scoreboards for each competition: coming in with the side in trouble, about level and on top. */
export function Situations({ s }: { s: SituationsT }) {
  return (
    <div data-chart><div className="sit"><span /><b className="bad">In trouble</b><b>About level</b><b className="good">On top</b>
      {s.rows.map((r) => [<span className="pn sit-n" key={r.section}>{r.section.length > 12 ? fmtOf(r.section) : r.section}</span>, ...r.cells.map((c) => (
        <div className="bd sit-b" key={r.section + c.name}><div className="bd-in"><div className="sit-h"><span>{c.at ? `in at ${c.at}` : "never yet"}</span><span>{plural(c.n, "innings", "innings")}</span></div>
          <div className="sit-v">{c.average == null ? <span className="bd-none">{c.n ? "never out" : "–"}</span> : <Flip v={f1(c.average)} px={44} />}<span>{c.usual != null && <small>others {f1(c.usual)}</small>}{c.average != null && c.usual != null && <Gap v={c.average - c.usual} least={Math.max(0.5, c.least ?? 0)} n={c.n} />}</span></div></div></div>))])}</div>
      {s.tell && <div className="plain">{s.tell}</div>}</div>
  );
}

/** 29D: every opponent a slice: the further it reaches, the better they average against it; the dashed ring is their average. Up to fourteen sides, the ones
 *  met least left out. */
export function Wheel({ a }: { a: AgainstT }) {
  const t = useTheme(), [box, W0] = useWidth();
  useFonts();
  const known = a.rows.filter((r) => r.ratio != null), met = [...known].sort((x, y) => y.innings - x.innings), rows = met.filter((r, i) => i < 14 && (r.innings >= 3 || known.length < 5)).sort((x, y) => y.ratio! - x.ratio!), out_ = known.filter((r) => !rows.includes(r)), n = rows.length;
  if (n < 2) return null;
  const W = Math.max(520, W0 || 900), R0 = Math.min(200, W * 0.2), cx = W / 2, r0 = 46, top = Math.max(1.25, Math.min(2, Math.max(...rows.map((r) => r.ratio!)))), rr = (v: number) => r0 + (R0 - r0) * Math.min(1, v / top), GAP = 47, step = (Math.PI * 2) / n;
  const good = under(t.win), bad = under(t.loss), grey = under(t.grey), mid = under(t.led);
  // the names round the wheel: each at its slice's height, moved apart where two would touch, close to the rim all the same
  const seats = rows.map((r, i) => { const m = (i + 0.5) * step; return { r, i, m, right: Math.sin(m) >= 0, y: -(R0 + 22) * Math.cos(m) }; });
  for (const right of [true, false]) { const list = seats.filter((s) => s.right === right).sort((p, q) => p.y - q.y);
    for (let turn = 0; turn < 60; turn++) for (let k = 1; k < list.length; k++) { const p = list[k - 1]!, q = list[k]!, over = GAP - (q.y - p.y); if (over > 0) { p.y -= over / 2; q.y += over / 2; } } }
  const up = Math.min(-R0, ...seats.map((s) => s.y - 24)), down = Math.max(R0, ...seats.map((s) => s.y + 24)), cy = -up + 6, H = down - up + 12, rim = (y: number) => Math.sqrt(Math.max(0, (R0 + 22) ** 2 - y * y)), ring = rr(1);
  const p = (r: number, an: number) => `${cx + r * Math.sin(an)} ${cy - r * Math.cos(an)}`;
  return (
    <div ref={box} data-chart><svg className="wh" width="100%" height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Their average against each side, as a wheel">
      <circle cx={cx} cy={cy} r={R0} className="wh-b" />
      {seats.map(({ r, i, m, right, y }) => { const a0 = i * step + 0.012, a1 = (i + 1) * step - 0.012, out = rr(r.ratio!), c = r.innings < a.few ? grey : r.shelf === 3 ? bad : r.shelf === 2 ? mid : good, big = a1 - a0 > Math.PI ? 1 : 0, ly = cy + y, lx = cx + (right ? 1 : -1) * Math.max(rim(y), 26);
        const v0 = out - 17, at = Math.abs(v0 - ring) < 13 ? (out > ring ? ring - 15 : v0 - 6) : v0;                       // (the number clear of the dashed ring)
        return (<g key={r.team}><title>{`${r.team}: ${f1(r.average)}, ${plural(r.runs, "run")} in ${plural(r.innings, "innings", "innings")}, ${plural(r.hundreds, "hundred")}`}</title>
          <path d={`M ${p(out, a0)} A ${out} ${out} 0 ${big} 1 ${p(out, a1)} L ${p(r0, a1)} A ${r0} ${r0} 0 ${big} 0 ${p(r0, a0)} Z`} fill={c} />
          <text x={cx + Math.max(r0 + 13, at) * Math.sin(m)} y={cy - Math.max(r0 + 13, at) * Math.cos(m) + 6} textAnchor="middle" className="wh-v" fill={inkOn(c)}>{rnd(r.average!)}</text>
          <foreignObject x={right ? lx : lx - 230} y={ly - 23} width="230" height="46"><div className={`wh-l${right ? "" : " end"}`}><span className="disc"><Logo team={r.team} size={28} on="light" fallback /></span><span><span className="pn">{r.team}</span><small>{plural(r.runs, "run")}, {plural(r.innings, "inns", "inns")}</small></span></div></foreignObject></g>); })}
      <circle cx={cx} cy={cy} r={ring} className="wh-r" /><circle cx={cx} cy={cy} r={r0 - 3} className="wh-c" /><text x={cx} y={cy + 4} textAnchor="middle" className="wh-o">{f1(a.own)}</text><text x={cx} y={cy + 21} textAnchor="middle" className="wh-s">overall</text>
    </svg>{out_.length > 0 && <div className="note">Left off the wheel, met least: {out_.map((r) => `${r.team} (${f1(r.average)} in ${plural(r.innings, "innings", "innings")})`).join(", ")}.</div>}</div>
  );
}
