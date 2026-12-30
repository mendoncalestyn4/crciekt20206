// The title race's two picked charts (the owner's picks of 30 December, design/chart-ideas/README.md): who wins the title, on the match day you pick (56F), and one side's road to the trophy,
// game by game (56G). Every chance and word comes from the server (server/racelook.py).
import { useEffect, useState } from "react";
import type { RoadStop, TitleRaceT, TrophyRoadT } from "../api";
import { ab, day, dayY, plural, rnd } from "../format";
import { useTheme } from "../theme";
import { Lamp, MatchLink } from "./base";
import { useWidth } from "./charts";
import { fl, floor } from "./look";
import { nameWide, numWide, wide } from "./measure";
import { Cup, Disc } from "./teamlook";

const GOLD = "#d49a1c", BLUES = ["#1c6fa5", "#30599f", "#17766f", "#54508f"], LINES = ["#2f9e95", "#3f7fe0", "#8a63d2", "#4b9e55", "#d0693a", "#c2578f", "#7d8fb3", "#a08a25"];
/** A chance as it's said: never a certainty it isn't, and 0% only for a side that is out. */
const said = (v: number | null | undefined, out = false) => (v == null ? "–" : out ? "0%" : v < 0.5 ? "<1%" : v >= 100 ? "100%" : v >= 99.5 ? ">99%" : `${rnd(v)}%`);
type P = [number, number];
/** A line through these points with no corners, never above or below the two it joins. */
const smooth = (p: P[]) => p.map(([x, y], i) => { if (!i) return `M${x} ${y}`; const [a, b] = p[i - 1]!, m = (a + x) / 2; return `C${m} ${b} ${m} ${y} ${x} ${y}`; }).join(" ");

// ------------------------------------------------------------------ 56F · who wins the title?
export function WhoWins({ d, pick, right }: { d: TitleRaceT; pick: string; right: string }) {
  const n = d.days.length, [at, setAt] = useState(n - 1), [whole, setWhole] = useState(false), [box, W0] = useWidth(), W = W0 || 1200;
  useEffect(() => { setAt(n - 1); }, [d, n]);
  const i = Math.min(at, n - 1), D = d.days[i]!, over = d.champions.length > 0 && i === n - 1, colour = new Map(d.sides.map((s, k) => [s.team, s.team === pick ? GOLD : LINES[k % LINES.length]!]));
  const gone = (s: TitleRaceT["sides"][number]) => s.out != null && s.out <= i, now = (s: TitleRaceT["sides"][number]) => s.chance[i] ?? null;
  const top = (s: TitleRaceT["sides"][number]) => s.chance.slice(0, i + 1).reduce<[number, number]>((b, v, k) => (v != null && v > b[0] ? [v, k] : b), [-1, 0]);
  // the likeliest first; the sides that are out after them, the last to go first, then by the best they had
  const order = [...d.sides].sort((a, b) => Number(gone(a)) - Number(gone(b)) || (gone(a) ? b.out! - a.out! : (now(b) ?? -1) - (now(a) ?? -1)) || top(b)[0] - top(a)[0] || a.team.localeCompare(b.team));
  const words = (s: TitleRaceT["sides"][number]) => { const x = gone(s) ? d.days[s.out!]! : D; return x.words[s.team] ?? x.rest; };

  // ---- the bar: the whole title, shared out
  const live = order.filter((s) => !gone(s) && (now(s) ?? 0) > 0), sum = live.reduce((a, s) => a + now(s)!, 0) + D.others || 1, room = W - 4 * (live.length + (D.others > 0 ? 1 : 0) - 1), blue = live.filter((s) => s.team !== pick);
  const seg = live.map((s, k) => { const w = (now(s)! / sum) * room, text = over && d.champions.length > 1 ? "shared" : said(now(s)), line = over ? [`champions: ${(D.words[s.team] ?? []).filter(Boolean).join(" ")}`, "champions"] : [D.words[s.team]?.filter(Boolean).join(" ") ?? "", D.words[s.team]?.[0] ?? "", D.next[s.team] ?? ""];
    const big = [40, 34, 28].map((px) => ({ px, need: 24 + 92 + 20 + nameWide(s.team, px) + 26 + numWide(text, px * 1.85) + 30 })).find((x) => x.need <= w), left = w - 24 - 92 - 20 - 26 - 30 - numWide(text, (big?.px ?? 28) * 1.85);
    const under = big ? line.find((x) => x && wide(x, fl(16.5), 600) <= left) : undefined, mid = !big && w >= 62 + 14 + Math.max(numWide(text, fl(30)), wide(ab(s.team), fl(17), 700)) + 22;
    return { s, w, text, big, under, mid, small: !big && !mid && w >= Math.max(46, numWide(text, fl(19)) + 10), last: k > 0 && k === live.length - 1 && !D.others, c: s.team === pick ? "#96690c" : BLUES[blue.indexOf(s) % BLUES.length]! }; });
  const bare = seg.filter((x) => !x.big && !x.mid && !x.small), others = (D.others / sum) * room;

  // ---- the sides, a row each
  const cut = 9, rows = whole || order.length <= cut + 1 ? order : order.filter((s, k) => k < cut || s.team === pick), f = fl(16), small = fl(14.5);
  const all = d.days.flatMap((x) => [...Object.values(x.words), x.rest]), what = Math.min(300, Math.ceil(Math.max(120, ...all.map(([a, b]) => Math.max(wide(a ?? "", f, 700), wide(b ?? "", small, 500))))) + 4);
  // (a name too long for its column goes by its letters; the others stay whole)
  const most_ = W * 0.24, names = Math.ceil(Math.max(...d.sides.map((s) => nameWide(nameWide(s.team, 27) <= most_ ? s.team : ab(s.team), 27)))) + 4;
  const nowW = Math.ceil(Math.max(numWide(">99%", 27), wide("Chance", small, 500))) + 6, bestW = Math.ceil(Math.max(numWide(">99%", 22), wide("30 May", small, 500), wide("Best day", small, 500))) + 6, pill = Math.ceil(Math.max(wide("Champions", fl(15.5), 700), wide("Out 30 May", fl(15.5), 700))) + 30, long = Math.max(pill, wide("Since the day before", small, 500) + 4);
  // everything beside each other while it has room (the line of the race at least 110, the words 180); else the words stand under the name, and in the narrowest the line goes too
  const free = W - 32 - 7 * 14 - 30 - 44 - names - nowW - bestW - long, wide_ = free >= 110 + Math.min(what, fl(180)), whatW = Math.min(what, free - 110), line_ = W - 32 - 5 * 14 - 74 - nowW - pill >= fl(220) + 90;
  const nameW = names, since = wide_ ? long : pill, called = (t: string) => (!wide_ || nameWide(t, 27) <= most_ ? t : ab(t));
  const cols = wide_ ? `30px 44px ${nameW}px ${nowW}px minmax(110px, 1fr) ${bestW}px ${since}px ${whatW}px` : line_ ? `30px 44px minmax(0, 1.3fr) ${nowW}px minmax(90px, 1fr) ${since}px` : `44px minmax(0, 1fr) ${nowW}px ${since}px`;
  const most = Math.max(5, ...d.sides.flatMap((s) => s.chance.slice(0, d.champions.length ? n - 1 : n).map((v) => v ?? 0)));
  const H = 46, x = (k: number) => 3 + (k / Math.max(1, n - 1)) * 194, y = (v: number) => H - 3 - (Math.min(v, most) / most) * (H - 8);
  return (
    <div ref={box} data-chart className="wtx">
      <div className="wtx-d"><b className="pn">{right}</b>{n > 1 && <span className="wtx-c"><button className="btn quiet sm" aria-label="The match day before" disabled={i === 0} onClick={() => setAt(i - 1)}>◀</button>
        <input type="range" min={0} max={n - 1} step={1} value={i} aria-label="Match day" onChange={(e) => setAt(Number(e.target.value))} />
        <button className="btn quiet sm" aria-label="The next match day" disabled={i === n - 1} onClick={() => setAt(i + 1)}>▶</button></span>}<span className="wtx-w"><b>{`after ${day(D.date)}`}</b><small>{`match day ${i + 1} of ${n}`}</small></span></div>
      <div className="wtx-b">{seg.map(({ s, w, text, big, under, mid, small: sm, last, c }) => (
        <div key={s.team} className={`wtx-s${big ? " big_" : mid ? " mid_" : ""}${last && big ? " end_" : ""}`} style={{ width: w, background: c }} title={`${s.team}: ${over ? "won the title" : `${said(now(s))} for ${d.what}`}`}>
          {big ? <><Disc team={s.team} px={92} /><span><b className="pn" style={{ fontSize: big.px }}>{s.team}</b>{under && <small>{under}</small>}</span><b className="nm" style={{ fontSize: big.px * 1.85 }}>{text}</b></>
            : mid ? <><Disc team={s.team} px={62} /><span><b className="t_">{ab(s.team)}</b><b className="nm">{text}</b></span></> : sm ? <><Disc team={s.team} px={38} /><b className="nm sm_">{text}</b></> : null}</div>))}
        {D.others > 0 && <div className="wtx-s rest_" style={{ width: others }} title={`Sides with no game yet: ${D.others}%`}>{others >= wide("still to begin", fl(15), 600) + 16 && <span><b className="nm">{`${D.others}%`}</b><small>still to begin</small></span>}</div>}</div>
      {bare.length > 0 && <div className="wtx-n">{`Also still in it: ${bare.map((b) => `${b.s.team} ${b.text}`).join(", ")}.`}</div>}
      <div className="wtx-l" style={{ ["--cols" as string]: cols }}>
        <div className="wtx-r head_">{wide_ ? <><i /><i /><i /><small>Chance</small><small>The race so far</small><small>Best day</small><small>Since the day before</small><small>What moved it</small></> : line_ ? <><i /><i /><i /><small>Chance</small><small>The race so far</small><i /></> : null}</div>
        {rows.map((s) => { const k = order.indexOf(s), out = gone(s), v = now(s), was = i ? s.chance[i - 1] : null, by = v == null || was == null ? null : rnd(v) - rnd(was), [bv, bi] = top(s), [a, b] = words(s), champ = over && d.champions.includes(s.team), c = colour.get(s.team)!;
          const end = out ? s.out! : i, pts = s.chance.slice(0, end + 1).flatMap((q, j) => (q == null ? [] : [[x(j), y(q)] as P])), tip = pts[pts.length - 1];
          const move = champ ? <span className="wtx-p win_">Champions</span> : out ? <span className="wtx-p out_">{`Out ${day(d.days[s.out!]!.date)}`}</span> : by == null ? <small>{v == null ? "no game yet" : "the first day"}</small>
            : <span className={`wtx-m ${by > 1 ? "up_" : by < -1 ? "down_" : ""}`}><i>{by > 1 ? "▲" : by < -1 ? "▼" : "•"}</i><b className="nm">{by > 0 ? `+${by}` : by < 0 ? `−${-by}` : "0"}</b></span>;
          const best = bv < 0 ? "–" : said(bv, bv === 0 && out);
          return (
            <div key={s.team} className={`wtx-r${s.team === pick ? " mine_" : ""}${out ? " gone_" : ""}`} title={`${s.team}: ${out ? `out on ${dayY(d.days[s.out!]!.date)}` : `${said(v)} after ${dayY(D.date)}`}${bv > 0 ? `, at best ${best} (${dayY(d.days[bi]!.date)})` : ""}. ${[a, b].filter(Boolean).join(" ")}`}>
              {line_ && <b className="nm n_">{k + 1}</b>}<Disc team={s.team} px={42} /><span className="wtx-t"><b className="pn">{called(s.team)}</b>{!wide_ && <small>{[a, b].filter(Boolean).join(" ")}</small>}</span><b className="nm v_">{champ ? "100%" : said(v, out)}</b>
              {line_ && <span className="wtx-g"><svg viewBox={`0 0 200 ${H}`} preserveAspectRatio="none" aria-hidden><line x1={0} x2={200} y1={H - 2} y2={H - 2} className="base_" vectorEffect="non-scaling-stroke" />{pts.length > 1 && <><path d={`${smooth(pts)} L${tip![0]} ${H - 2} L${pts[0]![0]} ${H - 2} Z`} fill={c} opacity={0.2} />
                <path d={smooth(pts)} fill="none" stroke={c} strokeWidth={3} strokeLinecap="round" vectorEffect="non-scaling-stroke" /></>}</svg>{tip && <i style={{ left: `${tip[0] / 2}%`, top: `${(tip[1] / H) * 100}%`, background: c }} />}</span>}
              {wide_ && <span className="wtx-o"><b className="nm">{best}</b>{bv > 0 && <small>{day(d.days[bi]!.date)}</small>}</span>}{move}{wide_ && <span className="wtx-y"><b>{a}</b>{b && <small>{b}</small>}</span>}</div>); })}</div>
      {order.length > cut + 1 && <div className="field cutline"><button className="btn quiet sm" onClick={() => setWhole(!whole)}>{whole ? "Show fewer" : `Show all ${plural(order.length, "side")}`}</button>{!whole && <span className="note">{`the ${cut} likeliest are shown`}</span>}</div>}
    </div>
  );
}

// ------------------------------------------------------------------ 56G · the road to the trophy
/** "by 5 runs" where there's hardly any room: "5 runs", "9 wkts", "innings". */
const shorter = (how: string) => how.replace("wickets", "wkts").replace("wicket", "wkt");
const brief = (how: string) => (how.includes("innings") ? "innings" : how.replace(/^(by|in the) /, "").replace("wickets", "wkts").replace("wicket", "wkt"));
const FORMS = [(how: string) => how, shorter, brief];
const LAMP: Record<string, "W" | "L" | "D" | "T" | "NR"> = { W: "W", L: "L", D: "D", T: "T", N: "NR" }, WORD: Record<string, string> = { W: "Won", L: "Lost", D: "Drawn", T: "Tied", N: "No result" };
export function RoadToTrophy({ d, right }: { d: TrophyRoadT; right: string }) {
  const [box, W0] = useWidth(), t = useTheme(), W = W0 || 1200, u = Math.max(1, floor() / 13), n = d.stops.length, won = d.state === "won" || d.state === "shared", END = 186 * u;
  // a full card under every stop while there's room for them, then narrower ones, then the badge and the result alone; on more than one stretch when there are too many for one
  const room = (w: number) => Math.max(1, Math.floor((W - END) / w)), per = (w: number) => Math.max(1, Math.floor((W - 20) / w)), stretches = (w: number) => (n <= room(w) ? 1 : 1 + Math.ceil((n - room(w)) / per(w)));
  const kind = n <= room(172 * u) ? "full" : stretches(128 * u) <= Math.max(2, stretches(82 * u)) ? "mid" : "small", big = kind !== "small", need = { full: 172, mid: 128, small: 82 }[kind] * u, many = stretches(need), lanes: RoadStop[][] = [];
  const last = Math.min(room(need), Math.ceil(n / many)), each = many > 1 ? Math.ceil((n - last) / (many - 1)) : 0;
  for (let i = 0; i < many - 1; i++) lanes.push(d.stops.slice(i * each, (i + 1) * each));
  lanes.push(d.stops.slice((many - 1) * each));
  const R = { full: 41, mid: 36, small: 29 }[kind] * u, amp = { full: 230, mid: 190, small: 140 }[kind] * u, card = { full: 118, mid: 106, small: 104 }[kind] * u, val = (s: RoadStop) => s.chance ?? [...d.stops.slice(0, d.stops.indexOf(s))].reverse().find((x) => x.chance != null)?.chance ?? 0, up = (v: number) => Math.sqrt(Math.max(0, Math.min(100, v)) / 100) * amp;
  // (the margins all written one way: whole, with "wkts", or without the "by", whichever has room on every card)
  const word = (o: string) => (kind === "full" ? wide(WORD[o]!, fl(14.5), 700) + 26 * u : 38 * u), tight = Math.min(...lanes.map((x, li) => (W - (li === lanes.length - 1 ? END : 20)) / x.length)) - 8 * u, form = FORMS.findIndex((f, k) => k === 2 || d.stops.every((s) => wide(f(s.how), fl(14), 600) <= Math.min(tight, (kind === "full" ? 196 : 150) * u) - 28 * u - word(s.o)));
  return (
    <div ref={box} data-chart className={`rtx${t.dark ? " dark_" : ""}`} style={{ ["--u" as string]: u }}>
      <div className={`rtx-h${won ? " won_" : ""}`}><Disc team={d.team} px={Math.round(62 * Math.min(u, 1.4))} /><span><b className="pn">{d.head}</b><small>{d.line}</small></span><b className="pn r_">{right}</b></div>
      {lanes.map((stops, li) => { const lastOne = li === lanes.length - 1, space = (W - (lastOne ? END : 20)) / stops.length, step = Math.min(space, big ? 260 * u : 150 * u), X = (i: number) => 10 + step * (i + 0.5);
        // (as high as this stretch needs: from its highest stop to its lowest)
        const high = lastOne && d.state === "open" ? 100 : Math.max(...stops.map(val)), ends = lastOne && d.state === "out" && stops[stops.length - 1]!.text !== "0%", low = ends ? 0 : Math.min(...stops.map(val)), topPad = Math.max(R + (big ? 20 : 36) * u, lastOne ? (won ? 100 : d.state === "open" ? 140 : 124) * u : 0), Y = (v: number) => topPad + up(high) - up(v), H = Y(low) + R + 12 * u + card + 16 * u, pts = stops.map((s, i) => [X(i), Y(val(s))] as P);
        const from: P = [-20, Y(li ? val(lanes[li - 1]![lanes[li - 1]!.length - 1]!) : Math.max(0, val(stops[0]!) - 2))], lp = pts[pts.length - 1]!, to: P[] = !lastOne ? [[W + 20, Y(val(lanes[li + 1]![0]!))]] : won ? [[lp[0] + R + 24 * u, lp[1]], [W + 20, lp[1]]] : d.state === "open" ? [[W + 20, Y(100)]] : ends ? [[Math.min(lp[0] + step, W - 50 * u), Y(0)]] : [];
        const road = smooth([from, ...pts, ...(lastOne && !won && !ends ? [] : to)]), hill = `${smooth([from, ...pts, ...to, ...(to.length && !ends ? [] : [[W + 20, (ends ? Y(0) : lp[1]) + 14 * u] as P])])} V${H} H-20 Z`, cw = Math.min(step - 8 * u, (kind === "full" ? 196 : 150) * u), id = `rtx${li}`, cx = Math.max(lp[0] + R + 30 * u, W - 150 * u);
        return (
          <div key={li} className="rtx-l" style={{ height: H }}><svg width={W} height={H} aria-hidden><defs><linearGradient id={`${id}s`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" className="sky1_" /><stop offset="1" className="sky2_" /></linearGradient><linearGradient id={`${id}h`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" className="hill1_" /><stop offset="1" className="hill2_" /></linearGradient></defs>
            <rect width={W} height={H} fill={`url(#${id}s)`} /><path d={hill} fill={`url(#${id}h)`} /><path d={road} fill="none" className="dust_" strokeWidth={(big ? 40 : 28) * u} transform={`translate(0 ${5 * u})`} /><path d={road} fill="none" className="way_" strokeWidth={(big ? 36 : 25) * u} /><path d={road} fill="none" stroke="#fff" strokeWidth={3 * u} strokeDasharray={`${14 * u} ${12 * u}`} />
            {lastOne && d.state === "open" && <path d={smooth([lp, ...to])} fill="none" className="way_" strokeWidth={(big ? 36 : 25) * u} opacity={0.4} />}
            {stops.map((s, i) => { const [x, y] = pts[i]!, r = R - 5 * u, c = 2 * Math.PI * r; return <g key={s.id}><circle cx={x} cy={y} r={R + 3 * u} className="rim_" /><circle cx={x} cy={y} r={r} fill="none" className="ring_" strokeWidth={8 * u} />{(s.chance ?? 0) > 0 && <circle cx={x} cy={y} r={r} fill="none" stroke={GOLD} strokeWidth={8 * u} strokeDasharray={`${(c * val(s)) / 100} ${c}`} transform={`rotate(-90 ${x} ${y})`} />}
              <text x={x} y={y + (big ? 8 : 5.5) * u} textAnchor="middle" fontFamily="Space Grotesk" fontWeight={700} fontSize={(kind === "full" ? (s.text.length > 3 ? 21 : 25) : kind === "mid" ? (s.text.length > 3 ? 18 : 21.5) : s.text.length > 3 ? 14 : 16.5) * u}>{s.text}</text></g>; })}</svg>
            {stops.map((s, i) => { const [x, y] = pts[i]!, before = i ? stops[i - 1]! : li ? lanes[li - 1]![lanes[li - 1]!.length - 1]! : null, m = s.moved, px = Math.min(23 * u, (cw - 73 * u) / (nameWide(`v ${s.opp}`, 100) / 100)), short = px < 17 * u;
              const pill = before && m != null ? <span className={`rtx-p ${m > 0 ? "up_" : m < 0 ? "down_" : ""}`} style={big && i ? { left: (pts[i - 1]![0] + x) / 2, top: Math.min(pts[i - 1]![1], y) / 2 + Math.max(pts[i - 1]![1], y) / 2 - (kind === "full" ? 47 : 40) * u } : { left: big ? x - R - 18 * u : x, top: big ? y - 40 * u : y - R - 17 * u }}>{m > 0 ? `+${m}` : m < 0 ? `−${-m}` : "0"}</span> : null;
              const words = `v ${s.opp}, ${dayY(s.date)}${s.stage ? `, ${s.stage}` : ""}: ${WORD[s.o]!.toLowerCase()}${s.how ? ` ${s.how}` : ""}. ${s.text} after it. Open the match`;
              return (<span key={s.id}>{pill}<MatchLink id={s.id} className={`rtx-c ${s.o}_${big ? "" : " small_"}`} style={{ left: x - (big ? cw : step - 4 * u) / 2, top: y + R + 11 * u, width: big ? cw : step - 4 * u, height: card }} title={words}>
                {big ? <><span className="rtx-t"><Disc team={s.opp} px={Math.round((kind === "full" ? 42 : 38) * u)} /><span><b className="pn" style={{ fontSize: short ? 20 * u : px }}>{`v ${short ? ab(s.opp) : s.opp}`}</b><small>{s.stage && wide(s.stage, fl(14), 600) <= cw - 73 * u ? s.stage : day(s.date)}</small></span></span><span className="rtx-o">{kind === "full" ? <b>{WORD[s.o]}</b> : <Lamp o={LAMP[s.o]!} />}{s.how && <small>{FORMS[form]!(s.how)}</small>}</span></>
                  : <><Disc team={s.opp} px={Math.round(38 * u)} /><Lamp o={LAMP[s.o]!} /><small>{brief(s.how) || day(s.date)}</small></>}</MatchLink></span>); })}
            {ends && <span className="rtx-p down_" style={{ left: to[0]![0], top: to[0]![1] }}>{`Out ${day(d.gone)}`}</span>}
            {lastOne && <span className={`rtx-e${won ? "" : " far_"}`} style={{ left: won ? cx : W - 150 * u, top: won ? lp[1] - 98 * u : 12 * u, width: 140 * u }}><Cup px={(won ? 122 : 92) * u} opp={won ? undefined : d.champions[0]} />{!won && <small>{d.state === "open" ? "still to be won" : d.champions.length ? `${ab(d.champions[0]!)} won it` : d.state === "none" ? "no winner" : "not decided yet"}</small>}</span>}</div>); })}
    </div>
  );
}
