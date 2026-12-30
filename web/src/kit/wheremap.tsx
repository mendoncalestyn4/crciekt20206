// The map of where a side wins (round 9, N15; the owner's pick of 23 December): national sides on the world, league and
// domestic sides on their own country. The shapes are Natural Earth's (public domain), kept in the site (shapes.json), so
// it works without the internet; they're only loaded by a page that shows a map.
import { useEffect, useMemo, useState } from "react";
import type { MapPlace, WhereMapT } from "../api";
import { ab, plural, rnd, wdl } from "../format";
import { useTheme } from "../theme";
import { T } from "../shell/names";
import { Explain, Lamp, Logo, MatchLink, three } from "./base";
import { inkOn, useFonts, wide } from "./measure";
import { ROW } from "./sizes";

type Land = { w: number; h: number; lon0: number; lat1: number; kx: number; ky: number; shapes: string[]; also: string };
type Shapes = { world: { w: number; h: number; lon0: number; lat1: number; kx: number; ky: number; land: string; places: Record<string, string> }; lands: Record<string, Land> };

const mix = (a: string, b: string, k: number) => { const p = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)), x = p(a), y = p(b);
  return `#${x.map((v, i) => Math.round(v + (y[i]! - v) * k).toString(16).padStart(2, "0")).join("")}`; };

/** How often they win there, as a colour: orange for never, through grey at half, to blue for always. */
export function useHeat() {
  const t = useTheme(), even = t.dark ? "#8a93a3" : "#aab2be", bad = "#e07a1f";
  return (pct: number | null) => (pct == null ? even : pct >= 50 ? mix(even, t.blue, (pct - 50) / 50) : mix(even, bad, (50 - pct) / 50));
}

const said = (p: MapPlace) => p.town || p.place;
const rec = (p: MapPlace) => wdl(p.won, p.drawn, p.lost);

export function WhereMap({ m, team }: { m: WhereMapT; team: string }) {
  const t = useTheme(), heat = useHeat();
  const [shapes, setShapes] = useState<Shapes | null>(null), [pick, setPick] = useState("");
  useFonts();
  useEffect(() => { let on = true; void import("./shapes.json").then((x) => { if (on) setShapes(x.default as unknown as Shapes); }); return () => { on = false; }; }, []);
  useEffect(() => setPick(""), [m]);
  const world = m.map === "world", land = shapes ? (world ? shapes.world : shapes.lands[m.map]) : undefined;
  const W = 1000, k = land ? W / land.w : 1, H = land ? Math.round(land.h * k) : 400;
  // a circle for each place, bigger for more matches, moved apart where two would touch (England and Wales, two sides in one town)
  const dots = useMemo(() => {
    if (!land) return [];
    const most = Math.max(...m.places.map((p) => p.played), 1), small = world ? 11 : 15, big = world ? 27 : 34;
    const d = m.places.filter((p) => p.lat != null && p.lon != null).map((p) => {
      const x = (p.lon! - land.lon0) * land.kx * k, y = (land.lat1 - p.lat!) * land.ky * k;
      return { p, x0: x, y0: y, x, y, r: small + (big - small) * Math.sqrt(p.played / most) };
    });
    for (let n = 0; n < 240; n++) {
      for (let i = 0; i < d.length; i++) for (let j = i + 1; j < d.length; j++) {
        const a = d[i]!, b = d[j]!, dx = b.x - a.x || 0.01 * (j - i), dy = b.y - a.y || 0.01, far = Math.hypot(dx, dy), need = a.r + b.r + 3;
        if (far < need) { const s = (need - far) / 2 / far; a.x -= dx * s; a.y -= dy * s; b.x += dx * s; b.y += dy * s; }
      }
      for (const a of d) { a.x += (a.x0 - a.x) * 0.04; a.y += (a.y0 - a.y) * 0.04; a.x = Math.min(W - a.r - 2, Math.max(a.r + 2, a.x)); a.y = Math.min(H - a.r - 2, Math.max(a.r + 2, a.y)); }
    }
    return d;
  }, [land, m, k, H, world]);
  const row = m.places.find((p) => p.place === pick) ?? (pick === "nowhere" ? m.nowhere : undefined);
  const fills = useMemo(() => new Map(m.places.flatMap((p) => p.place.split(" & ").map((c) => [c, p] as const))), [m]);
  if (!m.places.length && !m.nowhere) return <div className="plain">No matches here yet.</div>;
  return (<>
    {!m.places.length ? null : land ? <svg data-chart className="wm" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Where ${team} win`}>
      <g transform={`scale(${k})`}>
        {world ? <><path d={shapes!.world.land} fill={t.track} />
          {Object.entries(shapes!.world.places).map(([name, d]) => { const p = fills.get(name); return p
            ? <path key={name} d={d} fill={heat(p.pct)} className="on" role="button" tabIndex={0} onClick={() => setPick(pick === p.place ? "" : p.place)}
                onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setPick(pick === p.place ? "" : p.place); } }}><title>{`${said(p)}: ${rec(p)}`}</title></path> : null; })}</>
          : <>{(land as Land).also && <path d={(land as Land).also} fill={t.track} opacity={0.45} />}{(land as Land).shapes.map((d, i) => <path key={i} d={d} fill={t.track} stroke={t.edge} strokeWidth={1 / k} />)}</>}
      </g>
      {dots.filter((d) => Math.hypot(d.x - d.x0, d.y - d.y0) > 9).map((d) => <line key={d.p.place} x1={d.x0} y1={d.y0} x2={d.x} y2={d.y} stroke={t.dim} strokeWidth={1.2} />)}
      {dots.map((d) => { const c = heat(d.p.pct), on = pick === d.p.place, words = d.p.pct == null ? "–" : `${rnd(d.p.pct)}`, px = Math.max(12.5, Math.min(d.r * 0.9, 22)); return (
        <g key={d.p.place} className={`wm-d${on ? " on" : ""}`} role="button" tabIndex={0} onClick={() => setPick(on ? "" : d.p.place)}
          onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setPick(on ? "" : d.p.place); } }}>
          <title>{`${said(d.p)}${d.p.town && d.p.place !== d.p.town ? ` (${d.p.place})` : ""}: ${plural(d.p.played, "match")}, won ${d.p.won}, lost ${d.p.lost}${d.p.drawn ? `, drawn ${d.p.drawn}` : ""}${d.p.pct == null ? "" : ` (${rnd(d.p.pct)}% of those with a winner)`}`}</title>
          <circle cx={d.x} cy={d.y} r={d.r} fill={c} stroke={d.p.own ? t.led : on ? t.ink : t.tile} strokeWidth={d.p.own || on ? 3 : 1.5} />
          {wide(words, px, 700) < d.r * 1.8 && <text x={d.x} y={d.y + px * 0.35} textAnchor="middle" fontFamily="Space Grotesk" fontWeight={700} fontSize={px} fill={inkOn(c)}>{words}</text>}</g>); })}
    </svg> : shapes ? <div className="note">There's no map for {m.map || "these matches"}: every place is listed below.</div> : <div className="empty working" style={{ minHeight: 380 }}>Drawing the map…</div>}
    {m.places.length > 0 && <div className="legend"><span><i style={{ background: heat(0) }} />never win there</span><span><i style={{ background: heat(50) }} />half the time</span><span><i style={{ background: heat(100) }} />always win there</span>
      <span>the number: % won of the matches with a winner</span><span>a bigger circle: more matches</span><span><i className="dot" style={{ border: `3px solid ${t.led}`, background: "none" }} />home</span></div>}
    {!m.places.length && <div className="plain">Every match here was on neutral or unknown ground, so there's nothing to put on the map yet.</div>}
    <div className="wm-l">{[...m.places, ...(m.nowhere ? [{ ...m.nowhere, place: "nowhere" }] : [])].map((p) => { const name = p.place === "nowhere" ? "Neutral or unknown ground" : said(p); return (
      <button key={p.place} className={pick === p.place ? "on" : ""} onClick={() => setPick(pick === p.place ? "" : p.place)}>
        <i style={{ background: heat(p.pct) }} /><Logo team={p.place} size={32} room={m.places.map((y) => y.place)} /><b>{name}</b><span>{rec(p)}{p.pct == null ? "" : ` · ${rnd(p.pct)}%`}</span></button>); })}</div>
    {row && <div className="wm-g"><div className="k3">{pick === "nowhere" ? "Neutral or unknown ground" : said(row)} · every match</div>
      <table className="c"><tbody>{row.games.map((g) => <tr key={g.id}><td><span className="tn dimn">{g.date}</span></td><td><Lamp o={g.outcome} /></td>
        <td className="lead"><span className="cell"><Logo team={g.opp} size={ROW} room={row.games.map((y) => y.opp)} /><MatchLink id={g.id} className="why lk">v {ab(g.opp) === g.opp ? g.opp : g.opp}</MatchLink></span></td>
        <td><span className="why"><T>{g.result}</T></span></td></tr>)}</tbody></table></div>}
    {!row && <div className="note">{m.places.length ? "Click a circle or a name for every match there." : "Click it for every match."}</div>}
    <Explain {...three(m)} /></>);
}
