// The Teams page's own pieces: a plain table from the server (names in it open the player menu, a row can open its
// match), bars either side of the average team, and the league race (position after each match day).
import { useLayoutEffect, useMemo, useRef, useState, type ReactNode, type RefObject } from "react";
import { Link } from "react-router";
import type { Dot, GridT, RaceLine, SignedBar, TapeRow, TeamBarRow } from "../api";
import { ab, plural, sgn } from "../format";
import { T } from "../shell/names";
import { Logo, Luck, useCut, type Short } from "./base";
import { useShell } from "../shell/Shell";
import { useTheme } from "../theme";
import { alpha, useWidth } from "./charts";
import { EChart, type Option } from "./EChart";
import { Even, widest } from "./even";
import { look, ts } from "./look";
import { ROW } from "./sizes";

/** ⭐ or 👻 after a name (never before it: the names start together, and the name alone finds the badge). */
const marked = (m?: string) => (m ? `\u00a0${m}` : "");

/** A team's name with its badge (only teams that have one), or "India v Australia" with both. */
export function Badged({ text, slot = false, wide, mark = "" }: { text: string; slot?: boolean; wide?: string[]; mark?: string }) {
  if (!text) return null;                        // (nobody to name: no room kept for a badge or a name either)
  const sides = text.split(" v ");
  // `slot`: some names in this table have a badge, so every name keeps the badge's room and they line up; `wide`: the widest
  // name of the column on each side, whose room every name takes, so badges and names stand in straight lines
  // (the "v" ends the first side, so when a narrow column puts the second side on a line of its own, it starts with its
  // badge like the first: both names line up)
  return <span className="badged">{sides.map((x, i) => <span key={i}>
    {slot ? <span className="slot"><Logo team={x} size={ROW} /></span> : <Logo team={x} size={ROW} />}{wide?.[i] ? <Even w={wide[i]!}><span><T>{x}</T>{marked(mark)}</span></Even> : <><T>{x}</T>{marked(mark)}</>}
    {i < sides.length - 1 && <i className="vs">v</i>}</span>)}</span>;
}

const cols = new WeakMap<string[], string>();
const widestOf = (all: string[]) => { let w = cols.get(all); if (w === undefined) cols.set(all, w = widest(all)); return w; };

/** A team in a column of teams: its logo (or the logo's room, when others have one) and its name, every one starting at the same place. `all`: the
 *  whole column, made once for the table. */
export function TeamIn({ team, all }: { team: string; all: string[] }) {
  const { logos } = useShell();
  return <Badged text={team} slot={all.some((x) => logos.teams.has(x))} wide={[widestOf(all)]} />;
}

/** A word (a role, a competition, a stage) in a column of them: every one starts at the same place (`all`: the whole column). A column of sentences wraps,
 *  so it's left as it is. */
export function WordIn({ v, all }: { v: string; all: string[] }) {
  const w = room(all);
  return w == null ? <span className="why"><T>{v}</T></span> : <Even w={w} className={v.length > SHORT ? "why in" : "why"}><T>{v}</T></Even>;
}

/** A column whose words are longer than this is one of sentences: they wrap, and are left as they are. */
const SHORT = 60;
/** The room of a column of words: its widest, or null for a column of sentences. One or two long ones among short ones don't make it that: they wrap within the room of the
 *  others ("Z van der Merwe with N Cholmondeley, L Siriwardhana or F Wimmeramommaw" left all ten pairs above it to wander left and right, 30 December). */
const room = (all: string[]): string | null => {
  const few = all.filter((x) => x.length <= SHORT);
  return few.length && all.length - few.length <= all.length / 4 ? widest(few) : null;
};

/** How big a team's badge is beside a player's name in a table (the owner picks it from screenshots, 16 December). */
export const WHO_LOGO = ROW;

const HALVES = 8, BETWEEN = 32;      // rows from which a narrow table is drawn in two halves, and the room between them

/** Whether a table's words fit twice across its box: then its rows stand in two halves side by side, half as tall, instead of one with a
 *  hand's width of nothing between its columns (the owner, 23 December: "too much space too big"). Measured as if nothing wrapped, again
 *  when the box gets wider or narrower and when the letters have loaded. */
export function useHalves(rows: unknown[]): [RefObject<HTMLDivElement | null>, boolean] {
  const box = useRef<HTMLDivElement>(null), [two, setTwo] = useState(false);
  useLayoutEffect(() => {
    const el = box.current;
    if (!el || rows.length < HALVES) { setTwo(false); return; }
    let had = -1;
    const look = () => {
      const have = el.clientWidth;
      if (have === had) return;
      had = have;
      let need = Infinity;
      if (have >= 900) {
        need = 0;
        for (const tb of el.querySelectorAll("table")) {
          const { width, zoom } = tb.style;
          tb.style.width = "max-content"; tb.style.zoom = "1";
          need = Math.max(need, tb.offsetWidth);
          tb.style.width = width; tb.style.zoom = zoom;
        }
      }
      setTwo(2 * need + BETWEEN <= have);
    };
    look();
    let on = true;
    document.fonts?.ready.then(() => { if (on) { had = -1; look(); } });
    const ro = new ResizeObserver(look); ro.observe(el);
    return () => { on = false; ro.disconnect(); };
  }, [rows]);
  return [box, two];
}

/** A table's rows, all in one or (when its words fill less than half of its box) in two halves side by side, the second going on where the first
 *  stops. `head`: the headings, for each; `row`: one row (its place in the list, for the key and what goes with it). */
export function Halves<R>({ rows, head, row, className = "c" }: { rows: R[]; head: ReactNode; row: (r: R, i: number) => ReactNode; className?: string }) {
  const [box, two] = useHalves(rows), half = Math.ceil(rows.length / 2);
  const table = (from: number, to: number) => <table className={className}><thead>{head}</thead><tbody>{rows.slice(from, to).map((r, k) => row(r, from + k))}</tbody></table>;
  return <div className={`scrollx${two ? " side2" : ""}`} ref={box}>{two ? <>{table(0, half)}{table(half, rows.length)}</> : table(0, rows.length)}</div>;
}

/** A table as the server sends it: numbers centred under their headings, the picked team's rows lit, the first column opening
 *  the match when the row is one. */
export function Grid({ t, keep = "", short }: { t: GridT; keep?: string; short?: Short }) {
  const num = new Set(t.num), badge = new Set(t.badges ?? []);
  const { logos } = useShell();
  const slot = badge.size > 0 && t.rows.some((r) => [...badge].some((j) => String(r[j] ?? "").split(" v ").some((x) => logos.teams.has(x))));
  // names with their team's logo (whoteams.py): when any row's team has one, every name keeps its room, so they line up
  const whoSlot = t.who_col != null && (t.who_teams ?? []).some((x) => x != null && logos.teams.has(x));
  // a column with nothing in any row (a stage where no meeting was a knockout, the team of a team's own record) isn't drawn
  const holds = t.cols.map((_, j) => !t.rows.length || t.rows.some((r) => r[j] !== ""));
  // the widest name of each column of teams (both sides of an "A v B") and of the players with a badge: every row takes its room
  const wide = useMemo(() => {
    const of = (j: number) => t.rows.flatMap((r, i) => (r[j] != null ? [String(r[j]) + (j === (t.mark_col ?? 0) ? marked(t.marks?.[i]) : "")] : []));
    const teams = new Map((t.badges ?? []).map((j) => { const x = of(j).map((v) => v.split(" v ")); return [j, [0, 1].map((k) => widest(x.flatMap((s) => (s[k] != null ? [s[k]!] : []))))]; }));
    // (and the columns of short words in the middle of a table, players without a badge most of all: they start together too, under a centred heading;
    // a column of sentences wraps, so it's left alone)
    const words = new Map(t.cols.flatMap((_, j) => {
      const all = of(j), w = all.length > 1 ? room(all) : null;
      return j && !num.has(j) && !badge.has(j) && w != null && all.some((x) => /\p{L}{2}/u.test(x)) ? [[j, w] as const] : [];
    }));
    // (a date, a score, "6/30 (3.4)": never in two lines; where there isn't room it's the names that wrap)
    const tight = new Set(t.cols.flatMap((_, j) => (!badge.has(j) && j !== t.who_col && of(j).every((x) => x.length <= 14) ? [j] : [])));
    return { teams, words, tight, who: t.who_col != null ? widest(of(t.who_col)) : "" };
  }, [t]);
  // a long list (every series of every format: 950 rows) starts with its first rows, the rest one click away
  const [shown, rest] = useCut(useMemo(() => t.rows.map((_, i) => i), [t]), short);      // (each row's place in the list: its light, link and mark go with it)
  return (<>
    <Halves rows={shown} head={<tr>{t.cols.map((c, i) => holds[i] && <th key={i} className={num.has(i) ? "r" : ""}>{c}</th>)}{t.luck?.some(Boolean) && <th className="lkc">Real or luck?</th>}</tr>}
      row={(i) => (
        <tr key={i} className={t.hi[i] ? "me" : t.dim?.[i] ? "dimrow" : ""} data-parts={t.parts?.[i] ? JSON.stringify(t.parts[i]) : undefined}>{t.rows[i]!.map((v, j) => {
          if (!holds[j]) return null;
          const text = v == null ? "–" : String(v).replace(" 🆕", "\u00a0🆕");      // (the mark never on a line of its own)
          const link = j === 0 ? t.links[i] : null;
          if (whoSlot && j === t.who_col && v != null) {
            const who = t.who_teams?.[i];
            return <td key={j}><span className="badged who"><span className="slot">{who ? <Logo team={who} size={WHO_LOGO} /> : null}</span><Even w={wide.who} className="why"><T>{text}</T></Even></span></td>;
          }
          if (badge.has(j) && v != null) return <td key={j}>{link ? <Link className="lk" to={`/matches/${link}${keep}`}><Badged text={text} slot={slot} wide={wide.teams.get(j)} mark={j === (t.mark_col ?? 0) ? t.marks?.[i] : ""} /></Link>
            : <Badged text={text} slot={slot} wide={wide.teams.get(j)} mark={j === (t.mark_col ?? 0) ? t.marks?.[i] : ""} />}</td>;
          return <td key={j} className={`${num.has(j) ? "r" : wide.tight.has(j) ? "nw" : ""}${t.bold === j ? " bold" : ""}`}>{num.has(j) ? <span className="tn">{text}</span>
            : link ? <Link className="lk" to={`/matches/${link}${keep}`}>{text}</Link> : wide.words.has(j) ? <Even w={wide.words.get(j)!} className={text.length > SHORT ? "why in" : "why"}><T>{text}</T></Even>
            : <span className="why"><T>{text}</T>{j === (t.mark_col ?? 0) ? marked(t.marks?.[i]) : ""}</span>}</td>;
        })}{t.luck?.some(Boolean) && <td className="lkc"><Luck m={t.luck[i]} /></td>}</tr>)} />
    {rest}</>
  );
}

/** How tall those bars stand: a long list (every team of a competition) closer together, so it isn't a page of its own. */
export const signedHeight = (rows: number) => Math.max(120, 30 + rows * (rows > 12 ? 34 : 44));

/** Bars either side of nought: better (blue) or worse (red) than the average team; or, with `colour`, more or less of
 * something that isn't better or worse. Each bar says its own figures. */
export function SignedBars({ rows, colour, height }: { rows: SignedBar[]; colour?: string; height?: number }) {
  const t = useTheme();
  const option = useMemo<Option>(() => {
    const L = look(t), vals = rows.map((r) => r.value);
    // room beyond each bar's end for its label ("+12% · 8.6 v 7.7"), on the side it grows towards
    const lo = Math.min(0, ...vals), hi = Math.max(0, ...vals), pad = Math.max(hi - lo, 10) * 1.35;
    return {
      grid: { left: 6, right: 12, top: 6, bottom: 6, containLabel: true },
      xAxis: { show: false, min: lo - (lo < 0 ? pad : 0), max: hi + pad },
      yAxis: { type: "category", inverse: true, data: rows.map((r) => r.label), axisLine: { show: false }, axisTick: { show: false },
        axisLabel: { color: t.ink, fontFamily: "Bebas Neue", fontSize: ts(14), margin: 10 } },
      tooltip: { ...L.TT, formatter: (p: { dataIndex: number }) => { const r = rows[p.dataIndex]; return r ? `${r.label}: ${r.text}${r.note ? `<br/><span style="opacity:.75">${r.note}</span>` : ""}` : ""; } },
      series: [{ type: "bar", barWidth: "58%",
        data: rows.map((r) => ({ value: r.value, itemStyle: { borderRadius: 0, color: colour ?? (r.value >= 0 ? t.blue : t.loss) },
          label: { position: r.value >= 0 ? "right" : "left" } })),
        label: { show: true, ...L.VAL(13), color: t.ink, formatter: (p: { dataIndex: number }) => rows[p.dataIndex]?.text ?? "" },
        markLine: { silent: true, symbol: "none", label: { show: false }, lineStyle: { color: t.dim, width: 1.5 }, data: [{ xAxis: 0 }] } }],
    };
  }, [t, rows, colour]);
  if (!rows.length) return <div className="empty">Not enough games yet.</div>;
  return <EChart option={option} height={height ?? signedHeight(rows.length)} label="Against the average team" />;
}

/** Each team's league position after every match day: the picked team in gold, the rest grey; hover for points. */
export function PositionRace({ lines, team, height }: { lines: RaceLine[]; team: string; height?: number }) {
  // each position at least 22px apart, so the teams' names at the line ends never touch (16 December: a T20I season of
  // 20 sides on the owner's save had them 14px apart, written over each other)
  const tall = height ?? Math.max(380, lines.length * 22 + 56);
  const t = useTheme();
  const [box, w] = useWidth();
  const option = useMemo<Option>(() => {
    const L = look(t), rounds = Math.max(1, ...lines.flatMap((l) => l.points.map((p) => p.round)));
    // every how-many-th match day is numbered: as many as fit the chart's width, about 30px a number (found on the
    // owner's save: an IPL season's 57 match days ran together)
    const step = Math.max(1, Math.ceil(rounds / Math.max(2, Math.floor((Math.max(w, 300) - 184) / 30))));
    const teams = lines.length, mine = lines.find((l) => l.team === team);
    const order = [...lines.filter((l) => l.team !== team), ...(mine ? [mine] : [])];
    return {
      grid: { left: 64, right: 120, top: 16, bottom: 40 },
      tooltip: { ...L.TT, trigger: "item", formatter: (p: { seriesName: string; data: [number, number, number | null, number] }) =>
        `${p.seriesName}: ${p.data[1]} of ${teams} after match day ${p.data[0]}${p.data[2] != null ? ` · ${plural(Number(p.data[2]), "point")}` : ""} · ${p.data[3]} played` },
      xAxis: { type: "value", min: 1, max: rounds, interval: step, name: "Match day", nameLocation: "middle", nameGap: 26, ...L.AX,
        nameTextStyle: { color: t.dim, fontFamily: "Inter", fontSize: ts(11) }, splitLine: { show: false } },
      yAxis: { type: "value", inverse: true, min: 1, max: teams, interval: 1, name: "Position", nameLocation: "middle", nameRotate: 90, nameGap: 34, ...L.AX,
        nameTextStyle: { color: t.dim, fontFamily: "Inter", fontSize: ts(11) } },
      series: order.map((l) => {
        const me = l.team === team, last = l.points[l.points.length - 1];
        return { name: l.team, type: "line", z: me ? 5 : 2, symbolSize: me ? 9 : 5, smooth: false,
          lineStyle: { width: me ? 4 : 2, color: me ? L.MINE : alpha(t.dim, 0.55), ...(me ? L.glow(alpha(t.led, 0.6)) : {}) },
          itemStyle: { color: me ? L.MINE : alpha(t.dim, 0.7) },
          data: l.points.map((p) => [p.round, p.position, p.points, p.played]),
          endLabel: { show: Boolean(last), formatter: ab(l.team), color: me ? t.led : t.dim, fontFamily: "Bebas Neue", fontSize: ts(me ? 15 : 12) } };
      }),
    };
  }, [t, lines, team, w]);
  if (!lines.length) return <div className="empty">No table for this one.</div>;
  return <div ref={box}><EChart option={option} height={tall} label="League race" /></div>;
}

/** The tale of the tape (chart 14B of 22 December): one bar for each measure, pointing at the better side and as long as
 *  its lead, which it says; the two figures at the ends. The left side's biggest lead at the top, the right side's at the
 *  bottom. */
export function WhoIsBetter({ rows, a, b }: { rows: TapeRow[]; a: string; b: string }) {
  if (!rows.length) return <div className="empty">Not enough games yet.</div>;
  const most = Math.max(...rows.map((r) => r.edge), 1);
  // (the measure's own words, short: "(batting)" and "(bowling)" say nothing the words around them don't)
  const say = (s: string) => s.replace(/ \((batting|bowling)\)$/, "");
  const bar = (r: TapeRow, on: boolean, k: "a" | "b") => <span className={`wb-b ${k}`}>{on && <><i style={{ width: `calc((100% - 92px) * ${Math.max(r.edge / most, 0.02)})` }} /><b>{r.gap}</b></>}</span>;
  return (
    <div className="wb" data-chart>
      <div className="wb-h"><Logo team={a} size={50} fallback /><b className="a">◀ {a} better</b><b className="b">{b} better ▶</b><Logo team={b} size={50} fallback /></div>
      {rows.map((r) => (
        <div className="wb-r" key={r.label}><span className={`n a${r.a_better ? " on" : ""}`}>{r.at}</span>{bar(r, r.a_better, "a")}
          <span className="pill2">{say(r.label)}{!r.a_better && !r.b_better ? <small> · level</small> : null}</span>
          {bar(r, r.b_better, "b")}<span className={`n b${r.b_better ? " on" : ""}`}>{r.bt}</span></div>))}
    </div>
  );
}

/** Two teams' players as dots (team A gold, team B blue), with the competition's average rate as a dashed line and the
 * better side of it shaded; each side's top two named; hover a dot for the player's figures. */
export function TwoScatter({ points, a, slope, x, y }: { points: Dot[]; a: string; slope: number; x: string; y: string }) {
  const t = useTheme();
  const option = useMemo<Option>(() => {
    const L = look(t);
    const nice = (v: number) => { const step = 10 ** Math.floor(Math.log10(Math.max(v, 1))); return Math.ceil(v / step) * step; };
    const xmax = nice(Math.max(1, ...points.map((p) => p.x)) * 1.08), ymax = nice(Math.max(1, ...points.map((p) => p.y)) * 1.15);
    const teams = [...new Set(points.map((p) => p.team))].sort((p, q) => (p === a ? -1 : q === a ? 1 : 0));
    // each side's top two named in a column in the empty top left, highest first, each with a thin line to its dot, so
    // two dots close together never put their names on top of each other
    const named = teams.flatMap((tm) => points.filter((p) => p.team === tm).sort((p, q) => q.y - p.y).slice(0, 2)).sort((p, q) => q.y - p.y);
    const at = (k: number): [number, number] => [xmax * 0.4, ymax * (0.95 - k * 0.08)];
    const ax = (name: string, extra: object) => ({ type: "value", min: 0, name, nameLocation: "middle", ...L.AX,
      nameTextStyle: { color: t.dim, fontFamily: "Inter", fontSize: ts(11) }, ...extra });
    return {
      legend: { top: 0, textStyle: { color: t.ink, fontFamily: "Inter", fontSize: ts(11) }, data: teams },
      grid: { left: 70, right: 20, top: 40, bottom: 46 },
      xAxis: ax(x, { max: xmax, nameGap: 28 }),
      yAxis: ax(y, { max: ymax, nameGap: 54, nameRotate: 90 }),
      tooltip: { ...L.TT, trigger: "item", formatter: (p: { data: { d?: Dot } }) => { const d = p.data?.d; return d ? `<b>${d.player}</b> · ${d.team}<br/>${d.note.join("<br/>")}` : ""; } },
      series: [
        { name: "average", type: "line", silent: true, symbol: "none", data: [[0, 0], [xmax, slope * xmax]],
          lineStyle: { color: t.dim, type: "dashed", width: 1.5 }, areaStyle: { color: alpha(t.win, 0.08), origin: "end" } },
        ...named.map((p, k) => ({ type: "line", silent: true, symbol: "none", z: 1, data: [at(k), [p.x, p.y]],
          lineStyle: { color: p.team === a ? t.led : t.blue, width: 1, opacity: 0.6 } })),
        // (a name written here opens the player menu, like a name on an axis)
        { type: "scatter", symbolSize: 0, z: 5, tooltip: { show: false }, data: named.map((p, k) => ({ value: at(k), name: p.player,
          label: { show: true, position: "left", formatter: who(p.player, p.team), color: p.team === a ? t.led : t.blue_t, fontFamily: "Bebas Neue", fontSize: ts(13) } })) },
        ...teams.map((tm) => ({ name: tm, type: "scatter", symbolSize: 13, z: tm === a ? 4 : 3,
          itemStyle: { color: tm === a ? t.led : t.blue, borderColor: t.tile, borderWidth: 2 },
          data: points.filter((p) => p.team === tm).map((p) => ({ value: [p.x, p.y], d: p })) })),
      ],
    };
  }, [t, points, a, slope, x, y]);
  if (!points.length) return <div className="empty">Nothing to show yet.</div>;
  return <EChart option={option} height={440} label={`${y} against ${x.toLowerCase()}`} />;
}

/** A player's name on a chart with their side ("J Root · ENG"); a name split by team already carries it in brackets
 *  ("P Sharma (Australia)"), so it isn't added twice (found at 1440 wide: the label ran past the chart's edge). */
function who(player: string, team: string): string {
  return player.includes(`(${team})`) ? player : `${player} · ${ab(team)}`;
}

/** Every player of both sides as a bar either side of nought, coloured by team (A gold, B blue). */
export function TeamBars({ rows: every, a }: { rows: TeamBarRow[]; a: string }) {
  const t = useTheme(), [rows, rest] = useCut(every, { part: [18, 14], last: 5 });
  const option = useMemo<Option>(() => {
    const L = look(t), vals = rows.map((r) => r.value), lo = Math.min(0, ...vals), hi = Math.max(0, ...vals), pad = (hi - lo) * 0.22 || 1;
    return {
      // (room beside the names: the chart measures a long name a few pixels short, found at 1440 wide on the owner's
      // save, "P Sharma (Australia)" 4 pixels past the edge)
      grid: { left: 28, right: 12, top: 4, bottom: 4, containLabel: true },
      xAxis: { show: false, min: lo - (lo < 0 ? pad : 0), max: hi + pad },
      yAxis: { type: "category", inverse: true, data: rows.map((r) => who(r.player, r.team)), axisLine: { show: false }, axisTick: { show: false },
        axisLabel: { color: t.ink, fontFamily: "Bebas Neue", fontSize: ts(12), margin: 8 } },
      tooltip: { ...L.TT, formatter: (p: { dataIndex: number }) => { const r = rows[p.dataIndex]; return r ? `<b>${r.player}</b> · ${r.team}<br/>${r.note.join("<br/>")}` : ""; } },
      series: [{ type: "bar", barWidth: "62%",
        data: rows.map((r) => ({ value: r.value, itemStyle: { borderRadius: 0, color: r.team === a ? t.led : t.blue }, label: { position: r.value >= 0 ? "right" : "left" } })),
        label: { show: true, ...L.VAL(12), color: t.ink, formatter: (p: { value: number }) => sgn(+p.value, 1) },
        markLine: { silent: true, symbol: "none", label: { show: false }, lineStyle: { color: t.dim, width: 1.5 }, data: [{ xAxis: 0 }] } }],
    };
  }, [t, rows, a]);
  if (!rows.length) return <div className="empty">Nothing to show yet.</div>;
  return <><EChart option={option} height={Math.max(300, 26 * rows.length + 20)} label="Every player" />{rest}</>;
}

/** A line from the engine with **bold** parts (the old site wrote them as Markdown): bold shown as bold, names
 * opening the player menu. */
export function Md({ s }: { s: string }) {
  return <>{s.split("**").map((part, i) => (i % 2 ? <b key={i}><T>{part}</T></b> : <T key={i}>{part}</T>))}</>;
}
