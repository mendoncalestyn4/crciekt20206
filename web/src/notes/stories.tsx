// The ⓘ notes of Player stories (stage 6): how each box is worked out (checked against server/storiespage.py and the
// engine's players.py, playerdeep.py, teamdeep.py, patterns.py and breakers.py), with the page's own numbers.
import type { ReactNode } from "react";
import type { GridT, LeansT, NGrid, StoriesPage, TwoTables } from "../api";
import { chartNote, gridNote, POINTS, poss } from "./common";
import { LUCK, luck } from "./round9";

const extraOf = (t?: { note?: string; luck?: unknown[] } | null, more?: string) =>
  t?.note || more || t?.luck ? <>{t?.note ? <p>{t.note}</p> : null}{more ? <p>{more}</p> : null}{luck(t)}</> : null;

/** A table on Stories: what it is, then its columns, first row and the server's own note. */
export const table = (what: ReactNode, t: NGrid | GridT | null | undefined, own?: Record<string, string>, more?: string): ReactNode =>
  t ? gridNote(what, t, extraOf(t as NGrid, more), own) : undefined;

const IMPACT = `Impact: ${POINTS} (no fielding counts)`;

export const WHAT: Record<string, ReactNode> = {
  formBat: <>Batters who usually bat in the top 7, with 6+ innings: their last 5 scores (oldest first, * not out), their average over those 5 and
    their average here. ▲: those five are in the best tenth of what their own innings give, ▼ in the worst tenth. Hottest first.</>,
  formBowl: <>Bowlers with 6+ innings: their last 5 figures, wickets per innings over those 5 against their own, and their economy over those 5.
    ▲ / ▼: those five are in the best or the worst tenth of what their own innings give. Hottest first.</>,
  miles: <>Players still playing who are close to their next round number in every season of this competition: runs and wickets (within 12%), matches (within 10%) or
    one hundred away. Closest first.</>,
  records: <>Records that could fall soon: the career runs and wickets records (anyone within 15% of the holder) and, while a season is going, the
    season records (within 25%).</>,
  fire: <>Their team's win % in the matches where they made the big score (or took the haul) above, against every other match they played; Lift is
    the difference. A draw counts as not won. Players with 3+ such games.</>,
  heroesBat: <>The highest scores made in a losing side (fewer balls first when level). Click a row for the match.</>,
  heroesBowl: <>The best bowling figures in a losing side (most wickets, then fewest runs). Click a row for the match.</>,
  one: <>The innings that made up the biggest share of the team's total (the batter's runs ÷ the whole total, extras included), from scores big
    enough to count: 25+ in T20, 40+ in one-day, 50+ in multi-day cricket.</>,
  nineties: <>Out between 90 and 99 (a not-out in the nineties doesn't count), most often first, with the scores.</>,
  pairs: <>Out for 0 in both innings of the same match: only possible in two-innings matches.</>,
  notOuts: <>The most not-outs, with how many innings they batted and the share unbeaten.</>,
  after: <>Every batter's innings straight after each of their hundreds here: the scores, their average in those innings and their average
    overall. Do they kick on or come back down?</>,
  batPairs: <>Pairs who batted together in 2+ stands, from innings where the scorecard shows who batted together.</>,
  bowlPairs: <>Two bowlers who both bowled in the same innings (3+ times): their wickets and runs added together in those innings.</>,
  chem: <>Named pairs with 3+ stands: the runs they make a stand against what the average pair makes a stand for the same wickets here, so openers are compared
    with opening stands. Chemistry: how much more (or less) to expect of them than of the average pair, in %. A few stands together are mostly luck, so
    usual stands are added to their own first (30 in multi-day cricket, 120 in white-ball).</>,
  pressure: <>White-ball cricket, batters who usually bat in the top 7 with 3+ named stands: how fast their partners score in innings they bat
    together, against the same partners' strike rate in their other innings. The slowest first, then the fastest.</>,
  series: <>For every bilateral series, the player with the most impact over the whole series, newest first. {IMPACT}.</>,
  upsets: <>Wins by the side the team ratings (Elo) gave the least chance just before the game, least likely first. Their chance comes from the gap
    between the two ratings, as on Rankings.</>,
  fast: <>The quickest players to each milestone here, counted in innings (in matches in multi-day cricket, as Test records are), every season
    counted.</>,
  impactTop: <>The biggest single-match impact: {POINTS}. No fielding counts.</>,
  badges: <>Every badge earned here, newest first. Click a row for the match.</>,
  titles: <>What your teams have won in the competitions and seasons picked: 🏆 a title, 🧹 a clean sweep (every match of a series of three or more won, a super over
    counted), 🛡️ a league season without a defeat (5 games or more).</>,
  common: <>How many times each badge has been earned here, the most common first.</>,
  clutchBat: <>Batters who usually bat in the top 7: their average in big games against every other game; Lift is how much higher, in %. 3+ innings
    each way.</>,
  clutchBowl: <>Bowlers' wickets per innings in big games against every other game, with their average (multi-day) or economy (white-ball) in big
    games; Lift is how much higher, in %. 3+ innings each way.</>,
  breakers: <>Bowlers ranked by the stands of 50 and more they ended (the wicket that broke the stand was theirs), with the biggest such stand,
    the average size and the matches they've bowled in here.</>,
  biggest: <>The biggest stands ended by a bowler, and who broke them.</>,
  bvbOne: <>Every opponent met, most dismissals first: innings in which the two met, how often the bowler got the batter out, how often it would usually have been
    (Usual: from how often each of the two gets out, or gets others out), and the batter's runs in those innings.</>,
  meetings: <>Every innings in which the two met, with the batter's score, how they were out and the bowler's figures in that innings.</>,
};

/** The four patterns (bouncing back, series starters, settling in, early and late). */
export const pattern = (d: TwoTables, side: "bat" | "bowl", t?: NGrid): ReactNode => table(<>{side === "bat"
  ? "Each batter's average in this situation against the other innings, with how many innings in it."
  : "Each bowler's bowling average (runs a wicket) in this situation against the other matches, with how many matches in it."} {d.note}</>, t);

export const leans = (l: LeansT): ReactNode => chartNote(l, <>Each batter's runs out of their side's total, in the innings they batted in. An even share between eleven is 9%. A side's one is its highest share with a few innings at an
  even share mixed in, so eight good innings don't pass a hundred. Under the name: what the side makes on average when that player {l.fires}, and when they're {l.fails}{l.several
    ? ", against the side's usual total in the same format (100% is the usual), so a T20 total never stands beside a Test's; a good one and a cheap one go by each format's own bar (50 and 25; in T20s 30 and 15)"
    : ""}. With no season picked it's the last two seasons and the one being played, and only players still playing. The numbers under them say how often it has happened: three or four times isn't much to go by.</>);

export const leansSide = (s: NonNullable<LeansT["side"]>): ReactNode => chartNote(s, <>The same share for {poss(s.team)} batters, format by format: the three highest. The bar is how many of every 100 runs they make when they bat, the black mark an even share between eleven. The
  small line is what {s.team} make when they get a good one, and when they're out cheaply (50 and 25; in T20s 30 and 15).</>);

export const perMatch = (d: StoriesPage): ReactNode => chartNote(d.per,
  <>Each regular's impact averaged over their matches ({d.per?.least} or more: at least as many as half the players here, and never under 3). The bars of the next seven: gold is what they did with the bat, blue
    with the ball; hatched is bowling that cost more than it gave, taken off. With bat and ball: at least a third from each.
    {d.per?.several ? " Several formats together: each match beside the usual player of its own competition, so 2.0 is twice as much." : ` The usual player is worth ${d.per?.usual} a match here.`}</>, <p>{WHAT.impactTop}</p>);

export const breakersTile = (d: StoriesPage): ReactNode => table(<>{WHAT.breakers} {d.breakers_note}</>, d.breakers,
  { "Stands broken": "stands of 50+ they ended", Biggest: "the biggest of those stands", "Avg stand": "the average size of the stands they ended" },
  d.best ? `${d.best_label ?? "Top"}: ${d.best}.` : undefined);

export const bvbBoth = (d: StoriesPage): ReactNode => <>
  <p>{d.batter} against {d.bowler}: every innings in which {d.bowler} bowled at {poss(d.batter)} side while {d.batter} batted. The scorecards don't say
    which bowler each run came off, so the runs are the batter's whole innings; the average is those runs in the innings they got out ÷ the times
    out. Usual for these two: how often a bowler and a batter like them would usually have gone that way. Verdict: bowler on top with a dismissal in 40%+ of the meetings, batter
    on top with none in 3+.</p>
  <p>{LUCK}</p>
  {d.kpis ? <p>Here: {d.kpis.map((k) => `${k.k} ${k.v}`).join(" · ")}. {d.verdict}</p> : null}
</>;
