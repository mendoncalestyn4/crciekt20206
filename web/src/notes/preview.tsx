// The ⓘ notes of Opponent preview (stage 6): how each box is worked out (checked against server/previewpage.py and the
// engine's preview.py, winprob.py, aim.py, reach.py, moments.py and howtheyplay.py), with the page's own numbers.
import type { ReactNode } from "react";
import type { GridT, PreviewPage } from "../api";
import { dayY, plural } from "../format";
import { chartNote, gridNote, poss } from "./common";
import { LUCK, luck } from "./round9";

type P = PreviewPage;
type Body = NonNullable<P["body"]>;
const first = (g?: GridT | null) => (g?.rows?.[0] ? g.cols.map((c, i) => (c ? `${c} ${g.rows[0]![i] ?? "–"}` : String(g.rows[0]![i] ?? "–"))).join(" · ") : "");

export const top = (d: P): ReactNode => d.head && <>
  <p>{poss(d.opp)} own record in {d.where_note}, against every side: played, won–lost, win % (out of the games won, lost or drawn: a tie or a match without a result is left out) and their last 5 results. Collapses: innings where they lost 4 or more wickets for 30 runs or fewer.</p>
  <p>Here: {d.head.kpis.map((k) => `${k.k} ${k.v}`).join(" · ")}; last 5 {d.head.last5.join(" ") || "–"}.</p>
</>;

export const predicted = (d: P, where: string): ReactNode => {
  const pr = d.head?.predicted?.[where];
  return pr && <>
    <p>The chance of each result, built in steps you can see in the table: first the two team ratings (Elo) — a 400-point gap makes the stronger
      side about 10 times as likely to win; then recent form (wins in each side's last 5, at most 6 points), head to head (3+ decided
      meetings, at most 5) and home ground (from how often home sides win here, at most 6), each counted only as far as it has really added
      something to the ratings in your career's own results: often that's nothing, and the step says so; then the two elevens: each side's last one, player by
      player, against the elevens that earned its rating. Pick another eleven in the XI lab (Planner) to see the chance move. It never goes
      below 3% or above 97%.
      {pr.steps.rows.length && /draw/.test(pr.line) ? " In multi-day cricket the draw share is how often games here are drawn." : ""} Pick Home, Away
      or Neutral for where your match is.</p>
    <p>Here ({where.toLowerCase()}): {pr.line}. {pr.steps.rows.map((r) => `${r[0]}: ${r[2]}`).join(" · ")}.</p>
  </>;
};

export const plan = (d: P): ReactNode => <>
  <p>A few plain lines drawn from the boxes below, each only when it's clear: make them chase (or set a total) when they win 15+ points more one
    way (3+ games each way); the key wicket when the gap is 15+ points; their weak spot when a wicket's stand is 20%+ below average; a bowler to
    go after when they're 5%+ more expensive than the average bowler here; and a bowler of theirs (or yours) who has got the same batter out
    twice or more.</p>
  <p>Who got whom out: every match the two have met in, and beside it how often it would usually have been for a bowler and a batter like these two. {LUCK}</p>
  {d.head?.plan?.length ? <p>Here: {d.head.plan.length} line{d.head.plan.length === 1 ? "" : "s"}, the first: {d.head.plan[0]!.replace(/\*\*/g, "")}</p> : null}
</>;

export const form = (f: NonNullable<NonNullable<P["head"]>["form"]>[number]): ReactNode => <>
  <p>{poss(f.team)} players who are hot right now, three at most: batters by the runs, bowlers by the wickets of their last 5 innings, in the best tenth of what their own innings
    here give. The figure on the right is how far above their usual they are (9+ innings, current players only).</p>
  {f.rows[0] ? <p>First: {f.rows[0].player}, {f.rows[0].what}: {f.rows[0].line} ({f.rows[0].lift}); last 5: {f.rows[0].last}.</p> : null}
</>;

export const reach = (d: P): ReactNode => <>
  <p>Career and all-time records a player on either side could break with one good match: 100 runs in a multi-day game, 75 in a one-day game, 50
    in a T20; 5 wickets (3 in a T20); one hundred or one five-wicket haul. A record is the team's own or the competition's; only players still
    playing for the team are listed, never the holder.</p>
  {d.head?.reach?.[0] ? <p>First: {d.head.reach[0].text}</p> : null}
</>;

export const aim = (d: P, where: string): ReactNode => {
  const a = d.head?.aim;
  if (!a || a.none) return undefined;
  const v = a.venues[where];
  return <>
    {a.kind === "multi"
      ? <p>Your first-innings totals against {d.opp} here, the middle one in the games won, drawn and lost: in multi-day cricket the first innings
          doesn't decide the match on its own, so this shows the totals that did. Pick Home, Away or Neutral.</p>
      : <p>The total batting first that gives you an even game against {d.opp} and the one that wins 7 times in 10, fitted to every finished game
          here: the usual total batting first, how well you bowl, how well they bat and how much home is worth. Pick Home, Away or Neutral.</p>}
    {a.note ? <p>{a.note}</p> : null}
    {v?.line ? <p>Here ({where.toLowerCase()}): {v.line}</p> : null}
  </>;
};

export const theirBatFirst = (b: Body, opp: string): ReactNode => b.bat_first && !("none" in b.bat_first && b.bat_first.none !== undefined) ? chartNote(b.bat_first,
  <>{poss(opp)} games split by whether they batted first or {b.bat_first.multi ? "second" : "chased"}, against every side: wins, defeats and the rest,
    with the totals that decided them. Win % is out of the games played that way. Rain-shortened games are left out of the totals.</>) : undefined;

export const theirWhere = (b: Body, opp: string): ReactNode => b.where && !("none" in b.where && b.where.none !== undefined) ? chartNote(b.where,
  <>{poss(opp)} record at home, away and on neutral grounds, then each host with every match there in order (green won, red lost, grey the rest). The
    scorecards don't name the ground, so it goes by the home side.</>) : undefined;

export const h2h = (d: P, b: Body): ReactNode => b.h2h && !b.h2h.never && <>
  <p>Every meeting between {d.mine} and {d.opp} in {d.where_note}: how many, {poss(d.mine)} won–lost, win % and the last 5 (oldest first), how the
    games were won (batting first or second) and each side's typical (middle) first-innings score.</p>
  <p>Here: {b.h2h.kpis?.map((k) => `${k.k} ${k.v}`).join(" · ")}. {b.h2h.how} {b.h2h.typical}</p>
</>;

export const keys = (k: { title: string; rows: (string | number)[][] }): ReactNode => <>
  <p>The side's top run-scorers and wicket-takers in these meetings (with their innings and best, or their economy), and its Player of the Match
    awards in them. Greyed out: not in that team's last 3 games, so maybe not playing now.</p>
  {k.rows[0] ? <p>First: {k.rows[0].filter(Boolean).join(", ")}.</p> : null}
</>;

export const cards = (b: Body): ReactNode => {
  const c = b.h2h?.cards?.[0];
  return <>
    <p>Every meeting, newest first: both scores, each side's top scorer (🏏) and best bowler (🎯), the Player of the Match and the story of the game
      in a line. Click Scorecard for the full card.</p>
    {c ? <p>Latest: {dayY(c.date)}, {c.sides.map((s) => `${s.team} ${s.score}`).join(" v ")}. {c.story}</p> : null}
  </>;
};

export const matchups = (b: Body): ReactNode => {
  const s = b.matchups?.find((x) => "cols" in x) as (GridT & { title: string; note?: string }) | undefined;
  return <>
    <p>How often each bowler has got each batter out (run-outs left out), the most first. “Only our meetings” counts the games between these two
      sides; “Every match these players faced each other” counts any game here. “Current players only”: players in each team's last 5 games here.
      Innings met: innings in which the batter batted and the bowler bowled at them. The scorecards don't say which bowler each run came off, so
      the runs are the batter's whole score in the innings that bowler got them out.</p>
    <p>Usual: how often it would usually have been, from how often each of the two gets out, or gets others out. {LUCK}</p>
    {s ? <p>{s.title}, first row: {first(s)}.</p> : null}
  </>;
};

/** Who has come in and gone since you last met (ccstats/newfaces.py). */
export const faces = (b: Body): ReactNode => b.new_faces ? <>
  <p>The players {"they've"} used in their latest games here (five at most) against the ones they used in the last series against you: who is new, and who has gone. Beside each new one: how many of
    those games they played, where they bat, and what they've done here so far. <b>Dangerous</b>: well above the usual here; <b>useful</b>: above it; <b>early days</b>: too few games to say.</p>
  <p>{b.new_faces.line} {b.new_faces.note}</p></> : undefined;

export const how = (b: Body): ReactNode => b.how && !b.how.none ? <>
  <p>{b.how.summary ? `${b.how.summary} ` : ""}Their bowling and batting {b.how.showing_last ? "last season" : "this season"} ({b.how.season}, {plural(b.how.matches ?? 0, "match")})
    read in plain words from their own figures against the competition's average; with fewer than 5 matches this season, last season is a click
    away.</p>
  {b.how.rules ? <p>{b.how.rules}</p> : null}
</> : undefined;

export const danger = (b: Body): ReactNode => b.danger && !b.danger.none ? <>
  <p>{b.danger.shows}</p>
  <p>Impact points are Season review's MVP points.{b.danger.note ? ` ${b.danger.note}` : ""}</p>
  {b.danger.men[0] ? <p>First: {b.danger.men[0].player}, {b.danger.men[0].line}.</p> : null}
</> : undefined;

export const talk = (b: Body): ReactNode => chartNote(b.talk,
  <>Red: runs by their batters in their last 10 games here, with their last five scores (the latest on the right). Blue: wickets by their bowlers in those games. Green: their average stand for each of the 1st to 6th wickets (runs of
    every stand, unbroken ones too, ÷ the stands that were broken) against every team's for the same wicket; after the 6th it's the tail, never called a weak spot. The red ring is the weakest. Hover a bar for more.</>);

export const keyWicket = (b: Body): ReactNode => gridNote(<>Their batters (5+ matches batted in, still in the side) whose score decides their results: the team's win % when they
  make a decent score (20 in T20, 30 in one-day, 50 in a Test, both innings together) against when they don't; Gap is the difference in points. The order goes by the gap after 10
  matches at the side's usual win % are added to both halves, so two good days don't put anybody on top. The top one is lit up.</>,
  b.key_wicket);

export const attack = (b: Body): ReactNode => gridNote(<>Their regular bowlers (60+ balls here), most expensive first: by economy in limited-overs
  cricket, by average in multi-day cricket.</>, b.attack, b.attack?.note ? <p>{b.attack.note}</p> : null);

export const styles = (b: Body): ReactNode => gridNote(<>Their seven main batters (most runs here), each placed against the competition's average
  batter: above or below on average, and on strike rate, gives the style.</>, b.styles);

export const chase = (b: Body): ReactNode => b.chase && <>{gridNote(<>Their record batting first and the other way in this competition, against
  every side, with their highest winning chase and lowest total defended (click either for the match).</>, b.chase)}
  {b.chase.extremes.map((x) => <p key={x.id}>{x.label}: {x.text}.</p>)}</>;

export const venues = (b: Body, you: string): ReactNode => b.venues?.[you] ? gridNote(<>Their record in home, away and neutral games here, against
  every side; pick where your match is (“You are”) to light up the one that counts. The scorecards don't name the ground, so it goes by the home
  side.</>, b.venues[you], b.venues[you]!.note ? <p>{b.venues[you]!.note}</p> : null) : undefined;

export const byCountry = (b: Body, you: string): ReactNode => {
  const bc = b.by_country;
  if (!bc || bc.none) return undefined;
  const k = Object.keys(bc.venues).includes(you) ? you : Object.keys(bc.venues)[0]!;
  const v = bc.venues[k] as GridT & { place?: string; none?: string };
  return <>
    <p>{bc.shows} Current players: those in their last 10 games here. Batting: runs, average, strike rate; bowling: wickets, average, economy.</p>
    {v?.rows?.length ? <p>{k} ({v.place}), first row: {first(v)}.</p> : v?.none ? <p>{v.none}</p> : null}
  </>;
};

export const bigPlayers = (b: Body): ReactNode => {
  const t = b.big_players as (GridT & { shows?: string; none?: string }) | null | undefined;
  return t && !t.none ? <><p>{t.shows} Big games: every knockout and series decider. Each figure is runs (or wickets) with the average.</p>
    {t.rows?.length ? <p>First row: {first(t)}.</p> : null}</> : undefined;
};

export const big = (b: Body): ReactNode => gridNote("Their record in knockouts, finals and series deciders here, against every side.", b.big);

export const trend = (b: Body): ReactNode => b.trend && <>
  <p>Their last 5 results (oldest first), their win % in those against the games before, and their team rating (Elo): now, its change over the
    last 5 and their place among the teams here.</p>
  <p>Here: {b.trend.line}</p>
</>;

export const ways = (b: Body): ReactNode => chartNote(b.ways, <>Every wicket they've lost here, run-outs included, by the way it fell. The mark is what the usual side loses that way in the same competition (several formats together: each wicket
  beside its own format's). The number on the right is the difference in 100 wickets: green or red only when it's more than luck would give, green for more of them.</>);

export const aims = (b: Body): ReactNode => chartNote(b.aims, <>Straight: bowled and lbw together come more often than the usual batter's, by 5 in 100 or more; in the air: caught does; the bigger of the two when both do. Each batter's own wickets are first mixed with ten
  usual ones, so three out of four isn't a habit yet. Under 4 times out there's nothing to say.</>);

export const rings = (b: Body): ReactNode => chartNote(b.rings, <>Their runs off the bat here (no extras), by the place each was made in: 1 to 3, 4 to 7, 8 to 11. The thin white ring is the same share for the usual side. A batter who moves up and down counts in each place for the runs
  made there.</>);

export const stop = (b: Body): ReactNode => chartNote(b.three, <>From the eleven of their last match here. The three are those with the most runs an innings, once three usual innings for the places they bat in are added to each, so one big score by somebody new doesn't put them here. The
  share is of all the side's runs in the innings they batted in. “Has got them” names the bowler of your last eleven who has had them out here most. The others: all their innings here together.</>);

export const made = (b: Body): ReactNode => chartNote(b.made, <>Every run of theirs here: six for a six, four for a four, the rest of the runs off the bat as run, and the extras. The usual side is all the sides in the same competition. Below, those of their last eleven with the
  most runs in boundaries, with how many sixes and fours; on the right, how much of their own runs that is.</>);

export const sbs = (b: Body): ReactNode => b.sbs && gridNote(<>The two sides' figures in this competition against everyone, measure by measure;
  ✓ marks the better side on each (lower is better for runs per wicket conceded and economy).</>, b.sbs, b.sbs.note ? <p>{b.sbs.note}</p> : null);

export const xi = (b: Body): ReactNode => b.xi && !b.xi.none ? <>
  <p>{b.xi.title}: each player's record against them next to their own record here, and a verdict. {b.xi.note}</p>
  {b.xi.bat?.rows?.[0] ? <p>Batting, first row: {first(b.xi.bat)}.</p> : null}
  {b.xi.bowl?.rows?.[0] ? <p>Bowling, first row: {first(b.xi.bowl)}.</p> : null}
  {b.xi.lines.map((l) => <p key={l}>{l}</p>)}
  {luck(b.xi.bat) ?? luck(b.xi.bowl)}
</> : undefined;
