// Round 9, the owner's 19 picks of 23 December (design/ROUND9_CHECKLIST.md): the parts the pages show them with. Every
// number comes from the server (server/round9.py, server/xilab.py); this only draws it.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Link } from "react-router";
import { get, type BestStretch, type Blame, type BowlPlan, type ChaseTime, type DoorChange, type DoorT, type Duels, type GreatRaceT, type HandbookT, type MatchBlame, type NewFacesT,
  type PairsT, type ScoutCheckT, type SinceCupT, type SlumpsT, type StretchesT, type XRayT } from "../api";
import { cap, f1, f2, fmtOf, ord, plural, rnd } from "../format";
import { useShell } from "../shell/Shell";
import { T } from "../shell/names";
import { useTheme } from "../theme";
import * as N9 from "../notes/round9";
import { poss } from "../notes/common";
import { Drop, Explain, Logo, Luck, MatchLink, Missing, Num, PName, three, Tile } from "./base";
import { useWidth } from "./charts";
import { inkOn, under } from "./measure";
import { Grid, WordIn } from "./teams";
import { ROW } from "./sizes";

const nat = (nation: string | null, first = "&") => (nation ? `${first}nation=${encodeURIComponent(nation)}` : "");
/** Batting in gold, bowling in blue, wherever the two are set against each other (deep enough for the words on them). */
function useTwo(): CSSProperties {
  const t = useTheme(), a = under(t.led), b = under(t.blue);
  return { ["--bat" as string]: a, ["--bat-ink" as string]: inkOn(a), ["--bowl" as string]: b, ["--bowl-ink" as string]: inkOn(b) };
}

/** Good (blue) against bad (orange), told apart by everybody, deep enough for the words on them. */
export function useGoodBad(): CSSProperties {
  const t = useTheme(), a = under(t.blue), b = under(t.orange);
  return { ["--two-good" as string]: a, ["--two-good-ink" as string]: inkOn(a), ["--two-bad" as string]: b, ["--two-bad-ink" as string]: inkOn(b) };
}

// --------------------------------------------------------------------------- N7 · bat or ball
type Share = { n: number; bat: number; ball: number };
function Halves({ s, what }: { s: Share; what: string }) {
  if (!s.n) return <div className="bb-bar none">none</div>;
  return (
    <div className="bb-bar" title={`${plural(s.n, what)}: ${s.bat} mainly the batting, ${s.ball} mainly the bowling`}>
      {s.bat > 0 && <span className="bat" style={{ flexGrow: s.bat }}>{s.bat}</span>}
      {s.ball > 0 && <span className="bowl" style={{ flexGrow: s.ball }}>{s.ball}</span>}</div>
  );
}

/** Each competition's defeats and wins, each cut into the ones that were mainly the batting (gold) and mainly the
 *  bowling (blue): this season's and the whole career's. */
export function BatOrBall({ b }: { b: Blame }) {
  const two = useTwo(), now = b.rows.some((r) => r.now);
  if (b.none) return <div className="plain">{b.none}</div>;
  return (<>
    <div className="verdict2">{b.verdict}</div>
    <div className={`bb${now ? "" : " one"}`} data-chart style={two}>
      <span />{now && <><b className="bb-h">Defeats {b.when}</b><b className="bb-h">Wins {b.when}</b></>}
      <b className="bb-h">Defeats, whole career</b><b className="bb-h">Wins, whole career</b>
      {b.rows.map((r) => [
        <span className="bb-n" key={`${r.section}n`}><span className="pn" style={{ fontSize: 30 }}>{fmtOf(r.section)}</span></span>,
        ...(now ? [<Halves key={`${r.section}a`} s={r.now!.lost} what="defeat" />, <Halves key={`${r.section}b`} s={r.now!.won} what="win" />] : []),
        <Halves key={`${r.section}c`} s={r.all.lost} what="defeat" />, <Halves key={`${r.section}d`} s={r.all.won} what="win" />])}
    </div>
    <div className="legend" style={two}><span><i style={{ background: "var(--bat)" }} />mainly the batting</span><span><i style={{ background: "var(--bowl)" }} />mainly the bowling</span></div>
    <Explain {...three(b)} /></>);
}

/** One match: what the batting and the bowling were each worth, in runs against the usual, either side of the middle. */
export function MatchBlameBars({ b }: { b: MatchBlame }) {
  const two = useTwo();
  if (b.none) return <div className="plain">{b.none}</div>;
  const most = Math.max(30, Math.abs(b.bat), Math.abs(b.bowl));
  const row = (k: "bat" | "bowl", v: number) => (
    <div className="mb-r" key={k}><span className="mb-n">{k === "bat" ? "Batting" : "Bowling"}</span>
      <span className="mb-t"><i className={k} style={{ width: `${(Math.abs(v) / most) * 50}%`, ...(v < 0 ? { right: "50%" } : { left: "50%" }) }} /><u /></span>
      <b className="nm" style={{ fontSize: 26 }}>{v > 0 ? "+" : v < 0 ? "−" : ""}{Math.abs(v)}</b></div>);
  return <div data-chart style={two}><div className="plain" style={{ marginBottom: 8 }}><b><T>{b.text}</T></b></div>{row("bat", b.bat)}{row("bowl", b.bowl)}</div>;
}

// --------------------------------------------------------------------------- N14 · since the last World Cup
export function SinceCup({ s, team, section }: { s: SinceCupT; team: string; section: string }) {
  const { nation } = useShell();
  const r = s.record;
  const extra = [r.drawn && `${r.drawn} drawn`, r.tied && `${r.tied} tied`, r.no_result && `${r.no_result} no result`].filter(Boolean).join(", ");
  const most = Math.max(1, ...s.rows.map((x) => x.played));
  return (
    <div className="two">
      <div>
        <div className="row2" style={{ gap: 18, alignItems: "flex-end" }}><Num v={`${r.won}–${r.lost}`} px={56} />
          <div className="s"><b>{plural(s.played, "match")}</b>{s.win_pct != null ? <> · won <b>{rnd(s.win_pct)}%</b></> : null}{extra ? ` · ${extra}` : ""}</div></div>
        {s.note && <div className="note" style={{ margin: "2px 0 10px" }}><T>{s.note}</T></div>}
        <div data-chart>{s.rows.slice(0, 12).map((x) => (
          <div className="sc-r" key={x.opponent}>
            <span className="cell"><Logo team={x.opponent} size={ROW} room={s.rows.map((y) => y.opponent)} /><span className="pn" style={{ fontSize: 27 }}>{x.opponent}</span></span>
            <MatchLink id={x.last_id} className="sc-b" title={`${team} v ${x.opponent} since then: won ${x.won}, lost ${x.lost}. Last met ${x.last} (open that match)`}>
              <span className="sc-f" style={{ width: `${(x.played / most) * 100}%` }}>
                {x.won > 0 && <i className="w" style={{ flexGrow: x.won }} />}{x.drawn + x.tied + x.no_result > 0 && <i className="d" style={{ flexGrow: x.drawn + x.tied + x.no_result }} />}
                {x.lost > 0 && <i className="l" style={{ flexGrow: x.lost }} />}</span></MatchLink>
            <span className="tn">{x.won}–{x.lost}</span></div>))}
          {s.rows.length > 12 && <div className="note">and {plural(s.rows.length - 12, "more side")}.</div>}</div>
      </div>
      <div>
        <div className="verdict2">{s.jobs[0]?.state === "early" ? "Too early to say" : `${s.ready} of ${s.of} jobs settled`}</div>
        <div className="plain" style={{ marginBottom: 6 }}>{s.verdict}</div>
        {s.jobs.map((j) => (
          <div className="sj" key={j.job}><span className="pn" style={{ fontSize: 27 }}>{j.job}</span>
            <span className="sj-p">{j.players.map((p, i) => <span key={p.player}>{i ? " and " : ""}<PName p={p.player} px={18} /> <small>{p.games} of {j.of}</small></span>)}</span>
            <span className={`sj-s ${j.state}`} title={`${plural(j.tried, "player")} tried since then. Settled: the same ${j.places === 1 ? "player" : "two"} in at least 7 of the last 10; nearly: 5 or 6.`}>{j.word}</span></div>))}
        <div className="note">Who did each job in the last {plural(s.counted, "match")}. <Link className="lk" to={`/teams/planner?tab=XI lab&section=${encodeURIComponent(section)}&team=${encodeURIComponent(team)}${nat(nation)}`}>Try an eleven in the XI lab →</Link></div>
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------- N4 · team X-ray
/** The X-ray in its tile, with the seasons to pick: it opens on the last two; any others are asked for on their own, so the
 *  page around it stays as it is. */
export function XRayTile({ x, team }: { x: XRayT; team: string }) {
  const { career } = useShell();
  const [pick, setPick] = useState<string[]>([]);
  const first = x.section ?? "";
  const [secs, setSecs] = useState<string[]>(first.split("|"));
  useEffect(() => { setPick([]); setSecs(first.split("|")); }, [team, first]);
  const asked = pick.join("|"), section = secs.join("|"), other = Boolean(asked) || section !== first;
  const q = useQuery({ queryKey: ["xray", section, team, asked, career?.name], enabled: other, retry: false, placeholderData: (was) => was,
    queryFn: () => get<XRayT>(`/api/xray?section=${encodeURIComponent(section)}&team=${encodeURIComponent(team)}&seasons=${encodeURIComponent(asked)}`) });
  const now = other ? q.data ?? x : x;
  const comps = x.comps ?? [];
  const name = secs.length > 1 && secs.length === comps.length ? "Overall" : secs.length > 3 ? `${secs.length} formats together` : secs.map(fmtOf).join(" + ");
  return (
    <Tile span={12} title={`Team X-ray · ${name}`} right={`every job against the other sides' · ${[...now.shown].sort().join(", ") || "no seasons yet"}`} note={N9.xray(now, team)}>
      {(comps.length > 1 || now.seasons.length > 1) && <div className="drops" style={{ marginBottom: 8 }}>
        {comps.length > 1 && <Drop label="Competition" all={comps} on={secs} keepOne local set={(v) => { setSecs(v); setPick([]); }} />}
        {now.seasons.length > 1 && <Drop label="Seasons" all={now.seasons} on={pick} none={now.seasons.length > 2 ? "The last two" : "Every season"} set={setPick} />}</div>}
      {q.error && other ? <Missing why={String(q.error)} /> : <XRayRows x={now} team={team} section={secs[0] ?? ""} />}
    </Tile>
  );
}

/** Every job as a line of dots, one per side: the better the further right; this side's gold, with its place. */
export function XRayRows({ x, team, section }: { x: XRayT; team: string; section: string }) {
  const { nation } = useShell();
  const door = `/teams/planner?tab=Knocking on the door&section=${encodeURIComponent(section)}&team=${encodeURIComponent(team)}${nat(nation)}`;
  const lab = `/teams/planner?tab=XI lab&section=${encodeURIComponent(section)}&team=${encodeURIComponent(team)}${nat(nation)}`;
  if (x.none) return <div className="plain">{x.none}</div>;
  return (<>
    <div className="verdict2">{x.verdict}</div>
    <div className="xr" data-chart>
      {x.rows.map((r) => {
        const w = r.dots.map((d) => d.worth), lo = Math.min(...w, 0), hi = Math.max(...w, 0), at = (v: number) => 3 + ((v - lo) / (hi - lo || 1)) * 94;
        const word = r.side === "bat" ? "SR" : "econ", per = x.several ? "% of a side's runs in a match" : " runs a match";
        const num = (a: number | null, b: number | null) => (x.several ? `${a == null ? "–" : `${rnd(a)}%`}${b == null ? "" : ` · ${word} ${rnd(b)}%`}` : `${f1(a)}${b == null ? "" : ` · ${word} ${r.side === "bat" ? rnd(b) : f2(b)}`}`);
        return (
          <div className={`xr-r${r.weak ? " weak" : ""}`} key={r.job}>
            <div className="xr-n"><span className="pn" style={{ fontSize: 30 }}>{r.job}</span>
              <small>{r.who.map((p, i) => <span key={p.player}>{i ? ", " : ""}<PName p={p.player} px={14} /></span>)}</small></div>
            <div className="xr-s"><u style={{ left: `${at(0)}%` }} title="a usual side" />
              {r.dots.filter((d) => d.team !== team).map((d) => <i key={d.team} style={{ left: `${at(d.worth)}%` }} title={`${d.team}: ${d.worth >= 0 ? "+" : "−"}${f1(Math.abs(d.worth))}${per} against a usual side`} />)}
              {r.dots.filter((d) => d.team === team).map((d) => <b key={d.team} style={{ left: `${at(d.worth)}%` }} title={`${team}: ${ord(r.place)} of ${r.of}, ${d.worth >= 0 ? "+" : "−"}${f1(Math.abs(d.worth))}${per} against a usual side`}>{r.place}</b>)}</div>
            <div className="xr-v"><span className="tn">{num(r.average, r.rate)}</span><small>usual {num(r.usual_average, r.rate == null ? null : r.usual_rate)}</small></div>
            <div className="xr-w">{r.weak ? <><span className="tag bad">Weak</span><Link className="lk" to={door}>Who could do it →</Link></> : r.place === 1 ? <span className="tag">Best of all</span> : <small>{ord(r.place)} of {r.of}</small>}</div>
          </div>); })}
    </div>
    <div className="note">Each dot is a side, the better the further right, by what the job was worth to it in {x.several ? "a share of the runs a side makes in a match (each format against its own usual side)" : "runs a match"}; the line is a usual side. {team} in gold, with the place. Weak: in the last third.
      {" "}<Link className="lk" to={lab}>Try another player in a job in the XI lab →</Link></div>
    <Explain {...three(x)} /></>);
}

// --------------------------------------------------------------------------- N10 · best stretches
export function Stretches({ s }: { s: StretchesT }) {
  const all = s.parts.flatMap((p) => p.rows);
  const from = Math.min(...all.map((r) => Date.parse(r.start))), to = Math.max(...all.map((r) => Date.parse(r.end)));
  return <>{s.parts.map((p) => <StretchPart key={p.side} p={p} from={from} to={to} />)}<div className="note">{s.note}</div></>;
}

function StretchPart({ p, from, to }: { p: StretchesT["parts"][number]; from: number; to: number }) {
  const at = (d: string) => ((Date.parse(d) - from) / (to - from || 1)) * 100;
  const y0 = new Date(from).getUTCFullYear() + 1, y1 = new Date(to).getUTCFullYear(), step = Math.max(1, Math.ceil((y1 - y0 + 1) / 8));
  const years = Array.from({ length: Math.max(0, y1 - y0 + 1) }, (_, i) => y0 + i).filter((_, i) => i % step === 0);
  return (
    <div style={{ marginTop: 6 }}><div className="k3">{p.title}</div>
      {p.none ? <div className="plain">{p.none}</div> : <>
        <div className="str" data-chart>
          <div className="st-y"><span /><span /><span className="st-t">{years.map((y) => <em key={y} style={{ left: `${at(`${y}-01-01`)}%` }}>{y}</em>)}</span></div>
          {p.rows.map((r) => (
            <div className={`st-r${r.mine ? " me" : ""}`} key={r.player}>
              <span className="st-n"><i>{r.place}</i><Logo team={r.team} size={ROW} room={p.rows.map((x) => x.team)} /><span><PName p={r.player} px={19} /><small>{r.line}</small></span></span>
              <Num v={f1(r.average)} px={30} how={r.line} />
              <span className="st-t">{years.map((y) => <u key={y} style={{ left: `${at(`${y}-01-01`)}%` }} />)}
                {/* when it was, in the bar when it's long enough, else beside it on the side with room */}
                <MatchLink id={r.last_id} className={`st-b${at(r.end) - at(r.start) > 36 ? " in" : at(r.end) > 62 ? " l" : ""}`} title={`${r.player}: ${r.when} (open the last match of it)`}
                  style={{ left: `${at(r.start)}%`, width: `max(10px, ${at(r.end) - at(r.start)}%)` }}><span>{r.when}</span></MatchLink></span></div>))}
        </div><Explain {...three(p)} /></>}
    </div>
  );
}

/** A player's own best stretch: one line on their page, with its first and last match. */
export function OwnStretch({ s }: { s?: BestStretch[] | null }) {
  if (!s?.length) return null;
  return <>{s.map((x) => <div className="plain" key={x.text}>📈 {x.text} <MatchLink id={x.first_id} className="lk">The first match →</MatchLink> <MatchLink id={x.last_id} className="lk">The last match →</MatchLink></div>)}</>;
}

// --------------------------------------------------------------------------- B3 · who gets whom out
/** On a player's page: how often each one got them out (the bar), how often it would usually have been (the line on it), and
 *  whether that's more than luck. */
export function DuelBars({ s, what }: { s: Duels; what: string }) {
  const most = Math.max(1, ...s.rows.map((r, i) => Math.max(r.value ?? 0, s.usual?.[i] ?? 0)));
  return (<>
    <div className="du" data-chart>{s.rows.map((r, i) => { const u = s.usual?.[i]; return (
      <div className="du-r" key={r.label}><PName p={r.label} px={20} />
        <span className="pr-b" title={`${r.label}: ${plural(r.value ?? 0, "time")}${u == null ? "" : `, ${f1(u)} would be usual`}${r.note ? ` · ${r.note}` : ""}`}><i style={{ width: `${((r.value ?? 0) / most) * 100}%` }} />{u != null && <u style={{ left: `${(u / most) * 100}%` }} />}</span>
        <Num v={r.value ?? 0} px={26} /><span className="how" style={{ margin: 0 }}>{u == null ? "" : `usual ${f1(u)}`}</span><span className="du-l"><Luck m={s.lucks?.[i]} /></span></div>); })}</div>
    <div className="legend"><span><i style={{ background: "var(--led)" }} />{what}</span><span><i className="ln" style={{ background: "var(--ink)", width: 4, height: 16 }} />how often it would usually have been</span></div>
    <Explain is_={s.is_} best={s.best} best_label={s.best_label} shows={s.shows} for_={s.for_} /></>);
}

// --------------------------------------------------------------------------- N16 · the great race
const SPEED = 1100;     // how long one season (or month) lasts, in milliseconds
export function GreatRace({ r }: { r: GreatRaceT }) {
  const end = r.steps.length - 1;
  const [at, setAt] = useState(end), [on, setOn] = useState(false);
  const pos = useRef(end);
  const [box, w] = useWidth();
  useEffect(() => { pos.current = end; setAt(end); setOn(false); }, [r, end]);
  useEffect(() => {
    if (!on) return;
    let id = 0, was = performance.now();
    const go = (now: number) => {
      pos.current = Math.min(end, pos.current + (now - was) / SPEED);
      was = now;
      setAt(pos.current);
      if (pos.current >= end) setOn(false); else id = requestAnimationFrame(go);
    };
    id = requestAnimationFrame(go);
    return () => cancelAnimationFrame(id);
  }, [on, end]);
  const play = () => { if (on) { setOn(false); return; } if (pos.current >= end) { pos.current = 0; setAt(0); } setOn(true); };
  const i = Math.floor(at), part = at - i, next = Math.min(end, i + 1);
  const rows = useMemo(() => r.players.map((p) => ({ p, v: (p.v[i] ?? 0) + ((p.v[next] ?? 0) - (p.v[i] ?? 0)) * part }))
    .filter((x) => x.v > 0).sort((a, b) => b.v - a.v || a.p.player.localeCompare(b.p.player)).slice(0, r.top), [r, i, next, part]);
  const most = Math.max(1, rows[0]?.v ?? 1), step = 46;
  const story = [...(r.story ?? [])].reverse().find((s) => s.step <= Math.round(at));
  const place = new Map(rows.map((x, k) => [x.p.player, k]));
  if (r.none) return <div className="plain">{r.none}</div>;
  return (
    <div ref={box}>
      <div className="gr-c">
        <button className="btn" onClick={play} aria-label={on ? "Pause" : "Play"}>{on ? "❚❚ Pause" : at >= end ? "▶ Play it" : "▶ Go on"}</button>
        <input type="range" min={0} max={Math.max(end, 1)} step={1} value={Math.round(at)} disabled={!end} aria-label={r.by === "season" ? "Season" : "Month"}
          onChange={(e) => { setOn(false); pos.current = Number(e.target.value); setAt(pos.current); }} />
        <span className="gr-y nm">{r.steps[Math.round(at)]}</span></div>
      <div className="gr" data-chart style={{ height: r.top * step }}>
        {r.players.map((p) => { const k = place.get(p.player), x = k == null ? null : rows[k]!; return x && (
          <div className={`gr-r${p.mine ? " me" : ""}`} key={p.player} style={{ transform: `translateY(${k! * step}px)` }}>
            <span className="gr-n"><i>{k! + 1}</i><Logo team={p.team} size={ROW} fallback /><PName p={p.player} px={20} /></span>
            <span className="gr-b"><b style={{ width: `${(x.v / most) * (w && w < 900 ? 82 : 88)}%` }} /><em className="nm">{Math.round(x.v).toLocaleString("en-GB")}</em></span></div>); })}
      </div>
      <div className="gr-s plain">{story ? <T>{`${story.step < Math.round(at) ? "The last change at the top so far · " : ""}${story.text}`}</T> : " "}</div>
      <Explain {...three(r)} />
    </div>
  );
}

// --------------------------------------------------------------------------- N9 · the captain's handbook
const SURE: Record<string, number> = { "very sure": 3, "fairly sure": 2, "a hint": 1 };
const TAB_AT: Record<string, string> = { "Is the form real?": "/insights/analytics" };
export function Handbook({ h, section }: { h: HandbookT; section: string }) {
  const { nation } = useShell();
  const said = h.rules.filter((r) => !r.need), wait = h.rules.filter((r) => r.need);
  return (<>
    <div className="hb" data-chart>{said.map((r) => (
      <div className="hb-c" key={r.key}><div className="k3">{r.title}</div>
        <div className="hb-s">{r.say}</div>
        {r.rows.length > 0 && <Grid t={{ cols: r.cols, rows: r.rows, num: r.cols.map((_, i) => i).filter((i) => i > 0 && r.rows.every((x) => /^[\d.,%–-]+$/.test(String(x[i])))), hi: [], links: [] }} />}
        <div className="hb-f"><span className={`hb-m s${SURE[r.sure] ?? 1}`} title="Very sure: the true figure is within 6 points of this, 19 times in 20. Fairly sure: within 12. A hint: further off than that."><i /><i /><i />{cap(r.sure)}</span>
          <span>from {r.rests}</span>
          {r.tab && <Link className="lk" to={`${TAB_AT[r.tab] ?? "/insights"}?tab=${encodeURIComponent(r.tab)}&section=${encodeURIComponent(section)}${nat(nation)}`}>Work one out →</Link>}</div>
        {r.why && <div className="note" style={{ marginTop: 4 }}>{r.why}</div>}</div>))}</div>
    {wait.length > 0 && <div style={{ marginTop: 14 }}><div className="k3">Still waiting for more</div>
      {wait.map((r) => <div className="plain" key={r.key} style={{ margin: "4px 0" }}><b>{r.title}</b>: {r.rests} so far, {r.needs} more needed.</div>)}</div>}
  </>);
}

// --------------------------------------------------------------------------- N11 · new faces since you last met
const LEVEL: Record<string, string> = { dangerous: "bad", useful: "warm", "about the usual": "", "below the usual": "", "early days": "" };
export function NewFaces({ f, opp }: { f: NewFacesT; opp: string }) {
  const list = (rows: NewFacesT["new"], gone: boolean) => rows.map((p) => (
    <div className={`nf${gone ? " gone" : ""}`} key={p.player}><span className="cell"><Logo team={opp} size={30} /><PName p={p.player} px={20} /></span>
      <span className="how">{gone ? `played ${p.games} of ${p.of} v you` : `in ${p.games} of their last ${p.of}, bats no. ${p.position}`}; {p.did}</span>
      {!gone && <span className={`tag ${LEVEL[p.verdict] ?? ""}`}>{cap(p.verdict)}</span>}</div>));
  return (<>
    <div className="plain"><b><T>{f.line}</T></b> <MatchLink id={f.last_id} className="lk">Open that match →</MatchLink></div>
    {(f.new.length > 0 || f.gone.length > 0) && <div className="two" style={{ marginTop: 8 }}>
      <div><div className="k3">New since then</div>{f.new.length ? list(f.new, false) : <div className="note">Nobody.</div>}</div>
      <div><div className="k3">Gone since then</div>{f.gone.length ? list(f.gone, true) : <div className="note">Nobody.</div>}</div></div>}
    <div className="note">{f.note}</div></>);
}

// --------------------------------------------------------------------------- B2 · what usually happens next
export function Slumps({ s }: { s: SlumpsT }) {
  const two = useGoodBad();
  const bar = (x: NonNullable<SlumpsT["next"]>, still: string) => (
    <div className="sl" data-chart style={two} title={`${rnd(x.back)}% back to normal, ${rnd(x.part)}% part of the way, ${rnd(x.still)}% ${still}`}>
      <span className="sl-g" style={{ flexGrow: x.back }}><b>{rnd(x.back)}%</b> back to normal</span>
      <span className="sl-m" style={{ flexGrow: x.part }}><b>{rnd(x.part)}%</b> part of the way</span>
      <span className="sl-w" style={{ flexGrow: x.still }}><b>{rnd(x.still)}%</b> {still}</span></div>);
  return (<>
    {s.next ? <><div className="plain" style={{ marginBottom: 10 }}><b>{s.line}</b> {s.advice}</div>
      {bar(s.next, "still in it")}</> : <div className="plain">{s.none}</div>}
    <div className="two" style={{ marginTop: 14 }}>
      <div><div className="k3">In a slump now</div>{s.slumps ? <Grid t={s.slumps} /> : <div className="note">Nobody here right now.</div>}</div>
      <div><div className="k3">In a purple patch now</div>{s.patchs ? <Grid t={s.patchs} /> : <div className="note">Nobody here right now.</div>}
        {s.patch && <div className="note">After {plural(s.patch.n, "patch", "patches")} like that, the next ten innings were {rnd(s.patch.share)}% of the batter's usual: most of it goes away too.</div>}</div></div>
    {s.next && <Explain {...three(s)} />}</>);
}

// --------------------------------------------------------------------------- B5 · the chase with the time left
export function ChaseBars({ c }: { c: ChaseTime }) {
  const two = useGoodBad();
  const show = (v: number) => (v >= 7 ? `${rnd(v)}%` : "");
  return (
    <div style={{ marginTop: 14, ...two }}><div className="k3">With more or less time left</div>
      <div className="ct" data-chart>{c.bars.map((b) => (
        <div className={`ct-r${b.on ? " on" : ""}`} key={b.left}><span>{plural(b.left, "over")} left</span>
          <span className="ct-b" title={`${plural(b.left, "over")} left: chasers win ${rnd(b.win)}%, draw ${rnd(b.draw)}%, defenders win ${rnd(b.lose)}%`}>
            <i className="w" style={{ width: `${b.win}%` }}>{show(b.win)}</i><i className="d" style={{ width: `${b.draw}%` }}>{show(b.draw)}</i><i className="l" style={{ width: `${b.lose}%` }}>{show(b.lose)}</i></span></div>))}</div>
      <div className="legend"><span><i className="ct-w" />chasers win</span><span><i className="ct-d" />draw</span><span><i className="ct-l" />defenders win</span></div>
      <Explain {...three(c)} /></div>
  );
}

// --------------------------------------------------------------------------- B4 · best pairs to bat together
export function Pairs({ p, team }: { p: PairsT; team: string }) {
  if (p.none) return <div className="plain">{p.none}</div>;
  const most = Math.max(1, ...p.rows.map((r) => Math.max(r.expect, r.usual ?? 0)));
  return (<>
    <div className="pr" data-chart>{p.rows.slice(0, 15).map((r) => (
      <div className="pr-r" key={r.a + r.b}><span className="cell"><Logo team={team} size={30} /><span><PName p={r.a} px={19} /> <span className="why">&amp;</span> <PName p={r.b} px={19} /></span></span>
        <span className="how" style={{ margin: 0 }}>{r.wicket_said}</span>
        <span className="pr-b" title={`${r.a} and ${r.b}: ${f1(r.expect)} runs to expect for the ${r.wicket_said}; the usual stand for it is ${f1(r.usual)}`}><i style={{ width: `${(r.expect / most) * 100}%` }} />{r.usual != null && <u style={{ left: `${(r.usual / most) * 100}%` }} />}</span>
        <span className="pr-n"><Num v={rnd(r.expect)} px={26} />{r.over != null && <small>{r.over >= 0 ? "+" : "−"}{rnd(Math.abs(r.over))}</small>}</span>
        <span className="how" style={{ margin: 0 }}>{r.stands ? `${plural(r.stands, "stand")} so far: ${r.average != null ? `average ${f1(r.average)}, ` : ""}best ${r.best}` : "never together yet"}</span></div>))}</div>
    <div className="legend"><span><i style={{ background: "var(--led)" }} />runs to expect from the two</span><span><i className="ln" style={{ background: "var(--ink)", width: 4, height: 16 }} />the usual stand for that wicket</span><span>in order of how far above it they are (the small number)</span></div>
    <Explain {...three(p)} />{p.note && <div className="note">{p.note}</div>}</>);
}

// --------------------------------------------------------------------------- B9 · the bowling plan
export function BowlingPlan({ p, team }: { p: BowlPlan; team: string }) {
  const t = useTheme();
  if (p.none) return <div className="plain">{p.none}</div>;
  const hues = [under(t.led), under(t.blue), under(t.win), under(t.violet), under(t.grey)], at = new Map(p.rows.map((r, i) => [r.player, i]));
  const paint = (name: string): CSSProperties => { const c = hues[at.get(name) ?? 4]!; return { background: c, color: inkOn(c) }; };
  const letters = (n: string) => n.split(" ").map((x) => x[0]).join("").slice(0, 3);
  const per = 10, most = Math.max(...p.rows.map((r) => r.runs), 1), jobs = p.rows.map((r) => r.job);   // ten boxes a line: overs 1–10, 11–20...
  return (<>
    <div className="verdict2">{p.verdict}</div>
    {p.order.length > 0 && <div className="bp-o" data-chart style={{ gridTemplateColumns: `repeat(${per}, minmax(0, 1fr))` }}>{p.order.map((n, i) => (
      n ? <span key={i} style={paint(n)} title={`${p.unit === "over" ? "Over" : "Balls"} ${p.unit === "over" ? i + 1 : `${i * 5 + 1}–${i * 5 + 5}`}: ${n}`}><small>{p.unit === "over" ? i + 1 : i * 5 + 5}</small>{letters(n)}</span>
        : <span key={i} className="none" title="No bowler for it"><small>{i + 1}</small>?</span>))}</div>}
    <table className="c" style={{ marginTop: 12 }}><thead><tr><th>Bowler</th><th>Job</th><th className="r">Bowls</th><th className="r">Runs</th><th className="r">Wkts</th><th className="r">{p.kind === "multi" ? "Avg to expect" : "Econ to expect"}</th></tr></thead>
      <tbody>{p.rows.map((r) => (
        <tr key={r.player}><td><span className="cell"><span className="bp-k" style={paint(r.player)}>{letters(r.player)}</span><Logo team={team} size={ROW} /><PName p={r.player} px={20} />{r.new && <span className="tagx">a fair guess: new here</span>}</span></td>
          <td><WordIn v={r.job} all={jobs} /></td><td className="r"><span className="tn">{r.overs}</span></td>
          <td className="r"><span className="cell" style={{ justifyContent: "center" }}><span className="bp-b"><i style={{ width: `${(r.runs / most) * 100}%` }} /></span><span className="tn">{r.runs}</span></span></td>
          <td className="r"><span className="tn">{f1(r.wickets)}</span></td><td className="r"><span className="tn">{p.kind === "multi" ? f1(r.average) : f2(r.economy)}</span></td></tr>))}</tbody></table>
    {p.short > 0 && <div className="plain" style={{ marginTop: 8 }}>⚠ Only {plural(p.rows.length, "regular bowler")} in the side: {plural(p.short, "place")} in the attack to fill.</div>}
    {p.others.length > 0 && <div className="note">Not needed: {p.others.map((o) => `${o.player} (${p.kind === "multi" ? `average ${f1(o.average)}` : `economy ${f2(o.economy)}`})`).join(", ")}.</div>}
    <Explain {...three(p)} />{p.note && <div className="note">{p.note}</div>}</>);
}

// --------------------------------------------------------------------------- B7 · scouting that checks itself
export function ScoutCheck({ c }: { c: ScoutCheckT }) {
  const two = useGoodBad();
  if (c.none) return <div className="plain">{c.none}</div>;
  return (<>
    {c.score.length > 0 && <div className="two">{c.score.map((s) => (
      <div key={s.job}><div className="k3">Call-ups · {s.job}</div>
        <div className="sl" data-chart style={two} title={`${s.better} better than expected, ${s.as_expected} as expected, ${s.worse} worse`}>
          {s.better > 0 && <span className="sl-g" style={{ flexGrow: s.better }}><b>{s.better}</b> better</span>}{s.as_expected > 0 && <span className="sl-m" style={{ flexGrow: s.as_expected }}><b>{s.as_expected}</b> as expected</span>}
          {s.worse > 0 && <span className="sl-w" style={{ flexGrow: s.worse }}><b>{s.worse}</b> worse</span>}</div>
        <div className="plain" style={{ marginTop: 6 }}>{plural(s.n, "call-up")}: expected {s.job === "batters" ? "to average" : "to take a wicket every"} {f1(s.expected)}{s.job === "batters" ? "" : " runs"}, did {f1(s.did)}.</div>
        <div className="note">How far to trust it: {s.trust}.</div></div>))}</div>}
    <div className="two" style={{ marginTop: 14 }}>
      <div><div className="k3">What carries over from domestic cricket</div>
        <div className="cv" data-chart>{c.carry.map((x) => <div key={x.what}><span>{x.what}</span><span className="cv-b"><i style={{ width: `${x.share}%` }} /></span><b className="nm" style={{ fontSize: 22 }}>{rnd(x.share)}%</b></div>)}</div>
        {c.carry_lines && <Explain {...three(c.carry_lines)} />}</div>
      <div>{c.conversions ? <><div className="k3">What a domestic average turns into here</div><Grid t={c.conversions} />{c.conversions.note && <div className="note">{c.conversions.note}</div>}</> : null}</div></div>
    {c.starts && <div style={{ marginTop: 14 }}><div className="k3">How new batters start here</div>
      <div className="ns" data-chart>{c.starts.blocks.map((b) => { const most = Math.max(...c.starts!.blocks.map((y) => Math.max(y.average, y.usual)), 1); return (
        <div key={b.label} title={`${b.label}: ${f1(b.average)} an innings over ${plural(b.innings, "innings", "innings")}, the usual at those places ${f1(b.usual)}`}><span>{b.label}</span>
          <span className="pr-b"><i style={{ width: `${(b.average / most) * 100}%` }} /><u style={{ left: `${(b.usual / most) * 100}%` }} /></span><b className="nm" style={{ fontSize: 22 }}>{f1(b.average)}</b><small>usual {f1(b.usual)}</small></div>); })}</div>
      <Explain {...three(c.starts)} /></div>}
    {c.mine && <div style={{ marginTop: 14 }}><div className="k3">Your call-ups, one by one</div><Grid t={c.mine} />{c.mine.note && <div className="note">{c.mine.note}</div>}</div>}</>);
}

// --------------------------------------------------------------------------- B10 · knocking on the door
/** The two sides of a change, wherever one is shown: out of the team (left), into it (right). */
export function InOut({ way, children }: { way: "out" | "in"; children?: ReactNode }) {
  const t = useTheme(), on = under(t.win);
  return <span className={`io ${way}`} style={way === "in" ? { background: on, color: inkOn(on) } : undefined}><b>{way === "out" ? "▼ Out" : "▲ In"}</b>{children && <span>{children}</span>}</span>;
}

/** One change as a card (the owner, 23 December: "which one is in the team and which one should replace him, make that easier"): the one in the last eleven on the left, the one
 *  who should come in on the right, their figures between them with the better of each pair lit, and what the change would do in one line. */
function Change({ p, team, lab }: { p: DoorChange; team: string; lab: string }) {
  const t = useTheme(), good = under(t.win), lit = { background: good, color: inkOn(good) };
  return (
    <div className="ch">
      <div className="ch-h">
        <div><InOut way="out">in the team now</InOut><span className="ch-n"><Logo team={team} size={34} /><PName p={p.player} px={30} /></span><small>{p.role}</small><small>{p.lately}</small></div>
        <span className="ch-k"><b>{p.kind}</b><i aria-hidden="true">→</i></span>
        <div className="r"><InOut way="in">should replace them</InOut><span className="ch-n"><PName p={p.into.player} px={30} /><Logo team={p.into.side} size={34} /></span><small>{p.into.role}</small><small>{p.into.lately}</small></div>
      </div>
      <div className="ch-t">{p.tape.map((x) => <div key={x.label}><b style={x.better === "out" ? lit : undefined}>{x.out}</b><span>{x.label}</span><b style={x.better === "in" ? lit : undefined}>{x.into}</b></div>)}</div>
      <div className="ch-w"><T>{p.into.player}</T> would {p.gain}. <Link className="lk" to={lab}>Try it in the XI lab →</Link></div>
      {p.others.length > 0 && <div className="ch-o"><b><T>{`Also better in ${poss(p.player)} place`}</T>, in runs a match:</b> {p.others.map((o, i) => <span key={o.player}>{i ? " · " : ""}<T>{o.player}</T> {f1(o.gain)}</span>)}{p.more > 0 && ` · and ${plural(p.more, "other")}`}</div>}
      <details className="more"><summary>All the figures, and how much cricket they rest on</summary><Grid t={p.table} /></details>
    </div>
  );
}

/** Who should come in, and for whom: a card for each change, the most to gain first. */
export function DoorChanges({ d, team, section, nation }: { d: DoorT; team: string; section: string; nation: string | null }) {
  const lab = (xi: string) => `/teams/planner?tab=XI lab&section=${encodeURIComponent(section)}&team=${encodeURIComponent(team)}&xi=${encodeURIComponent(xi)}${nat(nation)}`;
  return (<>
    {d.none ? <div className="plain"><T>{d.none}</T></div> : <div className="plain">{d.say}</div>}
    {d.changes && <div className="chs">{d.changes.map((p) => <Change key={p.player} p={p} team={team} lab={lab(p.swap)} />)}</div>}
    {d.quiet && <div className="note">{d.quiet}</div>}
    {!d.none && <Explain {...three(d)} />}</>);
}
