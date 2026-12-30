// Boxes, columns and flags (the owner's picks of 30 December, design/chart-ideas/README.md): what kind of batter (72A), lucky, as deserved, unlucky and the dial between them (76E, 76H) in
// Analytics; rising, holding, fading (75E), how safe a score is (77A) and against whom it's enough (77D) in Insights. Every number and word comes from the server (server/boxlook.py).
import { useState, type ReactNode } from "react";
import type { EnoughT, DialT, FlagsT, BatterBoxesT, LuckColumnsT, LuckRow, PhaseRow, PhasesT } from "../api";
import { ab, plural } from "../format";
import { PName } from "./base";
import { useWidth } from "./charts";
import { fl, ts } from "./look";
import { nameWide, numWide, wide } from "./measure";
import { Disc } from "./teamlook";

/** The longest of some names, for every pixel of size (measured large: at one pixel a browser rounds each letter up). */
const longestOf = (names: string[]) => Math.max(1, ...names.map((t) => nameWide(t, 100) / 100));
/** The first `n` of a list in its order, your own always among them; every one with `whole`. */
function some<T extends { mine?: boolean }>(rows: T[], n: number, whole: boolean): T[] {
  if (whole || rows.length <= n) return rows;
  const own = rows.filter((r) => r.mine).slice(0, n), kept = new Set([...own, ...rows.filter((r) => !r.mine).slice(0, n - own.length)]);
  return rows.filter((r) => kept.has(r));
}
/** The button under columns that start short: how many of each are shown, and all of them. */
const More = ({ whole, set, all, said }: { whole: boolean; set: (v: boolean) => void; all: string; said: string }): ReactNode =>
  <div className="field cutline"><button className="btn quiet sm" onClick={() => set(!whole)}>{whole ? "Show fewer" : all}</button>{!whole && <span className="note">{said}</span>}</div>;

// ------------------------------------------------------------------ 72A · what kind of batter?
export function BatterBoxes({ d }: { d: BatterBoxesT }) {
  const [box, W0] = useWidth(), W = W0 || 1100, [whole, setWhole] = useState(false), across = W < 640 ? 1 : 2, w = (W - 14 * (across - 1)) / across - 24;
  const all = d.boxes.flatMap((b) => b.rows), t = Math.ceil(Math.max(0, ...all.map((r) => numWide(r.text, fl(15))))) + 4, longest = longestOf(all.map((r) => r.player));
  const room = (n: number) => (w - 10 * (n - 1)) / n - 18 - 38 - t - 16, two = Math.floor(room(2) / longest) >= ts(14), px = Math.max(ts(13), Math.min(ts(17), Math.floor(room(two ? 2 : 1) / longest)));
  const cut = d.boxes.some((b) => b.n > 8);
  return (
    <div ref={box} data-chart className="qbx"><div className="qbx-g" style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))` }}>{d.boxes.map((b) => {
      const shown = some(b.rows, 8, whole), rest = b.n - shown.length;
      return <div key={b.name} className={`qbx-b ${b.tone}_`}><div className="qbx-h"><span><b className="pn">{b.name}</b><small>{b.says}{b.by && b.n ? ` · ${b.by}` : ""}</small></span><b className="nm">{b.n}</b></div>
        <div className="qbx-l" style={{ gridTemplateColumns: `repeat(${two ? 2 : 1}, minmax(0, 1fr))`, ["--cols" as string]: `38px minmax(0, 1fr) ${t}px` }}>{shown.map((r) => (
          <div key={r.player} className={`qbx-r${r.mine ? " mine_" : ""}`} title={`${r.player}, ${r.team}: ${plural(r.innings, "innings", "innings")}, out for under 10 in ${r.low} of them, a big score in ${r.big}`}>
            <Disc team={r.team} px={38} /><span style={{ ["--n" as string]: `${px}px` }}><PName p={r.player} px={17} /></span><b className="nm">{r.text}</b></div>))}
          {!b.n && <div className="qbx-e">Nobody.</div>}</div>{rest > 0 && <small className="qbx-m">and {rest} more</small>}</div>; })}</div>
      {cut && <More whole={whole} set={setWhole} all="Show every batter" said="Up to eight in each box, your side's always among them." />}</div>
  );
}

// ------------------------------------------------------------------ 76E · lucky, as deserved, unlucky
/** Whether two short pieces stand on one line in `room` pixels (1), on two (2), or not at all (0). */
const spread = (all: [string, string][], room: number): 0 | 1 | 2 => { const w = (t: string) => wide(t, fl(14), 500) + 4; return Math.max(...all.map((x) => w(x.join(", ")))) <= room ? 1 : Math.max(...all.flat().map(w)) <= room ? 2 : 0; };
const Two = ({ t, one }: { t: [string, string]; one: boolean }) => (one ? <small>{t.join(", ")}</small> : <><small>{t[0]}</small><small>{t[1]}</small></>);
const luckSays = (r: LuckRow) => `${r.team}: won ${r.won} of ${r.of}, ${r.due} deserved (${r.text})`;
export function LuckColumns({ d }: { d: LuckColumnsT }) {
  const [box, W0] = useWidth(), W = W0 || 1100, [whole, setWhole] = useState(false), cols = [["win_", "Lucky", d.lucky], ["calm_", "As deserved", d.even], ["loss_", "Unlucky", d.unlucky]] as const;
  const all = cols.flatMap((c) => c[2]), v = Math.ceil(Math.max(...all.map((r) => numWide(r.text, 24)))) + 4, line = (r: LuckRow): [string, string] => [`won ${r.won} of ${r.of}`, `should be ${r.due}`];
  const fixed = 24 + 22 + 40 + v + 20, under = spread(all.map(line), (W - 32) / 3 - fixed), across = under ? 3 : 1, room = (W - 16 * (across - 1)) / across - fixed;
  const px = fl(17), full = Math.max(...all.map((r) => wide(r.team, px))) <= room;
  return (
    <div ref={box} data-chart className="lkx"><div className="lkx-g" style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))`, ["--cols" as string]: `40px minmax(0, 1fr) ${v}px` }}>{cols.map(([k, name, l]) => (
      <div key={k} className={`lkx-b ${k}`}><div className="lkx-h"><b className="pn">{name}</b><b className="nm">{l.length}</b></div>
        {some(l, 6, whole).map((r) => <div key={r.team} className={`lkx-r${r.mine ? " mine_" : ""}`} title={luckSays(r)}><Disc team={r.team} px={40} /><span><b className="t_">{full ? r.team : ab(r.team)}</b><Two t={line(r)} one={across === 1 || under === 1} /></span><b className="nm">{r.text}</b></div>)}
        {!l.length && <div className="lkx-e">Nobody.</div>}</div>))}</div>
      {cols.some((c) => c[2].length > 6) && <More whole={whole} set={setWhole} all={`Show all ${all.length} sides`} said="Up to six in each column, yours always among them." />}</div>
  );
}

// ------------------------------------------------------------------ 76H · who has had the luck?
export function LuckDial({ d }: { d: DialT }) {
  const [box, W0] = useWidth(), W = W0 || 1100, all = [...d.top, ...d.low, d.me], v = Math.ceil(Math.max(...all.map((r) => numWide(r.text, 24)))) + 4, line = (r: LuckRow): [string, string] => [`won ${r.won} of ${r.of}`, `${r.due} deserved`];
  const fixed = 24 + 40 + 20 + v, lines = all.map(line), mid = W >= 1000 ? 380 : 330, one = !!spread(lines, (W - mid - 36) / 2 - fixed), side = one ? Math.min((W - mid - 36) / 2, 420) : spread(lines, (W - 16) / 2 - fixed) ? (W - 16) / 2 : W, flat = spread(lines, side - fixed) !== 2;
  const px = fl(17), full = Math.max(...all.map((r) => wide(r.team, px))) <= side - fixed, D = Math.min(one ? W - side * 2 - 36 : W, 440);
  const R = D / 2 - 44, cx = D / 2, cy = R + 40, at = (x: number, r: number): [number, number] => { const a = Math.PI * (1 - (Math.max(-d.span, Math.min(d.span, x)) + d.span) / (2 * d.span)); return [cx + r * Math.cos(a), cy - r * Math.sin(a)]; };
  const arc = (a: number, b: number, fill: string) => { const T = R * 0.24, [x1, y1] = at(a, R), [x2, y2] = at(b, R), [x3, y3] = at(b, R - T), [x4, y4] = at(a, R - T); return <path d={`M${x1} ${y1} A${R} ${R} 0 0 1 ${x2} ${y2} L${x3} ${y3} A${R - T} ${R - T} 0 0 0 ${x4} ${y4} Z`} fill={fill} stroke="#0b1d44" strokeWidth={3} />; };
  const step = d.span <= 3 ? 1 : Math.ceil(d.span / 3), ticks = Array.from({ length: 2 * Math.floor(d.span / step) + 1 }, (_, i) => (i - Math.floor(d.span / step)) * step), f = fl(14), [nx, ny] = at(d.me.v, R * 0.94), [ax, ay] = at(d.me.v + d.span / 2, 9), [bx, by] = at(d.me.v - d.span / 2, 9);
  const List = ({ k, name, l, none }: { k: string; name: string; l: LuckRow[]; none: string }) => (
    <div className={`ldx-l ${k}`} style={{ ["--cols" as string]: `40px minmax(0, 1fr) ${v}px` }}><div className="ldx-h"><b className="pn">{name}</b></div>{!l.length && <div className="lkx-e">{none}</div>}
      {l.map((r) => <div key={r.team} className={`lkx-r${r.mine ? " mine_" : ""}`} title={luckSays(r)}><Disc team={r.team} px={40} /><span><b className="t_">{full ? r.team : ab(r.team)}</b><Two t={line(r)} one={flat} /></span><b className="nm">{r.text}</b></div>)}</div>);
  const big = Math.min(30, Math.floor((30 * (D - 12)) / nameWide(`${d.team}: ${d.me.text}`, 30)));
  return (
    <div ref={box} data-chart className="ldx" style={{ gridTemplateColumns: one ? `${side}px minmax(0, 1fr) ${side}px` : side < W ? "1fr 1fr" : "minmax(0, 1fr)" }}>
      <List k="win_" name="The luckiest" l={d.top} none="Nobody has won more than they deserve." />
      <div className="ldx-d" style={one ? undefined : { gridColumn: "1 / -1", gridRow: 1 }}>
        <svg width={D} height={cy + f * 2 + 10} aria-hidden style={{ maxWidth: "none" }}>{arc(-d.span, -1, "#d9515c")}{arc(-1, 1, "#5876c4")}{arc(1, d.span, "#35ad84")}
          {ticks.map((x) => { const [tx, ty] = at(x, R + 17); return <text key={x} x={tx} y={ty + 5} textAnchor="middle" fontFamily="Space Grotesk" fontWeight={700} fontSize={f} fill="#d6deef">{x > 0 ? `+${x}` : x < 0 ? `−${-x}` : "0"}</text>; })}
          <path d={`M${ax} ${ay} L${nx} ${ny} L${bx} ${by} Z`} fill="#fff" /><circle cx={cx} cy={cy} r={13} fill="#fff" /><circle cx={cx} cy={cy} r={5.5} fill="#0b1d44" />
          <text x={cx - R * 0.88} y={cy + f * 2 + 2} textAnchor="middle" fontFamily="Inter" fontWeight={600} fontSize={f} fill="#ff9c96">unlucky</text><text x={cx + R * 0.88} y={cy + f * 2 + 2} textAnchor="middle" fontFamily="Inter" fontWeight={600} fontSize={f} fill="#7fdcae">lucky</text></svg>
        <b className="pn" style={{ fontSize: big }}>{d.team}: {d.me.text}</b><small>{line(d.me).join(", ")}</small></div>
      <List k="loss_" name="The unluckiest" l={d.low} none="Nobody has won less than they deserve." />
    </div>
  );
}

// ------------------------------------------------------------------ 75E · rising, holding, fading
function Little({ r, w, h, of }: { r: PhaseRow; w: number; h: number; of: string[] }) {
  const n = r.bars.length, step = w / n, bw = Math.max(2, Math.min(14, step - 3)), top = Math.max(1e-6, ...r.bars.map((b) => Math.max(0, b ?? 0))), low = Math.max(0, ...r.bars.map((b) => Math.max(0, -(b ?? 0)))), mid = 1 + (h - 2) * (top / (top + low)), k = (h - 2) / (top + low), late = r.bars.map((b, i) => (b == null ? -1 : i)).filter((i) => i >= 0).slice(-r.last);
  return <svg width={w} height={h} style={{ maxWidth: "none" }}><line x1={0} x2={w} y1={mid} y2={mid} stroke="#9aa9cc" strokeWidth={1.2} />{r.bars.map((b, i) => b != null &&
    <rect key={i} x={i * step + (step - bw) / 2} y={b >= 0 ? mid - Math.max(1.5, b * k) : mid} width={bw} height={Math.max(1.5, Math.abs(b) * k)} rx={1.5} fill={b >= 0 ? "#4cc3a0" : "#ff7d7d"} opacity={late.includes(i) ? 1 : 0.6}><title>{of[i]}</title></rect>)}</svg>;
}
export function Phases({ d, several }: { d: PhasesT; several: boolean }) {
  const [box, W0] = useWidth(), W = W0 || 1100, [whole, setWhole] = useState(false), across = W < 640 ? 1 : 3, w = (W - 14 * (across - 1)) / across - 24 - 22;
  const v = Math.ceil(Math.max(...d.rows.flatMap((r) => [numWide(r.now, 23), wide(`was ${r.was}`, fl(14), 500)]))) + 4, longest = longestOf(d.rows.map((r) => r.player)), job = wide("with the ball", fl(14), 500) + 4;
  const least = Math.max(64, d.seasons.length * 7), beside = w - v - 24 - least >= Math.max(longest * ts(14), job), px = Math.max(ts(13), Math.min(ts(18), Math.floor((beside ? w - v - 24 - least : w - v - 12) / longest)));
  const name = Math.ceil(Math.max(longest * px, job)) + 6, bars = beside ? w - v - 24 - name : w;
  const cols = [["win_", "Rising", "rising"], ["calm_", "Holding", "holding"], ["loss_", "Fading", "fading"]] as const, by = cols.map((c) => d.rows.filter((r) => r.phase === c[2]));
  return (
    <div ref={box} data-chart className="phx"><div className="phx-g" style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))` }}>{cols.map(([k, title], c) => (
      <div key={k} className={`lkx-b ${k}`}><div className="lkx-h"><b className="pn">{title}</b><b className="nm">{by[c]!.length}</b></div>
        {some(by[c]!, 8, whole).map((r) => <div key={r.player + r.job} className={`phx-r${beside ? "" : " under_"}`} style={{ gridTemplateColumns: beside ? `${name}px minmax(0, 1fr) ${v}px` : `minmax(0, 1fr) ${v}px`, ["--n" as string]: `${px}px` }}
          title={`${r.player}, with the ${r.job}: ${r.now}${several ? "" : " an innings"} in their last ${r.last === 1 ? "season" : "two seasons"}, ${r.was} before; ${plural(r.seasons, "season")} here`}>
          <span className="phx-n"><PName p={r.player} px={17} /><small>with the {r.job}</small></span><span className="phx-b"><Little r={r} w={bars} h={beside ? 40 : 30} of={d.seasons} /></span>
          <span className="phx-v"><b className={`nm ${r.now_v >= 0 ? "up_" : "down_"}`}>{r.now}</b><small>was {r.was}</small></span></div>)}
        {!by[c]!.length && <div className="lkx-e">Nobody.</div>}</div>))}</div>
      {by.some((l) => l.length > 8) && <More whole={whole} set={setWhole} all="Show everybody" said="The first eight in each column." />}</div>
  );
}

// ------------------------------------------------------------------ 77A · how safe is your score?
const DOT = { W: "#45bd92", L: "#ff7078", D: "#aab6d3" } as const, FLAG = { even: ["#94a8dd", "#0f1b2d"], three: ["#9dbcff", "#0f1b2d"], nine: ["#ffcf5a", "#0f1b2d"] } as const;
function Strip({ s, W, named }: { s: FlagsT["strips"][number]; W: number; named: boolean }) {
  const runs = s.dots.map((x) => x[0]), least = Math.min(...runs), most = Math.max(...runs, ...s.flags.map((x) => x.runs)), f = fl(14), num = 25;
  const fw = s.flags.map((x) => Math.ceil(numWide(x.runs.toLocaleString("en-GB"), num) + Math.max(wide(x.word, f, 700), wide(x.says, f, 600)) + 36));
  const step = [5, 10, 20, 50, 100, 200, 500].find((v) => ((most - least) / v) * (numWide("1,000", f) + 22) < W) ?? 1000, lo = Math.max(0, least - step * 0.35);
  let hi = most + step * 0.35;                    // (as far as the last flag needs to fly inside the picture)
  s.flags.forEach((x, i) => { const share = 1 - (fw[i]! + 6) / W; if (share > 0.2) hi = Math.max(hi, lo + (x.runs - lo) / share); });
  const X = (r: number) => ((r - lo) / (hi - lo)) * W;
  // dots stand on each other; smaller ones where there are too many
  const put = (d: number) => { const h = new Map<number, number>(), out = s.dots.map(([r, o]) => { const k = Math.min(Math.max(0, Math.floor(X(r) / d)), Math.floor(W / d) - 1), n = h.get(k) ?? 0; h.set(k, n + 1); return { x: k * d + d / 2, n, r, o }; }); return { out, d, tall: Math.max(...h.values()) * d }; };
  const p = [15, 13, 11, 9, 7, 6, 5, 4].map(put).find((q) => q.tall <= 190) ?? put(3);
  const level: number[] = []; for (let i = s.flags.length - 1; i >= 0; i--) level[i] = i === s.flags.length - 1 ? 0 : X(s.flags[i]!.runs) + fw[i]! + 6 <= X(s.flags[i + 1]!.runs) ? level[i + 1]! : level[i + 1]! + 1;
  const up = s.flags.length ? Math.max(...level) : -1, FH = Math.max(44, f * 2 + 15), base = (up + 1) * (FH + 5) + (up >= 0 ? 10 : 4) + p.tall + 4, ticks = Array.from({ length: Math.floor(hi / step) + 1 }, (_, i) => i * step).filter((v) => v >= lo && X(v) > 14 && X(v) < W - 18), id = `fl-${s.section.replace(/\W+/g, "")}`;
  const even = s.flags.find((x) => x.key === "even"), nine = s.flags.find((x) => x.key === "nine"), e = even ? X(even.runs) / W : 0.5, g = nine ? X(nine.runs) / W : Math.min(0.98, e + (1 - e) * 0.9);
  const words: [number, number, string, string][] = even ? [[0, X(even.runs), "seldom enough", "#ff9c96"], [X(even.runs), nine ? X(nine.runs) : W, "your chance", "#e4eaf7"], ...(nine ? [[X(nine.runs), W, "nearly home", "#7fdcae"] as [number, number, string, string]] : [])] : [];
  return (
    <div className="flx-s">{named && <b className="pn">{s.section}</b>}
      <svg width={W} height={base + 26 + f + (words.length ? f + 6 : 0) + 6} style={{ maxWidth: "none" }} role="img" aria-label={s.tell}>
        <defs><linearGradient id={id}><stop offset={0} stopColor="#f25c64" /><stop offset={Math.max(0.02, e * 0.75)} stopColor="#a5485f" /><stop offset={e} stopColor="#5b6791" /><stop offset={g} stopColor="#3aa886" /><stop offset={1} stopColor="#45bd92" /></linearGradient></defs>
        {p.out.map((q, i) => <circle key={i} cx={q.x} cy={base - 3 - q.n * p.d - p.d / 2} r={p.d * 0.42} fill={DOT[q.o]}><title>{q.r} all told: {q.o === "W" ? "won" : q.o === "L" ? "lost" : "drawn"}</title></circle>)}
        <rect x={0} y={base} width={W} height={20} rx={10} fill={even ? `url(#${id})` : "#5b6791"} />
        {ticks.map((v) => <g key={v}><line x1={X(v)} x2={X(v)} y1={base + 4} y2={base + 16} stroke="#fff" opacity={0.65} strokeWidth={1.4} /><text x={X(v)} y={base + 22 + f} textAnchor="middle" fontFamily="Space Grotesk" fontWeight={600} fontSize={f} fill="#d6deef">{v.toLocaleString("en-GB")}</text></g>)}
        {words.map(([a, b, t, c]) => b - a > wide(t, f, 700) + 10 && <text key={t} x={(a + b) / 2} y={base + 27 + f * 2} textAnchor="middle" fontFamily="Inter" fontWeight={700} fontSize={f} fill={c}>{t}</text>)}
        {s.flags.map((x, i) => { const at = X(x.runs), y = (up - level[i]!) * (FH + 5), [c, ink] = FLAG[x.key], n = numWide(x.runs.toLocaleString("en-GB"), num); return <g key={x.key}><line x1={at} x2={at} y1={y} y2={base + 20} stroke={c} strokeWidth={3} />
          <path d={`M${at} ${y} H${at + fw[i]!} l-9 ${FH / 2} l9 ${FH / 2} H${at} Z`} fill={c} /><text x={at + 9} y={y + FH / 2 + num * 0.35} fontFamily="Space Grotesk" fontWeight={700} fontSize={num} fill={ink}>{x.runs.toLocaleString("en-GB")}</text>
          <text x={at + 9 + n + 8} y={y + FH / 2 - f * 0.22} fontFamily="Inter" fontWeight={700} fontSize={f} fill={ink}>{x.word}</text><text x={at + 9 + n + 8} y={y + FH / 2 + f * 0.95} fontFamily="Inter" fontWeight={600} fontSize={f} fill={ink}>{x.says}</text></g>; })}
      </svg><div className="flx-t">{s.tell}</div></div>
  );
}
export function Flags({ d }: { d: FlagsT }) {
  const [box, W0] = useWidth(), W = (W0 || 1100) - 36, [whole, setWhole] = useState(false), l = whole ? d.strips : d.strips.slice(0, 4);
  return <div ref={box} data-chart className="flx">{W > 120 && l.map((s) => <Strip key={s.section} s={s} W={W} named={d.strips.length > 1} />)}
    {d.strips.length > 4 && <More whole={whole} set={setWhole} all={`Show all ${d.strips.length} competitions`} said="The first four are shown." />}</div>;
}

// ------------------------------------------------------------------ 77D · enough against whom?
const HALF = [["strong", "#6f9dff", "against a stronger side"], ["weak", "#ffcf5a", "against a weaker side"]] as const;
export function Against({ d }: { d: EnoughT }) {
  const [box, W0] = useWidth(), W = (W0 || 1100) - 36, f = fl(15), g = fl(13), n = d.rows.length, left = wide("even", g, 600) + 10, col = (W - left) / n, bw = Math.min(54, (col - 14) / 2), H = 170, foot = Math.ceil(24 + H + g + f + 14 + f * 0.35);
  const standing = bw >= numWide("100%", f) + 2 && col >= Math.max(...d.rows.map((r) => wide(r.band, f, 600))) + 8, band = Math.ceil(Math.max(...d.rows.map((r) => wide(r.band, f, 600)))) + 6, end = numWide("100%", f) + 8 + Math.max(...d.rows.flatMap((r) => HALF.map(([k]) => wide(`of ${r[k].n}`, g, 500)))) + 6;
  return (
    <div ref={box} data-chart className="agx">{standing ? <svg width={W} height={foot} style={{ maxWidth: "none" }}>
      {d.rows.map((r, i) => <g key={r.band}><title>{`${r.band}: ${HALF.map(([k, , t]) => (r[k].n ? `${r[k].text} won ${t} (${plural(r[k].n, "match")})` : `no match ${t}`)).join("; ")}`}</title><rect x={left + i * col} y={0} width={col} height={foot} fill="transparent" />{HALF.map(([k, c], j) => {
        const v = r[k].v, x = left + i * col + col / 2 + (j ? 2 : -2 - bw), h = v == null ? 0 : Math.max(3, (H * v) / 100), y = 24 + H - h; return <g key={k}>{v != null && <path d={`M${x} ${24 + H} V${y + Math.min(6, h)} Q${x} ${y} ${x + Math.min(6, h)} ${y} H${x + bw - Math.min(6, h)} Q${x + bw} ${y} ${x + bw} ${y + Math.min(6, h)} V${24 + H} Z`} fill={c} />}
          {v != null && <text x={x + bw / 2} y={24 + H + g + 5} textAnchor="middle" fontFamily="Inter" fontWeight={600} fontSize={g} fill={j ? "#ffd98a" : "#9dbcff"}>{r[k].n}</text>}</g>; })}
        <text x={left + i * col + col / 2} y={24 + H + g + f + 14} textAnchor="middle" fontFamily="Inter" fontWeight={600} fontSize={f} fill="#d6deef">{r.band}</text></g>)}
      <line x1={0} x2={W} y1={24 + H / 2} y2={24 + H / 2} stroke="#fff" strokeWidth={1.4} strokeDasharray="6 5" opacity={0.75} pointerEvents="none" /><text x={0} y={24 + H / 2 - 6} fontFamily="Inter" fontWeight={600} fontSize={g} fill="#d6deef">even</text>{d.rows.flatMap((r, i) => HALF.map(([k], j) => { const v = r[k].v, h = v == null ? 0 : Math.max(3, (H * v) / 100); return (
        <text key={r.band + k} x={left + i * col + col / 2 + (j ? 2 : -2 - bw) + bw / 2} y={24 + H - h - 7} textAnchor="middle" fontFamily="Space Grotesk" fontWeight={700} fontSize={f} fill="#fff" stroke="var(--board)" strokeWidth={5} paintOrder="stroke" pointerEvents="none">{r[k].text}</text>); }))}<line x1={left} x2={W} y1={24 + H} y2={24 + H} stroke="#7d8db5" strokeWidth={1.4} /></svg>
      : <div className="agx-l" style={{ ["--cols" as string]: `${band}px minmax(0, 1fr)` }}>{d.rows.map((r) => <div key={r.band} className="agx-r"><b className="t_">{r.band}</b><span>{HALF.map(([k, c]) => (
        <span key={k} className="agx-b"><i style={{ width: `calc((100% - ${end}px) * ${(r[k].v ?? 0) / 100})`, background: c }} /><b className="nm">{r[k].text}</b>{r[k].n > 0 && <small>of {r[k].n}</small>}</span>))}</span></div>)}</div>}
      <div className="agx-k">{HALF.map(([k, c, t]) => <span key={k}><i style={{ background: c }} />{t}</span>)}</div></div>
  );
}
