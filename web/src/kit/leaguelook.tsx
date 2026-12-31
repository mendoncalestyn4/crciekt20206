// The league race's two picked charts (the owner's picks of 30 December, design/chart-ideas/README.md): the table day by day with a play button (60B, the team page) and where everyone
// stood after each match day (60D, My team). Every number and word comes from the server (server/leaguelook.py).
import { useEffect, useRef, useState } from "react";
import type { LeagueDays } from "../api";
import { f0, ab, day, dayY, ord, plural } from "../format";
import { MatchLink } from "./base";
import { useWidth } from "./charts";
import { wide } from "./measure";
import { Disc } from "./teamlook";

const pts = (v: number | null) => (v == null ? "" : Number.isInteger(v) ? v.toLocaleString("en-GB") : v.toLocaleString("en-GB", { maximumFractionDigits: 1 }));
const ROW = 56, CUT = 14, BEAT = 750;     // (a row's height, the room the green line takes, and how long a match day lasts while it plays)

// ------------------------------------------------------------------ 60B · the table, day by day
export function TableByDay({ t }: { t: LeagueDays }) {
  const n = t.days.length, [at, setAt] = useState(n), [on, setOn] = useState(false), pos = useRef(n), [box, w] = useWidth();
  useEffect(() => { pos.current = n; setAt(n); setOn(false); }, [t, n]);
  useEffect(() => {
    if (!on) return;
    const id = window.setInterval(() => { pos.current = Math.min(n, pos.current + 1); setAt(pos.current); if (pos.current >= n) setOn(false); }, BEAT);
    return () => window.clearInterval(id);
  }, [on, n]);
  const play = () => { if (on) { setOn(false); return; } if (pos.current >= n) { pos.current = 1; setAt(1); } setOn(true); };
  const most = Math.max(1, ...t.teams.flatMap((x) => x.points.map((p) => p ?? 0))), games = Math.max(1, ...t.teams.map((x) => x.of));
  const W = w || 1200, lamps = W >= 560, bar = W >= 900, name = Math.max(...t.teams.map((x) => wide(x.team.toUpperCase(), 24, 400, "Bebas Neue") + x.team.length * 1.2)), nameW = Math.min(name + 6, W * (lamps ? 0.3 : 0.6));
  const free = W - 28 - 34 - 44 - 38 - nameW - 74 - 6 * 12 - (bar ? Math.max(120, W * 0.16) : 0), px = Math.max(8, Math.min(29, Math.floor(free / games) - 5));
  // the sides in the order of the day; the ones that hadn't played by then below them, by name
  const place = new Map(t.teams.map((x) => [x.team, x.places[at - 1] ?? null])), waiting = t.teams.filter((x) => place.get(x.team) == null).map((x) => x.team).sort(), of = t.teams.length - waiting.length;
  const row = (team: string) => (place.get(team) ?? of + 1 + waiting.indexOf(team)) - 1, cut = t.places > 0 ? t.places : 0;
  return (
    <div ref={box} data-chart className="tbd">
      <div className="tbd-h"><span>{`after match day ${at} of ${n} · ${dayY(t.days[at - 1]!)}`}</span><span>{`${t.counts}s`}</span></div>
      <div className="tbd-l" style={{ height: t.teams.length * ROW + (cut ? CUT : 0) }}>{cut > 0 && <i className="tbd-c" style={{ top: cut * ROW + CUT / 2 - 5 }} />}
        {t.teams.map((x) => { const k = row(x.team), p = place.get(x.team), was = at > 1 ? x.places[at - 2] ?? null : null, up = p != null && was != null ? was - p : 0, v = x.points[at - 1] ?? 0, past = x.games.filter((g) => g.day <= at), left = Math.max(0, x.of - past.length);
          return (
            <div key={x.team} className={`tbd-r${x.mine ? " mine_" : ""}${p == null ? " none_" : ""}`} style={{ transform: `translateY(${k * ROW + (cut && k >= cut ? CUT : 0)}px)`, gridTemplateColumns: `34px 44px 38px ${nameW}px ${lamps && bar ? `${games * (px + 5)}px minmax(120px, 1fr)` : "minmax(0, 1fr)"} 74px` }}>
              <b className={`nm${cut && p != null && p <= cut ? " in_" : ""}`}>{p ?? "–"}</b><span className={`rkb-m ${up > 0 ? "up_" : up < 0 ? "dn_" : ""}`}>{p == null ? "" : up > 0 ? `▲${up}` : up < 0 ? `▼${-up}` : "–"}</span><Disc team={x.team} px={38} /><b className="pn">{x.team}</b>
              {lamps ? <span className="tbd-g">{past.map((g) => <MatchLink key={g.id} id={g.id} className={`tbd-o o${g.o}`} style={{ width: px, height: px }} title={`v ${g.opp}: ${({ W: "won", L: "lost", D: "drawn", T: "tied" } as Record<string, string>)[g.o] ?? "no result"}, match day ${g.day}`}>{px >= 22 ? g.o : ""}</MatchLink>)}
                {Array.from({ length: left }, (_, i) => <i key={i} className="tbd-o next_" style={{ width: px, height: px }} />)}</span> : <span className="tbd-g"><small>{`${past.length} played`}</small></span>}
              {bar && <span className="tbd-k"><i style={{ width: `${(100 * v) / most}%` }} /></span>}<b className="nm v_">{pts(x.points[at - 1] ?? 0)}</b></div>); })}</div>
      {n > 1 && <div className="gr-c tbd-p"><button className="btn" onClick={play} aria-label={on ? "Pause" : "Play"}>{on ? "❚❚ Pause" : at >= n ? "▶ Play it" : "▶ Go on"}</button>
        <input type="range" min={1} max={n} step={1} value={at} aria-label="Match day" onChange={(e) => { setOn(false); pos.current = Number(e.target.value); setAt(pos.current); }} /><span className="gr-y nm">{`${at} / ${n}`}</span></div>}
    </div>
  );
}

// ------------------------------------------------------------------ 60D · where everyone stood
export function WhereStood({ t }: { t: LeagueDays }) {
  const [box, W0] = useWidth(), W = W0 || 1200, n = t.days.length, of = t.teams.length, narrow = W < 640;
  const nameW = narrow ? 48 : Math.min(W * 0.27, Math.max(...t.teams.map((x) => wide(x.team.toUpperCase(), 23, 400, "Bebas Neue") + x.team.length * 1.2)) + 6), END = narrow ? 58 : 128, CELL = 32;
  // as many match days as there's room for, evenly spread, the first and the last among them
  const fit = Math.max(4, Math.floor((W - 38 - 12 - nameW - 24 - END) / (CELL + 4))), days = n <= fit ? Array.from({ length: n }, (_, i) => i) : [...new Set(Array.from({ length: fit }, (_, i) => Math.round((i * (n - 1)) / (fit - 1))))];
  const shade = (p: number) => (t.places ? (p <= t.places ? { g: 1, a: 1 - (0.55 * (p - 1)) / Math.max(1, t.places - 1 || 1) } : { g: 0, a: 0.75 - (0.6 * (p - t.places - 1)) / Math.max(1, of - t.places - 1 || 1) }) : { g: 1, a: 1 - (0.85 * (p - 1)) / Math.max(1, of - 1) });
  return (
    <div ref={box} data-chart className="wst" style={{ ["--n" as string]: days.length, ["--name" as string]: `${nameW}px`, ["--end" as string]: `${END}px` }}>
      {days.length < n && <div className="wst-m">{`${days.length} of the ${f0(n)} match days, evenly spread`}</div>}
      <div className="wst-r head_"><span>match day</span><span className="wst-c">{days.map((i) => <small key={i} title={dayY(t.days[i]!)}>{i + 1}</small>)}</span><span>{t.done ? "finished" : "now"}</span></div>
      {t.teams.map((x) => <div key={x.team} className={`wst-r${x.mine ? " mine_" : ""}`}><span className="wst-t"><Disc team={x.team} px={38} /><b className="pn">{narrow ? ab(x.team) : x.team}</b></span>
        <span className="wst-c">{days.map((i) => { const p = x.places[i]; if (p == null) return <i key={i} className="none_" title={`${x.team}: hadn't played by ${day(t.days[i]!)}`} />; const s = shade(p);
          return <i key={i} className={s.g ? `go_${s.a >= 0.61 ? " dark_" : ""}` : ""} style={{ ["--a" as string]: s.a }} title={`${x.team}: ${ord(p)} after match day ${i + 1} (${day(t.days[i]!)}), ${plural(x.points[i] ?? 0, t.counts)}`}><b>{p}</b></i>; })}</span>
        <span className="wst-e"><b className={`nm${t.places && x.places[n - 1]! <= t.places ? " in_" : ""}`}>{ord(x.places[n - 1]!)}</b>{!narrow && <small>{`${pts(x.points[n - 1]!)} ${t.counts === "point" ? (x.points[n - 1] === 1 ? "pt" : "pts") : x.points[n - 1] === 1 ? "win" : "wins"}`}</small>}</span></div>)}</div>
  );
}
