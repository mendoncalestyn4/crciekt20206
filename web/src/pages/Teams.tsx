// Teams (stage 2): one team's record in one competition and season, overall, home or away, with every part of the
// old site's Teams page in its seven tabs. The pickers sit at the top; the search opens a team at /teams/<name>.
import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { get, type Era, type GridT, type LeagueDays, type NGrid, type Outcome, type TeamBody, type TeamPage, type ThenNow, remember } from "../api";
import { Cut, Explain, FormatTicks, Lamps, Logo, Missing, Num, Pick, three, Tile, type Short } from "../kit/base";
import { LeaderBars, ShareRing } from "../kit/charts";
import { BatOrBall, XRayTile } from "../kit/round9";
import { Streaks } from "../kit/season";
import { AllShares, AverageFight, EveryFormat, IdentityCard, MoreOrLess, numberWord, SevenLadders, Shelves, StandByStand, StrongWeak, WaysByFormat, WinsExpected, WorstDefeat } from "../kit/sidelook";
import { HomeAway, HonoursBoard, honoursKey, Hosts } from "../kit/teamlook";
import { honoursNote } from "../notes/myteam";
import { TableByDay } from "../kit/leaguelook";
import { Grid } from "../kit/teams";
import { TossRows } from "../kit/versuslook";
import { WhereMap } from "../kit/wheremap";
import { f0, NO_MATCHES, plural, rnd, fx } from "../format";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";
import { T } from "../shell/names";
import { chartNote, gridNote, poss } from "../notes/common";
import * as N9 from "../notes/round9";
import * as NT from "../notes/teams";
import * as NV from "../notes/versus";
import { TOP } from "../kit/sizes";

const VENUES: [string, string][] = [["Overall", "all"], ["Home", "home"], ["Away", "away"]];
/** The Teams section's pages, switched from the top of each. */
export const TEAM_PAGES = [{ label: "Team record", to: "/teams" }, { label: "Team v team", to: "/teams/vs" },
  { label: "Opponent preview", to: "/teams/preview" }, { label: "Planner", to: "/teams/planner" },
  { label: "Rivalries", to: "/teams/rivalries" }, { label: "Team leaders", to: "/teams/leaders" }];

export function Teams() {
  const { career, noCareer, nation } = useShell();
  const { pick } = useParams();
  const [params] = useSearchParams();
  const go = useNavigate();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const want = { team: pick ?? params.get("team") ?? "", section: params.get("section") ?? "", season: params.get("season") ?? "",
    venue: params.get("venue") ?? "", tab: params.get("tab") ?? "", race: params.get("race") ?? "" };
  const qs = Object.entries(want).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
  const q = useQuery({ queryKey: ["team", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<TeamPage>(`/api/team?${qs}`) });
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const set = (changes: Record<string, string>) => {
    remember(changes);
    const next = { ...want, ...changes };
    if ("team" in changes || "section" in changes) { next.race = ""; }
    if ("section" in changes) next.season = "";
    if (nation) Object.assign(next, { nation });
    const p = new URLSearchParams(Object.entries(next).filter(([, v]) => v));
    go(`/teams?${p.toString()}`);
  };
  if (noCareer) return <><Head title="Teams" crumb="No career open yet" /><div className="grid"><Tile span={12} title="No career yet">
    <div className="plain">Add a career in <b>Settings → Careers</b>: point it at your game's Scorecards folder, and every page fills in.</div></Tile></div></>;
  if (q.error) return <><Head title="Teams" crumb="Team record" /><div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <><Head title="Teams" crumb="Team record" /><div className="empty">Working out the team's record…</div></>;
  const d = q.data, p = d.page;
  if (!p) return <><Head title="Teams" crumb="Team record" /><div className="grid"><Tile span={12}><Missing why={NO_MATCHES} /></Tile></div></>;
  // the competitions ticked: their teams together (those still to play marked)
  const chs = d.choices.filter((c) => p.ticked.includes(c.section));
  const teams = [...new Set(chs.flatMap((c) => c.teams))].sort(), todo = new Set(chs.flatMap((c) => c.todo));
  const h = p.head, b = p.body, scope = `${p.name}${p.season === "All seasons" ? "" : ` · ${p.season}`}`;
  const vlabel = VENUES.find(([, v]) => v === p.venue)?.[0] ?? "Overall";
  return (
    <>
      <Head title="Teams" crumb={`Team record · ${p.team}`} chips={TEAM_PAGES.map((x) => x.label)} on={0}
        onChip={(i) => go(`${TEAM_PAGES[i]!.to}${keep}`)} />
      <div className="grid">
        <Tile span={12} title="Pick a competition and a team">
          <div className="plain">Every comparison is against the average of all the teams in that competition; with several ticked, they are
            counted together and each competition's own average is used, weighted by the team's games in it.</div>
          <div className="drops">
            <FormatTicks all={d.played?.length ? d.played : d.choices.map((c) => c.section)} on={p.ticked} set={(v) => set({ section: v.join("|") })} />
            <Pick label="Season" value={p.season || "All seasons"} options={["All seasons", ...p.seasons]}
              set={(v) => set({ season: v === "All seasons" ? "" : v })} />
            <Pick label="Team" value={p.team} options={(teams.includes(p.team) ? teams : [p.team, ...teams]).map((t) => ({ v: t, label: t, note: todo.has(t) ? "no games" : "" }))}
              set={(v) => set({ team: v })} />
            <Pick label="Venue" value={p.venue} options={VENUES.map(([l, v]) => ({ v, label: l }))} set={(v) => set({ venue: v === "all" ? "" : v })} />
          </div>
        </Tile>
        {!h.none && <div className="itabs">{p.tabs.map((x, i) => (
          <button key={x} className={x === p.tab ? "on" : ""} onClick={() => set({ tab: i === 0 ? "" : x })}>{x}</button>))}</div>}
        {h.none ? <Tile span={12} title={p.team}>
          <div className="plain"><T>{h.none}</T></div>
          {(h.elsewhere ?? []).length > 0 && <div className="field">{h.elsewhere!.map((s) => (
            <button key={s} className="btn quiet" onClick={() => set({ section: s, venue: "" })}>Show {s}</button>))}</div>}
        </Tile> : <>
          <Tile span={12} title={scope} right={p.venue === "all" ? undefined : `${vlabel} games`} note={<>
            <p>{poss(p.team)} record in the games picked above{p.venue === "all" ? "" : ` (${vlabel.toLowerCase()} games only)`}: each figure, then the last 5
              results, oldest first (W won, L lost, D drawn, T tied). Win % is out of every game played: a draw or tie is a game not won. Point at a
              figure for how it's worked out.</p>
            <p>Here: {(h.kpis ?? []).map((k) => `${k.k} ${k.v}`).join(" · ")}; last 5 {(h.last5 ?? []).join(" ") || "–"}.</p>
            {h.runs ? <p>{h.runs}</p> : null}{h.ratings ? <p>{h.ratings}</p> : null}</>}>
            <div className="row2" style={{ gap: 26, alignItems: "center", flexWrap: "wrap" }}>
              <Logo team={p.team} size={TOP} />
              <div className="hl" style={{ fontSize: 44 }}>{p.team}</div>
              <div className="kpis">{(h.kpis ?? []).map((k) => <div key={k.k}><span>{k.k}</span><Num v={k.v} px={34} how={k.how} /></div>)}
                <div><span>Last 5</span>{(h.last5 ?? []).length ? <Lamps seq={h.last5 as Outcome[]} /> : <Num v="–" px={34} />}</div></div>
            </div>
            <div className="note">{h.runs}</div>
            {h.ratings && <div className="plain">{h.ratings}</div>}
            {h.venue_note && <div className="note">📍 {h.venue_note}</div>}
          </Tile>
          {!b ? <div className="empty">Working out {p.tab.toLowerCase()}…</div> : <Body tab={p.tab} b={b} team={p.team} keep={keep} scope={scope}
            race={(r) => set({ race: r })} />}
        </>}
      </div>
    </>
  );
}

/** One table in its own tile, or the plain reason there's nothing. */
function GridTile({ g, title, span = 6, sub, none = "Nothing yet.", keep, missing, what, short }: {
  g?: NGrid | GridT | null; title: string; span?: number; sub?: string; none?: string; keep: string; missing?: string;
  /** how many rows it starts with (a list much longer than the box beside it) */
  short?: Short;
  /** what the table shows, for its ⓘ note (else its own line under the title) */
  what?: ReactNode;
}) {
  const n = g as NGrid | null | undefined, line = n?.right ?? sub;
  const said = what ?? (line ? `${n?.title ?? title}: ${line}.` : null);
  return (
    <Tile span={span} title={n?.title ?? title} note={n && !n.none && n.cols ? gridNote(said, n, <>{n.note ? <p>{n.note}</p> : null}{N9.luck(n)}</>) : undefined}>
      {line && <div className="how" style={{ marginTop: -4, marginBottom: 6 }}><T>{line.charAt(0).toUpperCase() + line.slice(1)}</T></div>}
      {missing ? <Missing why={missing} /> : n && !n.none && n.cols && !n.rows?.length ? null : n && !n.none && n.cols ? <Grid t={n} keep={keep} short={short} /> : <div className="plain">{n?.none ?? none}</div>}
      {n?.note && <div className="note"><T>{n.note}</T></div>}
    </Tile>
  );
}

function Body({ tab, b, team, keep, race, scope }: { tab: string; b: TeamBody; team: string; keep: string; race: (r: string) => void; /** "Tests · 2038" */ scope: string }) {
  const m = b.missing, va = b.vs_average, hp = b.how_they_play;
  if (tab === "Overview") return <>
    {va?.rows.length ? <>
      <Tile span={12} title={`${team} against the average side`} right={scope} note={NT.fight(va, team)}><AverageFight d={va} team={team} /><div className="plain">{va.fight.tell}</div><Explain {...three(va.fight)} /></Tile>
      <Tile span={12} title={`${numberWord(va.rows.length)} ladders`} right={`${team} among the ${va.sides}`} note={NT.ladders(va, team)}><SevenLadders d={va} team={team} /><div className="plain">{va.ladders.tell}</div><Explain {...three(va.ladders)} /></Tile>
      <Tile span={12} title="Strong, middling, weak" right={va.formats.length > 1 ? "every format ticked" : scope} note={NT.board(va, team)}><StrongWeak d={va} /><div className="plain">{va.board.tell}</div><Explain {...three(va.board)} />
        {va.formats.length < 2 && <div className="note">Tick more formats at the top to see them side by side, with a table of the same measures in each.</div>}</Tile>
      {va.table && <Tile span={12} title="The same measures, in every format" right="against the average side of each" note={NT.table(va, team)}><EveryFormat d={va} /><Explain {...three(va.table)} /></Tile>}</>
      : <Tile span={12} title="Against the average side">{m.vs_average ? <Missing why={m.vs_average} /> : <div className="plain">{va?.none ?? "No matches yet."}</div>}</Tile>}
    <Tile span={12} title="Runs of results" right="every match in order" note={chartNote(b.streaks, <>Every match in the order played: a green square won, red lost, grey drawn, tied or no result. The longest winning and losing runs are marked, and the run they're on now is at the end.</>)}>
      {b.streaks ? <><Streaks cal={b.streaks} /><Explain {...three(b.streaks)} /></>
        : m.streaks ? <Missing why={m.streaks} /> : <div className="plain">No matches yet.</div>}</Tile>
    <Tile span={12} title="What should have happened, and what did" right="against stronger and weaker sides" note={b.strength ? NT.expected(b.strength, team) : undefined}>
      {b.strength?.groups.length ? <><WinsExpected x={b.strength} /><div className="plain">{b.strength.tell}</div><WorstDefeat x={b.strength} /><Explain {...three(b.strength)} /></>
        : m.strength ? <Missing why={m.strength} /> : <div className="plain">No rated matches yet (a no-result isn't rated).</div>}</Tile>
    <Tile span={12} title="Home against away" right={!b.venues?.rows.some((r) => r.home.played || r.away.played) ? undefined : b.venues.rows.some((r) => r.home.matches.length || r.away.matches.length) ? "one block for each match" : "the longer, the more matches"} note={chartNote(b.venues, <>Home on the left, away on the right, a row for each competition, the wins nearest the middle: green won, red lost, grey drawn, tied or no result. Then each host with every result there in order. The scorecards don't name the ground, so it goes by the home side{b.venues?.nation ? "'s country" : ""}.</>)}>
      {b.venues ? <><HomeAway v={b.venues} />{b.venues.rows.some((r) => r.home.played || r.away.played) && <Explain {...three(b.venues)} />}
        <div className="k3" style={{ marginTop: 16 }}>{b.venues.nation ? "Country by country" : "Ground by ground"}</div><Hosts v={b.venues} team={team} />
        <div className="note">The scorecards don't name the ground, so it goes by the home side{b.venues.nation ? "'s country" : ""}.</div>
        {b.venues.host_lines && <Explain {...b.venues.host_lines} />}</>
        : m.venues ? <Missing why={m.venues} /> : <div className="plain">No matches yet.</div>}</Tile>
    <Tile span={12} title="Top run-scorers and wicket-takers" right="the honours board" note={honoursNote(b.honours)}>
      {b.honours ? <><HonoursBoard h={b.honours} />{honoursKey(b.honours)}{b.honours.tell && <div className="plain">{b.honours.tell}</div>}<Explain {...three(b.honours)} /></> : <Missing why={m.honours} />}</Tile>
    <Tile span={12} title="The innings, stand by stand" right={`${team} against the usual side`} note={b.stands?.rows.length ? NT.innings(b.stands, team) : undefined}>
      {b.stands?.rows.length ? <><StandByStand s={b.stands} team={team} />{b.stands.tell && <div className="plain">{b.stands.tell}</div>}<Explain {...three(b.stands)} /></>
        : m.stands ? <Missing why={m.stands} /> : <div className="plain">No partnerships yet.</div>}</Tile>
    <Tile span={6} title="Batting depth" right="share of the runs" note={chartNote(b.depth, <>The team's runs split by where in the order they came from (the top order, the middle order and the tail, 8–11), as shares of all their runs, against the average team here (the line under the ring).</>)}>
      {b.depth ? <><ShareRing rows={b.depth.rows} count={(r) => r.runs ?? 0} centre={f0(b.depth.rows.reduce((a, r) => a + (r.runs ?? 0), 0))} sub="runs" />
        <div className="note">The average team here: {b.depth.rows.map((r) => `${r.label.toLowerCase()} ${rnd(r.ref ?? 0)}%`).join(", ")}.</div>
        {b.depth.best && <Explain {...three(b.depth)} />}</>
        : m.depth ? <Missing why={m.depth} /> : <div className="plain">No runs yet.</div>}</Tile>
    <GridTile g={b.collapses} title="Collapses" sub="4 or more wickets lost for 30 runs or fewer" none="No collapses. Nice." keep={keep} missing={m.collapses} />
    <GridTile g={b.big_stands} title="Big stands" sub="the team's biggest partnerships here (* not out)" none="No stands yet." keep={keep} missing={m.big_stands} short={{ part: [7, 5] }} />
    <GridTile g={b.openers} title="Opening pairs" sub="the two players who opened, and their stands" none="No innings yet." keep={keep} missing={m.openers} />
    <Tile span={12} title="Who carries the team" note={gridNote("Each player's share of the team's runs (off the bat) and of its wickets in the games picked above: who the side leans on.", b.carry)}>
      <div className="how" style={{ marginTop: -4, marginBottom: 6 }}>Each player's share of the team's runs and wickets</div>
      {m.carry ? <Missing why={m.carry} /> : b.carry ? <><Grid t={b.carry} keep={keep} />{b.carry.shows && <Explain shows={<T>{b.carry.shows}</T>} for_={b.carry.for_} />}</>
        : <div className="plain">No runs or wickets yet.</div>}</Tile>
    <Tile span={12} title="Carried it, helped, hardly seen" right="every player's share of the side's work" note={b.contribution?.rows.length ? NT.shelves(b.contribution, team) : undefined}>
      {b.contribution?.rows.length ? <><Shelves s={b.contribution} /><div className="plain">{b.contribution.tell}</div><Explain {...three(b.contribution)} /><AllShares c={b.contribution} /></>
        : m.contribution ? <Missing why={m.contribution} /> : <div className="plain">No runs or wickets yet.</div>}</Tile>
    <Tile span={12} title="The usual score at each wicket" note={gridNote("The typical score when each wicket fell (the middle score of all their innings), against their opponents in the same games: a team that loses early wickets cheaply shows lower numbers at the top.", b.usual)}>
      <div className="how" style={{ marginTop: -4, marginBottom: 6 }}>The typical score when each wicket fell, against their opponents in the same games</div>
      {m.usual ? <Missing why={m.usual} /> : b.usual ? <>{b.usual.line && <div className="plain" style={{ marginBottom: 8 }}><b><T>{b.usual.line}</T></b></div>}<Grid t={b.usual} keep={keep} />{b.usual.shows && <Explain shows={<T>{b.usual.shows}</T>} for_={b.usual.for_} />}</>
        : <div className="plain">No wickets have fallen yet.</div>}</Tile>
    {hp?.ways.length ? <>
      <Tile span={12} title="The identity card" right={`how ${team} play${hp.every ? " · every game here" : ""}`} note={NT.idcard(hp, team)}><IdentityCard d={hp} team={team} scope={scope} /><div className="plain">{hp.idcard.tell}</div><Explain {...three(hp.idcard)} /></Tile>
      {hp.styles && <Tile span={12} title="One side, a style for each format" right={`${team}, format by format`} note={NT.styles(hp, team)}><WaysByFormat d={hp} />{hp.styles.tell && <div className="plain">{hp.styles.tell}</div>}<Explain {...three(hp.styles)} /></Tile>}
      <Tile span={7} title="More or less than the others" right={hp.every ? "every game here" : scope} note={NT.bars(hp, team)}><MoreOrLess d={hp} team={team} /><Explain {...three(hp.bars)} /></Tile></>
      : b.how_they_play !== null && <Tile span={7} title={`How ${team} play`}>{m.how_they_play ? <Missing why={m.how_they_play} /> : <div className="plain">Only one side has played here yet.</div>}</Tile>}
    {b.discipline !== null && <Tile span={5} title="Discipline" note={chartNote(b.discipline, b.discipline?.share ? <>Extras each team gives away (wides, no-balls, byes and leg-byes) against what the average side of the same competitions does: 100% is the usual, fewest first.</>
      : <>Extras each team gives away per match (wides, no-balls, byes and leg-byes), fewest first.</>)}>
      <div className="how" style={{ marginTop: -4 }}>{b.discipline?.share ? "Extras given away, as a share of the usual in the same formats, fewest first" : "Extras given away per match, fewest first"}{b.discipline?.every ? " · every game here" : ""}</div>
      {b.discipline ? <><LeaderBars rows={b.discipline.rows} value="extras" mine={team} height={34 * b.discipline.rows.length + 16} noTeam nameSize={17} valSize={20}
        fmt={(v) => (b.discipline?.share ? `${rnd(v)}%` : fx(v, 1))} label="Discipline" />{b.discipline.best && <Explain {...three(b.discipline)} />}</>
        : <Missing why={m.discipline} />}</Tile>}
    <GridTile g={b.every_team} title="Every team" span={12} keep={keep} missing={m.every_team} />
  </>;
  if (tab === "How they win") return <>
    {b.blame ? <Tile span={12} title="Bat or ball: what to fix first" right="what was mainly behind each defeat and win" note={N9.blame(b.blame, team)}><BatOrBall b={b.blame} /></Tile>
      : m.blame && <Tile span={12} title="Bat or ball: what to fix first"><Missing why={m.blame} /></Tile>}
    {b.bat_first && b.bat_first.rows.length > 0 ? <Tile span={12} title="Bat or bowl?" right={b.bat_first.rows.length > 1 ? "format by format" : undefined} note={NV.toss(b.bat_first)}>
      <TossRows t={b.bat_first} /><div className="plain">{b.bat_first.tell}</div><Explain {...three(b.bat_first)} />
      {b.bat_first.table && <details className="more"><summary>The records behind it, beside every team's</summary><Grid t={b.bat_first.table} keep={keep} />{b.bat_first.table.note && <div className="note">{b.bat_first.table.note}</div>}</details>}</Tile>
      : <Tile span={12} title="Bat or bowl?"><Missing why={m.bat_first ?? "No games decided here yet."} /></Tile>}
    <GridTile g={b.recipe} title="Their winning recipe" span={12} keep={keep} missing={m.recipe} />
    <Tile span={6} title="Close games" note={b.close ? gridNote("Their record in close games: won by under 10 runs in a T20 (20 in one-day cricket, 50 in a Test) or by 1 or 2 wickets, or tied; then those games.", b.close) : undefined}>
      {b.close?.right && <div className="how" style={{ marginTop: -4, marginBottom: 6 }}>{b.close.right[0]!.toUpperCase() + b.close.right.slice(1)}</div>}
      {b.close ? <><Grid t={b.close} keep={keep} />{b.close.games && <Grid t={b.close.games} keep={keep} />}</> : <Missing why={m.close} />}</Tile>
    {/* (the two short ones under each other beside the list of close games) */}
    <GridTile g={b.start} title="The openers' start" sub="result when the first wicket fell…" keep={keep} missing={m.start} />
    <GridTile g={b.dominance} title="How they win and lose" sub="thrashings, comfortable results and scrapes" keep={keep} missing={m.dominance} />
    <GridTile g={b.targets} title="Chasing and defending" span={12} keep={keep} missing={m.targets} />
    <GridTile g={b.comebacks} title="Comebacks" span={b.comebacks?.rows?.length ? 6 : 12} none="No comeback wins yet." keep={keep} missing={m.comebacks} short={{ part: [8, 6] }} />
    <GridTile g={b.chases} title="Chase comfort" span={b.comebacks?.rows?.length ? 6 : 12} keep={keep} missing={m.chases} />
  </>;
  if (tab === "Opponents and stages") return <>
    {b.map ? <Tile span={12} title="Where they win" right="click a place for its matches" note={N9.map(b.map, team)}><WhereMap m={b.map} team={team} /></Tile>
      : m.map && <Tile span={12} title="Where they win"><Missing why={m.map} /></Tile>}
    <GridTile g={b.opponents} title="Every opponent" sub={b.opponents?.marks?.some(Boolean) ? "⭐ favourite and 👻 bogey team (met at least twice)" : undefined} span={12} keep={keep} missing={m.opponents} />
    {/* (the three short ones under each other beside the list of every side's home record) */}
    <GridTile g={b.fortress} title="Home fortress" sub="home record against the average home side here" keep={keep} missing={m.fortress} />
    <GridTile g={b.stages} title="League games and knockouts" keep={keep} missing={m.stages} />
    <GridTile g={b.bounce} title="Bouncing back" sub="their next game after…" none="Not enough games yet." keep={keep} missing={m.bounce} />
    <GridTile g={b.revenge} title="Revenge games" sub="against a side that beat them the last time they met" keep={keep} missing={m.revenge} />
  </>;
  if (tab === "Season") return <>
    <Tile span={12} title="The league race" right={b.race?.group || undefined} note={chartNote(b.race?.teams ? b.race as LeagueDays : null, <>The league table after the match day picked: each row a side, the arrow the places it moved since the match day before, a lamp for each game (tap one to open the
      match; dashed: still to play then) and its {b.race?.counts ?? "point"}s. {b.race?.places ? `The green line: the top ${b.race.places} go through. ` : ""}Pick another competition and season above it; a World Cup's second group stage has a table of its own.</>)}>
      {b.race ? (b.race.options.length ? <>
        <div className="drops"><Pick label="Competition and season" value={b.race.picked} options={b.race.options} set={race} /></div>
        {b.race.none || !b.race.teams ? <div className="plain">{b.race.none}</div> : <><TableByDay t={b.race as LeagueDays} /><div className="plain">{b.race.tell}</div>
          <Explain {...three(b.race as LeagueDays)} /></>}</> : <div className="plain">{b.race.none}</div>) : <Missing why={m.race} />}
    </Tile>
    <GridTile g={b.halves} title="Early or late starters" sub="league games in the first and second half of each season" span={12}
      none="No league games yet." keep={keep} missing={m.halves} />
  </>;
  if (tab === "Series and Tests") return <>
    {!b.has_series && !b.multi && <Tile span={12} title="Series and Tests"><div className="plain">Bilateral series and multi-day games only: this competition has neither.</div></Tile>}
    {b.has_series && <>
      <GridTile g={b.first_blood} title="First blood" sub="how their series went after the first match" none="No finished series yet." keep={keep} missing={m.first_blood} />
      <Tile span={6} title="Deciders and dead rubbers" note={gridNote("Their record in series games that decided the series (level with one to play, or the last game with the series still open), in dead rubbers (the series already won) and in the other live games.", b.deciders)}>
        {m.deciders ? <Missing why={m.deciders} /> : b.deciders ? <Grid t={b.deciders} keep={keep} /> : <div className="plain">No series games yet.</div>}
        <div className="note">Decider: the last game with the series level. Dead rubber: the series was already won.</div></Tile></>}
    {b.multi && <>
      <Tile span={12} title="Second innings and fourth-innings chases" note={gridNote("Each team's second time batting in a multi-day match (after a follow-on too), and their 4th-innings chases with how those games ended.", b.second_innings)}>
        {b.second_innings ? <Grid t={b.second_innings} keep={keep} /> : <Missing why={m.second_innings} />}
        <div className="note">Second innings: each team's second time batting in a match (after a follow-on too). Chases: batting in the 4th innings, with how those games ended.</div></Tile>
      <GridTile g={b.follow_on} title="Follow-on and declarations" sub="what happened next" span={12} none="No follow-ons or declarations yet." keep={keep} missing={m.follow_on} /></>}
  </>;
  if (tab === "Squad") return <>
    {b.xray ? b.xray.map((x) => <XRayTile key={x.section} x={x} team={team} />) : m.xray && <Tile span={12} title="Team X-ray"><Missing why={m.xray} /></Tile>}
    <GridTile g={b.best_xi} title="Best XI" span={12} keep={keep} missing={m.best_xi} />
    <GridTile g={b.by_innings_bat} title="Batting innings by innings" span={12} keep={keep} missing={m.by_innings_bat} />
    <GridTile g={b.by_innings_bowl} title="Bowling innings by innings" span={12} keep={keep} missing={m.by_innings_bowl} />
    <Tile span={12} title="Who came in and who went out" right={b.changes?.right} note={b.changes && !b.changes.none ? <p>Season to season: the players who first played for them in each season (🟢 in) and those who didn't play again after the season before (🔴 out), with their figures, the latest first. {b.changes.note}</p> : undefined}>
      {!b.changes ? <Missing why={m.changes} /> : b.changes.none ? <div className="plain">{b.changes.none}</div> : <>
        <Cut rows={b.changes.steps} wide={[4, 3]}>{(steps) => steps.map((s) => (
          <div key={s.title} className="step"><div className="k3">{s.title}</div>
            {/* (nobody on one side: the other has the whole width) */}
            <div className={s.ins.rows.length && s.outs.rows.length ? "two" : undefined}><div><div className="how">🟢 {s.ins.rows.length ? `In (${s.ins.rows.length})` : "In: nobody new"}</div>{s.ins.rows.length > 0 && <Grid t={s.ins} keep={keep} />}</div>
              <div><div className="how">🔴 {s.outs.rows.length ? `Out (${s.outs.rows.length})` : "Out: nobody"}</div>{s.outs.rows.length > 0 && <Grid t={s.outs} keep={keep} />}</div></div></div>))}</Cut>
        <div className="note">{b.changes.note}</div></>}
    </Tile>
  </>;
  if (tab === "Then and now") return <>
    {!b.then_now ? <Tile span={12}><Missing why={m.then_now} /></Tile> : <>
      {b.then_now.blocks.map((x) => <ThenNowTile key={x.section} section={x.section} none={x.none} comps={x.comps} team={team} />)}
      <div className="note" style={{ gridColumn: "span 12" }}>{b.then_now.note}</div></>}
  </>;
  if (tab === "Eras") return <>
    {!b.eras ? <Tile span={12}><Missing why={m.eras} /></Tile> : <>
      {b.eras.blocks.map((x) => <div key={x.section} style={{ display: "contents" }}>
        {x.none && <Tile span={12} title={`Eras · ${x.section}`}><div className="plain">{x.none}</div></Tile>}
        {x.eras.map((e) => <EraTile key={e.name} e={e} section={x.section} team={team} />)}
        <GridTile g={x.seasons} title={`Every season · ${x.section}`} sub="where they finished in the team ratings" span={12} keep={keep}
          none="No finished games yet." /></div>)}
      <div className="note" style={{ gridColumn: "span 12" }}>{b.eras.note}</div></>}
  </>;
  return <GridTile g={b.results} title="Results" span={12} none="No games yet." keep={keep} missing={m.results} />;
}

/** Then and now: the latest season beside 1, 3 or 5 seasons ago (a button for each the career has), with ✓ on the
 *  better figure, and the players who came in, went out and stayed. */
function ThenNowTile({ section, none, comps, team }: { section: string; none: string; comps: ThenNow[]; team: string }) {
  const [pick, setPick] = useState(0);
  const c = comps[Math.min(pick, comps.length - 1)];
  if (!c) return <Tile span={12} title={`Then and now · ${section}`}><div className="plain">{none}</div></Tile>;
  const mark = (on: boolean) => (on ? <span className="up"> ✓</span> : null);
  const names = (xs: { player: string; games: number }[]) => xs.length ? xs.map((x, i) => <span key={x.player}>{i ? ", " : ""}<T>{x.player}</T> <span className="dimn">({x.games})</span></span>) : <span className="dimn">nobody</span>;
  return <>
    <Tile span={12} title={`Then and now · ${team} in ${section}`} right={`${c.now} against ${c.then}`} note={<p>The latest season ({c.now}) beside {c.then}, measure by measure: ✓ marks the better figure. Pick 1, 3 or 5 seasons ago with the buttons (each the career has).</p>}>
      {comps.length > 1 && <div className="itabs" style={{ marginBottom: 10 }}>{comps.map((x, i) => (
        <button key={x.ago} className={i === pick ? "on" : ""} onClick={() => setPick(i)}>{x.label} ({x.then})</button>))}</div>}
      <table className="c"><thead><tr><th /><th className="r">{c.then}</th><th className="r">{c.now}</th></tr></thead>
        <tbody>{c.rows.map((r) => <tr key={r.what}><td><span className="why">{r.what}</span></td>
          <td className="r"><span className="tn"><T>{r.then}</T></span>{mark(r.better === "then")}</td>
          <td className="r"><span className="tn"><T>{r.now}</T></span>{mark(r.better === "now")}</td></tr>)}</tbody></table>
    </Tile>
    <Tile span={12} title="Who changed" right={`${c.came_in.length} in · ${c.went_out.length} out · ${c.stayed.length} stayed`} note={<p>The players between {c.then} and {c.now}: who came in (played in {c.now}, not {c.then}), who went out (the other way round) and who stayed, with their games in brackets.</p>}>
      <div className="plain"><b>🟢 Came in ({c.came_in.length}):</b> {names(c.came_in)}</div>
      <div className="plain" style={{ marginTop: 6 }}><b>🔴 Went out ({c.went_out.length}):</b> {names(c.went_out)}</div>
      <div className="plain" style={{ marginTop: 6 }}><b>Stayed ({c.stayed.length}):</b> {c.stayed.length ? c.stayed.map((x, i) => <span key={x.player}>{i ? ", " : ""}<T>{x.player}</T></span>) : <span className="dimn">nobody</span>}</div>
    </Tile>
  </>;
}

/** One era: its name, the seasons with where they finished, the results, the peak rating and the key players. */
function EraTile({ e, section, team }: { e: Era; section: string; team: string }) {
  const list = (xs: { player: string; value: number }[], unit: string) => xs.length ? xs.map((x, i) => <span key={x.player}>{i ? ", " : ""}<T>{x.player}</T> <span className="tn dimn">{plural(x.value, unit)}</span></span>) : <span className="dimn">–</span>;
  return (
    <Tile span={12} title={`${team}: ${e.name}`} right={`${section} · ${e.seasons.length} seasons near the top · ${plural(e.matches, "match")}${e.tied ? `, ${e.tied} tied` : ""}${e.no_result ? `, ${e.no_result} with no result` : ""}`} note={<p>An era: {e.seasons.length} seasons in a row near the top of {poss(section)} team ratings (Elo), named after its best players. The seasons with where they finished, the results, the peak rating and the key run-scorers and wicket-takers.</p>}>
      <div className="kpis">
        <div><span>{e.drawn ? "Won–drawn–lost" : "Won–lost"}</span><Num v={e.drawn ? `${e.won}–${e.drawn}–${e.lost}` : `${e.won}–${e.lost}`} px={40} /></div>
        <div><span>Win %</span><Num v={e.win_pct == null ? "–" : `${Math.round(e.win_pct)}%`} px={40} /></div>
        <div><span>Peak rating ({e.peak_season})</span><Num v={String(e.peak)} px={40} /></div>
      </div>
      <div className="plain" style={{ marginTop: 8 }}>{e.ranks.map((r, i) => <span key={r.season}>{i ? " · " : ""}{r.season}: <b>{ordinal(r.rank)}</b> of {r.teams}</span>)}</div>
      {e.outside && <div className="how" style={{ marginTop: 4 }}>Win % in this era against {e.outside}.</div>}
      <div className="plain" style={{ marginTop: 8 }}><b>Most runs:</b> {list(e.runs, "run")}</div>
      <div className="plain" style={{ marginTop: 4 }}><b>Most wickets:</b> {list(e.wickets, "wkt")}</div>
    </Tile>
  );
}

const ordinal = (n: number) => `${n}${n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] ?? "th"}`;

