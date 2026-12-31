// My team, the home page: your side's season at a glance (as on the approved mock-up), the latest result and what it
// changed, what's next, the marks out of 10 after the latest series with who to bring in, form in every format, runs
// of results, our score v theirs, home and away, match-winners, where you rank, then one competition in detail. With a
// national side and a franchise, the chips at the top switch between them; it opens on whichever played last.
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router";
import { get, type MyTeam as Data, type Result, type ScoutingPage, type SelectionPage } from "../api";
import { Cut, Drop, Explain, Lamps, Logo, Luck, Missing, Name, Num, Pick, PName, Tile, three, Working } from "../kit/base";
import { SquadTable, Story, Ticker } from "../kit/blocks";
import { WhereStood } from "../kit/leaguelook";
import { OursAmong } from "../kit/ranklook";
import { SeasonBoards } from "../kit/seasonboards";
import { DepthRow, Msg } from "../kit/fm";
import { AdviceList, AfterLines, Grades, MarksTable, NextUp } from "../kit/myteam";
import { useInbox } from "./Inbox";
import { ScoreSum, Streaks } from "../kit/season";
import { Cabinet, HomeAway, HonoursBoard, honoursKey, Hosts, RatingLadders } from "../kit/teamlook";
import { BatOrBall, ScoutCheck, SinceCup, XRayTile } from "../kit/round9";
import { FormBattery, ScoreBoards, seriesPlaces, SeriesTV } from "../kit/teamcharts";
import { dayY, elo, f0, f1, f2, fmtsOf, onUsual, ord, plural, rnd, seriesWord, thou, wdl, wonPct } from "../format";
import { useReady } from "../ready";
import { FirstStartPage } from "./Settings";
import { Md, TeamIn, WordIn } from "../kit/teams";
import { Head, useShell } from "../shell/Shell";
import * as N from "../notes/myteam";
import * as N9 from "../notes/round9";
import { T } from "../shell/names";
import { ROW, CARD, HEAD } from "../kit/sizes";
import { poss } from "../notes/common";

const greeting = () => { const h = new Date().getHours(); return h < 12 ? "Good morning, captain" : h < 18 ? "Good afternoon, captain" : "Good evening, captain"; };

export function MyTeam() {
  const { career, noCareer, nation } = useShell();
  const [params, setParams] = useSearchParams();
  const go = useNavigate();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const team = params.get("team") ?? "", section = params.get("section") ?? "", view = params.get("view") ?? "", fmts = params.get("formats") ?? "";
  const scouting = view === "scouting", selecting = view === "selection";
  const q = useQuery({ queryKey: ["myteam", team, section, fmts, career?.name], enabled: Boolean(career),
    queryFn: () => get<Data>(`/api/myteam?team=${encodeURIComponent(team)}&section=${encodeURIComponent(section)}${fmts ? `&formats=${encodeURIComponent(fmts)}` : ""}`), retry: false });
  const box = useInbox();
  // Scouting asks for the team My team settled on (yours, or the one picked), and only once there is one: a career
  // with no matches yet has no team to scout, and nor does a picked team still waiting for its first match
  const scTeam = q.data?.missing.everything || q.data?.waiting ? "" : q.data?.team ?? "";
  const sc = useQuery({ queryKey: ["scouting", scTeam, career?.name], enabled: Boolean(career) && scouting && Boolean(scTeam), retry: false,
    queryFn: () => get<ScoutingPage>(`/api/scouting?team=${encodeURIComponent(scTeam)}`) });
  const sel = useQuery({ queryKey: ["selection", scTeam, career?.name], enabled: Boolean(career) && selecting && Boolean(scTeam), retry: false,
    queryFn: () => get<SelectionPage>(`/api/selection?team=${encodeURIComponent(scTeam)}`) });
  useReady(Boolean(q.data || q.error || noCareer) && (!scouting || !scTeam || Boolean(sc.data || sc.error))
    && (!selecting || !scTeam || Boolean(sel.data || sel.error)), `${team}|${section}|${view}|${fmts}`);
  const set = (k: string, v: string) => { const p = new URLSearchParams(params); if (v) p.set(k, v); else p.delete(k); if (k === "team") { p.delete("section"); p.delete("formats"); } setParams(p); };
  if (noCareer) return <><Head title={greeting()} crumb="No career open yet" /><FirstStartPage /></>;
  if (q.error) return <><Head title={greeting()} crumb="My team" /><div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <><Head title={greeting()} crumb="Working out your season…" /><div className="empty">Working out your season…</div></>;
  const d = q.data, miss = d.missing;
  // a part still being worked out (the page is shown at once and asks again until it's whole)
  const wk = (n: string) => Boolean(d.working?.includes(n));
  // the address named a team that hasn't played in this career (an old link, or another career's team): said so
  const asked = d.asked ? <Tile span={12} title="Not in this career"><div className="plain"><b>{d.asked}</b> hasn't played in this career (an old
    link, or a team from another career), so this is {d.team ? <><b>{poss(d.team)}</b> page</> : "the career as it is"}.</div></Tile> : null;
  if (miss.everything) return <><Head title={greeting()} crumb={d.team || "My team"} /><div className="grid">{asked}<Tile span={12}><Missing why={miss.everything} /></Tile></div></>;
  // your teams are picked, but none has a match in the career yet: their page waits for it (never another team's)
  if (d.waiting) return <><Head title={greeting()} crumb={`${d.team} · your team · waiting for the first match`} /><div className="grid">{asked}
    <Tile span={12} title={`Waiting for ${poss(d.waiting.teams.join(" and "))} first match`}
      note={<p>Your teams are picked, but none of them has a match in this career yet ({d.waiting.matches} match{d.waiting.matches === 1 ? "" : "es"} read so
        far, all of other teams). This page fills in by itself as soon as their first match is in. What the career shows about why it isn't yet is listed here.</p>}
      right={<Link className="btn sm" to={`/settings/data-check${keep}`}>Open Data check →</Link>}>
      {d.waiting.lines.map((t) => <div key={t} className="plain">👉 {t}</div>)}
      <div className="note">Picked the wrong team? Change it in <Link to={`/settings?tab=Your%20teams${nation ? `&nation=${encodeURIComponent(nation)}` : ""}`}>Settings → Your teams</Link>.</div>
    </Tile></div></>;
  const cal = d.season, rs: Result[] = cal?.results ?? [];
  const news = (box.q.data?.messages ?? []).filter((m) => m.team === d.team && !m.read);
  const won = rs.filter((r) => r.outcome === "W").length, lost = rs.filter((r) => r.outcome === "L").length;
  const drawn = rs.filter((r) => r.outcome === "D").length, share = wonPct(won, lost, drawn);
  const label = cal ? `${cal.year}–${String(cal.year + 1).slice(2)} season` : "";
  const b = d.block, tiles = d.banner?.tiles ?? [];
  const hows = b?.trophies?.map((r) => r.how) ?? [], beaten = b?.trophies?.map((r) => r.runners_up) ?? [], finishes = (d.history ?? []).map((r) => r.finish || "–");
  const bn = b?.name ?? b?.section ?? "";      // the competitions in detail, as a title says them
  const chips = d.teams.length > 1 ? d.teams : undefined;
  const sq = b?.squad ?? [];
  return (
    <>
      <Head title={greeting()} crumb={`${d.team} · ${d.mine ? "your team" : team && !d.asked ? "not one of your teams" : "the team with the most matches"}${label ? ` · ${label}` : ""}`}
        chips={chips} on={chips ? chips.indexOf(d.team) : 0} onChip={chips ? (i) => set("team", chips[i]!) : undefined} />
      <div className="grid">
        <div className="itabs">{[["Season", ""], ["Scouting", "scouting"], ["Selection", "selection"]].map(([x, v]) => (
          <button key={x} className={view === v || (!["scouting", "selection"].includes(view) && v === "") ? "on" : ""} onClick={() => set("view", v!)}>{x}</button>))}</div>
        {asked}
        {selecting ? <Selection s={sel.data} error={sel.error} team={d.team} keep={keep} /> : scouting ? <Scouting sc={sc.data} error={sc.error} team={d.team} keep={keep} /> : <>
        {!d.mine && <Tile span={12} title="Pick your team"><div className="plain">You haven't said which teams you play as, so this shows the team
          with the most matches. Pick yours in <Link to={`/settings?tab=Your%20teams${nation ? `&nation=${encodeURIComponent(nation)}` : ""}`}>Settings → Your teams</Link>.</div></Tile>}
        {(d.datacheck ?? []).length > 0 && <Tile span={12} title="Worth a minute of your time" note={<p>Shown only when Data check has something that needs you: players who may appear under two
          names, a name used by two different players or by teams of two countries, knockout games that look like leftovers from a replayed season,
          or files in the folder that couldn't be read. Nothing is joined or split without you, except pairs beyond doubt (listed there, and
          undoable). Each line says which Data check tab to open.</p>}
          right={<Link className="btn sm" to={`/settings/data-check${keep}`}>Open Data check →</Link>}>
          {(d.datacheck ?? []).map((t) => <div key={t} className="plain">👉 <Md s={t} /></div>)}</Tile>}
        {d.ticker?.length ? <Ticker results={d.ticker} team={d.team} /> : null}

        {/* the season below, in every format or the ones ticked (your rule of 23 December) */}
        {(d.season_formats?.all.length ?? 0) > 1 && <div className="part"><span className="tl2">{d.over || "This season"}</span>
          <Drop label="Formats" all={d.season_formats!.all} on={d.season_formats!.on.length ? d.season_formats!.on : d.season_formats!.all} keepOne local set={(v) => set("formats", v.length === d.season_formats!.all.length ? "" : v.join("|"))} /></div>}
        <Tile span={4} rows={2} title="Season" note={rs.length ? N.seasonNote(d, rs, label) : undefined}>{wk("season") || wk("boards") ? <Working /> : <>
          <div className="row2"><Logo team={d.team} size={HEAD + 28} /><div><Num v={wdl(won, drawn, lost)} px={48} />
            <div className="s"><b>{rs.length}</b> {rs.length === 1 ? "match" : "matches"} · won <b>{share == null ? "–" : `${rnd(share)}%`}</b></div>
            {d.boards?.last && <div className="how">last season {d.boards.last.said}, won {d.boards.last.pct == null ? "–" : `${rnd(d.boards.last.pct)}%`}</div>}</div></div>
          {d.boards ? <SeasonBoards b={d.boards} /> : <Missing why={miss.boards ?? miss.season} />}
          {d.boards?.tell && <div className="plain">{d.boards.tell}</div>}
          <div className="note">{d.season_formats?.on.length ? d.season_formats.on.join(", ") : "Every format"}, April to March{cal ? ` (Apr ${cal.year} – Mar ${cal.year + 1})` : ""}.</div>
          {rs.length > 0 && cal?.record_lines && <Explain {...cal.record_lines} />}</>}
        </Tile>
        <div className="sub" style={{ gridColumn: "span 8", gridTemplateColumns: `repeat(${Math.max(1, Math.min(3, tiles.length || (wk("banner") ? 1 : 0)))}, minmax(0, 1fr))` }}>
          {wk("banner") && <Tile span={1} title="Team rating"><Working /></Tile>}
          {tiles.slice(0, 3).map((t) => (
            <Tile span={1} key={t.section} title={fmtsOf(t.section)} note={N.ratingNote(d)}>
              <Num v={`${t.record.won}–${t.record.lost}`} px={46} />
              <div className="s">Elo <b>{elo(t.elo)}</b> <span className={(t.moved ?? 0) >= 0 ? "up" : "down"}>{(t.moved ?? 0) >= 0 ? "▲" : "▼"}{f0(Math.abs(t.moved ?? 0))}</span>
                {t.rank ? <> · <b>{ord(t.rank)}</b>/{t.teams}</> : null}</div>
              <div className="how">{t.season}{t.position ? ` · ${ord(t.position[2])} of ${t.position[3]} in the table` : ""}</div>
            </Tile>))}
        </div>
        <Tile span={8} title="Latest result · player of the match" note={N.latestNote(d)}>
          {d.latest ? <Story kicker={`${d.latest.kicker} · player of the match`} headline={d.latest.result.headline || d.latest.result.result}
            report={d.latest.report} size={42} scores={{ team: d.team, opp: d.latest.result.opp, r: d.latest.result }} comp={d.latest.result.event} /> : wk("latest") ? <Working /> : <Missing why={miss.latest} />}
          {d.latest && <div className="note"><Link to={`/matches/${d.latest.result.id}${keep}`}>Open the match →</Link></div>}
        </Tile>
        {d.banner?.caption && <div className="note" style={{ gridColumn: "span 12", marginTop: -4 }}>{d.banner.caption}</div>}

        <Tile span={6} title="What changed after the latest game" note={N.afterNote(d)}>{d.after ? <AfterLines a={d.after} keep={keep} /> : wk("after") ? <Working /> : <Missing why={miss.after ?? "No match yet."} />}</Tile>
        <Tile span={6} title="Next up" note={N.nextUpNote(d)}>{d.next_up ? <NextUp n={d.next_up} keep={keep} /> : wk("next_up") ? <Working />
          : <div className="plain">No schedule for {d.team} yet. Your next match and series chances show here once there's one: add it on the <Link className="lk" to={`/fixtures${keep}`}><b>Fixtures</b></Link> page.</div>}</Tile>

        {news.length > 0 && <Tile span={12} title={`📬 Inbox · ${news.length} new for ${d.team}`} right={<Link className="lk" to={`/inbox${keep}`}>Open the inbox →</Link>} note={<p>The newest messages about {d.team} you haven't read yet: new
          records, goals reached, series won, milestones, career bests, streaks and ranking moves from the matches taken in. The first 3 are here; open the inbox for the rest. Opening one
          marks it read.</p>}>
          <div className="inbox">{news.slice(0, 3).map((m) => <Msg key={m.id} m={m} keep={keep} onOpen={() => box.read([m.id])} onRemove={() => box.remove([m.id])} />)}</div>
          {news.length > 3 && <div className="note">and {news.length - 3} more in the inbox.</div>}</Tile>}

        {d.on_this_day && d.on_this_day.length > 0 && <Tile span={12} title={`📅 On this day · ${dayY(d.on_this_day[0]!.date).slice(0, -5)}`} right="earlier years, by the game's calendar" note={N.onThisDayNote()}>
          <table className="c"><tbody>{d.on_this_day.map((x) => (
            <tr key={x.id}><td><span className="tn dimn">{dayY(x.date).slice(-4)}</span><div className="how">{x.years} year{x.years === 1 ? "" : "s"} ago</div></td>
              <td><span className={`why ${x.outcome === "won" ? "up" : x.outcome === "lost" ? "down" : ""}`}><T>{x.result || `${x.outcome} v ${x.opponent}`}</T></span>
                <div className="how">{x.section} · v {x.opponent}{x.moments.length ? ` · ${x.moments.join(" · ")}` : ""}</div></td>
              <td className="r"><Link to={`/matches/${x.id}${keep}`} className="why lk">Scorecard →</Link></td></tr>))}</tbody></table>
          <div className="note">Your matches on this date in earlier years (a match spread over several days is under the day it began), with your hundreds and
            five-wicket hauls (four in a T20) in them. Only shown on a day when something happened.</div></Tile>}

        {d.report ? <>
          <Tile span={12} title={`After the series · marks out of 10`} right={d.report.label} note={N.marksNote(d)}>
            <MarksTable r={d.report} keep={keep} />
            <div className="note">Each match is measured against the match itself: a batter's runs as a share of their side's runs and of the average side's,
              a bowler's wickets as a share of the wickets their side took, speed and economy in white-ball cricket (no fielding is counted). A
              lone hundred counts for about twice one of three. The mark is where that series ranks among every player's series in {d.report.among} in
              this career: 5–6 usual, 8 the best one in seven, 10 the best one in forty. Batters are marked against batters, bowlers against bowlers.</div>
          </Tile>
          <Tile span={d.report.earlier.length > 0 ? 6 : 12} title="Who to bring in" right={d.report.advice.length ? undefined : "nobody struggling"} note={N.adviceNote(d)}>
            {d.report.advice.length ? <AdviceList items={d.report.advice} keep={keep} />
              : <div className="plain">Nobody is struggling: no one has had two poor series running (4 or less in both) or three (4 or less on average). One bad series alone doesn't count.</div>}
            <div className="note">Candidates come from {poss(d.team)} own competitions of the same kind, their numbers converted to this level (never easier
              than 25% in first-class cricket, 15% in white-ball), and must beat your player by 10%. Settled: a few dismissals (or wickets) at the
              usual level are added to everyone's record, so seven good innings don't count for as much as thirty.</div>
          </Tile>
          {d.report.earlier.length > 0 && <Tile span={6} title="Earlier series · the top three" note={N.earlierNote()}>
            <div className="earlier">{d.report.earlier.map((e) => (
              <div key={e.series}><div className="k3">{e.label}</div>{e.top.map((p) => (
                <div className="how" key={p.player}><b className="mk">{p.mark}</b> {p.player}</div>))}</div>))}</div>
          </Tile>}
        </> : <Tile span={12} title="After the series · marks out of 10">{wk("report") ? <Working /> : <Missing why={miss.report ?? "No series yet."} />}</Tile>}

        {wk("forms") && <Tile span={12} title="Form"><Working /></Tile>}
        {d.forms && d.forms.length > 0 && <Tile span={12} title="Form · the battery" right="five cells = the last five matches" note={N.formNote(d.forms)}>
          <FormBattery forms={d.forms} />{d.form_lines && <Explain {...d.form_lines} />}</Tile>}
        {wk("blame") && <Tile span={12} title="Bat or ball: what to fix first"><Working /></Tile>}
        {d.blame ? <Tile span={12} title="Bat or ball: what to fix first" right="what was mainly behind each defeat and win" note={N9.blame(d.blame, d.team)}><BatOrBall b={d.blame} /></Tile>
          : miss.blame && <Tile span={12} title="Bat or ball: what to fix first"><Missing why={miss.blame} /></Tile>}
        {wk("season") && <><Tile span={12} title="Runs of results"><Working /></Tile>
          <Tile span={12} title="Our score v theirs"><Working /></Tile></>}
        {rs.length > 0 && cal && <Tile span={12} title={`Runs of results · every format · ${label}`} note={N.streaksNote(label)}><Streaks cal={cal} />
          <div className="note">Every match in order; the longest runs marked; the run you're on at the end.</div>
          {cal.runs_lines && <Explain {...cal.runs_lines} />}</Tile>}
        {rs.length > 0 && <Tile span={12} title="Our score v theirs" right={rs.length > 1 ? `the last ${Math.min(6, rs.length)} matches, on the big screen` : "on the big screen"} note={N.scoresNote(rs)}>
          {wk("scores") ? <Working /> : <>{d.scores && <ScoreSum scores={d.scores} of={rs.length > 6 ? rs.length : undefined} />}<ScoreBoards results={rs.slice(-6).reverse()} team={d.team} />
          <div className="note">Newest first; a board opens its match. <Link className="lk" to={`/matches?team=${encodeURIComponent(d.team)}${nation ? `&nation=${encodeURIComponent(nation)}` : ""}`}>Every
            match's scores, one line each →</Link></div>
          {d.scores?.lines && <Explain {...d.scores.lines} />}</>}</Tile>}
        {wk("tug") && <Tile span={12} title="Series score"><Working /></Tile>}
        {d.tug && <Tile span={12} title={`Series score · v ${d.tug.opp}`} right={d.tug.story.complete ? "the end-of-series graphic" : seriesPlaces(d.tug).left ? "under way" : "over, with a scorecard missing"} note={N.tugNote(d)}>
          <SeriesTV s={d.tug} team={d.team} />{d.tug.tv && <Explain {...d.tug.tv} />}</Tile>}
        {wk("venues") && <Tile span={12} title="Home against away"><Working /></Tile>}
        {d.venues && <Tile span={12} title="Home against away, format by format" right={d.venues.rows.some((r) => r.home.matches.length || r.away.matches.length) ? "one block for each match" : "the longer, the more matches"} note={N.venuesNote(d)}><HomeAway v={d.venues} />
          {d.venues.lines && <Explain {...d.venues.lines} />}</Tile>}
        {d.venues && <Tile span={6} title={d.venues.nation ? "Country by country" : "Ground by ground"} right="every result there, in order" note={N.hostsNote(d)}><Hosts v={d.venues} team={d.team} />
          {d.venues.host_lines && <Explain {...d.venues.host_lines} />}</Tile>}
        {wk("series") && <Tile span={6} title={d.over ? `Series in ${d.over}` : "Series this season"}><Working /></Tile>}
        {d.series && <Tile span={6} title={d.over ? `Series in ${d.over}` : "Series this season"} note={N.seriesListNote()}>
          <div className="list">{d.series.slice(0, 6).map((s) => (
            <div className="li" key={s.key}><span>{s.opp ? <Logo team={s.opp} size={CARD} /> : null}</span>
              <div><Name p={s.opp || s.event} px={22} /><div className="how">{s.opp ? `${s.section} · ` : ""}{dayY(s.start).slice(-8)}</div></div>
              <span className="tag">{s.tournament ? `${s.won}–${s.lost}` : seriesWord(s)}</span></div>))}</div>
        </Tile>}
        {wk("winners") && <Tile span={12} title="Match-winners"><Working /></Tile>}
        {d.winners && <Tile span={12} title="Match-winners" right="the trophy cabinet: a cup for every win" note={N.winnersNote(d)}><Cabinet w={d.winners} />
          {d.winners.lines && <Explain {...d.winners.lines} />}</Tile>}
        {tiles.some((t) => t.rank != null) && <Tile span={12} title={`Where ${d.team} rank · team rating (Elo)`} right="every side on its step" note={N.rankNote(d)}>
          <RatingLadders tiles={tiles} team={d.team} />
          {d.banner?.lines && <Explain {...d.banner.lines} />}</Tile>}

        {wk("block") && <Tile span={12} title={d.section ?? "This competition"}><Working /></Tile>}
        {b && <>
          <div className="part"><span className="tl2">{bn} {b.season}</span>
            {d.sections && d.sections.length > 1 && <Drop label="Competition" all={d.sections} on={b.sections ?? [b.section]} keepOne set={(v) => set("section", v.join("|"))} />}</div>
          <Tile span={6} title={`${bn} ${b.season} so far`} note={N.soFarNote(bn, b.season)}>
            {b.so_far ? <><div className="row2" style={{ gap: 12, marginBottom: 10 }}><span className="k3" style={{ margin: 0 }}>Last 5</span><Lamps seq={b.so_far.last5} /></div>
              {b.so_far.line && <div className="plain">{b.so_far.line}</div>}
              {[...(b.era ? [b.era] : []), ...(b.more_eras ?? [])].map((e) => <div key={e.link} className="plain" style={{ marginTop: 6 }}><Link to={e.link} className="lk"><T>{e.text}</T></Link></div>)}
              {b.so_far.card.length > 0 && <><Grades card={b.so_far.card} />
                <div className="note">Grades against the average team in {(b.sections?.length ?? 1) > 1 ? "each competition" : "this competition"} this season: A well above, C about average, E well below.</div></>}</>
              : <Missing why={b.missing.so_far} />}
          </Tile>
          <Tile span={6} title={d.over ? `Your stars in ${b.season}` : "Your stars this season"} right="▲▼ form: hot or cold" note={N.starsNote()}>
            {b.stars && (b.stars.bat.length || b.stars.bowl.length) ? <table className="c"><tbody>
              {b.stars.bat.map((r) => <tr key={`b${r.player}`}><td><PName p={r.player} px={22} /></td><td className="r"><span className="tn">{thou(r.runs)}</span> runs</td>
                <td className="r"><span className="tn dimn">avg {f1(r.average)}</span></td><td className="r">{r.form}</td></tr>)}
              {b.stars.bowl.map((r) => <tr key={`w${r.player}`}><td><PName p={r.player} px={22} /></td><td className="r"><span className="tn">{thou(r.wickets)}</span> wkts</td>
                <td className="r"><span className="tn dimn">econ {f2(r.economy)}</span></td><td /></tr>)}</tbody></table> : <Missing why="No games yet." />}
            {b.alerts && b.alerts.length > 0 && <><div className="k3" style={{ marginTop: 14 }}>Worth a look</div>{b.alerts.map((a) => <div className="plain" key={a}><T>{a}</T></div>)}</>}
          </Tile>
          {b.since_cup ? <Tile span={12} title={`${b.since_cup.title} · ${b.section}`} right="the record, and who has which job" note={N9.since(b.since_cup, d.team)}>
            <SinceCup s={b.since_cup} team={d.team} section={b.section} /></Tile>
            : b.missing.since_cup && <Tile span={12} title="Since the last World Cup"><Missing why={b.missing.since_cup} /></Tile>}
          {b.since_cups?.map((x) => <Tile key={x.section} span={12} title={`${x.title} · ${x.section}`} right="the record, and who has which job" note={N9.since(x, d.team)}>
            <SinceCup s={x} team={d.team} section={x.section} /></Tile>)}
          {b.xray ? <XRayTile x={b.xray} team={d.team} /> : b.missing.xray && <Tile span={12} title="Team X-ray"><Missing why={b.missing.xray} /></Tile>}
          {sq.length > 0 && <>
            <Tile span={12} title="Top run-scorers and wicket-takers" right="the honours board" note={N.honoursNote(b.honours)}>{b.honours ? <><HonoursBoard h={b.honours} />{honoursKey(b.honours)}
              {b.honours.tell && <div className="plain">{b.honours.tell}</div>}<Explain {...b.honours} /></> : <Missing why={b.missing.honours ?? "No games yet."} />}</Tile>
            <Tile span={12} title={`Squad · everyone who has played for ${d.team} in ${(b.sections?.length ?? 1) > 1 ? `${bn.charAt(0).toLowerCase()}${bn.slice(1)}` : b.section} ${b.season}`} note={N.squadNote()}>
              <SquadTable rows={sq} dim={new Set(sq.filter((x) => !x.recent).map((x) => x.player))} />
              <div className="note">Greyed out: not in the last 3 games{(b.sections?.length ?? 0) > 1 ? " of any of them" : ""}.</div></Tile>
          </>}
          {b.stood && <Tile span={12} title="Where everyone stood" right={`${b.stood.picked}${b.stood.group ? ` · ${b.stood.group}` : ""}`} note={N.stood(b.stood)}>
            <WhereStood t={b.stood} /><div className="plain">{b.stood.tell}</div><Explain {...three(b.stood)} /></Tile>}
          {b.among && <Tile span={12} title="Your players among the best" right={`${(b.sections?.length ?? 1) > 1 ? bn : b.section} · now`} note={N.among(b.among)}>
            <OursAmong a={b.among} /><div className="plain"><T>{b.among.tell}</T></div><Explain {...three(b.among)} /></Tile>}
          {wk("depth") && <Tile span={12} title={`Squad depth · ${b.section}`}><Working /></Tile>}
          {d.depth && d.depth.section === b.section && <Tile span={12} title={`Squad depth · ${b.section}`} right="who starts, who's next, who's waiting to come in" note={N.depthNote(b.section)}>
            <div className="depth">{d.depth.roles.filter((r) => r.starters.length || r.backups.length || r.waiting.length).map((r) => (
              <div className="drole" key={r.role}><div className="k3">{r.role}</div>
                {r.starters.map((p) => <DepthRow key={p.player} p={p} />)}
                {r.backups.length > 0 && <div className="dsub">Backups</div>}
                {r.backups.map((p) => <DepthRow key={p.player} p={p} />)}
                {r.waiting.length > 0 && <div className="dsub">Waiting to come in</div>}
                {r.waiting.map((w) => (
                  <div className={`dwait ${w.clears ? "ok" : ""}`} key={w.player}><PName p={w.player} px={19} />
                    <span className="gain">{w.gain == null ? "" : onUsual(w.gain * 100)}</span>
                    <div className="how">{w.side} · {w.raw_bat || w.raw_bowl}</div></div>))}
              </div>))}</div>
            <div className="note">Starters: who played in the latest series here. The number is their rating out of 20 here (the average of their attributes; – means
              not enough cricket here yet); the small marks are their last three series, newest first. Waiting: {d.depth.pool ?? "the best eligible players"}, and how much
              better than your weakest in the role they are after the conversion (green: 10% or more).</div></Tile>}
          {sq.length > 0 && <Tile span={6} title="How you win" note={N.howWinNote(b.how_you_win?.second.word ?? "chasing")}>{b.how_you_win ? <>
              {([["Batting first", b.how_you_win.first], [b.how_you_win.second.word.replace(/^./, (x) => x.toUpperCase()), b.how_you_win.second]] as const).map(([k, x]) => (
                <div className="hw" key={k}><span>{k}</span><b>{x.pct}</b><div className="bar"><i style={{ width: `${x.decided ? (x.won / x.decided) * 100 : 0}%` }} /></div><small>{x.decided ? `won ${x.won} of ${x.decided}` : "none yet"}</small></div>))}
              {b.how_you_win.extra && <div className="note">{b.how_you_win.extra}</div>}
              {b.how_you_win.recipe && <div className="note"><T>{b.how_you_win.recipe}</T> The full recipe is on Teams → Team record → How they win.</div>}</> : <Missing why="No decided games here yet." />}</Tile>}
          <Tile span={6} title={`📰 ${d.team} headlines`} note={N.headlinesNote(d.team)}>{b.headlines?.length ? <ul className="dots">{b.headlines.map((h) => <li key={h}><T>{h}</T></li>)}</ul>
            : <div className="note">Nothing big in your recent games.</div>}</Tile>
          <Tile span={6} title="Milestones and records in sight" note={N.milestonesNote()}>{b.milestones?.length ? <table className="c"><tbody>{b.milestones.map((r) => (
            <tr key={r.player + r.chasing}><td><PName p={r.player} px={22} style={{ whiteSpace: "nowrap" }} /></td><td><span className="why">{r.chasing}</span></td>
              {/* (a race's "needs 355, about 14 more matches: ahead": the pace under the number, so the names keep their room) */}
              <td className="r"><span className="tn">{r.needs.split(", ")[0]}</span>{r.needs.includes(", ") && <div className="how" style={{ whiteSpace: "normal" }}>{r.needs.split(", ").slice(1).join(", ")}</div>}
                {r.when && <div className="how" style={{ whiteSpace: "normal" }}>{r.when}</div>}</td></tr>))}</tbody></table>
            : <div className="note">Nobody close to a milestone or a record right now.</div>}</Tile>
          {b.reach && b.reach.length > 0 && <Tile span={6} title="Records within reach" right="one good match away" note={N.reachNote()}>
            <table className="c"><tbody>{b.reach.map((r) => (
              <tr key={r.player + r.record}><td><PName p={r.player} px={22} style={{ whiteSpace: "nowrap" }} /></td>
                <td><span className="why">needs {r.needs} to pass {r.record}</span><div className="how">record: {r.holder} · now {r.now}</div></td></tr>))}</tbody></table>
          </Tile>}
          {b.projections && b.projections.rows.length > 0 && <Tile span={6} title="📈 Season projections" right={`${b.projections.season} · with the matches still to come`}
            note={<p>{b.projections.note}</p>}>
            <table className="c"><thead><tr><th>Player</th><th className="r">So far</th><th className="r">On course for</th><th className="r">Season record</th></tr></thead>
              <tbody>{b.projections.rows.map((r) => <tr key={`${r.player}-${r.what}-${r.section ?? ""}`}><td><PName p={r.player} px={21} />{r.section ? <div className="how">{r.section}</div> : null}</td>
                <td className="r"><span className="tn dimn">{plural(r.so_far, r.what.slice(0, -1))}</span></td>
                <td className="r"><span className="tn">{r.beats ? "★ " : ""}{plural(r.projected, r.what.slice(0, -1))}</span></td>
                <td className="r"><span className="how">{r.record ? `${r.record} · ${r.holder}` : "–"}</span></td></tr>)}</tbody></table>
            <div className="note">{b.projections.left}</div></Tile>}
          <Tile span={6} title="Rivals at a glance" right="most-played opponents here" note={N.rivalsNote(d)}>
            {b.rivals?.rows.length ? <table className="c"><thead><tr><th>Opponent</th><th className="r">Played</th><th className="r">Record</th><th className="r">Win %</th></tr></thead>
              <tbody>{b.rivals.rows.map((r) => <tr key={r.opponent}><td><span className="cell"><Logo team={r.opponent} size={ROW} room={b.rivals!.rows.map((y) => y.opponent)} /><Name p={r.opponent} mark={r.favourite ? "⭐" : r.bogey ? "👻" : ""} px={21} /><Luck m={r.luck} /></span></td>
                <td className="r"><span className="tn dimn">{r.played}</span></td><td className="r"><span className="tn">{r.record}</span></td><td className="r"><span className="tn dimn">{r.win_pct}</span></td></tr>)}</tbody></table>
              : <Missing why="No opponents here yet." />}
            {b.rivals && b.rivals.next.length > 0 && <div className="drops" style={{ marginTop: 14 }}>
              <Pick label="Next opponent: open their preview" value={b.rivals.next[0]!.team}
                options={b.rivals.next.map((o) => ({ v: o.team, label: o.team, note: o.note ?? "" }))}
                set={(v) => go(`/teams/preview?opp=${encodeURIComponent(v)}${nation ? `&nation=${encodeURIComponent(nation)}` : ""}`)} /></div>}
          </Tile>
          <Tile span={6} title="🏆 Trophy cabinet" note={N.trophiesNote(d)}>
            {b.trophies?.length ? <Cut rows={b.trophies} part={[8, 6]}>{(rows) => <table className="c"><thead><tr><th>Title</th><th>How</th><th>Runners-up</th></tr></thead><tbody>{rows.map((r) => (
              <tr key={r.section + r.season}><td><Name p={`${r.section} ${r.season}`} px={21} /></td><td><WordIn v={r.how} all={hows} /></td><td><TeamIn team={r.runners_up} all={beaten} /></td></tr>))}</tbody></table>}</Cut>
              : <div className="note">No titles yet.</div>}
            {b.records && b.records.length > 0 && <><div className="k3" style={{ marginTop: 14 }}>{d.team} records{(b.sections?.length ?? 1) > 1 ? "" : ` in ${b.section}`}</div>
              <table className="c"><tbody>{b.records.map((r) => <tr key={r.what + (r.section ?? "")}><td><span className="why" style={{ whiteSpace: "nowrap" }}>{r.section ? `${fmtsOf(r.section)} · ` : ""}{r.what}</span></td><td><span className="why" style={{ color: "var(--ink)" }}>{r.detail}</span></td></tr>)}</tbody></table></>}
          </Tile>
        </>}
        {wk("history") && <Tile span={6} title="Season by season"><Working /></Tile>}
        {d.history && d.history.length > 0 && <Tile span={6} title="Season by season" note={N.historyNote(d)}>
          <Cut rows={d.history} part={[16, 12]}>{(rows) => <table className="c"><thead><tr><th>Season</th><th className="lead">Competition</th><th className="r">Record</th><th className="r">Win %</th><th>Finished</th></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.season + r.section}><td><span className="tn dimn">{r.season}</span></td><td className="lead"><Name p={r.section} px={20} /></td>
                <td className="r"><span className="tn">{wdl(r.won, r.drawn, r.lost)}</span></td>
                <td className="r"><span className="tn dimn">{r.win_pct == null ? "–" : `${rnd(r.win_pct)}%`}</span></td><td><WordIn v={r.finish || "–"} all={finishes} /></td></tr>))}</tbody></table>}</Cut>
        </Tile>}
        <Tile span={d.history?.length || wk("history") ? 6 : 12} title="📝 Your match notes" note={N.notesNote()}>
          {wk("notes") ? <Working /> : d.notes?.length ? <Cut rows={d.notes}>{(rows) => <table className="c"><tbody>{rows.map((n) => (
            <tr key={n.id}><td><span className="tn dimn">{dayY(n.date)}</span><div><Link to={`/matches/${n.id}${keep}`} className="why lk">{n.home} v {n.away}</Link></div></td>
              <td><span className="why">{n.note}</span></td></tr>))}</tbody></table>}</Cut>
            : <div className="note">No notes yet. Open any match on Matches and write one under the summary.</div>}
          {d.latest && <div className="note">Latest scorecard: <Link to={`/matches/${d.latest.result.id}${keep}`}>{d.team} v {d.latest.result.opp}, {dayY(d.latest.result.date)}</Link></div>}
        </Tile>
        {wk("career") && <Tile span={12} title="Whole career"><Working /></Tile>}
        {d.career && <>
          <div className="part"><span className="tl2">Whole career</span>
            <span className="note" style={{ margin: 0 }}>every team and competition in {career?.name ?? "this career"}</span></div>
          <div className="sub" style={{ gridColumn: "span 12", gridTemplateColumns: "repeat(3, minmax(0, 1fr))" }}>
            {([["Matches", d.career.matches], ["Competitions", d.career.sections], ["Seasons", d.career.seasons], ["Players", d.career.players],
              ["Runs", d.career.runs], ["Wickets", d.career.wickets]] as [string, number][]).map(([k, v]) => (
              <Tile span={1} key={k} title={k} note={N.careerNote(d)}><Num v={v.toLocaleString("en-GB")} px={46} /></Tile>))}</div>
          <Tile span={12} title="📰 Headlines" right="hundreds, five-fors, collapses, titles and new records from the 10 latest matches" note={N.careerHeadlinesNote()}>
            {d.career.headlines.length ? <ul className="dots">{d.career.headlines.map((h) => <li key={h}><T>{h}</T></li>)}</ul>
              : <div className="note">Nothing big in the last 10 matches. Hundreds, five-wicket hauls, collapses, titles and new records show up here.</div>}
            <div className="note">International matches are grouped by format (all Tests, all ODIs, all T20Is, World Cups included); everything else, like
              the IPL, the T20 Blast and each County Championship division, is its own competition. The latest results everywhere are on <Link to={`/matches${keep}`}>Matches</Link>.</div>
          </Tile>
        </>}
        </>}
      </div>
    </>
  );
}

/** The Scouting tab: in every competition the team plays, who is struggling after the latest series there, and who
 * could come in, with their numbers and the verdict (the same advice as "Who to bring in", for every competition). */
function Scouting({ sc, error, team, keep }: { sc?: ScoutingPage; error: unknown; team: string; keep: string }) {
  if (error) return <Tile span={12}><Missing why={String(error)} /></Tile>;
  if (!sc) return <div className="empty" style={{ gridColumn: "span 12" }}>Looking at {poss(team)} players in every competition…</div>;
  const struggling = sc.sections.reduce((n, s) => n + s.advice.length, 0);
  return <>
    <Tile span={12} title={`Scouting · ${sc.team}`} right={struggling ? `${struggling} struggling` : "nobody struggling"}>
      <div className="plain">Every competition {sc.team} plays, after its latest series or tournament: anyone who has had two poor series running
        (4 or less out of 10 in both), or three (4 or less on average), with the best players who could take their place. One bad series alone
        doesn't count.</div>
      <div className="note">Candidates come from {poss(sc.team)} own competitions of the same kind, their numbers converted to this level (never easier
        than 25% in first-class cricket, 15% in white-ball), and must beat your player by 10%. Settled: a few dismissals (or wickets) at the usual
        level are added to everyone's record, so seven good innings don't count for as much as thirty.</div>
    </Tile>
    {sc.sections.map((s) => (
      <Tile key={s.section} span={s.advice.length ? 12 : 6} title={`${fmtsOf(s.section)}${s.series ? ` · after ${s.series}` : ""}`}
        right={s.advice.length ? `${s.advice.length} struggling` : undefined}>
        {s.advice.length ? <AdviceList items={s.advice} keep={keep} /> : <div className="plain">{s.none}</div>}
      </Tile>))}
    {/* round 9 (your pick B7): what the domestic numbers turned out to be worth */}
    {sc.sections.some((s) => s.check) && <div className="part"><span className="tl2">Can the domestic numbers be trusted?</span>
      <span className="note" style={{ margin: 0 }}>past call-ups against what was expected of them</span></div>}
    {sc.sections.filter((s) => s.check && !s.check.none).map((s) => (
      <Tile key={`c${s.section}`} span={12} title={`${fmtsOf(s.section)} · scouting, checked`} right="call-ups, what carries over, how new players start" note={N9.check(s.check!)}><ScoutCheck c={s.check!} /></Tile>))}
    {sc.sections.some((s) => s.check?.none) && <Tile span={12} title="Nothing to check yet">
      {sc.sections.filter((s) => s.check?.none).map((s) => <div className="plain" key={s.section}><b>{fmtsOf(s.section)}</b>: {s.check!.none}</div>)}</Tile>}
  </>;
}


/** The Selection tab (stage 5): every competition the team plays, who was dropped straight after a good score, who was
 * kept through a poor run, and how often the side changes against the other teams. */
function Selection({ s, error, team, keep }: { s?: SelectionPage; error: unknown; team: string; keep: string }) {
  if (error) return <Tile span={12}><Missing why={String(error)} /></Tile>;
  if (!s) return <div className="empty" style={{ gridColumn: "span 12" }}>Going through {poss(team)} team sheets…</div>;
  return <>
    <Tile span={12} title={`Selection review · ${s.team}`}><div className="plain">Every XI {s.team} picked, straight from the scorecards.</div>
      <div className="note">{s.rules}</div>{s.recall_rule && <div className="note">{s.recall_rule}{s.recall_line ? ` ${s.recall_line}` : ""}</div>}</Tile>
    {s.sections.map((x) => (
      <Tile key={x.section} span={12} title={fmtsOf(x.section)} right={`${x.matches} match${x.matches === 1 ? "" : "es"}`}>
        {x.none ? <div className="plain">{x.none}</div> : <>
          {x.changes && <div className="plain" style={{ marginBottom: 8 }}>{x.changes}</div>}
          <div className="two">
            <div><div className="glabel">Dropped after a good score{x.more_dropped ? ` · newest ${x.dropped.length} of ${x.dropped.length + x.more_dropped}` : ""}</div>
              {x.dropped.length ? <table className="c"><tbody>{x.dropped.map((r) => (
                <tr key={r.player + r.id}><td><PName p={r.player} px={20} /></td><td><Link className="why lk" to={`/matches/${r.id}${keep}`}>{r.did} · {dayY(r.date)}</Link>
                  <div className="how">left out <Link className="lk" to={`/matches/${r.next_id}${keep}`}>{dayY(r.left_out)}</Link></div></td></tr>))}</tbody></table>
                : <div className="note">Nobody dropped straight after a good score.</div>}</div>
            <div><div className="glabel">Kept through a poor run{x.more_kept ? ` · newest ${x.kept.length} of ${x.kept.length + x.more_kept}` : ""}</div>
              {x.kept.length ? <table className="c"><tbody>{x.kept.map((r) => (
                <tr key={r.player + r.id + r.did}><td><PName p={r.player} px={20} /></td><td><span className="why">{r.did}</span>
                  <div className="how">still picked <Link className="lk" to={`/matches/${r.next_id}${keep}`}>{dayY(r.kept_for)}</Link></div></td></tr>))}</tbody></table>
                : <div className="note">Nobody kept through a poor run.</div>}</div>
          </div>
          {x.recalls && x.recalls.length > 0 && <div style={{ marginTop: 10 }}><div className="glabel">Brought back · newest first</div>
            <table className="c"><tbody>{x.recalls.map((r) => (
              <tr key={r.player + r.id}><td><PName p={r.player} px={20} /></td><td><Link className="why lk" to={`/matches/${r.id}${keep}`}>back {dayY(r.date)} after missing {r.missed} game{r.missed === 1 ? "" : "s"}</Link>
                <div className="how">{r.did}{r.better === "at least" ? ": at least their usual" : r.better === "below" ? ": below their usual" : ": one above their usual, one below"}</div></td></tr>))}</tbody></table></div>}</>}
      </Tile>))}
  </>;
}
