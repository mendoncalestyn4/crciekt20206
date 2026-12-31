// The ⓘ notes on a player's page (stage 6, the owner's answers of 3 December): what each box shows, every column and
// number, with the page's own numbers. Each note is written once for its kind of box and filled from the same answer
// the box draws.
import type { ReactNode } from "react";
import type { AwardsT, Batting, Bowling, PlayerPage, Split, StoryLookT, WalkInT } from "../api";
import { chartNote, POINTS, poss } from "./common";
import { LUCK } from "./round9";
import { f1, f2, ofThem, plural } from "../format";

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
    they're furthest above the average (with the bat on the Batting tab, with the ball on the Bowling tab), a lead counting for less the fewer matches it
    rests on: a few good games in one format don't beat years of nearly as good ones in another.</P>;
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
  return <P>The game after a poor one, against their usual: for batting, the match after one with a duck or a score under 10 in it; for
    bowling, after one with no wicket for 30 or more runs. All of that next match counts (both innings of a Test). With several
    formats ticked, the usual is each format's own, as often as the games after were in it. Shown from 3 such games.</P>;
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
      click one to open its match. {b.form.overall != null ? <>Over every innings shown they average <b>{f1(b.form.overall)}</b>.</> : "They haven't been out in the innings shown."}</P>
  </>;
}

export function compareNote(b: Batting): ReactNode {
  const c = b.compare;
  if (!c) return null;
  return <P>Where they rank among the {plural(c.pool, "batter")} here with 3 or more innings, measure by measure: 100 is the best, 50 the
    middle of the pack. Each bar is one measure (average, strike rate, boundaries and so on); with several formats ticked,
    each format's own rank is weighted by their innings in it.</P>;
}

const PLACES = "the usual batter in the same places in the order here (a number eleven is set against number elevens; with several competitions ticked, each innings against its own competition's usual)";

export function runsFromNote(b: Batting): ReactNode {
  const r = b.runs_from;
  return <P>{b.kpis.runs === 1 ? "Their only run" : `Their ${plural(b.kpis.runs, "run")}`} as a cricket ground: the middle is what they ran, the outfield {r.n4 ? <>the {ofThem(r.n4, "four")}</> : "their fours (none yet)"}, and beyond the rope {r.n6 ? <>the {ofThem(r.n6, "six", "sixes")}</> : "their sixes (none yet)"}, each
    part as big as its share. The bars beside it set each share against {PLACES}.</P>;
}

export function seasonsNote(b: Batting): ReactNode {
  const r = b.seasons.rows[b.seasons.rows.length - 1];
  return <>
    <P>A column for each season, oldest on the left. The bar is the runs (the best season is the deeper one) with a ★ for every {b.seasons.star}; above it is the average: green when it beats what {PLACES} averaged
      that season, the short line, and red when it doesn't. Point at a season for its innings, hundreds and fifties.</P>
    {r ? <P>Latest: {r.season}, {plural(r.runs, "run")} in {plural(r.innings, "innings", "innings")}, {r.average == null ? "never out" : `average ${f1(r.average)}`}{r.usual == null ? "" : `, the usual batter ${f1(r.usual)}`}.</P> : null}
  </>;
}

export function waysOutNote(b: Batting): ReactNode {
  const h = b.how_out;
  return <P>A card for each way of being out: how many of their {h && h.n > 1 ? plural(h.n, "dismissal") : "dismissals"} came that way and what share that is, then how often {PLACES} goes that way. "More" and "less" in colour: luck alone would
    give a gap like that one time in forty or less (and it's at least 3 points). "A bit more" and "a bit less", in grey: there's a gap, but it could well be luck. The rest are "as usual". The strip is every dismissal together.</P>;
}

export function convertNote(b: Batting): ReactNode {
  const q = b.convert?.rows[0];
  return <>
    <P>Four questions, each out of the times it could be asked: do they get in, go on, finish it and go big? The marks follow the format: 20, 50, 100 and 150 in one-day and longer cricket; 10, 30, 50 and 100 in T20s, where the
      fifty is the big score. Under each board, {PLACES}.</P>
    {q?.share != null ? <P>Here: they {q.what} in {q.did} of {plural(q.could, "innings", "innings")}, {Math.round(q.share)} times in 100{q.usual == null ? "" : `, usually ${Math.round(q.usual)}`}.</P> : null}
    <P>The small table under them is every mark: the share of their innings that got to 10, 20, 30 and so on, and every batter's here.</P>
  </>;
}

export function finishNote(b: Batting): ReactNode {
  const f = b.convert?.finish;
  if (!f) return null;
  return <P>Everybody with {f.least} or more scores of {f.start} here, by how often they turned one into {f.end}: the whole bar is their chances, the gold part the ones they finished. The first eight, this player
    and the last two are shown, out of {f.of}. {f.single ? "The pale row is the usual batter of the first seven in the order." : "They're in order of the bold figure: how many more times in 100 they finish than the usual batter of the first seven in the order would, in the same competitions (the small figures say both)."}</P>;
}

export function matchUpsNote(b: Batting): ReactNode {
  return <>
    <P>Four match-ups, each between two halves of the same innings, by batting average (runs ÷ times out): the better half is on the left and takes more of the bar (wins are always on the left). A neutral ground, a draw, a tie or no result is said
      underneath. {b.splits.overall == null ? "They haven't been out yet." : `Over everything they average ${f1(b.splits.overall)}.`}</P>
    <P>{LUCK}</P>
  </>;
}

export function againstNote(b: Batting): ReactNode {
  const a = b.against;
  return <>
    <P>Every side they've batted against, on a shelf by their average against it over their usual one here ({a.own == null ? "never out yet" : f1(a.own)}{a.single ? "" : ", each competition against its own"}): favourites, a quarter better or more; enjoys them, better than usual; as usual, down to 13% worse;
      nightmares, worse than that and under the usual batter in the same places too. A pale card is fewer than {a.few} innings. Point at one for the best score and the fifties.</P>
    {a.luck ? <P>{LUCK}</P> : null}
  </>;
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

export function dangerNote(x: { shows?: string; key?: string; dismissals?: number }): ReactNode {
  return <>
    <P>One box for each part of an innings (the bands fit the format). The big number is the share of their dismissals that came there; the
      two bars and the line under them set it against every batter here. Green is good: out cheaply less often than most, or past
      fifty more often. Orange is a band where they get out more than most, and the red outline is the danger zone, the one under 50 where the gap is widest.</P>
    <P>A gap only counts when it's bigger than chance would give{x.dismissals ? <> for {plural(x.dismissals, "dismissal")}</> : null} (and at least 3 points); the
      rest are "about the same". With fewer than 10 dismissals it's too early to say of any of them. ★ marks the band that matters most in T20 (20–49:
      in, but out before fifty).</P>
    {here(x)}
  </>;
}


export function seasonTableNote(): ReactNode {
  return <P>Every season of this competition, newest first, with the same columns as the table at the top of the tab (point at
    a column name for what it means).</P>;
}

export function positionsNote(x: { shows?: string; best_position?: number | null; few?: number }): ReactNode {
  return <>
    <P>The map: a row for each place in the order they've batted at, a column for each season. The number in a disc is their average there that season, the small one how many innings, and the disc grows with them. Green beats the usual batter in that place that season,
      red doesn't, grey is under {x.few ?? 5} innings. The line follows the place they batted at most.</P>
    <P>The table: each place on its own over every season shown, with the average batter there. <b>They are (settled)</b>: how much better (+) or worse than that batter they are. Better is counted after a few innings at the usual level for the position are added to theirs, so a couple of
      lucky innings don't decide it; worse is as it is. ★ their best position{x.best_position ? <> (no. {x.best_position})</> : null}, from 2 innings there. {LUCK}</P>
    {here(x)}
  </>;
}

export function cameInNote(x: WalkInT): ReactNode {
  const b = x.boards.find((y) => y != null);
  return <>
    <P>Four scoreboards for the four states a side can be in when they walk in. What's good and what's bad is worked out for each competition on its own: every score at the fall of each wicket there is put in order and cut into four equal quarters, from the worst (in trouble) to the
      best (on top); under each board is what that means at the wicket its own score is for. The score comes from the fall of wickets: the no. 5 walks in when the 3rd wicket falls.</P>
    <P>The big figure is what they average from there; "others" is the usual batter in the same place in the order, coming in from the same state. {LUCK}</P>
    {b ? <P>Here: {b.name.toLowerCase()}, {f1(b.average)} from {plural(b.n, "innings", "innings")}{b.usual == null ? "" : `, others ${f1(b.usual)}`}.</P> : null}
  </>;
}

export function rescueNote(): ReactNode {
  return <P>Their best innings after coming in at no. 4 to 8 with the side in trouble (the first scoreboard above: the lowest quarter of all the scores at that wicket in that competition): the score
    they came in at, what they made (click it for the match), balls faced, the opponent and the date.</P>;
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

/** The bowler's picked charts (61E, 61F, 62A, 70A). */
const USUAL_B = "The usual bowler: what a wicket and an over cost everybody in the same competition, and the wickets an innings of those who are in a side to bowl.";
const fig = (v: number, d: number) => (d === 2 ? f2(v) : f1(v));
export const bowlNowNote = (w: Bowling): ReactNode => chartNote(w.now, <>{w.now.rows.map((r) => `${r.name}: ${r.now == null ? "no wicket" : fig(r.now, r.dec)} now${r.own == null ? "" : `, ${fig(r.own, r.dec)} over everything shown`}${r.usual == null ? "" : `, usually ${fig(r.usual, r.dec)}`}`).join(". ")}.
  Green: better than their own, red: worse. In form or out of it: the wickets of the last five innings beside their earlier ones in the same competition, allowing for how much wickets come and go; the best tenth is form, the worst tenth out of it.
  {" "}{USUAL_B} With several formats ticked each innings is measured by its own format.</>);
export const bowlSeriesNote = (w: Bowling): ReactNode => chartNote(w.series, <>Each column is an innings (tap it for the match) and each ball a wicket; 0: none. Under it what a wicket cost in that series: its runs ÷ its wickets, green when that's less than their own usual
  {w.series.own == null ? "" : ` (${f1(w.series.own)} over everything shown)`}, red when more. A league's or a cup's season counts as one.</>);
export const bowlWaysNote = (w: Bowling): ReactNode => w.ways && chartNote(w.ways, <>Every wicket the scorecards give to them alone, by how the batter was out, with its share {w.ways.n === 1 ? "of the only one" : `of the ${w.ways.n}`}; the white mark is the share of everybody's wickets in the same competition that come that way.
  Green or red once it's three points or more away and more than a hair's breadth of luck.</>);
export const bowlCardsNote = (w: Bowling): ReactNode => chartNote(w.cards, <>Each: the runs they gave away that season ÷ their wickets. The usual: what a wicket cost everybody in the same competition that season (over every season where one had under forty wickets). The percentage is between the two as printed.</>);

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
/** 30E, 30F, 30G: what each match was worth, told three ways. */
const worthSaid = (l: StoryLookT) => <P>What a match was worth, batting and bowling together: {POINTS}. {l.several ? <>Several formats: each match as a share of {l.usual_said} in the same format, so a T20 and a Test can stand side by side.</>
  : <>The usual is {l.usual_said} in this competition.</>}</P>;
export function actsNote(l: StoryLookT): ReactNode {
  return <><P>The career cut where it changes: before the first season in {l.acts?.top_said} {l.who} {l.here}, from it to the last of them, and since. A column is a season, with the place that season on top (a crown for number one).</P>{worthSaid(l)}{here(l.acts)}</>;
}
export const awardsNote = (a: AwardsT): ReactNode => <>
  <p>{a.is_}</p>
  <p>Every scorecard here that names them Player of the Match. Gold: won with the bat; blue: with the ball; green: 30 runs or more and two wickets or more. * is not out; the two innings of a match over several
    days stand side by side. Click one for the match.</p>
  <p>Here: {a.tell}</p>
</>;
export function impactRankNote(l: StoryLookT, seasons = true): ReactNode {
  if (!seasons)
    return <><P>A bar for each match, oldest first: what it was worth, green when they won. With three seasons or more there's a column for each season instead.</P>{worthSaid(l)}</>;
  return <><P>A column for each season: the average impact of a match, in colour when it was above the usual one (the dashed line). The disc is the place among all the {l.who} {l.here} that season: gold first, silver 2nd or 3rd, blue in the
    top ten, grey below. Under it, how many of their matches were won.</P>{worthSaid(l)}{here(l.rank)}</>;
}
export function fiveNote(l: StoryLookT): ReactNode {
  return <><P>The matches with the most impact, the biggest first. “Usual matches”: how many times {l.usual_said} in that format it was worth. Click one for the match.</P>{worthSaid(l)}{here(l.five)}</>;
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
