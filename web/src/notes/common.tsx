// Notes shared by every page (stage 6): the note for a table the server makes, from its own columns and rows: what the
// box shows, what each column means, and the first row read out in words, so every table's note carries the page's
// own numbers.
import type { ReactNode } from "react";
import type { GridT } from "../api";
import { STAT_WORDS } from "../format";

/** Headings whose meaning isn't plain from the word itself (the rest: Team, Player, Date... say what they are). */
export const COLUMN_WORDS: Record<string, string> = {
  "Bdry balls %": "the share of balls faced that went for 4 or 6", "Balls/bdry": "balls faced per boundary",
  "Balls/out": "balls faced per dismissal", "Bdry runs %": "the share of runs scored in 4s and 6s",
  "Runs added": "runs more than the usual batter in the same place in the order makes, every innings added up: from as many balls, with every time out fewer than usual worth 8 runs in a T20 and 14 in a one-day game (in multi-day cricket, for as many times out)",
  "Runs saved": "runs fewer than the usual bowler gives away, every innings added up: from as many balls, with every wicket more than usual worth 8 runs in a T20 and 14 in a one-day game (in multi-day cricket, for as many wickets)",
  "Rank %": "where they rank, as a percentage: 100 is the best", "Impact": "match impact, by one rule in every format: a run 1, a fifty 10 more and a hundred another 10; a wicket 16, four or more in an innings 20 more; and the pace of it in white-ball cricket",
  "50+": "scores of 50 or more", "100+": "scores of 100 or more",
  "W–L": "won–lost", "Won–drawn–lost": "won–drawn–lost", "Pts/game": "points per game", "RR for": "runs scored per over",
  "RR against": "runs conceded per over", "v average": "against the average here (+ better)", "Runs v average": "runs against the average here",
  "Wkts/inns": "wickets per innings", "Avg before": "their average here before those five", "Wkts/inns before": "wickets per innings here before those five", "Avg v them": "average against them", "Avg overall": "average against everyone",
  "SR v them": "strike rate against them", "SR overall": "strike rate against everyone", "Econ v them": "economy against them",
  "Econ overall": "economy against everyone", "Inns v them": "innings against them", "Innings v them": "innings against them",
  "Dot %": "dot balls as a share of balls bowled (printed on T20 and Hundred cards)", "PCT %": "percentage of points won (the World Test Championship's measure)",
  "Lift": "how much higher the win % is when they play", "Win % then": "win % in the matches with them", "Win % otherwise": "win % in the matches without them",
  "Partners' SR with them": "their partners' strike rate batting with them", "Partners' SR otherwise": "the same partners' strike rate with anyone else",
  "Upsets": "wins by the side the ratings said would lose", "When 65%+ sure": "how often the favourite won when the ratings gave them 65% or more",
  "Home even": "the score batting first at home that gave an even game", "Home 70%": "the score batting first at home that won 70% of the time",
  "Away even": "the even-game score away", "Away 70%": "the 70% score away", "Neutral even": "the even-game score on a neutral ground",
  "Neutral 70%": "the 70% score on a neutral ground", "Elo going in": "the team rating just before the match",
  "Thrashing": "won or lost by a big margin for the format", "Comfortable": "a clear but not huge margin", "Scrape": "a close finish",
  "Avg stand": "the average partnership", "Runs a stand": "all their runs together over all their stands, unbroken ones too", "Usual there": "what the average pair makes a stand for the same wickets", "Unbroken": "partnerships still going at the end", "Stands broken (50+)": "partnerships of 50 or more they ended",
  "Chased (won/played)": "chases won of chases played", "Defended (won/played)": "totals defended of times defending",
  "Rating at the end": "the team rating at the end of the season", "Near the top": "seasons near the top of the team ratings",
};

/** What a heading means: the box's own words first (a heading can mean different things on different pages), then the
 *  shared ones; a meaning that only repeats the heading ("Runs: runs") says nothing and is left out. */
const meaningIn = (own?: Record<string, string>) => (c: string) => {
  const m = own?.[c] ?? COLUMN_WORDS[c] ?? STAT_WORDS[c];
  return m && m.toLowerCase() !== c.toLowerCase() ? m : undefined;
};

/** "India's", "West Indies'", "B Goodis'" (as the server writes it). */
export const poss = (t: string | undefined) => (t ? (t.endsWith("s") ? `${t}'` : `${t}'s`) : "");

const cellText = (v: string | number | null | undefined) => (v == null || v === "" ? "–" : typeof v === "number" ? v.toLocaleString("en-GB") : String(v));

/** A table's note: `what` it shows, the columns whose meaning isn't plain (`own`: this box's meaning of a heading), and
 *  its first row in words. */
export function gridNote(what: ReactNode, g: GridT | null | undefined, extra?: ReactNode, own?: Record<string, string>): ReactNode {
  const meaning = meaningIn(own);
  const cols = (g?.cols ?? []).filter((c) => c && meaning(c));
  const row = g?.rows?.[0];
  return <>
    {what ? <p>{what}</p> : null}
    {cols.length ? <p>{cols.map((c, i) => <span key={c}>{i ? "; " : ""}<b>{c}</b>: {meaning(c)}</span>)}.</p> : null}
    {g && row ? <p>First row: {g.cols.map((c, i) => [c, cellText(row[i])]).filter((x) => x[1]).map((x) => x.filter(Boolean).join(": ")).join(" · ")}.</p> : null}
    {extra}
  </>;
}

/** A chart's note from its own lines (what it is, and the page's own figure), with how to read it. */
export function chartNote(x: { is_?: string; shows?: ReactNode; best?: string; best_label?: string } | null | undefined,
  read: ReactNode, extra?: ReactNode): ReactNode {
  if (!x) return null;
  const own = x.best ? `${x.best_label ?? "Top"}: ${x.best}` : typeof x.shows === "string" ? x.shows : "";
  return <>
    {x.is_ ? <p>{x.is_}</p> : null}
    <p>{read}</p>
    {own ? <p>Here: {own}</p> : null}
    {extra}
  </>;
}

/** What a match is worth in points, one rule for every page (ccstats/points.py). */
export const POINTS = "a run is 1, a fifty 10 more and a hundred another 10; a wicket is 16, four or more in an innings 20 more; in white-ball cricket half the runs above the usual pace and the runs saved against the usual economy count too, over several days a quarter of the runs saved";

/** How a game's excitement rating out of 10 is made (ccstats/excitement.py): the Records, Matches and Season pages. */
export const EXCITEMENT = <>The excitement rating, out of 10, comes from the whole match, and each match is ranked within its competition. Every match starts at 1.
  Its drama can add 9 more, from three things, and any one of them can carry a match most of the way: the finish (how tight it was at the end: a tie, a win by
  a run or two, the last pair in, the last ball, a draw with the last pair holding on), twists and turns (how far the win chance moved in all, wicket by
  wicket, and how often there was a new favourite) and a comeback (how small the winners' chance once was, or a win after following on). On top come the
  stakes, up to 1 (a final or series decider 1; a semi-final, qualifier or eliminator 0.7; a league or group game near the end between two sides in the race
  to go through, or for the title, 0.7, from the points table before it; levelling a series or another knockout 0.5), big moments, up to ½ (a hundred, a big
  haul, both sides scoring big, a big chase), and a shock result, up to ½ (the winners' chance before the game from the team ratings, weighed for the
  competition: under 35% a shock, 15% or less the full ½). What goes past 9 counts a little less and nothing is over 10. A usual match gets 4 or 5. A game
  shortened by rain is judged on its margin only.</>;

/** How a report card's grades are given (ccstats/myteam.report_card): My team and Season review. */
export const GRADES = <><b>Results</b>: A 70% or more of games with a result won, B 55%, C 45%, D 30%, E less. <b>Batting</b>: runs per
  wicket against the average team's here; <b>Bowling</b>: runs per wicket conceded, likewise (lower is better). For both: A 15% or more
  better, B 5% better, C within 5%, D 5% worse, E 15% or more worse. <b>Form</b>: A 4 or 5 of the last 5
  won, B 3, C 2, D 1, E none (with fewer than five played, by the same share of them).</>;
