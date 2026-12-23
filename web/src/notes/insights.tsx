// The ⓘ notes of Insights and Analytics (stage 6): how each box is worked out (checked against server/insightspage.py,
// server/analyticspage.py and the engine's insights.py, players.py, winprob.py and arc.py), with the page's own numbers.
import type { ReactNode } from "react";
import type { AnalyticsPage, ArcTable, InsightsPage, NGrid } from "../api";
import { chartNote, gridNote, poss } from "./common";

const extraOf = (t?: { note?: string } | null) => (t?.note ? <p>{t.note}</p> : null);
const LEFT_OUT = "No-results and games shortened by rain are left out (a rain-shortened first innings wasn't made over the full overs).";

// ---------------------------------------------------------------- Insights: is this total enough?
/** The score asked about: runs, or a share of the usual total when several competitions are counted together. */
const asked = (d: InsightsPage) => `${d.score}${d.several ? "%" : ""}`;
export const board = (d: InsightsPage): ReactNode => d.board && <>
  <p>Every finished match in {d.board.label}, seen from the side that batted first: how often it won when its {d.what} was {asked(d)} or more,
    and how often when it was less. A draw or a tie counts as not won. {LEFT_OUT}</p>
  {d.several ? <p>Each total is set against the usual first-innings total of its own competition, so a T20's and a Test's can be counted together: 100% is the usual, where
    the box opens; type any other share in the box above.</p>
    : <p>The box opens on the middle {d.what} here ({d.default}); type any other score in the box above.</p>}
  <p>Here: {d.board.pct} {d.board.line}. {d.board.res}.</p>
</>;

export const side = (d: InsightsPage, s: NonNullable<InsightsPage["sides"]>[number]): ReactNode => {
  const first = !s.title.includes("kept them to");
  return <>
    <p>{d.team && d.team !== "Every team" ? `${poss(d.team)} games only: ` : "Every team's games: "}{first
      ? `the side batting first made about ${asked(d)}${d.several ? " of the usual total" : ""}; how often it went on to win.`
      : `the side batting first was kept to about ${asked(d)}${d.several ? " of the usual total" : ""}; how often the other side won ${d.multi ? "batting second" : "the chase"}.`}</p>
    {d.sides_note ? <p>{d.sides_note}</p> : null}
    {s.none ? <p>{s.none}</p> : <p>Here: {s.label} {s.value}. {s.note}</p>}
  </>;
};

export const bands = (d: InsightsPage): ReactNode => chartNote(d.bands,
  <>Every first innings (no-results and rain-shortened games left out) is put in a band of {d.bands?.size}{d.several ? "%" : " runs"}
    by its {d.what}; each bar is how often the side batting first won from that band (won ÷ matches; a draw or tie counts as not won), the highest
    band at the top. Hover a bar for won, lost, drawn and how many matches: a band with one or two matches is a small sample. The “Winning score”
    line is the lowest band from which every band above it (3+ matches each) wins half its games or more.</>);

export const strong = (d: InsightsPage): ReactNode => gridNote(<>Win % batting first for each band of the {d.what} (bands twice as wide as the chart
  above), split by the side bowling first: in the stronger or the weaker half of the teams here. Teams are ranked by their win % in these matches,
  each counted as if it had already won 2 and lost 2 (so one win from one game isn't “strong”: that's 60%); the stronger half are those above the
  middle team. Matches in brackets; “–” means no match like it.</>, d.strong, extraOf(d.strong));

// ---------------------------------------------------------------- Insights: score to aim for
export const aim = (d: InsightsPage): ReactNode => d.kind === "multi"
  ? gridNote(<>{poss(d.team)} first-innings total against each side, split by where it was played: the middle total in the games won, drawn and lost,
      with how many games in brackets. The first innings doesn't decide a multi-day match on its own (declarations, the follow-on and draws do), so
      this shows the totals that did instead of one target.</>, d.aim)
  : gridNote(<>For each opponent and each kind of ground, the total batting first that gives {d.team} an even game (wins half the time) and a 70%
      chance (wins seven times in ten). It's fitted to every finished game in the competition: the usual total batting first, how well {d.team} bowl,
      how well each opponent bats and how much home is worth, so a pair that has met only a few times still gets a figure; “few games” marks fewer than 10 behind it, and † a guess beyond the
      totals actually made here.</>, d.aim, extraOf(d.aim));

export const batFirst = (d: InsightsPage): ReactNode => chartNote(d.bat_first,
  <>{poss(d.bat_first?.who)} games in this competition split by whether they batted first or {d.multi ? "second" : "chased"}: wins, defeats and the rest,
    with the totals that decided them. Win % is out of the games played that way (a draw or tie is a game not won).</>);

export const strength = (d: InsightsPage): ReactNode => chartNote(d.strength,
  <>Each of {poss(d.team)} games here placed by how much stronger (right) or weaker (left) the other side was rated (Elo) just before it; the colour
    is the result. A win far to the right beat a much stronger side. A no-result isn't rated.</>);

// ---------------------------------------------------------------- Insights: chase calculator, home, seasons
export const chase = (d: InsightsPage): ReactNode => <>
  <p>From every {d.multi ? "4th-innings" : "2nd-innings"} chase in this competition: the chases that reached the same spot — the same wickets down
    and needing about the same runs — and how they ended. When there are too few chases that close, the runs band widens (the line under the
    numbers says how wide). The table shows one wicket either way.</p>
  <p>The scorecards have no overs or time left, so this is runs and wickets only.</p>
  {d.kpis ? <p>Here: {d.kpis.map((k) => `${k.k} ${k.v}`).join(" · ")}. {d.line}</p> : d.chase_none ? <p>{d.chase_none}</p> : null}
</>;

export const home = (d: InsightsPage): ReactNode => chartNote(d.home,
  <>Each competition's finished matches at home grounds (no-results left out): the share won by the home side (the first-named team on the
    scorecard), the share won by the away side, and the rest (draws and ties). Games at neutral grounds, such as World Cups, are left out.
    Matches in brackets after each name.</>);

export const season = (c: NonNullable<InsightsPage["charts"]>[number]): ReactNode => chartNote(c,
  <>One point per season of the competition, oldest on the left. Runs per wicket and run rate are from every innings; sixes per match and the
    share of runs in boundaries from the batting cards; the average first-innings score and win % batting first leave out no-results and
    rain-shortened games (win % batting first counts decided games only). Hover a point for how many matches it rests on.</>);

// ---------------------------------------------------------------- Insights: breakouts, fading
export const breakout = (d: InsightsPage, p: NonNullable<InsightsPage["parts"]>[number]): ReactNode => chartNote(p as never,
  <>Each player's {p.title.startsWith("Bat") ? "runs above average" : "runs saved"} per innings in {d.season} against the same per innings over
    every earlier season here, each season measured against its own average (so a year when everyone scored more doesn't make everyone look
    better). They need {d.min}+ innings in {d.season} and {d.min}+ before. The bar is the rise; hover it for both figures.</>);

export const fading = (d: InsightsPage): ReactNode => d.fading && <>
  <p>Your players this season clearly below their own earlier seasons here, on the same measure as the breakouts ({d.min}+ innings both ways).
    Drop: the change per innings (runs above average batting, runs saved bowling).</p>
  {d.fading.note ? <p>{d.fading.note}</p> : <p>{d.fading.none}</p>}
  {d.fading.rows?.[0] ? <p>First row: {d.fading.rows[0].player} ({d.fading.rows[0].team}), {d.fading.rows[0].what}: {d.fading.rows[0].line}; suggested: {d.fading.rows[0].pick}.</p> : null}
</>;

// ---------------------------------------------------------------- Insights: innings by innings, career arc
export const innings = (d: InsightsPage): ReactNode => chartNote(d.innings,
  <>Runs per wicket in the 1st, 2nd, 3rd and 4th innings of every match here (all runs ÷ all wickets in that innings), with the change
    against the 1st. Hover for how many innings, the average total, the run rate and how often the side was all out.</>);

export const lead = (d: InsightsPage): ReactNode => gridNote(<>Every finished match with a first-innings lead, put in a band by the size of the
  lead (each side's first innings against the other's): how often the side that led won, drew and lost.</>, d.lead, extraOf(d.lead));

export const follow = (d: InsightsPage): ReactNode => gridNote(<>How often each situation came up (a follow-on enforced, a declaration) and how the
  side in that row did afterwards.</>, d.follow, extraOf(d.follow));

export const arcChart = (c: NonNullable<InsightsPage["arc_charts"]>[number], note?: string): ReactNode => chartNote(c,
  <>For every player with two seasons in a row here, the change in their per-innings figure from one season to the next; those changes are
    averaged for each step (1st to 2nd season, 2nd to 3rd…) and added up from the 1st season. New players and those already playing when the
    career began are kept apart, because the second group may have played for years before it. Hover a point for how many players it rests on.</>,
  note ? <p>{note}</p> : null);

export const arcTable = (t: ArcTable, note?: string): ReactNode => <>
  <p>{t.title === "Your players against the usual curve" ? "Your players still in the side" : "Everyone still playing here"}: their own change since
    their first season here against the usual change over the same number of seasons. Their change and Usual are runs an innings (above average
    batting, saved bowling); “ahead” means clearly better than the usual curve, “behind” clearly worse.</p>
  {note ? <p>{note}</p> : null}
  {t.rows[0] ? <p>First row: {t.rows[0].player}: {t.rows[0].line}</p> : null}
</>;

// ---------------------------------------------------------------- Analytics
export const means = (d: InsightsPage): ReactNode => gridNote("The usual first-innings total of each competition ticked, and what the share you typed comes to there.", d.means, extraOf(d.means));

export const rae = (d: AnalyticsPage): ReactNode => chartNote(d.rae,
  <>Each innings against what the average batter here made coming in at the same position with the same wickets down (0, 1, 2, 3–4, 5+); the
    differences added up over every innings. Batters with 5+ innings; the twelve furthest above are drawn. Hover a bar for runs, expected runs
    and their usual position.</>);

export const raeTable = (d: AnalyticsPage): ReactNode => gridNote(<>The same sum for everyone with 5+ innings (the first 30). Expected: what the
  average batter would have made in the same spots; Above: runs minus expected; Per inns: Above ÷ innings.</>, d.rae_table, null,
  { Expected: "runs the average batter here made in the same spots", Above: "runs minus expected", "Per inns": "runs above expected per innings" });

export const fair = (d: AnalyticsPage, which: "bat" | "bowl"): ReactNode => gridNote(which === "bat"
  ? <>Batting average three ways, for players with 5+ innings (the first 25 by the settled figure). v attacks faced: each innings' runs scaled by
      how stingy the attack was (runs per wicket the competition gives away ÷ what that attack gave away). Settled: a few average innings added,
      so a short record is pulled towards the competition's average. Reliable once there are enough dismissals.</>
  : <>Bowling average three ways (lower is better), for bowlers with 5+ innings. v batting faced: wickets against sides that score more per
      wicket count for more. Settled: a few average innings added, so a short spell of luck is pulled towards the average.</>,
  which === "bat" ? (d.bat as NGrid) : (d.bowl as NGrid), d.note ? <p>{d.note}</p> : null);

export const wins = (d: AnalyticsPage): ReactNode => chartNote(d.wins,
  <>For every game with a winner, each measure (a higher run rate, more fours, more sixes, a higher top score, more big stands, the best
    bowling figures, fewer extras, fewer wickets lost…) is compared between the two sides; the bar is the
    share of games won by the side with more of it (games level on it left out). The dashed line at 50% is a coin toss. Hover for how many games.</>);

export const luck = (d: AnalyticsPage): ReactNode => chartNote(d.luck,
  <>Expected wins come from the share of all runs in its games that a team scored (per wicket in multi-day cricket), fitted to these games; the
    bar is wins minus expected wins (blue more, red fewer). Hover for won, decided games and expected.</>);

export const winners = (d: AnalyticsPage): ReactNode => d.winners?.lines ? chartNote(d.winners.lines as never,
  <>Every win of {d.winners.team} here with its player of the match (from the scorecard) and what they did; each player's bar is how many of those
    wins they were player of the match in.</>) : undefined;

export const mwTable = (d: AnalyticsPage): ReactNode => gridNote(<>In every win, the winning side's player with the most impact (runs, plus each
  wicket worth the competition's runs per wicket); Wins is how often each player was that, and the share is out of their team's wins. No fielding
  counts. Your teams are highlighted.</>, d.table);

export const leans = (d: AnalyticsPage): ReactNode => gridNote(<>For every team, the player (5+ games, and 2+ each way) whose good days change its results most: the
  team's win % when they fired ({d.leans_head?.match(/\(([^)]*)\)/)?.[1] ?? "a big score or a haul"}) against when they didn't. Gap: the
  difference in points. Your teams are highlighted.</>, d.leans);

export const styles = (d: AnalyticsPage, which: "bat" | "bowl"): ReactNode => chartNote(which === "bat" ? d.bat as never : d.bowl as never,
  which === "bat"
    ? <>Each dot a batter with {d.least ? `${d.least}+ balls faced` : `enough balls faced: ${d.least_said}`}: across is average, up is strike rate; the dashed lines are the average batter
        {d.least ? " here" : " of the same formats, so 120 is a fifth better than usual"}, cutting the chart into four corners. Hover a dot for the name.</>
    : <>Each dot a bowler with {d.least ? `${d.least}+ balls bowled` : `enough balls bowled: ${d.least_said}`}: across is economy, up is strike rate (balls per wicket), both lower-is-better so the best
        corner is bottom left; the dashed lines are the average bowler {d.least ? "here" : "of the same formats, so 80 is a fifth better than usual"}. Hover a dot for the name.</>);

export const boom = (d: AnalyticsPage): ReactNode => chartNote(d.boom,
  <>Each dot a batter with 8+ innings: across is the share of innings under 10, up the share of big scores; the dashed lines are the middle batter
    on each, cutting the chart into four types. Hover a dot for the name.</>);

export const boomTable = (d: AnalyticsPage): ReactNode => gridNote("The same batters as the chart, the first 25, with their type.", d.boom_table, extraOf(d.boom_table));

export const form = (d: AnalyticsPage): ReactNode => gridNote(<>Players with 12+ innings: runs per innings in their last 8 against all their
  innings before. Strength is the gap measured in the player's own usual ups and downs (how much their scores vary), so a steady player's jump
  counts for more than a streaky one's.</>, d.form, extraOf(d.form));

export const toss = (d: AnalyticsPage): ReactNode => d.toss && <>
  <p>How often the side batting first won the decided games here{d.season ? ` in ${d.season}` : ""}. A clear edge needs a 10-point gap from an even
    game over 20+ games; a slight edge 4 points; less is no real edge. In multi-day cricket it compares batting first with batting second.</p>
  <p>Here: {d.toss.verdict}. {d.toss.line}</p>
</>;

export const tossComps = (d: AnalyticsPage): ReactNode => gridNote("How often the side batting first, and the side batting second, won in each competition ticked; ties and games without a result are left out.", d.comps_table, extraOf(d.comps_table));

export const tossTeams = (d: AnalyticsPage): ReactNode => gridNote("Each team's own win % batting first and the other way, decided games only (in brackets).", d.teams_table, extraOf(d.teams_table));

export const months = (d: InsightsPage): ReactNode => <>
  <p>One side's season, April to March, as piles of matches. Above the line are the wins (green) and any draws, ties and no results (grey); under it
    the defeats (red). Each block says who it was against and the format, the first match of the month nearest the line; click one to open it.</p>
  <p>Pick any team and any season, and tick formats to see only those. A tournament belongs whole to the season most of it was played in, so
    an IPL starting on 29 March stays with April. Months without a match are left out.</p>
  <p>{d.team} {d.season}: <b>{d.record}</b>.</p>
</>;

export const landmarks = (d: InsightsPage): ReactNode => <>
  <p>Landmarks here are every {d.step} {d.what_}. Each road runs from the last landmark a player passed to the next one; the knob is where they are now.
    "About 13 inns" is what they still need divided by what to expect of them in an innings in {d.where ?? d.section}: their rate this season, with their own
    usual mixed in, so one big game doesn't promise too much.</p>
  <p>For a side with matches in Fixtures, the line under the road is the match of your schedule it should come in, counting how often they're picked too.
    "After the 9 matches scheduled" means it takes longer than what's in your schedule so far.</p>
  <p>Only players who have played here in the last year of the competition are counted. Change the order to see who's closest.</p>
</>;
