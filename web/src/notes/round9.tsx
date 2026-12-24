// The ⓘ notes of round 9, the owner's 19 picks of 23 December (design/ROUND9_CHECKLIST.md): how each new box is worked out
// (checked against the engines named in each), with the page's own numbers.
import type { ReactNode } from "react";
import type { Blame, BowlPlan, ChaseTime, DoorT, GreatRaceT, HandbookT, MatchBlame, PairsT, ScoutCheckT, SinceCupT, SlumpsT, StretchesT, TroubleT, WhereMapT, XRayT } from "../api";
import { chartNote, gridNote, poss } from "./common";
import { plural } from "../format";

/** What the "Real or luck?" mark means, wherever it stands (ccstats/realluck.py). */
export const LUCK = <><b>Real or luck?</b> A record is set against what luck alone would give: the player's own innings, dealt out at random. First the whole
  competition is looked at (how much do its players really differ in this?), then this one. <b>✔ Real</b>: more than 19 chances in 20 that it's true, and big
  enough to matter. <b>Could be luck</b>: the numbers can't tell it from chance; it may still be true. <b>Real but tiny</b>: true, but too small to matter.
  <b> Too early</b>: fewer than 8 times in it, or out of it. Point at a mark for the sum behind it.</>;
/** For a note's `extra`: the meaning of the marks, on a table that has them. */
export const luck = (t: { luck?: unknown[] } | null | undefined): ReactNode => (t?.luck?.some(Boolean) ? <p>{LUCK}</p> : null);

// batorball.py
export const blame = (b: Blame | null | undefined, team: string): ReactNode => b && !b.none ? chartNote(b,
  <>Every match with a winner: how many runs {poss(team)} batting was worth above or below the usual for that competition and season, and how many its bowling was. In
    multi-day cricket an innings is worth its runs less what the wickets it lost usually cost; in one-day and T20 cricket its runs less what the balls it used usually
    bring, wickets counted too. In a defeat the weaker of the two was mainly to blame, in a win the stronger was mainly behind it: gold for the batting, blue for
    the bowling, with how many matches on each part.</>, <p>{b.verdict}</p>) : undefined;
export const matchBlame = (b: MatchBlame | null | undefined): ReactNode => b && !b.none ? <>
  <p>What {poss(b.team)} batting and bowling were each worth in this match, in runs against the usual for this competition and season: to the right better than usual, to the
    left worse. In a multi-day match an innings is worth its runs less what the wickets it lost usually cost; in one-day and T20 cricket its runs less what the balls it used
    usually bring, wickets counted too. The bowling is the other side's batting turned round.</p>
  <p>Here: the batting {b.bat > 0 ? "+" : ""}{b.bat}, the bowling {b.bowl > 0 ? "+" : ""}{b.bowl}.{b.near ? " The two were close, so neither stands out much." : ""}</p></> : undefined;

// sincecup.py
export const since = (s: SinceCupT, team: string): ReactNode => chartNote(s,
  <>{poss(team)} matches {s.label ? <>after {s.label}</> : "here so far"}: won–lost, then against each side, the most-met first (green won, red lost, grey a draw, a tie or no result). For a league
    side it counts from the league's last final (or, where the table decides it, the end of its last finished season).</>,
  <p>The jobs: who opened, batted at no. 3 and so on, took the new ball and came on first change, in the last {plural(s.counted, "match")}. <b>Settled</b>: the same player (or the
    same two) in 7 of 10 or more; <b>nearly</b>: 5 or 6 of 10; <b>open</b>: fewer. How often is counted for the one of the two who changes most.</p>);

// xray.py
export const xray = (x: XRayT, team: string): ReactNode => x.none ? undefined : chartNote(x,
  <>Each column is one job and each step a place, 1st at the top; every badge is a side. The place is by what the job was worth to the side {x.several ? "against a usual side, as a share of the runs a side makes in a match" : "in runs a match against a usual side"} ({x.white === false
    ? "runs less what the wickets lost usually cost" : "runs less what the balls usually bring, wickets counted too"}{x.several ? ", each format against its own usual side, then added up by the matches played in it" : ""}). {team} are the gold ticket (red where they're weak), and the line shows how the side goes up and down from job to job. Under each job: the figures, the usual side's, the best side's, and who does it.
    A bowler's job is when they came on: the first two take the new ball, the third and fourth are first change.</>,
  <p>Weak: in the last third of the sides. It opens on the last two seasons; pick any others above. Only sides with 8 or more matches in them are compared (3 or more where few have
    that many).</p>);

// stretches.py
export const stretches = (s: StretchesT): ReactNode => <>
  <p>{s.note}</p>
  <p>The bar is when it was, the number the average over those {s.n} innings; click a bar for the last match of it. Pick 20, 30 or 40 innings, and everyone or one team, above.</p>
  {s.parts.map((p) => (p.best ? <p key={p.side}>{p.title}: {p.best}.</p> : null))}</>;

// allrace.py
export const race = (r: GreatRaceT): ReactNode => chartNote(r,
  <>The most {r.what} in this competition added up {r.by} by {r.by}: press play and the bars grow and change places, or drag the slider to any {r.by}. It opens on today's order. {
    r.team === "Everyone" ? "Each player's logo is the side they play for now." : `Only what was done for ${r.team} is counted.`}</>);

// handbook.py
export const handbook = (h: HandbookT): ReactNode => <>
  <p>Rules counted from this career's own scorecards, for one competition at a time, and counted again after every match; none of them comes from real cricket.</p>
  <p>How sure each one is comes from the range the true figure can be in, 19 times in 20: within 6 points either way "very sure", within 12 "fairly sure", wider "a hint". A rule with too few matches
    says how many more it needs.</p>
  <p>Here: {h.intro}</p></>;

// slumps.py
export const slumps = (s: SlumpsT): ReactNode => s.next ? chartNote(s,
  <>A slump: ten innings averaging under 60% of what the batter averaged before them; a purple patch: over 150%. Only batters in the top seven with 20 innings before those ten. Every one in {s.where} so
    far is looked up, and what the same batter's next ten innings brought: back to normal is 85% of their usual or more, still in it under 60%.</>,
  <p>To expect: their usual × what usually followed. The lists: everyone in one now who has batted here in the last year, yours lit.</p>) : <p>{s.none}</p>;

// timeleft.py
export const chaseTime = (c: ChaseTime): ReactNode => <>
  <p>How likely a side in this spot is to get there, to draw or to be bowled out, with the overs left counted. Two things can stop it: running out of wickets and running out of time. How likely each is
    comes from every finished last innings of the career, this competition's own counting most: more wickets or more time never make winning less likely.</p>
  <p>{c.line}</p>{c.note ? <p>{c.note}</p> : null}</>;

// stands.py
export const pairs = (p: PairsT, team: string): ReactNode => p.none ? undefined : chartNote(p,
  <>Every two of {poss(team)} batters who could bat together as the side is now, the best first. The bar is the stand to expect: the usual stand for the wicket they'd bat together, plus what each of the two usually
    adds to a stand whoever is at the other end. The mark on it is the usual stand for that wicket. Beside it: what the two have really added together so far.</>, p.note ? <p>{p.note}</p> : null);

// bowlplan.py
export const plan = (p: BowlPlan): ReactNode => p.none ? undefined : chartNote(p,
  <>{p.order.length ? <>One box for {p.unit === "over" ? "every over" : "every five balls"}, in the colour of the bowler who bowls it. </> : null}The table: how much each bowls, and the runs and wickets to expect from what each
    usually gives away here (a short record is pulled towards the usual).</>, p.note ? <p>{p.note}</p> : null);

// knocking.py
export const door = (d: DoorT): ReactNode => d.changes ? chartNote(d,
  <>Each card is one change. On the left, OUT: somebody who played in the last eleven. On the right, IN: who would do better at the same job. The figures between them are what to expect of each here, the better of the two lit: a batter
    is judged on runs, a bowler on wickets and the runs given away in a main bowler's share of the overs, an all-rounder on both. Nobody comes in twice: somebody who'd help in several places is named where they'd help most.</>,
  <><p>The gain is in runs a match, the same as the XI lab's: runs added with the bat, and runs kept off the other side with the ball, a wicket counting what it's worth here. A bowler's batting counts too when it changes something, and it says so.
    Under each card: who else would do better in that place, and every figure with how much cricket it rests on.</p>
    {d.note ? <p>{d.note}</p> : null}</>) : d.note ? <p>{d.note}</p> : undefined;

// scoutcheck.py, worth.carry
export const check = (c: ScoutCheckT): ReactNode => c.none ? undefined : <>
  <p><b>Past call-ups</b>: everyone who came into this competition with a domestic or league record first: what Scouting's numbers would have expected of them on that day, against what they did in their first
    innings here. As expected: within 15%.</p>
  <p><b>What carries over</b>: how much of a gap between two players there is still there here. Economy usually does, a batting average hardly.</p>
  <p><b>What an average turns into</b>: from the players who have played both, for each competition the side's players come from.</p>
  <p><b>How new batters start</b>: their first innings here against the usual at the same places in the order.</p></>;

// trouble.py
export const trouble = (d: Partial<TroubleT>): ReactNode => d.trouble ? gridNote(
  <>Batters who came in at no. 4 to 8 with the score in the lowest quarter of all the scores at that wicket here (the first of the four scoreboards on a player's page), five times or more; the best to have in first.</>, d.trouble,
  <>{d.trouble.note ? <p>{d.trouble.note}</p> : null}{luck(d.trouble)}</>,
  { "To expect": "the average to expect of them coming in then", "In trouble": "their average so far coming in then", Otherwise: "their average coming in at any other score",
    Best: "their highest score coming in then", "Of their usual": "in trouble ÷ otherwise" }) : undefined;
export const rescues = (d: Partial<TroubleT>): ReactNode => d.rescues ? gridNote(
  <>The highest scores by somebody who came in at no. 4 to 8 with the side in trouble (the lowest quarter of all the scores at that wicket). Click a player's row for the match.</>, d.rescues, null,
  { "Came in at": "the score and the wickets down when they came in", Score: "runs, with balls faced (* not out)" }) : undefined;

// wheremap.py
export const map = (m: WhereMapT, team: string): ReactNode => chartNote(m,
  <>Where {poss(team)} matches were played and how often they won: the colour runs from orange (never) through grey (half) to blue (always), out of the matches with a winner; the number says it in %, and
    a bigger circle means more matches. The scorecards don't name the ground, so it goes by the home side; a World Cup's games are in the hosts' country once you've picked the
    hosts (on Fixtures, or on the tournament's page in Seasons). The ring in gold is home.</>,
  <p>Click a circle, a country or a name for every match there.</p>);
