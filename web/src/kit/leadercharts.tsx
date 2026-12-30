// The Leaders pages' charts, the owner's picks of 22 December (NEW_SITE_PLAN.md section 30): the podium (13A) and the rank
// race (15A).
import { useState } from "react";
import type { RankRaceT, SbsBar } from "../api";
import { fx, ord } from "../format";
import { asWords, useTheme } from "../theme";
import { Logo, Num, PName } from "./base";
import { alpha, useWidth } from "./charts";
import { NUMF, sc } from "./look";
import { useFonts, wide } from "./measure";

const show = (v: number, d: number) => (d ? fx(v, d) : Math.round(v).toLocaleString("en-GB"));
const BLOCK: Record<number, number> = { 1: 214, 2: 160, 3: 122 };

/** Chart 13: the best three on a podium (level ones on the same step), everyone else beside it with how far they are
 *  behind the leader; the player you looked for lit up. */
export function Podium({ rows, reference, decimals }: { rows: SbsBar[]; reference: number | null; decimals: number }) {
  const [box, w] = useWidth();
  useFonts();
  const top = rows.slice(0, 3), rest = rows.slice(3), beside = w >= 980 && rest.length > 0 && rest.length <= 7;
  // the winner in the middle, the second on the left, the third on the right
  const stage = top.length === 3 ? [top[1]!, top[0]!, top[2]!] : top.length === 2 ? [top[1]!, top[0]!] : top;
  const room = Math.min(300, ((beside ? w * 0.68 : w) || 800) / Math.max(3, top.length)) - 14;
  const size = (name: string) => Math.max(17, Math.min(31, Math.floor((31 * room) / Math.max(1, wide(name.toUpperCase(), 31 * 1.45, 400, "Bebas Neue") * 1.09))));
  return (
    <div ref={box} data-chart className={`pod${beside ? " beside" : ""}`}>
      <div className="pod-s">{stage.map((r) => { const k = r.place ?? 1; return (
        <div className={`pod-p p${k}${r.hi ? " hi" : ""}`} key={r.player} style={{ width: room }}>
          <span className="disc"><Logo team={r.badge ?? r.team} size={52} on="light" fallback /></span>
          <PName p={r.player} px={size(r.player)} /><Num v={r.text} px={32} style={k === 1 ? undefined : { color: "var(--ink)" }} />
          <div className="blk" style={{ height: BLOCK[k] ?? 122 }}><b>{k}</b><small>{r.line}</small></div>
        </div>); })}</div>
      {rest.length > 0 && <div className="pod-l"><div className="k3">Still chasing</div>
        <div className={rest.length > 7 ? "cols" : ""}>{rest.map((r) => (
          <div className={`pod-r${r.hi ? " hi" : ""}`} key={r.player}><i>{r.place}</i><Logo team={r.badge ?? r.team} size={36} room={rest.map((x) => x.badge ?? x.team)} />
            <span><PName p={r.player} px={17} /><small>{Number(r.behind?.replace(/,/g, "")) ? `${r.behind} behind` : "level with the leader"}</small></span><b>{r.text}</b></div>))}</div></div>}
      {reference != null && <div className="pod-a">The average player here: <b>{show(reference, Math.max(decimals, 1))}</b></div>}
    </div>
  );
}

const curve = (pts: [number, number][]) => pts.reduce((d, [x, y], i) => { if (!i) return `M ${x} ${y}`; const [px, py] = pts[i - 1]!, mx = (px + x) / 2; return `${d} C ${mx} ${py} ${mx} ${y} ${x} ${y}`; }, "");

/** Chart 15: every team's place by rating, season by season, as a race: yours in bold gold with its place on it, three
 *  rivals in colours, the others grey; point at any team to follow it. */
/** A name beside a line's end, smaller when its place is narrower, on two lines when that isn't enough. */
const fitName = (name: string, has: number) => { const k = has / (wide(name.toUpperCase(), 24, 400, "Bebas Neue") * 1.04); return k >= 1 ? undefined : k > 0.72 ? { fontSize: 24 * k } : { fontSize: 18, whiteSpace: "normal" as const, lineHeight: 1 }; };

export function RankRaceChart({ race }: { race: RankRaceT }) {
  const t = useTheme();
  const [box, w] = useWidth();
  useFonts();
  const [over, setOver] = useState("");
  const rows = Math.min(10, Math.max(...race.teams.map((x) => x.ranks[x.ranks.length - 1] ?? 1).filter((r) => r <= 10), Math.min(race.of, 10)));
  // below the top ten: a line for each team shown that's there now (yours, a rival you picked), and one for the years when others were
  const under = (i: number) => race.teams.filter((q) => (q.ranks[i] ?? 0) > rows).sort((a, b) => a.ranks[i]! - b.ranks[i]!).map((q) => q.team);
  const lower = race.labels.map((_, i) => under(i)), n = race.labels.length, now = lower[n - 1]?.length ?? 0;
  const lines = rows + Math.max(now, lower.some((q) => q.length) ? 1 : 0);
  const step = 48, top = 28, left = 74, name = Math.max(...race.teams.map((x) => wide(x.team.toUpperCase(), 24, 400, "Bebas Neue"))) * 1.04, right = Math.min(now ? 410 : 360, Math.ceil(name) + (now ? 206 : 156));
  const H = top + lines * step + 26, plot = Math.max(120, (w || 1100) - left - right);
  const x = (i: number) => left + (n > 1 ? (i / (n - 1)) * plot : plot / 2), y = (k: number) => top + (Math.min(k, lines) - 0.5) * step - 4;
  const at = (q: RankRaceT["teams"][number], i: number) => { const r = q.ranks[i]!; return y(r <= rows ? r : rows + 1 + Math.max(0, lower[i]!.indexOf(q.team))); };
  const hues = [t.blue, t.teal, t.violet], rivals = race.teams.filter((q) => q.follow).map((q) => q.team);
  const colour = (q: RankRaceT["teams"][number]) => (q.mine ? t.led : q.follow ? hues[rivals.indexOf(q.team)] ?? t.blue : t.dark ? alpha(t.grey, 0.55) : "#b7c1d4");
  const f = sc(14), every = Math.max(1, Math.ceil((Math.max(...race.labels.map((s) => wide(s, f, 600))) + 12) / (plot / Math.max(1, n - 1))));
  const order = [...race.teams].sort((a, b) => Number(a.team === over) - Number(b.team === over) || Number(a.mine) - Number(b.mine) || Number(a.follow) - Number(b.follow));
  const place = (k: number) => <text key={k} x={0} y={y(k)} dominantBaseline="central" fontFamily="Bebas Neue" fontSize={24} letterSpacing=".02em" fill={k <= 3 ? t.gold_t : t.dim}>{k > rows + 1 ? "" : k > rows ? "lower" : ord(k)}</text>;
  return (
    <div ref={box} className="rrace" data-chart style={{ height: H }}>
      {w > 0 && <svg width={w} height={H} role="img" aria-label="Each team's place by rating">
        {Array.from({ length: lines }, (_, i) => (i % 2 ? null : <rect key={i} x={left - 12} y={y(i + 1) - 24} width={plot + 24} height={48} rx={10} fill={t.dark ? alpha(t.ink, 0.05) : t.page} />))}
        {Array.from({ length: lines }, (_, i) => place(i + 1))}
        {order.map((q) => {
          const pts = q.ranks.map((r, i) => (r == null ? null : ([x(i), at(q, i)] as [number, number]))).map((p, i) => ({ p, i })).filter((p): p is { p: [number, number]; i: number } => p.p != null);
          const lit = q.team === over, bold = q.mine || lit, col = lit && !q.mine && !q.follow ? t.ink : colour(q);
          return (
            <g key={q.team} opacity={over && !lit && !q.mine ? 0.35 : 1} onMouseEnter={() => setOver(q.team)} onMouseLeave={() => setOver("")}>
              <path d={curve(pts.map((p) => p.p))} fill="none" stroke="transparent" strokeWidth={18} />
              <path d={curve(pts.map((p) => p.p))} fill="none" stroke={col} strokeWidth={q.mine ? 11 : lit ? 7 : q.follow ? 5 : 3.5} strokeLinecap="round" />
              {pts.map(({ p: [px, py], i }) => { const r = q.ranks[i]!, words = `${q.team}, ${i === n - 1 ? "now" : race.by === "season" ? `after ${race.labels[i]}` : race.labels[i]}: ${ord(r)}, rated ${q.ratings[i]}`; return bold
                ? <g key={i}><circle cx={px} cy={py} r={13} fill={t.dark ? t.tile : "#fff"} stroke={col} strokeWidth={4} /><text x={px} y={py} dy={0.5} dominantBaseline="central" textAnchor="middle" fontFamily={NUMF} fontWeight={700} fontSize={sc(13)} fill={asWords(t, col)}>{r}</text><title>{words}</title></g>
                : <circle key={i} cx={px} cy={py} r={pts.length === 1 ? 5 : 9} fill={pts.length === 1 ? col : "transparent"}><title>{words}</title></circle>; })}
            </g>);
        })}
        {race.labels.map((s, i) => ((n - 1 - i) % every ? null : <text key={s + i} x={x(i)} y={H - 10} textAnchor="middle" fontFamily="Inter" fontWeight={600} fontSize={f} fill={t.dim}>{s}</text>))}
      </svg>}
      {w > 0 && race.teams.map((q) => { const r = q.ranks[n - 1] ?? rows; return (
        <span key={q.team} className={`rr-t${q.mine ? " mine" : ""}${q.team === over ? " lit" : ""}`} style={{ top: (q.ranks[n - 1] == null ? y(rows) : at(q, n - 1)) - 23, left: left + plot + 22, width: right - 24 }} tabIndex={0} title={`${q.team}: ${ord(r)} now, rated ${q.ratings[n - 1]}`}
          onMouseEnter={() => setOver(q.team)} onMouseLeave={() => setOver("")} onFocus={() => setOver(q.team)} onBlur={() => setOver("")}>
          <Logo team={q.team} size={34} on={q.mine && !t.dark ? "dark" : undefined} fallback /><b style={fitName(q.team, right - 24 - 28 - 52 - (r > rows ? 90 : 46))}>{q.team}</b><small>{r > rows ? `${ord(r)} · ` : ""}{q.ratings[n - 1]}</small></span>); })}
    </div>
  );
}
