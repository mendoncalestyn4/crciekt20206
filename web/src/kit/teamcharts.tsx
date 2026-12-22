// My team's charts, the owner's picks of 22 December (NEW_SITE_PLAN.md section 30): the form battery (8E), the
// scoreboards (9C) and the series on TV (10E).
import { useMemo, type ReactNode } from "react";
import type { MyTeam, Result, Series } from "../api";
import { ab, day, dayY, fmtOf, FORMAT, ord, plural } from "../format";
import { useTheme } from "../theme";
import { Logo, MatchLink, Num, PName } from "./base";
import { useWidth } from "./charts";
import { inkOn, under, wide } from "./measure";

/** "by 87 runs", "by 3 wkts", "by inns & 23", "drawn"... from the team's side, for a small space */
const by = (r: Result) => {
  if (r.outcome === "D") return "drawn";
  if (r.outcome === "T") return "tied";
  if (r.outcome === "NR") return "no result";
  if (r.innings_win) return r.margin_runs != null ? `by inns & ${r.margin_runs}` : "by an innings";
  return r.margin_runs != null ? `by ${plural(r.margin_runs, "run")}` : r.margin_wickets != null ? `by ${plural(r.margin_wickets, "wkt")}` : "";
};
/** a match said in full, for whoever points at it */
const full = (r: Result) => `${dayY(r.date)} v ${r.opp}: ${r.result} (open the match)`;

/** Chart 8: each format as a battery of five cells, its last five matches: a win fills a cell, a draw half fills it, a
 *  defeat leaves it empty, the wins pushed to the left; beside it the share won, and whether it's charging or draining. */
export function FormBattery({ forms }: { forms: NonNullable<MyTeam["forms"]> }) {
  const t = useTheme();
  const green = under(t.win);
  return (
    <div className="batts" data-chart style={{ ["--cell" as string]: green, ["--cell-ink" as string]: inkOn(green) }}>
      {forms.map((f) => <Battery key={f.section} f={f} />)}
    </div>
  );
}

const PLACE: Record<Result["outcome"], number> = { W: 0, D: 1, T: 1, NR: 2, L: 3 };

function Battery({ f }: { f: NonNullable<MyTeam["forms"]>[number] }) {
  const t = useTheme(), rs = f.results, n = f.form.n, tr = f.form.trend;
  const count = (o: Result["outcome"]) => rs.filter((r) => r.outcome === o).length;
  const rest = [count("D") ? `${count("D")} drawn` : "", count("T") ? `${count("T")} tied` : "", count("NR") ? `${count("NR")} no result` : ""].filter(Boolean).join(", ");
  const last = rs.slice(-n), newest = last[last.length - 1]?.id;
  const cells = last.map((r, i) => ({ r, i })).sort((a, b) => PLACE[a.r.outcome] - PLACE[b.r.outcome] || a.i - b.i).map((x) => x.r);
  const now = tr?.now ?? null, state = !tr || now == null || !tr.word ? "" : tr.word === "up" ? "Charging" : tr.word === "down" ? "Draining" : "Holding";
  const top = f.form.best != null ? f.form.pct[f.form.best] : null;
  const name = FORMAT[f.section] ? f.section : fmtOf(f.section);
  return (
    <>
      <div className="batt-n"><span className="pn" style={{ fontSize: Math.max(27, Math.min(50, Math.floor((50 * 168) / Math.max(1, wide(name.toUpperCase(), 50, 400, "Bebas Neue") * 1.05)))) }}>{name}</span>
        <small>{count("W")} won, {count("L")} lost{rest ? <><br />{rest}</> : null}</small></div>
      <div className="batt-b">
        {cells.map((r) => (
          <MatchLink key={r.id} id={r.id} className={`batt-c ${r.outcome}`} title={full(r)}>
            <span className="disc"><Logo team={r.opp} size={34} on="light" fallback exact /></span>
            <span className="w"><b>v {ab(r.opp)}</b><i>{by(r)}</i></span>
            {r.id === newest && <span className="tag">Latest</span>}
          </MatchLink>))}
        {Array.from({ length: n - cells.length }, (_, i) => <span className="batt-c none" key={`none${i}`}><span className="w"><i>not played yet</i></span></span>)}
      </div>
      <div className="batt-r">
        {tr ? <>
          <Num v={now == null ? "–" : `${now}%`} px={56} style={{ color: now == null ? t.dim : now >= 60 ? t.win : now >= 40 ? t.warm : t.loss }} />
          <div>{state && <div className={`st ${state}`}>{state === "Charging" && <Bolt />}{state}</div>}
            <small>{now == null ? "all drawn or no result" : tr.prev != null ? `was ${tr.prev}%` : `the last ${n} matches`}
              {top != null && now != null ? <><br />best this season {top}%</> : null}</small></div>
        </> : <><Num v={`${last.length} of ${n}`} px={40} style={{ color: t.dim }} /><small>played: the % starts<br />after {n} matches</small></>}
      </div>
    </>
  );
}
const Bolt = () => <svg className="bolt" viewBox="0 0 15 27" aria-hidden><path d="M 9 0 L 0 15 L 6.5 15 L 4 27 L 15 10.5 L 8.6 10.5 L 12 0 Z" /></svg>;

/** Chart 9: the latest matches as the ground's scoreboard, newest first: both sides' scores in lights, the winner's
 *  line lit up (neither for a draw), the result along the bottom. */
export function ScoreBoards({ results, team }: { results: Result[]; team: string }) {
  const [box, w] = useWidth();
  const across = w && w < 900 ? 2 : 3, room = ((w || 1100) - 18 * (across - 1)) / across - 54;
  const line = (name: string, score: string, on: boolean) => (
    <span className={`sb-l ${on ? "on" : ""}`}><Logo team={name} size={42} on="dark" fallback exact /><b>{ab(name)}</b>
      <i style={{ fontSize: Math.min(34, Math.floor((34 * (room - 130)) / Math.max(1, wide(score || "–", 34, 700, "Space Grotesk")))) }}>{score || "–"}</i></span>);
  return (
    <div className="sbs" ref={box} data-chart style={{ gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))` }}>
      {results.map((r) => {
        const fits = (s: string) => wide(s.toUpperCase(), 21, 400, "Bebas Neue") * 1.12 <= room;
        const said = fits(r.result) ? r.result : r.result.replace(team, ab(team)).replace(r.opp, ab(r.opp));
        return (
          <MatchLink key={r.id} id={r.id} className="sb" title={full(r)}>
            <span className="sb-h"><span>{fmtOf(r.section)}{r.no ? ` ${r.no}${r.of ? ` of ${r.of}` : ""}` : ""} · {day(r.date)}</span>{r.rain && <span>rain</span>}</span>
            {line(team, r.us, r.outcome === "W")}{line(r.opp, r.them, r.outcome === "L")}
            <span className={`sb-r ${r.outcome}`}>{said}</span>
          </MatchLink>);
      })}
    </div>
  );
}

/** Chart 10: the series as TV shows it when it ends: the score, every match with its player of the match, the leading
 *  players. While it's still going: who leads, and the matches to come. */
export function SeriesTV({ s, team }: { s: Series; team: string }) {
  const [box, w] = useWidth();
  const n = s.matches.length, of = Math.max(n, ...s.matches.map((m) => m.of ?? 0)), done = s.story.complete;
  const won = s.story.won, lost = s.story.lost, drawn = n - won - lost, left = of - n;
  const kind = FORMAT[s.section] ?? fmtOf(s.section), what = of === 1 ? `one-off ${kind}` : `${kind} series`;
  const lead = won > lost ? team : lost > won ? s.opp : "";
  const line = lead ? `${lead} ${done ? "win" : "lead"} the ${what}` : done ? (of === 1 ? `The ${what} is ${s.story.results[0] === "D" ? "drawn" : "level"}` : `The ${what} is shared`) : `All level in the ${what}`;
  const more = [drawn && n > 1 ? `${drawn} drawn` : "", !done && left > 0 ? `${left} to play` : ""].filter(Boolean).join(" · ");
  const hosts = new Set(s.matches.map((m) => (m.venue === "home" ? team : m.venue === "away" ? m.host || s.opp : "")));
  const role = (name: string) => (done && name === lead ? "the winners" : hosts.size === 1 && !hosts.has("") ? (hosts.has(name) ? "the hosts" : "the visitors")
    : hosts.size === 1 ? "on neutral ground" : "home and away");
  // the match cards: as many in a row as fit, the rows as even as they can be (five: 3 and 2, never 4 and 1)
  const rows = useMemo(() => {
    const cards = Array.from({ length: of }, (_, i) => i), room = Math.max(1, Math.floor(((w || 1100) + 16) / (270 + 16)));
    const lines = Math.ceil(of / Math.max(1, room)), out: number[][] = [];
    for (let k = 0, at = 0; k < lines; k++) { const take = Math.ceil((of - at) / (lines - k)); out.push(cards.slice(at, at + take)); at += take; }
    return out;
  }, [of, w]);
  const across = Math.max(1, rows[0]?.length ?? 1), cw = ((w || 1100) - 16 * (across - 1)) / across - 36;
  const side = (name: string, end: boolean) => {
    const px = Math.max(26, Math.min(52, Math.floor((52 * ((w || 1100) / 2 - 104 - 128 - 40)) / Math.max(1, wide(name.toUpperCase(), 52, 400, "Bebas Neue") * 1.04))));
    return <div className={`tv-s ${end ? "end" : ""} ${lead && name !== lead ? "off" : ""}`}><span className={`disc ${done && name === lead ? "won" : ""}`}><Logo team={name} size={86} on="light" fallback exact /></span>
      <span><b style={{ fontSize: px }}>{name}</b><small>{role(name)}</small></span></div>;
  };
  let a = 0, b = 0;
  const steps = s.progress.map((p) => { const who = p.won > a ? team : p.lost > b ? s.opp : ""; a = p.won; b = p.lost; return { ...p, who }; });
  const card = (i: number) => {
    const r = s.matches[i], st = steps[i], star = s.stars?.[i];
    if (!r || !st) return <div className="tv-c none" key={`to${i}`}><span className="h"><b>{ord(i + 1)} {kind}</b></span><span className="next">still to come</span></div>;
    const mine = (name: string, score: string) => (
      <span className={`l ${st.who === name ? "on" : ""}`}><Logo team={name} size={29} room={[team, s.opp]} exact /><span>{wide(name, 17, 700) + wide(score, 22, 700, "Space Grotesk") + 64 > cw ? ab(name) : name}</span><i>{score || "–"}</i></span>);
    const how = by(r);
    return (
      <div className={`tv-c ${st.who === team ? "us" : st.who ? "them" : ""}`} key={r.id}>
        <span className="h"><b>{of > 1 ? `${ord(r.no ?? i + 1)} ${kind}` : kind}</b><small>{day(r.date)}</small></span>
        {mine(team, r.us)}{mine(r.opp, r.them)}
        <span className="res"><MatchLink id={r.id} className="lk">{st.who ? `${st.who} ${how.startsWith("by") ? how : "in the super over"}` : how}</MatchLink>{of > 1 && <small title="the series after this match">{st.won}–{st.lost}</small>}</span>
        {star && <span className="tv-star">★ <PName p={star.player} px={16} style={{ fontSize: "inherit" }} /> {star.text}</span>}
      </div>);
  };
  const run = s.most_runs[0], wk = s.most_wickets[0], pos = s.story.player_of_series;
  const level = (k: ReactNode[]) => (k.length ? <> · {k.map((p, i) => <span key={i}>{i ? ", " : ""}{p}</span>)} level</> : null);
  const lead3: [string, string, string, ReactNode][] = [];
  if (run && run.runs > 0) lead3.push(["Most runs", run.player, run.team, <>{plural(run.runs, "run")}{run.balls ? ` off ${plural(run.balls, "ball")}` : ""}{level(s.most_runs.slice(1).filter((x) => x.runs === run.runs).map((x) => <PName key={x.player} p={x.player} px={15} style={{ fontSize: "inherit" }} />))}</>]);
  if (wk && wk.wickets > 0) lead3.push(["Most wickets", wk.player, wk.team, <>{wk.wickets} for {wk.runs}{level(s.most_wickets.slice(1).filter((x) => x.wickets === wk.wickets).map((x) => <PName key={x.player} p={x.player} px={15} style={{ fontSize: "inherit" }} />))}</>]);
  if (pos) lead3.push([done ? "Player of the series" : "Best player so far", pos.player, pos.team, [pos.runs ? plural(pos.runs, "run") : "", pos.wickets ? plural(pos.wickets, "wicket") : ""].filter(Boolean).join(" · ") || "the most impact"]);
  return (
    <div className="tvg" ref={box} data-chart>
      <div className="tv-b">
        {side(team, false)}
        <div className="tv-m"><span className="score"><span className={lead === team || !lead ? "on" : ""}>{won}</span><i>–</i><span className={lead === s.opp || !lead ? "on" : ""}>{lost}</span></span></div>
        {side(s.opp, true)}
        <div className="tv-t">{line}{more && <small> · {more}</small>}</div>
      </div>
      {rows.map((x, k) => <div className="tv-r" key={k} style={{ gridTemplateColumns: `repeat(${x.length}, minmax(0, 1fr))` }}>{x.map(card)}</div>)}
      {lead3.length > 0 && <div className="tv-r" style={{ gridTemplateColumns: `repeat(${lead3.length}, minmax(0, 1fr))` }}>{lead3.map(([k, p, tm, what_]) => (
        <div className="tv-p" key={k}><span className="disc"><Logo team={tm} size={50} on="light" fallback exact /></span>
          <span><small className="k">{k}</small><PName p={p} px={32} /><small>{what_}</small></span></div>))}</div>}
    </div>
  );
}
