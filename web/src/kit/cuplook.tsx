// The knockouts (the owner's picks of 30 December, design/chart-ideas/README.md): the road to the cup (63A) in Seasons, Competitions, and knockout night, game by game (63C) in Insights, A side up
// close. Every number and word comes from the server (server/cuplook.py).
import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import type { CupNightT, CupRoadT, KoGame } from "../api";
import { ab, dayY } from "../format";
import { MatchLink, PName } from "./base";
import { useWidth } from "./charts";
import { ts } from "./look";
import { nameWide, wide } from "./measure";
import { Cup, Disc } from "./teamlook";

/** Short names for the sides of one picture: their letters, or their first word where two sides have the same letters (Paarl Panthers and Pretoria Pumas are both PP). */
const shorts = (games: KoGame[]): Record<string, string> => {
  const all = [...new Set(games.flatMap((g) => g.teams.map((x) => x.team)))], n: Record<string, number> = {}; all.forEach((t) => { n[ab(t)] = (n[ab(t)] ?? 0) + 1; });
  return Object.fromEntries(all.map((t) => [t, n[ab(t)]! > 1 ? t.split(" ")[0]! : ab(t)]));
};
const digits = (t: string, px: number) => wide(t, px, 700, "Space Grotesk");

// ------------------------------------------------------------------ 63A · the road to the cup
/** One game on the road: both sides with their scores, the one that went through lit, who was the best and how it was won. `w`: how wide it's drawn. */
function Tie({ g, w, big, gold, names, children }: { g: KoGame; w: number; names: Record<string, string>; big?: boolean; gold?: boolean; children?: ReactNode }) {
  const px = big ? 28 : 23, disc = big ? 42 : 38, room = w - 2 * 8 - 2 * 8 - disc - 9 - 8 - 6;
  const name = (x: KoGame["teams"][number]) => (nameWide(x.team, px) + digits(x.score, px - 3) > room ? names[x.team] ?? ab(x.team) : x.team);
  return (
    <div className={`cr-t${big ? " big_" : ""}${gold ? " gold_" : ""}`} data-tie={g.id}>
      {children}
      <MatchLink id={g.id} className="cr-m" title={`${g.teams[0]?.team} v ${g.teams[1]?.team}, ${dayY(g.date)}: ${g.result}. Open the match`}>
        {g.teams.map((x, i) => <span key={x.team} className={`cr-s${x.won ? " on" : ""}`} data-row={i}><Disc team={x.team} px={disc} /><span className="pn" style={{ fontSize: px }} title={x.team}>{name(x)}</span><b style={{ fontSize: px - 3 }}>{x.score}</b></span>)}</MatchLink>
      <span className="cr-w">{g.by}</span>
      {g.best && <span className="cr-p"><PName p={g.best} px={18} /> <small>was the best</small></span>}
    </div>
  );
}
type Line = { d: string; on: boolean };
export function CupRoad({ d }: { d: CupRoadT }) {
  const [box, W0] = useWidth(), W = W0 || 900, plot = useRef<HTMLDivElement>(null), [lines, setLines] = useState<Line[]>([]);
  const f = d.final, champ = d.champion, deep = (s: "l" | "r") => Math.max(0, ...d.nodes.filter((n) => n.side === s).map((n) => n.level));
  const L = deep("l"), R = deep("r"), cols = L + R, gap = 34, pad = 22;
  // as wide as the cup's own column can be with every other at least 178 wide; too narrow for that: the cup on top, and the two roads to it side by side under it
  const mid = Math.max(270, Math.min(400, (W - 2 * pad) * (cols > 2 ? 0.27 : 0.36))), side = cols ? (W - 2 * pad - mid - cols * gap) / cols : 0, flat = cols > 0 && side < 178;
  const cw = flat ? (W - 2 * pad - (L && R ? gap : 0)) / (L && R ? 2 : 1) : Math.min(side, 380);
  const names = shorts([...d.nodes, ...(f ? [f] : [])]);
  // a round's games in the order of the ones they lead to
  const order: Record<string, number> = {};
  const round = (s: "l" | "r", k: number) => { const l = d.nodes.filter((n) => n.side === s && n.level === k).sort((a, b) => (order[a.to] ?? 0) - (order[b.to] ?? 0) || a.slot - b.slot); l.forEach((n, i) => { order[n.id] = i; }); return l; };
  const rounds = (["l", "r"] as const).map((s) => Array.from({ length: s === "l" ? L : R }, (_, k) => round(s, k + 1)));
  useLayoutEffect(() => {
    const host = plot.current; if (!host) return;
    const draw = () => {
      const o = host.getBoundingClientRect(), z = o.width / (host.offsetWidth || 1) || 1, at = (id: string) => host.querySelector(`[data-tie="${id}"]`);
      const box = (e: Element) => { const r = e.getBoundingClientRect(); return { l: (r.left - o.left) / z, r: (r.right - o.left) / z, t: (r.top - o.top) / z, b: (r.bottom - o.top) / z }; };
      const out: Line[] = [];
      for (const n of d.nodes) {
        const a = at(n.id), b = n.to ? at(n.to) : host.querySelector("[data-cup]"); if (!a || !b) continue;
        const row = n.to ? b.querySelector(`[data-row="${n.slot}"]`) ?? b : b, A = box(a), B = box(b), y1 = (box(a.querySelector(".on") ?? a).t + box(a.querySelector(".on") ?? a).b) / 2, y2 = (box(row).t + box(row).b) / 2;
        if (flat) { const x = (A.l + A.r) / 2, x2 = n.level === 1 && f ? Math.max(B.l + 24, Math.min(B.r - 24, x)) : x; out.push({ d: `M ${x} ${A.t} V ${B.b}`, on: false }); if (x2 !== x) out[out.length - 1]!.d = `M ${x} ${A.t} V ${(A.t + B.b) / 2} H ${x2} V ${B.b}`; }
        else if (n.side === "l") { const x = (A.r + B.l) / 2; out.push({ d: `M ${A.r} ${y1} H ${x} V ${y2} H ${B.l}`, on: false }); }
        else { const x = (A.l + B.r) / 2; out.push({ d: `M ${A.l} ${y1} H ${x} V ${y2} H ${B.r}`, on: false }); }
        out[out.length - 1]!.on = Boolean(champ) && n.through === champ;
      }
      out.sort((a, b) => Number(a.on) - Number(b.on));
      setLines((was) => (JSON.stringify(was) === JSON.stringify(out) ? was : out));
    };
    draw();
    const ro = new ResizeObserver(draw); ro.observe(host); host.querySelectorAll("[data-tie]").forEach((e) => ro.observe(e));
    return () => ro.disconnect();
  }, [d, W, flat]);
  const head = (g: KoGame) => <span className="cr-h"><b className="pn">{g.stage}</b><small>{dayY(g.date)}</small></span>;
  const tie = (g: KoGame) => <Tie key={g.id} g={g} w={cw} names={names} gold={Boolean(champ) && g.through === champ}>{head(g)}</Tie>;
  const top = (
    <div className={`cr-c${d.nodes.length ? "" : " one_"}`} data-cup style={{ width: flat || !d.nodes.length ? "100%" : mid }}>
      <div className={`cr-cup${champ || d.shared.length ? "" : " wait_"}`}><Cup opp={champ || undefined} px={132} />
        {champ ? <><b className="pn" style={{ fontSize: Math.min(38, Math.max(24, (38 * ((flat ? W : d.nodes.length ? mid : W * 0.5) - 20)) / Math.max(1, nameWide(champ, 38)))) }}>{champ}</b><span className="cr-k">champions</span></>
          : d.shared.length ? <><span className="cr-two">{d.shared.map((t) => <Disc key={t} team={t} px={46} />)}</span><b className="pn" style={{ fontSize: 26 }}>{d.shared.map((t) => names[t] ?? ab(t)).join(" and ")}</b><span className="cr-k">share the title</span></>
          : <><b className="pn" style={{ fontSize: 28 }}>{f ? "No winner" : "Still to come"}</b>{d.waiting.length > 0 && <span className="cr-two">{d.waiting.map((t) => <Disc key={t} team={t} px={46} title={`${t}: through`} />)}</span>}</>}</div>
      {f && <Tie g={f} w={flat ? Math.min(W - 2 * pad, 460) : d.nodes.length ? mid : Math.min(460, W * 0.45)} names={names} big>{head(f)}</Tie>}
    </div>);
  return (
    <div ref={box} data-chart className="cr" style={{ ["--cw" as string]: `${cw}px`, ["--gp" as string]: `${gap}px` }}>
      <div ref={plot} className={`cr-g${flat ? " flat_" : ""}`}>
        <svg className="cr-l" aria-hidden>{lines.map((l, i) => <path key={i} d={l.d} className={l.on ? "on" : ""} />)}</svg>
        {flat ? <>{top}<div className="cr-two2">{rounds.map((r, i) => r.length > 0 && <div key={i} className="cr-r">{r.map((games, k) => <div key={k} className="cr-col">{games.map(tie)}</div>)}</div>)}</div></>
          : <>{[...rounds[0]!].reverse().map((games, i) => <div key={`l${i}`} className="cr-col">{games.map(tie)}</div>)}{top}{rounds[1]!.map((games, i) => <div key={`r${i}`} className="cr-col">{games.map(tie)}</div>)}</>}
      </div>
    </div>
  );
}
/** A knockout game on nobody's road to the cup (the Plate Final, a semi-final whose winner isn't in the final): its card by itself. */
export function Aside({ games }: { games: KoGame[] }) {
  if (!games.length) return null;
  return <div className="cr cr-a" data-chart>{games.map((g) => <Tie key={g.id} g={g} w={360} names={shorts(games)}><span className="cr-h"><b className="pn">{g.stage}</b><small>{dayY(g.date)}</small></span></Tie>)}</div>;
}

// ------------------------------------------------------------------ 63C · knockout night, game by game
export function CupNight({ d, team }: { d: CupNightT; team: string }) {
  const [box, W0] = useWidth(), W = W0 || 900, gap = 16, n = d.games.length, room = Math.max(1, Math.floor((W + gap) / (300 + gap)));
  // as many in a row as fit, the rows as even as they can be (four in a room for three: two and two)
  const lines = Math.ceil(n / Math.min(room, n || 1)), across = Math.ceil(n / Math.max(1, lines)), w = ((W - gap * (across - 1)) / across) * (n === 1 && W >= 700 ? 0.5 : 1) - 40, names = shorts(d.games);
  const most = Math.max(1, ...d.games.flatMap((g) => g.teams.map((x) => x.runs)));
  const half = (w - 14) / 2, long1 = Math.max(1, ...d.games.flatMap((g) => [g.bat, g.ball].map((x) => (x ? nameWide(x.player, ts(23)) : 0)))), px = Math.max(16, Math.min(23, Math.floor((23 * half) / long1)));
  const best = (label: string, x: KoGame["bat"] | KoGame["ball"], after: string) => x && <div className="kn-b"><small>{label}</small><PName p={x.player} px={px} /><span><b className="nm">{x.text}</b>{after && <small> {after}</small>}</span></div>;
  return (
    <div ref={box} data-chart className="kn" style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))` }}>{d.games.map((g) => {
      const name = (x: KoGame["teams"][number]) => (nameWide(x.team, 24) + digits(x.score, 25) + 40 + 10 + 12 > w ? names[x.team] ?? ab(x.team) : x.team);
      return (
        <div key={g.id} className={`kn-c${n === 1 && W >= 700 ? " lone_" : ""}${g.stage === "Final" ? " fin_" : ""}${g.teams.some((x) => x.team === team) ? " ours_" : ""}`}>
          <span className="kn-h"><b className="pn">{g.stage}</b><small>{dayY(g.date)}</small></span>
          <MatchLink id={g.id} className="kn-m" title={`${g.result}. Open the match`}>{g.teams.map((x) => (
            <span key={x.team} className={`kn-s${x.won ? " on" : ""}`}><Disc team={x.team} px={40} /><span className="pn" title={x.team}>{name(x)}</span><b className="nm">{x.score}</b><i><u style={{ width: `${Math.max(1, (100 * x.runs) / most)}%` }} /></i></span>))}</MatchLink>
          <div className="kn-two">{best("best with the bat", g.bat, g.bat ? `off ${g.bat.balls}` : "")}{best("best with the ball", g.ball, "")}</div>
          <span className={`kn-w${g.through ? "" : " none_"}`}>{g.by}</span>
        </div>); })}</div>
  );
}
