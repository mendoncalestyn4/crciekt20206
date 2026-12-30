// Seasons · Season review (stage 2): each competition's season in one place: the champions, Team of the Season, the
// leading players, the best matches, the biggest upset, the records broken, your teams' report cards and the most
// valuable players; international cricket gets a calendar-year review, awards style.
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router";
import { get, type PosterT, type ReviewPage, type XiGrid } from "../api";
import { Drop, Explain, Missing, Num, Pick, three, Tile } from "../kit/base";
import { Grades } from "../kit/myteam";
import { MvpBoard, MvpThree } from "../kit/mvplook";
import { Cabinet } from "../kit/teamlook";
import { Grid } from "../kit/teams";
import { Poster } from "../kit/seasonlook";
import { Wrapped } from "../kit/wrapped";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";
import { T } from "../shell/names";
import * as NC from "../notes/seasons";
import { EXCITEMENT, GRADES, gridNote, poss } from "../notes/common";
import { SEASON_PAGES } from "./Competitions";
import { plural } from "../format";

function Xi({ xi, span = 12 }: { xi: XiGrid; span?: number }) {
  return <Tile span={span} title={xi.title}>{"none" in xi ? <Missing why={xi.none} /> : <><Grid t={xi} />{xi.note && <div className="note">{xi.note}</div>}</>}</Tile>;
}

export function Review() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const want = { pick: params.get("pick") ?? "", points: params.get("points") ?? "", wteam: params.get("wteam") ?? "", wcomp: params.get("wcomp") ?? "",
    wview: params.get("wview") ?? "" };
  const qs = Object.entries(want).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
  const q = useQuery({ queryKey: ["review", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<ReviewPage>(`/api/review?${qs}`) });
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const set = (changes: Record<string, string>) => {
    const next: Record<string, string> = { ...want, ...changes };
    if ("pick" in changes) Object.assign(next, { wteam: "", wcomp: "" });
    if (nation) next.nation = nation;
    go(`/seasons/review?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const on = SEASON_PAGES.findIndex((p) => p.to === "/seasons/review");
  const head = <Head title="Seasons" crumb="Season review · the end of the season" chips={SEASON_PAGES.map((p) => p.label)} on={on}
    onChip={(i) => go(`${SEASON_PAGES[i]!.to}${keep}`)} />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Reviewing the season…</div></>;
  const d = q.data, yr = d.year?.year, rv = d.season_review?.review, mv = d.mvp?.mvp, wr = d.wrapped?.wrapped;
  const poster = wr?.poster && "title" in wr.poster ? (wr.poster as PosterT) : null;
  const miss = { ...(d.year?.missing ?? {}), ...(d.season_review?.missing ?? {}), ...(d.mvp?.missing ?? {}), ...(d.wrapped?.missing ?? {}) };
  const mine = career?.my_teams[0] ?? null;
  return (
    <>
      {head}
      <div className="grid">
        <Tile span={12} title="Pick a season">
          <div className="plain">Each competition's season in one place. International cricket gets a calendar-year review, awards style. One season at a time:
            a title, a team of the season and its records belong to one competition. The wrapped slides can count several together.</div>
          {d.choices.length > 0 && <div className="drops"><Pick label="Season" value={d.pick} options={d.choices.map((c) => ({ v: c.key, label: c.label }))}
            set={(v) => set({ pick: v })} /></div>}
        </Tile>
        {d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : <>
          {Object.entries(miss).map(([k, v]) => <Tile key={k} span={12} title={k}><Missing why={v} /></Tile>)}
          {wr && <Tile span={12} title={wr.view === "career" ? "🎁 Your career, wrapped" : "🎁 Your season, wrapped"} note={<p>{poss(wr.team)} {wr.view === "career" ? "career" : "season"} on one poster: the record on the scoreboard, the player of the season in the middle, the top run-scorer and wicket-taker, the highest score, the best bowling, the biggest stand, the longest winning run, the biggest win, the best game (by the excitement rating) and the player of the {wr.view === "career" ? "career" : "season"} (most impact points). Every figure is the team's own in these matches, from the scorecards as printed. “What it covers”: the season picked above, the whole April-to-March season, or the whole career, which adds the titles, the best season and the best series. “Competition”: one of those the team played in it, any ticked together, or Overall (all of them added up).</p>}>
            <div className="drops">
              <Pick label="Team" value={wr.team} options={wr.teams} set={(v) => set({ wteam: v })} />
              <Pick label="What it covers" value={wr.view} options={wr.views} set={(v) => set({ wview: v, wcomp: "" })} />
              {wr.comps.length > 1 && <Drop label="Competition" all={wr.comps} on={wr.ticked} keepOne local set={(v) => set({ wcomp: v.join("|") })} />}
            </div>
            {wr.none ? <Missing why={wr.none} /> : <>{poster && <Poster p={poster} />}
              {wr.note && <div className="note">{wr.note}</div>}
              <details className="more"><summary>The same, slide by slide, to save one at a time</summary><Wrapped slides={wr.slides ?? []} team={wr.team} section={wr.section ?? ""} season={wr.season ?? ""} keep={keep} /></details></>}
          </Tile>}
          {yr && <>
            <Tile span={12} title={yr.title} note={<><p>The international year in numbers: how many matches of each kind were played in the calendar year.</p><p>Here: {yr.counts.map((c) => `${c.label} ${c.value}`).join(" · ")}.</p></>}><div className="kpis">{yr.counts.map((c) => (
              <div key={c.label}><span>{c.label}</span><Num v={c.value} px={44} /></div>))}</div></Tile>
            {yr.cricketer && <Tile span={12} title="🏅 Cricketer of the Year · the most match impact across Tests, ODIs and T20Is"><Grid t={yr.cricketer} /></Tile>}
            {yr.formats.map((f) => <div key={f.format} style={{ display: "contents" }}>
              <Tile span={12} title={`${f.format} Player of the Year · ${f.matches} match${f.matches !== 1 ? "es" : ""}`}>
                {f.player ? <Grid t={f.player} /> : <Missing why="Not enough cricket yet." />}
                {f.most && <div className="plain" style={{ marginTop: 10 }}><T>{f.most}</T></div>}</Tile>
              <Xi xi={f.xi} /></div>)}
            <Tile span={12}><div className="note">{yr.note}</div></Tile>
          </>}
          {rv && <>
            <Tile span={12} title={rv.title} note={<p>{rv.complete ? "The finished season" : "The season so far (it completes itself once the final, or the last game, is in)"}: {plural(rv.matches, "match")}; champions {rv.champion}.</p>}>
              {!rv.complete && <div className="plain">This season isn't finished yet, so this is the review so far. It completes itself once the
                final (or the last game) is in.</div>}
              <div className="kpis"><div><span>Matches</span><Num v={rv.matches} px={44} /></div>
                <div><span>Champions</span><div className="pn" style={{ fontSize: 34, overflowWrap: "anywhere" }}>{rv.champion}</div></div></div>
            </Tile>
            <Tile span={5} title="🏆 Champions" note={<p>Who won the competition and how they won it, the runners-up, and the final itself with its Player of the Match. Not decided yet while the season is going.</p>}>
              {rv.champions.length ? rv.champions.map((c) => <div key={c.team + c.section} className="plain"><b>{c.team}</b> · {c.how}
                {c.runners_up && ` · runners-up ${c.runners_up}`}{c.section && ` · ${c.section}`}</div>) : <div className="plain">Not decided yet.</div>}
              {rv.final && <div className="plain" style={{ marginTop: 10 }}>The final: <Link className="lk" to={`/matches/${rv.final.id}${keep}`}>{rv.final.teams}</Link>
                {" · "}{rv.final.result}{rv.final.pom && <> · Player of the Match <T>{rv.final.pom}</T></>}</div>}
            </Tile>
            <Tile span={7} title="Leading players" note={rv.leaders ? gridNote("The season's top run-scorers and wicket-takers (each with their average), and the breakout batter and bowler: the most improved on their earlier seasons here, in runs added (or runs saved) an innings.", rv.leaders) : undefined}>{rv.leaders ? <Grid t={rv.leaders} /> : <Missing />}</Tile>
            {/* (under the champions, beside the leading players: a hole stood there, 30 December) */}
            <Tile span={5} title="⭐ Best matches" right="out of 10" note={<><p>The season's most exciting games, best first, and its biggest upset (the win the team ratings gave the least chance). {EXCITEMENT}</p>{rv.upset ? <p>Biggest upset: {rv.upset.text}, {rv.upset.why}.</p> : null}</>}>
              {rv.best ? <Grid t={rv.best} keep={keep} /> : <div className="plain">No matches rated yet.</div>}
              {rv.upset && <div className="plain" style={{ marginTop: 12 }}><b>😱 Biggest upset</b>
                <div><Link className="lk" to={`/matches/${rv.upset.id}${keep}`}>{rv.upset.text}</Link>, {rv.upset.why}</div></div>}
            </Tile>
            <Xi xi={rv.xi} />
            <Tile span={12} title="📜 Records broken this season" note={rv.records ? gridNote("Every record of this competition that was set or beaten this season: the new holder and figure, against the record before the season.", rv.records, rv.records.note ? <p>{rv.records.note}</p> : null) : undefined}>
              {rv.records ? <><Grid t={rv.records} />{rv.records.note && <div className="note">{rv.records.note}</div>}</> : <div className="plain">{rv.records_none}</div>}
            </Tile>
            {rv.report_cards.map((r) => <Tile key={r.team} span={12} title={`📋 ${r.team} report card`} note={<><p>{poss(r.team)} season graded against the average team in this competition this season.</p><p>{GRADES}</p><p>Here: {r.card.map((c) => `${c.subject} ${c.grade}`).join(" · ")}.</p></>}>
              <Grades card={r.card} /><div className="note">Grades against the average team this season: A well above, C about average, E well below.</div></Tile>)}
            <Tile span={12}><div className="note">Team of the Season, best matches and upsets use the same rules as the Teams, Matches and Player stories pages.</div></Tile>
          </>}
          {mv && <Tile span={12} title={`🏅 Most valuable players${rv && !rv.complete ? " · so far" : ""}`} note={mv.none ? undefined : NC.mvpBoard(d)}
            right={mv.choose ? <div className="itabs" style={{ margin: 0 }}>{([["impact", "Impact points"], ["ipl", "IPL MVP points"]] as const).map(([v, l]) => (
              <button key={v} className={mv.points === v ? "on" : ""} onClick={() => set({ points: v === "impact" ? "" : v })}>{l}</button>))}</div> : undefined}>
            {mv.none ? <Missing why={mv.none} /> : <>
              {mv.board && <><MvpBoard d={mv.board} mine={mine} /><div className="plain"><T>{mv.board.tell}</T></div><Explain {...three(mv.board)} /></>}
              <div className="note">{mv.note}</div></>}
          </Tile>}
          {mv?.three && <Tile span={12} title="🏅 Best bat, best ball, best at both" right={mv.points === "ipl" ? "IPL MVP points" : "impact points"} note={NC.mvpThree(d)}>
            <MvpThree d={mv.three} /><div className="plain"><T>{mv.three.tell}</T></div><Explain {...three(mv.three)} />
          </Tile>}
          {d.winners?.winners && d.winners.winners.players.length > 0 && <Tile span={12} title={`Match-winners · ${d.winners.winners.team}`}
            right={`${plural(d.winners.winners.wins, "win")} · the player of the match in each`}>
            <Cabinet w={d.winners.winners} />
            {d.winners.winners.lines && <Explain {...d.winners.winners.lines} />}
            {!d.winners.winners.yours && <div className="note">Your team didn't play here, so it's the side with the most wins.</div>}</Tile>}
          {d.winners?.missing.winners && <Tile span={12} title="Match-winners"><Missing why={d.winners.missing.winners} /></Tile>}
        </>}
      </div>
    </>
  );
}
