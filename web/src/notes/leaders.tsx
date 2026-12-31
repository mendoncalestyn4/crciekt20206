// The ⓘ notes of the Leaders pages (stage 6): stat by stat, records, rankings and the Hall of fame. How each box is
// worked out (checked against server/leaderspage.py and the engine's ranking.py, rankings.py, hall.py, seasonal.py),
// with the page's own numbers.
import type { ReactNode } from "react";
import type { HallPage, RankingsPage, RecordsPage, RecTable, StatByStat } from "../api";
import { dayY } from "../format";
import { chartNote, EXCITEMENT, gridNote, POINTS, poss } from "./common";

const extraOf = (t?: { note?: string } | null) => (t?.note ? <p>{t.note}</p> : null);

// ---------------------------------------------------------------- stat by stat
const defOf = (d: StatByStat) => d.statdef ? <p><b>{d.statdef.label}</b>: {d.statdef.definition} {d.statdef.note}</p> : null;

export const sbsBars = (d: StatByStat): ReactNode => chartNote(d.bars,
  <>Every player who qualifies with the picks above, ranked on this one stat; the {d.view === "Best" ? "best" : "worst"} {d.top === "all" ? "" : d.top} are
    drawn. {d.view === "Best" ? "The first three stand on the podium, with the innings the figure rests on; the others are listed with how far they are behind the leader. Players level on the figure share a place." : ""}
    {d.bars?.reference != null ? (d.view === "Best" ? " The average player's figure is underneath." : " The dashed line is the average player here.") : ""}{d.ticked.length > 1 ? " The competitions picked are counted together, each player measured against each competition's own average." : ""} Find
    a player above to light them up.</>, defOf(d));

const who = (d: StatByStat) => (d.disc === "Batting" ? "batters and all-rounders" : "bowlers and all-rounders");
const fairly = (d: StatByStat) => (d.ticked.length > 1 ? <p>Several competitions are ticked, so the second figure is how much better each player is than the usual in each of them, added up by how much
  they've played there: a T20 innings is never set against a Test one.</p> : null);

export const sbsLists = (d: StatByStat): ReactNode => chartNote(d.look?.lists, <>Two questions the podium can't answer at once: who has done the most of it, and who does it best. The same {who(d)} are in both; the second list asks for
  enough innings to mean something (the number is under the chart), and it follows Best or Worst above. A gold line joins anybody who's on both; your team's players are in gold.</>, fairly(d));

export const sbsFour = (d: StatByStat): ReactNode => chartNote(d.look?.four, <>Every one of the {who(d)} who qualify is in exactly one box. “Played a lot” is a round number of innings that about one in six of them have reached ({d.look?.four?.lot} here);
  better or worse is against the average. The names: the best four of the new stars, the four with the most of the greats and of those still learning, and the four with the most innings of the long servants.</>, fairly(d));

export const sbsEach = (d: StatByStat): ReactNode => chartNote(d.look?.each, <>Only {d.look?.each?.noun} with {d.look?.each?.least} innings or more, so nobody gets here on a good month. The bar is the figure, the dashed line the average, and what it
  rests on is written at the end. Your team's players are in gold.</>, fairly(d));

export const sbsTable = (d: StatByStat): ReactNode => gridNote(<>The full figures of the players ranked above, the ranked figure in bold.
  {d.disc === "Batting" ? " Runs added: runs more than the usual batter in the same place in the order makes, times out fewer than usual counted in runs." : " Runs saved: runs fewer than the usual bowler gives away, wickets more than usual counted in runs."}</>,
  d.table, extraOf(d.table));

// ---------------------------------------------------------------- records
export const recTable = (t: RecTable, where?: string): ReactNode => gridNote(<>The top {t.rows.length} for “{t.title.toLowerCase()}” in {where ?? "the competitions picked"};
  equal records share a place, 🆕 marks one set in your 10 most recent matches. {t.cols.length < 4 ? "One figure per player per season." : "Click a row for its match."}</>,
  t, t.near ? <p>{t.near.replace(/^(?:😬 )?(Near miss|Next best) · /, "$1: ").replace(/^🤝 /, "")}</p> : null);

export const pace = (d: RecordsPage): ReactNode => d.pace && <>
  <p>Blue: what the player usually makes (or takes) in a match of their side's, counting how often they're picked. Red outline: what they'd need in every one of the matches left to pass the season's record. When the
    blue fills the outline, they're on course. {d.pace.note}</p>
  <p>The chance: how often somebody with that usual, over that many matches, would get there, given how much players' matches go up and down in that competition. 50% or more is on course, 20% within reach, 3% a long shot. A record
    belongs to one competition, so each one ticked is on its own.</p>
  <p>Best chance: {d.pace.lines.best}.</p>
</>;

export const stands = (d: RecordsPage): ReactNode => {
  const top = d.stands?.[0]?.rows[0];
  return <>
    <p>The highest partnership for each wicket in {d.where}, from the fall of wickets on the scorecards (each stand ends when a wicket falls; * means
      it was still going at the end of the innings). Equal stands share a place; “Show top 5” lists the next best for that wicket.</p>
    {top ? <p>First row: 1st wicket {top.runs} by {top.who} ({top.team} v {top.against}, {top.date}).</p> : null}
  </>;
};

export const games = (d: RecordsPage): ReactNode => {
  const g = d.games?.[0];
  return <>
    <p>The best rated games in the competitions picked, the newest first when level. {EXCITEMENT}</p>
    {g ? <p>Top: {g.home} v {g.away}, {dayY(g.date)}: {g.rating}/10. {g.why}</p> : null}
  </>;
};

export const streaks = (d: RecordsPage): ReactNode => chartNote(d.streaks,
  <>Every {d.team} match in the competitions picked, in the order played: a green square won, red lost, grey drawn, tied or no result. The longest
    winning and losing runs are marked, and the run they're on now is at the end. A draw or a tie ends a run; a match without a result is skipped. Pick another team above the chart.</>);

export const runs = (d: RecordsPage): ReactNode => gridNote("Each team's longest run of wins and of defeats in the competitions picked, with when, and the run it's on now.",
  d.runs, extraOf(d.runs));

export const timeline = (d: RecordsPage): ReactNode => d.timeline && chartNote(d.timeline,
  <>The band is time, from the first time the record was set to today, your career's latest day (a season that's over: to its last match); each colour is a reign, as long as the record stood. A reign too short for its words has a pin above it: the number is its line in the table
    underneath. The crown is on the record that stands. Your team's reigns are in gold; the other colours only tell neighbours apart. Equalling a record doesn't count as beating it.</>,
  d.timeline.shows ? <p>{String(d.timeline.shows)}</p> : null);

// ---------------------------------------------------------------- rankings
export const rankTable = (d: RankingsPage): ReactNode => {
  const r = d.rows?.[0];
  return <>
    {d.rule ? <p>{d.rule}</p> : null}
    <p>Move: places up or down since before the competition's last match day. Peak: the best rating they've reached, and when. At No. 1: matches
      played in the competition while they were top. Point at a rating for the series that make it up and how much each counts.</p>
    {r ? <p>First row: {r.player} ({r.team}) {r.rating} from {r.inns} innings in {r.series} series; {r.how}.</p> : null}
  </>;
};

export const rankBoard = (d: RankingsPage): ReactNode => d.board && !("own" in d.board) ? chartNote(d.board,
  <>The ten highest ratings, on the same marks out of 10 as the Player page. The arrow: places up (▲) or down (▼) since before the last match day; new: not on the list then. The line on a bar is the best rating they
    ever had, the tinted part what they've lost since. With several competitions ticked, every number is their rating in each, weighed by their innings in it.</>) : null;

export const rankCombined = (d: RankingsPage): ReactNode => gridNote(<>{d.rule} Formats: how many of the ticked competitions they're ranked in; Each one:
  their rating in each.</>, d.table);

export const near = (d: RankingsPage): ReactNode => {
  const r = d.near?.[0];
  return <>
    <p>The players closest to being ranked: their rating so far and what they still need (innings in the last two seasons, or series played).
      {d.need ? ` ${d.need} innings are needed here.` : ""}</p>
    {r ? <p>First row: {r.player} ({r.team}), {r.inns} innings, {r.rating} so far; still needs {r.needs}.</p> : null}
  </>;
};

export const race67 = (d: RankingsPage): ReactNode => d.race67 ? chartNote(d.race67,
  <>Each lane is a place on the list, 1st at the top; each line is one player, with a dot where their place changed (a gap: not on the list then). Pick up to six players above; it opens on the first five now. Every
    mark is measured against every series of the career as it is now, so a place from years ago can move a little as the career grows.</>) : null;

export const cards67 = (d: RankingsPage): ReactNode => d.cards ? chartNote(d.cards,
  <>The small line is their rating since they came on the list, every card on the same scale, so the lines can be compared. Gold dot: the best it has been. The change compares today with the first day they were on the
    list.</>) : null;

export const peaks = (d: RankingsPage): ReactNode => chartNote(d.peaks,
  <>The highest rating each player ever reached, with the day it came, each player once; the ten highest are drawn. The white mark (and the figure under the mouse) is their rating today; no mark: not ranked now.</>);

export const reigns = (d: RankingsPage): ReactNode => gridNote("Every spell at No. 1, newest first: from the day they went top to their last day there.", d.reigns, extraOf(d.reigns));

export const elo = (d: RankingsPage): ReactNode => chartNote(d.elo,
  <>Each rung is a team, the best at the top, with its rating (Elo) now on the right. The space between two rungs is as big as the gap in their ratings: sides close together are close on the ladder. Every team starts on
    1500. Point at a rung for matches played and the best it reached.</>, d.note ? <p>{d.note}</p> : null);

export const rankRace = (d: RankingsPage): ReactNode => d.race ? chartNote(d.race,
  <>Each line is a team's place by rating (Elo), {d.race.by === "season" ? "worked out at the end of every season; the last point is now" : "on days spread through the career; the last point is now"}. 1st is at the
    top. It shows today's top ten{d.race.teams.some((x) => x.mine) ? " and your team, in bold gold with its place on the line" : ""}; places count every rated team ({d.race.of} now). Three rivals are coloured:
    pick others with Teams to draw above (one from below the top ten gets a line underneath). Point at any team, or its name on the right, to follow it alone. The number beside a name is its rating now.</>) : null;

export const eloLines = (d: RankingsPage): ReactNode => d.board && "own" in d.board ? chartNote(d.board,
  <>The bar and the figure are each side's rating (Elo) now, the small mark on the bar 1500, where every side starts. The line is the rating after each of its last {d.board.games} matches, all on one scale. The lamps
    are its last five results; tap one to open the match. The ten strongest are shown first{d.board.own ? ", with your own side in gold" : ""}, and the teams picked above.</>, d.note ? <p>{d.note}</p> : null) : null;

export const units = (d: RankingsPage): ReactNode => gridNote(<>Each team's batting and bowling rated apart, 1000 being an average side against the
  same opponents. # is the rank on each.</>, d.units, extraOf(d.units));

export const should = (d: RankingsPage): ReactNode => chartNote(d.should,
  <>A row for each of {poss(d.team)} matches in {d.ticked[0]}, the latest first. The bar is the chance the site gave them before it was played, from what was known that day: the two ratings, the form, the meetings and the ground
    (not the elevens). Green means they won it, red that they lost it; the dashed line is an even match.{d.should?.multi ? " The dim piece after the bar is the chance of a draw." : ""} “A let-down” is a match lost as the likelier winner, “a good one” a match won
    as the less likely. All the chances added up are the wins to expect. Click a match to open it.</>);

export const totalsTwo = (d: RankingsPage): ReactNode => chartNote(d.two,
  <>Two tables of the same matches, from the start of the career (or the seasons picked) up to the date picked: runs off the bat on the left (extras are no one's), wickets on the right (run-outs too).
    {d.two?.several ? " Several formats together: the last column says how a side does beside the usual side of the competitions it played in, since a Test has several times the runs of a T20." : " The last column is how many a match, so a side that has played less can be compared."}
    {" "}Your side is lit, and shown even when it isn't among the first. Move the date or jump to the end of any season above.</>);

export const totals = (d: RankingsPage): ReactNode => gridNote("Every team ranked by runs and by wickets up to the date picked, with each per match.", d.table, extraOf(d.table));

// ---------------------------------------------------------------- Hall of fame
export const plaque = (d: HallPage, p: NonNullable<HallPage["plaques"]>[number]): ReactNode => <>
  <p>Inducted into this competition's Hall of fame on the day they first reached: {p.route}{p.also ? ` (also ${p.also})` : ""}. The figures are
    their whole record here; the best moments are their three highest innings and two best bowling figures here.</p>
  {d.rule ? <p>{d.rule}</p> : null}
  <p>Here: {p.figures}; inducted {p.date}.</p>
</>;

export const nextIn = (d: HallPage): ReactNode => {
  const r = d.next?.[0];
  return <>
    <p>The players not yet in who are closest to a way in: How close is how far along the nearest way they are; Still needs is what's left.</p>
    {d.rule ? <p>{d.rule}</p> : null}
    {r ? <p>First row: {r.player} ({r.team}), {r.share}% of the way; needs {r.needs}.</p> : null}
  </>;
};

export const shelf = (d: HallPage): ReactNode => chartNote(d.shelf,
  <>A medal for every Player of the Match award in the competitions picked (one per scorecard), then how many matches they played here and the share of them they won it in. The most awards first; level
    on awards, whoever needed fewer matches. Level on both, they share a place.</>);

export const hallBars = (d: HallPage): ReactNode => chartNote(d.bars, d.tab === "Batting duos"
    ? <>The pairs with the most runs together, from stands where the scorecard shows who batted together; the small figure is how many stands.</>
    : <>Each player's match with bat and ball added up: {POINTS}. Only players who both scored runs and took a wicket in the match are listed. Click a
        bar for the match.</>);

export const big = (d: HallPage): ReactNode => gridNote("Player of the Match awards in knockout games (finals included) and in finals alone, the most finals first.", d.big ?? null);

export const duos = (d: HallPage): ReactNode => gridNote("Every pair's stands together, where the scorecard shows who batted together.", d.table, extraOf(d.table),
  { Avg: "runs per stand that was broken", Best: "their highest stand (* unbroken)", "50+": "stands of 50 or more", "100+": "stands of 100 or more" });

export const firsts = (d: HallPage): ReactNode => {
  const e = d.events?.[0];
  return <>
    <p>Every first in {poss(d.team)} career and its players': the first match and win in each format and against each side, the first series and
      titles, big totals and chases; the players' first fifties, hundreds, five-fors, big stands, awards, No. 1 rankings and Hall of fame entries.
      Pick “The team's firsts” or “Its players' firsts” above to see one kind.</p>
    {e ? <p>The first: {e.date}, {e.what} {e.who}.</p> : null}
  </>;
};
