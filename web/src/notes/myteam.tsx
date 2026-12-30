// The ⓘ notes on My team (stage 6, the owner's answers of 3 December): behind a small ⓘ beside each box's title, a full
// explanation of what the box shows, every column and number, with this page's own numbers. Each note is written once
// for its kind of box and filled from the same answer the box draws (never a number the box doesn't show).
import type { ReactNode } from "react";
import type { AmongT, HonoursT, LeagueDays, MyTeam, Result } from "../api";
import { chartNote, poss } from "./common";
import { seriesPlaces } from "../kit/teamcharts";
import { LUCK } from "./round9";
import { f1, rnd, plural, wonPct } from "../format";

const P = ({ children }: { children: ReactNode }) => <p>{children}</p>;

export function seasonNote(d: MyTeam, rs: Result[], label: string): ReactNode {
  const won = rs.filter((r) => r.outcome === "W").length, lost = rs.filter((r) => r.outcome === "L").length;
  const drawn = rs.filter((r) => r.outcome === "D").length, other = rs.length - won - lost, share = wonPct(won, lost, drawn);
  return <>
    <P>{poss(d.team)} {label || "season"} in every format together, April to March: <b>{plural(rs.length, "match")}</b>,
      {" "}<b>{won}</b> won and <b>{lost}</b> lost{other ? <>, and {other} drawn, tied or with no result</> : null}.</P>
    <P>The big number is won–lost{drawn ? ", with the draws between them" : ""}. "Won" % is wins out of the games won, lost or drawn: {won} ÷ {won + lost + drawn}
      {share != null ? <> = <b>{rnd(share)}%</b></> : " (none yet)"}; ties and games with no result
      are left out.</P>
    <P>A board for each competition: won, drawn and lost, the share won as a bar, and a mark on it where last season (April to March too) ended. "Left" is what your schedule (Fixtures) still has before the end of March; a
      competition not begun yet has its board already when there are matches of it to come.</P>
  </>;
}

export function ratingNote(d: MyTeam): ReactNode {
  const t = d.banner?.tiles?.[0];
  return <>
    <P>One box for each competition {d.team} play this season (the most games first). The big number is the record in it
      this season (won–lost), counting the same April-to-March season as the Season box, so the boxes add up to it.</P>
    <P><b>Elo</b> is the team rating: every team starts at 1500; after each match the winner takes points from the loser,
      more for beating a stronger side and for a big win (20 points at stake in a normal match, 32 in a knockout; up to twice that for a win by
      an innings, about half for a scrape; and up to double in a side's first 20 matches, when nothing much is known of it), and a draw or tie moves both towards each other, so the average stays 1500. ▲▼ is how much it moved over the last 5 games; the rank is
      among every team rated in that competition{t ? <> (here {t.section}: Elo {t.elo == null ? "–" : rnd(t.elo)}
      {t.rank ? <>, {t.rank} of {t.teams}</> : null})</> : null}. The line under the box says where you are in the table.</P>
  </>;
}

export function latestNote(d: MyTeam): ReactNode {
  const l = d.latest;
  if (!l) return null;
  return <>
    <P>{poss(d.team)} most recent match ({l.result.event}, v {l.result.opp}): both scores, the result, and the player of the
      match as the scorecard names them, with what they did. The headline and report are written from the scorecard
      alone: the margin, how many balls or overs were left in a chase, and the player of the match's runs and wickets
      (a Test's two innings are kept apart, never added up).</P>
  </>;
}

export function afterNote(d: MyTeam): ReactNode {
  const a = d.after;
  if (!a) return null;
  return <>
    <P>What {poss(d.team)} latest game (v {a.opponent}) changed. <b>Rating</b>: the team rating (Elo) before → after that
      match. <b>Table</b>: the league position after it, up or down from before (only in a league). <b>Series</b>: the
      series score after it. <b>First-innings lead</b>: in a multi-day match, the runs ahead (or behind) after both first
      innings.</P>
    <P>Underneath: records broken (🏆) and round numbers reached (🎯) in that match, then your players who stood out against
      their season so far: ▲ a score well above their season average (at least 1.5 times it, and a decent score for the
      format) or a haul of wickets; ▼ a top-seven batter out cheaply after scoring well in their last 3 innings.</P>
  </>;
}

export function nextUpNote(d: MyTeam): ReactNode {
  const n = d.next_up;
  if (!n) return <P>Your next match and the series under way, from the schedule you add on Fixtures. Nothing is shown until
    there's a schedule for {d.team}.</P>;
  return <>
    <P>From your schedule on Fixtures: {n.played} of {n.total} scheduled games played. The next game, where and when, and{" "}
      {poss(d.team)} chances: win / draw (multi-day only) / lose. They start from the two sides' team ratings (Elo) in that
      format; recent form, head to head and home ground count only as far as they've added something to the ratings in your
      career's own results; then come the two elevens.</P>
    <P>"Score to aim for" (when shown): batting first against them, the total that gave an even game in their past
      matches, and the total that won 70% of the time. Under way: each series' score and the chance of winning it, the
      rest played out many times from the same chances.</P>
  </>;
}

export function marksNote(d: MyTeam): ReactNode {
  const r = d.report;
  if (!r) return null;
  const top = r.players[0];
  return <>
    <P>Every {d.team} player in their latest finished series or tournament ({r.label}), best first. <b>Mark</b>: out of 10, how
      that series ranks among every player's series in {r.among} in this career (batters against batters, bowlers against
      bowlers). <b>In the series</b>: their runs and average, and wickets and bowling average, in it. <b>Best match</b>: the
      match they did most in.</P>
    {top ? <P>For example {top.player}: {top.line} in {plural(top.games, "match")}, best {top.best}, gets {String(top.mark).startsWith("8") ? "an" : "a"} {top.mark}
      {top.mark >= 8 ? <> (8 or more is about the best one in seven series)</> : top.mark >= 5 ? <> (5–6 is a usual series)</> : null}.</P> : null}
    <P>How a match counts: its runs as a share of the side's runs and of the average side's; wickets as a share of the wickets
      the side took; speed and economy too in white-ball cricket; no fielding. A few matches at the usual level are added
      to every series first, so one great game in a short series can't top a great whole series.</P>
  </>;
}

export function adviceNote(d: MyTeam): ReactNode {
  return <>
    <P>Your players having a poor run: two series running with 4 or less out of 10 in both, or three averaging 4 or less
      (one bad series alone doesn't count). For each, the best players who could take their place.</P>
    <P>Candidates come from {poss(d.team)} own competitions of the same kind, their numbers converted to this level (never easier
      than 25% in first-class cricket, 15% in white-ball), and must beat your player by 10% to be suggested. "Settled": a
      few dismissals (or wickets) at the usual level are added to everyone's record, so seven good innings don't count
      for as much as thirty.</P>
  </>;
}

export function earlierNote(): ReactNode {
  return <P>The series before the latest one, newest first, with each series' top three by mark out of 10 (the same marks
    as the box above).</P>;
}

export function formNote(fs: NonNullable<MyTeam["forms"]>): ReactNode {
  const f = fs.find((x) => x.form.trend?.now != null), n = f?.form.n ?? 5, tr = f?.form.trend;
  return <>
    <P>Each format is a battery with {n} cells, one for each of its last {n} matches this season. A win fills a cell, a draw (or a
      tie) half fills it, and a defeat leaves it empty with a dashed edge; a game with no result stays blank. The wins are pushed to the left, so
      you see the charge at a glance; "Latest" marks the newest match. Click a cell to open its match.</P>
    <P>The big number is the share of those {n} won, counting only wins and defeats (draws and no results leave it as it is).
      "Charging": more than the {n} matches before them; "draining": less; "holding": the same.
      {f && tr ? <> {f.section} now: <b>{tr.now}%</b>{tr.prev != null ? <>, against {tr.prev}% in the {n} before</> : null}.</> : null} "Best this
      season" is the highest it has been after any match, from the {n}th on.</P>
    <P>Before {n} matches there's no share yet: the cells still to come say so.</P>
  </>;
}

export function streaksNote(label: string): ReactNode {
  return <P>Every match of the {label || "season"} in the order played, all formats together: a green square won, red lost,
    grey drawn, tied or no result. The longest winning and losing runs are marked, and the run you're on now is at the end. A draw or a tie ends a run; a match
    without a result is skipped.</P>;
}

export function scoresNote(rs: Result[]): ReactNode {
  const n = Math.min(6, rs.length);
  return <>
    <P>{n > 1 ? `The last ${n} matches, newest first, each` : "The latest match"} as the ground's big scoreboard: the format and which match of the series, the date, both sides'
      scores (a Test's two innings together) and the result. The winner's line is lit up; a draw lights neither. "Rain" marks a
      game shortened by rain. Click a board to open its match.</P>
    <P>Won and lost are this season's, every format together. With one competition only, the averages are runs per innings:
      what you make and what you concede (games shortened by rain left out).</P>
  </>;
}

export function venuesNote(d: MyTeam): ReactNode {
  const v = d.venues;
  if (!v) return null;
  const s = (r: { won: number; lost: number; played: number }) => `${r.won} won, ${r.lost} lost of ${r.played}`;
  return <>
    <P>Home on the left ({s(v.home)}), away on the right ({s(v.away)}), a row for each competition. Every block is a match of this season, with the other side's badge: green won, red lost, grey drawn, tied or no
      result. The wins stand nearest the middle, so the further the green reaches the better the side is there. Click one for the match.</P>
    <P>The percentage is of the matches won, lost or drawn. On neutral grounds: {s(v.neutral)}.</P>
  </>;
}

export function hostsNote(d: MyTeam): ReactNode {
  return <P>Each host, with every result of this season there in order: green won, red lost, grey drawn, tied or no result; the longer the bar, the more matches. The scorecards don't name the ground, so it goes
    by the home side{d.venues?.nation ? "'s country" : ""}.</P>;
}

export function seriesListNote(): ReactNode {
  return <P>Each series and tournament this season, newest first: the opponent (or the competition), when it started, and the
    score. A series is won by winning more matches than the other side; in a tournament the score is your won–lost.</P>;
}

export function tugNote(d: MyTeam): ReactNode {
  const t = d.tug;
  if (!t) return null;
  return <>
    <P>Your latest series, against {t.opp}, as TV shows it when a series ends: the score in the middle, the {t.story.complete ? "winners ringed in gold" : "side ahead lit up"},
      and who was at home. Under it, every match: both totals (the winner's line lit), the margin, the series score after it, and ★ the player of
      the match with what they did. Click a result to open its match.{seriesPlaces(t).left ? " Matches still to come wait for their score." : null}{seriesPlaces(t).missing ? " A match whose scorecard isn't in the folder keeps its place, so the score may be short of it." : null}</P>
    <P>Along the bottom, the most runs and the most wickets in the series (both sides), and the player of the series: the most impact
      over it (runs, plus each wicket worth what a wicket usually costs here), the same pick as on the Competitions and Stories pages.</P>
  </>;
}

export function winnersNote(d: MyTeam): ReactNode {
  const w = d.winners;
  if (!w) return null;
  return <P>Who won {poss(d.team)} matches this season: each player named player of the match in a win ({plural(w.wins, "win")}
    {w.others ? <>, {w.others} of them by someone not listed</> : null}), each cup one of those matches, with who it was against and what they did. Click one for the match. Every one of them is listed under the cabinet.</P>;
}

export function rankNote(d: MyTeam): ReactNode {
  return <P>A ladder for each competition's team ratings (Elo) right now: the best side on the top step, the steps as far apart as the ratings are, {d.team} in gold. Above it, how many points to the next side up
    and the next one down. The ratings never mix formats, so each has its own ladder. Elo is explained in the competition boxes at the top.</P>;
}

export function soFarNote(section: string, season: string): ReactNode {
  return <>
    <P>{section} {season} so far: the last 5 results (newest on the right), the record, and grades against the average team in
      this competition this season.</P>
    <P>Grades. <b>Results</b>: A 70% or more of games with a result won, B 55%, C 45%, D 30%, E less. <b>Batting</b>: runs per
      wicket against the average team's here; <b>Bowling</b>: runs per wicket conceded, likewise (lower is better). For both:
      A 15% or more better, B 5% better, C within 5%, D 5% worse, E 15% or more worse. <b>Form</b>: A 4 or 5 of the last 5
      won, B 3, C 2, D 1, E none.</P>
  </>;
}

export function starsNote(): ReactNode {
  return <P>Your top three run-scorers (runs and average: runs per time out) and wicket-takers (wickets and economy: runs
    per over) in this competition this season. ▲ hot: their last five innings this season are in the best tenth of what their own earlier innings here give; ▼
    cold: in the worst tenth. "Worth a look": a top-seven batter out 3 times or more in a row for under 10, or a player left
    out of your last 3 XIs whose runs or wickets per game would stand out.</P>;
}

export function honoursNote(h: HonoursT | null | undefined): ReactNode {
  if (!h) return null;
  return <><P>{h.is_}</P><P>Under each name the average{h.white ? ", the strike rate or economy" : ""} and how many {h.star[1]} or {h.haul[1]}. In gold {h.gold_bat} or {h.gold_bowl}; in blue {h.blue_bat} or three wickets.</P>
    {h.best ? <P>{h.best_label ?? "Top"}: {h.best}.</P> : null}</>;
}

export function howWinNote(word: string): ReactNode {
  return <P>Games won batting first, and {word}, in this competition this season: wins out of the games decided either way
    (draws, ties and no results left out). The two percentages show which way round suits you better.</P>;
}

export const stood = (t: LeagueDays): ReactNode => chartNote(t, <>The number in a square is the side's place in the table after that match day, by {t.counts}s and then net run rate, as the league table has it; an empty one: they hadn't played yet. Point at a square
  for the date and the {t.counts}s. {t.places ? `Green: among the ${t.places} who go through. ` : ""}The table match day by match day, with a play button, is on Teams&nbsp;→ Season.</>);

export const among = (a: AmongT): ReactNode => chartNote(a, <>The bar and the figure are the rating of Leaders&nbsp;→ Rankings, on marks out of 10, and the place is the one there; a bowler is only among the bowlers and a batter only among the batters, so a place can be missing in between. Gold: your own players. A dashed row isn't ranked yet: they've played most of the innings needed, and stand where
  their rating so far would put them. With several formats together each player's rating is their rating in each, weighed by their innings, and only ranked players are shown.</>);

export function squadNote(): ReactNode {
  return <P>Everyone who has played for you in this competition this season. Mat: matches; Runs; Avg: runs per time out;
    SR: runs per 100 balls; Wkts: wickets; Econ: runs per over; their last 5 scores, oldest first; Form: ▲ hot, those
    scores are in the best tenth of what their own earlier innings here give, ▼ cold, in the worst tenth (a bowler by wickets). Greyed out: not in the last 3 games.</P>;
}

export function depthNote(section: string): ReactNode {
  return <>
    <P>Your squad in {section}, role by role. <b>Starters</b>: who played in the latest series here. <b>Backups</b>: your other
      players here in the last two seasons. The number is their rating out of 20 here (the average
      of their attributes: – means not enough cricket here yet); the small marks are their last three series, newest
      first.</P>
    <P><b>Waiting to come in</b>: the best eligible players elsewhere, their numbers converted to this level, and how much
      better than your weakest in the role they'd be (green: 10% or more).</P>
  </>;
}

export function headlinesNote(team: string): ReactNode {
  return <P>The big moments in {poss(team)} latest 8 matches: hundreds, five-wicket hauls (four in a T20), collapses, titles and
    new records, newest first.</P>;
}

export function milestonesNote(): ReactNode {
  return <P>Your players near a round number in this competition (runs, wickets, matches, hundreds): within 12% of the next
    step for runs and wickets (250, 500, 750, 1,000 runs…; 25, 50, 75, 100 wickets…), 10% for matches, one away for
    hundreds. And anyone close to a competition record: the all-time career runs or wickets (within 15%), or this
    season's (within 25%, while the season's on). With matches in Fixtures, the match of your schedule it should come in is said too, by
    what to expect of them in each: their rate this season with their own usual mixed in, and how often they're picked.</P>;
}

export function reachNote(): ReactNode {
  return <P>Records in this competition one good match away for your current players: within 100 runs in multi-day cricket,
    75 in one-day and 50 in T20; 5 wickets (3 in T20); or one hundred or five-wicket haul. The holder and their figure,
    and where your player is now.</P>;
}

export function rivalsNote(d: MyTeam): ReactNode {
  return <P>{poss(d.team)} most-played opponents in this competition: games, record (won–lost, or won–drawn–lost when there are
    draws, with ties and no results added) and win % (wins out of decided games). ⭐ favourite: the best record among those met twice or more; 👻 bogey side: the worst. Pick the next
    opponent to open their preview. {LUCK} (Here: against what the two sides' ratings said before each match.)</P>;
}

export function trophiesNote(d: MyTeam): ReactNode {
  return <P>Every title {d.team} have won in this career: the final won, or top of the table when the league has no final
    (a season still being played isn't counted until it's over), with the runners-up. Underneath: {poss(d.team)} records in
    this competition.</P>;
}

export function historyNote(d: MyTeam): ReactNode {
  const h = d.history ?? [];
  return <P>Every season of every competition {d.team} have played, newest first ({plural(h.length, "season")} here): the
    record (won–lost, or won–drawn–lost when there were draws), win % (wins out of decided games) and where they finished: 🏆 for
    a title, the knockout stage they went out in, or their place in the table.</P>;
}

export function notesNote(): ReactNode {
  return <P>The notes you wrote on matches (under the summary on Matches), newest first, up to 10.</P>;
}

export function careerNote(d: MyTeam): ReactNode {
  const c = d.career;
  if (!c) return null;
  return <P>The whole career, every team and competition: {plural(c.matches, "match")} in {plural(c.sections, "competition")}{" "}
    over {plural(c.seasons, "season")}, {plural(c.players, "player")}, {plural(c.runs, "run")} and
    {" "}{plural(c.wickets, "wicket")}.</P>;
}

export function careerHeadlinesNote(): ReactNode {
  return <P>The big moments in the 10 latest matches anywhere in the career: hundreds, five-wicket hauls (four in a T20),
    collapses, titles and new records. International matches are grouped by format; every other competition is its own.</P>;
}

export function onThisDayNote(): ReactNode {
  return <P>Your matches on today's date (by the game's calendar) in earlier years, with the hundreds and five-wicket hauls
    (four in a T20) in them. A match over several days is under the day it began. Only shown on a day when something
    happened.</P>;
}

export const _f1 = f1;   // (kept for notes that show one decimal)
