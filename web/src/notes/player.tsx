// The ⓘ notes on a player's page (stage 6, the owner's answers of 3 December): what each box shows, every column and
// number, with the page's own numbers. Each note is written once for its kind of box and filled from the same answer
// the box draws.
import type { ReactNode } from "react";
import type { Batting, Bowling, PlayerPage, Split, Story } from "../api";
import { poss } from "./common";
import { LUCK } from "./round9";
import { f1, f2, plural } from "../format";

const P = ({ children }: { children: ReactNode }) => <p>{children}</p>;

/** A split chart's own numbers (the server's line under it), when it has one. */
const here = (s: { shows?: string } | null | undefined) => (s?.shows ? <P>Here: {s.shows}</P> : null);

export function cardNote(d: PlayerPage): ReactNode {
  const c = d.card;
  if (!c) return null;
  const bat = c.job !== "bowl", bowl = c.job !== "bat";
  return <P>{poss(d.player)} whole career, every competition together: {plural(c.matches, "match")}{bat && <>, {plural(c.runs, "run")}
    (best score {c.best_score})</>}{bowl && <>, {plural(c.wickets, "wicket")} (best bowling {c.best_bowling})</>} and {plural(c.badges, "badge")}.
    {bat ? " Best score has * when not out." : ""}{bowl ? " Best bowling is wickets/runs in one innings." : ""} Badges are special feats, listed below.
    {bat && bowl ? "" : ` ${bat ? "A batter" : "A bowler"} is said here by their ${bat ? "batting" : "bowling"}; the rest is on the ${bat ? "Bowling" : "Batting"} tab.`}</P>;
}

export function badgesNote(): ReactNode {
  return <P>Special feats in any competition, each with how many times: for example a T20 hundred, a five-wicket haul, a Test
    double hundred or ten wickets in a match. Point at a badge for the match it came in.</P>;
}

export function winnersNote(d: PlayerPage): ReactNode {
  return <P>The matches {poss(d.player)} side won with {d.player} as player of the match, what they did in each, and how many of
    their side's wins (in the games they played) that is. The scorecard names the player of the match.</P>;
}

export function shareNote(d: PlayerPage): ReactNode {
  const r = d.share?.[0];
  return <P>Each competition and season: their runs out of all the runs their side's batters made (extras belong to no one),
    and their wickets out of all the wickets the side took. Mat: their matches of the side's matches that season.
    {r ? <> Latest: {r.season} {r.section}, {r.runs} of {plural(r.team_runs, "run")} and {r.wickets} of {plural(r.team_wickets, "wicket")}.</> : null}</P>;
}

export function attributesNote(section: string): ReactNode {
  return <P>Their attributes in {section} out of 20, each measured against everyone who has played there: 10 is the middle,
    20 the best, worked out from their numbers there (every season of the competition, whatever season is picked above).
    The ones shown are those that fit what they do (batting, bowling or both).</P>;
}

export function scoutNote(section: string): ReactNode {
  return <P>A scout's report in words, from the same numbers as the attributes in {section}: their role, what they're best at
    and their weak spots, and where they bat best.</P>;
}

export function marksNote(d: PlayerPage): ReactNode {
  const m = d.marks?.[0];
  return <>
    <P>Every series or tournament they played, newest first. <b>Mark</b>: out of 10, where that series ranks among every
      player's series in that format in this career (batters against batters, bowlers against bowlers): 5–6 usual, 8 the
      best one in seven, 10 the best one in forty. <b>Rank</b>: their place among their side's players in it.
      <b> In the series</b>: their figures there; <b>Best match</b>: the match they did most in.</P>
    {m ? <P>Latest: {m.label}, {m.mark} out of 10, {m.rank} of {m.of} in their side ({m.line}).</P> : null}
  </>;
}

export function journeyNote(): ReactNode {
  return <P>Every team and competition they've played for, in order: the first and last match of each stint, the season, and
    their matches, runs and wickets in it.</P>;
}

export function lastInningsNote(c: NonNullable<PlayerPage["card"]>): ReactNode {
  return <P>Their latest {c.last10.length} innings in any competition, oldest on the left: each bar is the runs (green: 50 or
    more), the numbers underneath the same scores. Here: {c.last10.join(", ")}.</P>;
}

export function recordNote(kind: "bat" | "bowl"): ReactNode {
  return kind === "bat"
    ? <P>Their batting in every competition, the same columns everywhere. Mat matches, Inns innings, NO not outs, Runs, HS
      highest score (* not out), Avg runs per time out, BF balls faced, SR runs per 100 balls, 100 and 50 hundreds and fifties,
      0 ducks, 4s and 6s, and the boundary figures. Point at any column name for what it means.</P>
    : <P>Their bowling in every competition, the same columns everywhere. Overs (The Hundred's balls turned into overs), Mdns
      maidens (printed on longer-format cards), Dots dot balls (printed on T20 and Hundred cards), Runs, Wkts, BBI best in an
      innings, Avg runs per wicket, Econ runs per over, SR balls per wicket, 4w+ and 5w hauls. Point at any column name.</P>;
}

export function formatsNote(): ReactNode {
  return <P>Each format they've played side by side, each measured against the average player there: a 35 average is great in
    T20 but ordinary in Tests, so the comparison with that format's average player is what's fair. Best format: where
    they're furthest above the average (judged on what they're picked for).</P>;
}

export function countriesNote(): ReactNode {
  return <P>Their record in each country (for a national side) or at each ground (for a franchise or county), every season of
    the competitions ticked on the box; neutral grounds have a row of their own. Tick other formats on the box to count
    them together. {LUCK}</P>;
}

export function bigNote(): ReactNode {
  return <P>Big games against the rest: finals, semi-finals, qualifiers, eliminators and other knockouts, and series deciders
    (level with one to play, or the last game with the series open), against every other game. Shown from 3 big games.</P>;
}

export function bounceNote(): ReactNode {
  return <P>The game after a poor one, against their usual: for batting, the innings after a duck or a score under 10; for
    bowling, the match after one with no wicket for 30 or more runs. Shown from 3 poor games.</P>;
}

export function filteredNote(): ReactNode {
  return <P>Their record with only the series and opponents ticked above, counted together: the same figures as the tables,
    over just those matches.</P>;
}

// ------------------------------------------------------------------ batting
export function batKpiNote(b: Batting, scope: string): ReactNode {
  const k = b.kpis;
  return <P>Their batting in {scope}. Average: {plural(k.runs, "run")} ÷ {plural(k.outs, "time")} out = {f2(k.average)}. Strike rate: {plural(k.runs, "run")}
    ÷ {plural(k.balls, "ball")} × 100 = {f1(k.strike_rate)}. High score has * when not out. 100s / 50s: hundreds and fifties (50–99).</P>;
}

export function formBatNote(b: Batting): ReactNode {
  return <>
    <P>Every innings here as a building in a skyline, oldest on the left: as tall as the runs made. The lit gold towers are scores of 50
      or more (a hundred is brighter, with a ★), pale ones 30 to 49, dark ones under 30. The three tallest are named; the seasons are
      marked underneath. Towers close together mean a good run, a stretch of low roofs a lean one.</P>
    <P>Point at a building for the match, the balls and the average over the last {b.form.window} innings (runs ÷ times out) at that moment;
      click one to open its match. Over every innings shown they average{" "}
      {b.form.overall != null ? <b>{f1(b.form.overall)}</b> : "–"}.</P>
  </>;
}

export function compareNote(b: Batting): ReactNode {
  const c = b.compare;
  if (!c) return null;
  return <P>Where they rank among the {c.pool} batters here with 3 or more innings, measure by measure: 100 is the best, 50 the
    middle of the pack. Each bar is one measure (average, strike rate, boundaries and so on); with several formats ticked,
    each format's own rank is weighted by their innings in it.</P>;
}

export function runsFromNote(b: Batting): ReactNode {
  const r = b.runs_from;
  return <P>Their {plural(b.kpis.runs, "run")} split three ways: from fours ({plural(r.n4, "four")}), from sixes ({plural(r.n6, "six")}) and from running
    (everything else). The ring shows the shares.</P>;
}

export function splitNote(s: Split | null | undefined, what: string, extra?: ReactNode): ReactNode {
  return <>
    <P>{what} Each bar is one group, with how many innings (or spells) it's from when you point at it; the dashed line is
      their figure over everything, so a bar past it is better than usual.</P>
    {here(s)}
    {s?.luck ? <P>{LUCK}</P> : null}
    {extra}
  </>;
}

export function howOutNote(s: Split | null | undefined, wickets = false): ReactNode {
  return <>
    <P>{wickets ? "How they take their wickets" : "How they've been out"}, by kind of dismissal as the scorecard prints it
      (bowled, lbw, caught, stumped, run out…), with each one's share.</P>
    {here(s)}
  </>;
}

export function dangerNote(x: { shows?: string; key?: string; dismissals?: number }): ReactNode {
  return <>
    <P>One box for each part of an innings (the bands fit the format). The big number is the share of their dismissals that came there; the
      two bars and the line under them set it against every batter here. Green is good: out cheaply less often than most, or past
      fifty more often. Orange is a band where they get out more than most, and the red outline is the danger zone, the one under 50 where the gap is widest.</P>
    <P>A gap only counts when it's bigger than chance would give{x.dismissals ? <> for {plural(x.dismissals, "dismissal")}</> : null} (and at least 3 points); the
      rest are "about the same". With fewer than 10 dismissals no danger zone is named. ★ marks the band that matters most in T20 (20–49:
      in, but out before fifty).</P>
    {here(x)}
  </>;
}

export function funnelNote(x: { shows?: string }): ReactNode {
  return <>
    <P>The share of their innings that reach each score (10, 20, 30… up to 50 in T20, up to 150 in one-day cricket and 200 in
      multi-day) against every batter here (grey dots): how often they turn a start into a big score. The key marks for the
      format are picked out (20 and 50 in T20; 30, 50, 80 and 100 in one-day; 50, 80 and 100 in multi-day).</P>
    {here(x)}
  </>;
}

export function seasonTableNote(): ReactNode {
  return <P>Every season of this competition, newest first, with the same columns as the table at the top of the tab (point at
    a column name for what it means).</P>;
}

export function positionsNote(x: { shows?: string; best_position?: number | null }): ReactNode {
  return <>
    <P>Each position they've batted at on its own: innings, runs, not outs, best score, average, strike rate, 50s and 100s, and
      the average batter at that position here. <b>They are (settled)</b>: how much better (+) or worse than that batter they
      are, after a few innings at the usual level for the position are added to theirs, so a couple of lucky innings don't
      decide it. ★ their best position{x.best_position ? <> (no. {x.best_position})</> : null}, from 2 innings there. {LUCK}</P>
    {here(x)}
  </>;
}

export function cameInNote(x: { shows?: string }): ReactNode {
  return <>
    <P>Their batting average by the score when they walked in (worked out from the fall of wickets: the no. 5 walks in when the
      3rd wicket falls); the dashed line is their average overall. {LUCK}</P>
    {here(x)}
  </>;
}

export function rescueNote(press: number): ReactNode {
  return <P>Their best innings after coming in with 3 or more wickets down for {press} or fewer: the score they came in at, what
    they made, balls faced, the opponent and the date.</P>;
}

export function consistencyNote(bar: number): ReactNode {
  return <P>{bar}+ scores: how often they pass {bar}, a decent score in this format. Single figures: how often they're out for
    under 10. Golden ducks: out first ball. 50s → 100s: how often a fifty becomes a hundred.</P>;
}

export function nemesisNote(s: Split | null | undefined): ReactNode {
  return <>
    <P>The bowlers who have got them out most here: the bar is how many times, the line on it how often it would usually have been for a bowler and a batter like these two. {LUCK}</P>
    {here(s)}
  </>;
}

export function streaksNote(bowling = false): ReactNode {
  return <P>Runs of innings in a row ({bowling ? "for example taking a wicket in every innings bowled" : "for example passing 20, or getting out cheaply"}):
    the longest they've had here, and the current run counting back from their latest innings here.</P>;
}

export function chasingNote(): ReactNode {
  return <P>Their batting in the last innings of a match, when their side was chasing: chases won and lost, and their average
    in each. Not out at the end of a winning chase means they were still there when the runs were knocked off.</P>;
}

// ------------------------------------------------------------------ bowling
export function bowlKpiNote(w: Bowling, scope: string): ReactNode {
  const k = w.kpis;
  return <P>Their bowling in {scope}. Average: {plural(k.runs, "run")} ÷ {plural(k.wickets, "wicket")} = {f2(k.average)}. Economy: {plural(k.runs, "run")} ÷
    {" "}{plural(k.balls, "ball")} × 6 = {f2(k.economy)} an over. Strike rate: {plural(k.balls, "ball")} ÷ {plural(k.wickets, "wicket")} = {f1(k.strike_rate)}.
    Best: wickets/runs in one innings. 4+ hauls: innings with four or more wickets.</P>;
}

export function formBowlNote(w: Bowling): ReactNode {
  return <P>Every innings they bowled in, oldest first: each bar is the wickets (green: 4 or more). The solid line is wickets an
    innings over the last {w.form.window}; the faint line over everything shown. Point at a bar for the match.</P>;
}

export function matchPatternNote(): ReactNode {
  return <P>In multi-day matches, their figures in the first time they bowl in a match against the second (when the pitch is
    older), how often they take wickets in both, and their best match figures.</P>;
}

export function withWithoutNote(): ReactNode {
  return <P>Their spells split by whether they took a wicket: how many spells, wickets, economy (runs per over) and maidens per
    10 overs in each, so you can see whether they keep it tight when the wickets don't come.</P>;
}

export function qualityNote(s: Split | null | undefined): ReactNode {
  return <>
    <P>Where the batters they got out bat: the top order (1–3), the middle order (4–7) or the tail (8–11).</P>
    {here(s)}
  </>;
}

export function breakersNote(): ReactNode {
  return <P>Partnerships of 50 or more that ended with their wicket, worked out from the fall of wickets: who ends the big stands,
    not just who takes the tail.</P>;
}

export function bunniesNote(s: Split | null | undefined): ReactNode {
  return <>
    <P>The batters they have got out most here: the bar is how many times, the line on it how often it would usually have been for a bowler and a batter like these two. {LUCK}</P>
    {here(s)}
  </>;
}

// ------------------------------------------------------------------ story
export function impactNote(st: Story, section: string): ReactNode {
  return <>
    <P>One number for each match in {section}, batting and bowling together. Batting: their runs, and in white-ball cricket half
      the runs above (or below) what the competition's usual strike rate would have made off the same balls (in T20 a bonus
      for reaching 50, and a smaller one for 100). Bowling: each wicket worth the competition's runs per wicket, plus in
      white-ball cricket the runs kept below its usual economy. Green bars are matches their side won.</P>
    {here(st.impact)}
  </>;
}

export function rankNote(rk: { shows?: string }): ReactNode {
  return <>
    <P>Where they finished in each season here: their place among everyone for runs and for wickets (1 is the most).</P>
    {here(rk)}
  </>;
}

export function arcNote(): ReactNode {
  return <P>The player against the usual curve of careers in each competition: how players' numbers usually rise and fall over
    their seasons there. Ahead of it, on it, or behind it, and by how much.</P>;
}

export function milestonesNote(unit: string): ReactNode {
  return <P>Each round number they reached here (1,000 runs, 50 wickets and so on), how many {unit} it took, and how fast that was:
    their place among everyone here who got there (1 is the fastest), and the date.</P>;
}

export function storyBadgesNote(): ReactNode {
  return <P>Special feats in this competition, with the match each came in: for example a T20 hundred, a five-for, a Test double
    hundred or ten wickets in a match.</P>;
}

export function firstsNote(): ReactNode {
  return <P>Their firsts in any competition, in order: first match, first fifty, first hundred, first wicket, first five-for and
    so on, with the opponent and the date.</P>;
}

export function firesNote(): ReactNode {
  return <P>Their side's win % in the matches where they fired (a big score, or a haul of wickets) against the matches where they
    didn't, with how many times they fired. Odd ones: quirks of their record here, like out in the nineties, pairs, or a
    long run of not outs.</P>;
}

export function compareSeasonsNote(): ReactNode {
  return <P>Two seasons of this competition side by side, measure by measure: pick the seasons, and each figure shows which
    season was better (higher is better for runs and average, lower for economy and bowling average).</P>;
}

export function patternsNote(): ReactNode {
  return <P>How they do in four situations, each against the rest of their games: after a failure (out for under 10; for a
    bowler, a match with no wicket), the first match of a series or season, their first season in the competition, and the
    first half of a season against the second. {LUCK}</P>;
}

export function inningsNote(): ReactNode {
  return <P>Their figures innings by innings: first innings, second innings and so on, each against their other innings and
    against the usual player here (for bowlers also the same pitches, over the match, the new ball and dot balls in T20).
    Switch between the sections above the table. {LUCK}</P>;
}
