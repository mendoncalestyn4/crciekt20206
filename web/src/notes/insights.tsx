// The ⓘ notes of Insights and Analytics (stage 6): how each box is worked out (checked against server/insightspage.py,
// server/analyticspage.py and the engine's insights.py, players.py, winprob.py and arc.py), with the page's own numbers.
import type { ReactNode } from "react";
import type { AnalyticsPage, ArcTable, InsightsPage, NGrid } from "../api";
import { chartNote, gridNote, POINTS, poss } from "./common";
import { plural } from "../format";

const extraOf = (t?: { note?: string } | null) => (t?.note ? <p>{t.note}</p> : null);
const LEFT_OUT = "No-results and games shortened by rain are left out (a rain-shortened first innings wasn't made over the full overs).";

// ---------------------------------------------------------------- the charts picked on 23 December (server/insightlook.py)
export const goals = (d: InsightsPage): ReactNode => chartNote(d.goals, <>A curve through every finished match: the first-innings total against whether the side batting first won. It gives the total where it wins half the time, three times in four and nine
  times in ten. A draw isn't a win, which is why a Test needs so many more than an ODI; a tie is left out, as in every win percentage. {LEFT_OUT} How much more often a bigger total wins leans on every competition of the same length in the career, the more the fewer matches this one has: twenty can't say it on their own.{d.season ? " For one season the curve's shape is the whole competition's, and twenty matches at its usual level are mixed in, as one season is few matches." : ""} These are for two average sides; Score to
  aim for says it against each opponent.</>);

export const homeBoards = (d: InsightsPage): ReactNode => chartNote(d.boards, <>Every match at a home ground: those the home side won against those the visitors won. The label is the home side's share of the matches with a winner; it's coloured only when it's further from 50 than luck
  would take it (two standard errors), so a grey one means home isn't worth anything you can see. Runs a wicket: all the runs of each side's innings over the wickets they lost. With many competitions ticked the leagues and the domestic ones are added up, each match counted once.</>);

export const homeSides = (d: InsightsPage): ReactNode => chartNote(d.sides_, <>Each side's wins out of the matches it won, drew or lost, at home and away (a tie is neither won nor lost, so it's left out, as in every win percentage). Sides with fewer than {d.sides_?.least} matches either way are left out.{(d.ticked?.length ?? 1) > 1
    ? " Several competitions: both percentages are of the same mix of them, so a side that plays most of its Tests away and most of its T20s at home isn't compared across formats." : ""} The label is how many points in 100 better they do at home or away. A solid label is a gap luck would seldom make
  of that many matches; a pale one luck makes often. The records are won–lost, or won–drawn–lost.</>);

export const ownHome = (d: InsightsPage): ReactNode => chartNote(d.own as never, <>{poss(d.own?.team)} matches against each side, at home to the left of the names and away to the right. The longer the bar the more matches; green won, grey drawn or tied, red lost. The number's colour is
  who has the better of it there; a tie is said beside the record, as it's in no percentage. Every match counts once, whatever its format. Pick another team above.</>);

export const wall = (d: InsightsPage): ReactNode => d.wall && <>
  <p>{d.wall.tell}</p>
  <p>Each small chart is one measure, season by season. The grey band is what's normal here: the average of the seasons and one spread either side, so about two seasons in three are in it. The label says “going up” or “going down” only when a straight line through the seasons
    (each counting by its matches) climbs or falls by more than their own ups and downs explain; otherwise it's steady. Point at the line for a season's figure.</p>
  <p>Runs per wicket and run rate are from every innings; sixes and the share of runs in boundaries from the batting cards; the average first innings and win % batting first leave out matches cut short by rain.</p>
</>;

export const then = (d: InsightsPage): ReactNode => d.then && <><p>{d.then.tell}</p>
  <p>The first two seasons against the latest two (one against one while there are fewer than four), each season counting by its matches. The change is in % (for a share, in points), and it's called a change from 5% (or 3 points): less is what seasons do by themselves.</p></>;

export const chased = (d: InsightsPage): ReactNode => chartNote(d.chased, <>Every chase put in a band by its target: {d.chased?.is_.startsWith("Every fourth") ? "in multi-day cricket that's the fourth innings, and the target is what the other side's innings left to get" : "one more than the first innings"}.
  The column is how they ended: green got there, grey drawn, red fell short (a tie is left out, as in every win percentage); the figure on top is how many of every 100 got there, green from 60, amber from 40. {LEFT_OUT}</>);

export const answers = (d: AnalyticsPage): ReactNode => d.answers && <>
  <p>{d.answers.tell}</p>
  <p>What wins: of the matches where one side did more of it, how many times in 100 that side won. Lucky: matches won against the matches their runs scored and given away point to; the three furthest above, and the two furthest below, under the dashed line. Par: the runs the average
    batter makes coming in at the same place with as many wickets down{d.answers.several ? "; several formats are counted in average innings, so a Test hundred isn't worth more than a T20 one" : ""}.</p>
</>;

// ---------------------------------------------------------------- a side up close, a player up close (server/upclose.py)
export const balls = (d: InsightsPage): ReactNode => chartNote(d.side?.balls, <>Each ball is a match in the order played (click it to open it), with who it was against under it. The outlines are what your schedule (Fixtures) still has in the season being played: point at one for the
  chance of winning it. "Heading for" adds those chances up: a match you win 60% of the time counts as 0.6 of a win. With every season picked there's a row for each season instead of each competition.</>);

export const chance = (d: InsightsPage): ReactNode => chartNote(d.side?.chance, <>The figure under each side is how many times in a hundred {d.side?.team} would win, from the two team ratings (Elo) alone: no home ground, no
  form. How much a gap in ratings is worth is learnt from this career's own results in each competition. Point at a side for its rating and its place.</>);

export const left = (d: InsightsPage): ReactNode => chartNote(d.side?.left, <>The chance of winning each match is the one Opponent preview gives, from the team ratings (form, meetings and venue as far as they help). Easy: at least 60% of the ones with a winner; hard: 40% or less. A
  tournament's matches whose opponents aren't known yet count at {poss(d.side?.team)} usual in that format. "Expect about" adds the chances up.</>);

export const chains = (d: InsightsPage): ReactNode => chartNote(d.side?.chains, <>{poss(d.side?.team)} matches in the order they were played, whatever the format when several are ticked. A run is two or more wins, or two or more defeats, with nothing else between; a draw or a tie ends one, a match without a
  result doesn't. Each link is a match, with the badge of who it was against (point at it for the score, click it to open it). The broken link is the match that ended the run, and beside it is its player of the match.</>);

export const next = (d: InsightsPage): ReactNode => chartNote(d.side?.next, <>For every match straight after a win, how it went; the same after every defeat. With many of them it's a bar instead of badges. Under it, how many runs lasted one match, two, three and so on. The sentence compares how often they win after a win and after a
  defeat, and says so when the difference is no more than luck would make of so many matches (two standard errors). A real difference isn't only confidence: a side has good years and bad ones, so results come in spells.</>);

export const heroes = (d: InsightsPage): ReactNode => chartNote(d.side?.heroes, <>The ring is all of {poss(d.side?.team)} wins; {d.side?.heroes?.each ? "a slice for each, a player's own together" : "each player's slice is as big as the number they've won"}. A win is won by its player of the match, from the scorecard; grey is a win where the award went to the
  other side or wasn't given. The scale: pick two of the wins at random, and how often would they have different heroes? 0 is one player winning them all, the other end somebody else every time.</>);

export const places = (d: InsightsPage): ReactNode => chartNote(d.side?.places, <>The place is by rating (Elo), the same as Rankings: beating a strong side counts for more. The big number is now, green in the top quarter and red in the bottom half; beside it the side next above with the points to catch, and the one next below. A column for the place at the
  end of every season, the taller the better, gold when it ended at number one; the last one is now. The season picked above doesn't change it.</>);

export const pairs = (d: InsightsPage): ReactNode => chartNote(d.side?.pairs, <>The six batters (and all-rounders) with the most runs for {d.side?.team} this season and the six bowlers (and all-rounders) with the most wickets, each with the season before underneath. The label is the difference; “new” didn't play for them here the season before. They're totals, so
  fewer matches make fewer runs: point at a player for the innings behind both.{(d.ticked?.length ?? 1) > 1 ? " With several competitions ticked it's all of them added up, season by season from April to March." : ""}</>);

export const steps = (d: InsightsPage): ReactNode => chartNote(d.side?.steps, <>All {poss(d.side?.team)} runs off the bat, split by the place in the order they came from. The dashed step is the average side's share from the same place{(d.ticked?.length ?? 1) > 1 ? ", worked out in each competition and added up by the runs this side made there" : ""}. Green when it's more than the
  average side gets there, red when it's less: green in one place has to mean red in another, as the eleven add up to 100%. The three panels add the places up.</>);

export const given = (d: InsightsPage): ReactNode => d.side?.given && <><p>A free run is a wide or a no-ball. On the left, in red, those {poss(d.side.team)} bowlers gave away in each match; on the right, in green, those they were given. Byes and leg byes
  aren't the bowlers', so they aren't here.</p><p>All together: {d.side.given.gave} given away, {d.side.given.got} got, in {plural(d.side.given.rows.length, "match")}.</p></>;
export const ring = (d: InsightsPage): ReactNode => chartNote(d.side?.ring, <>Every run off the bat for {d.side?.team} in {d.side?.where}, a slice for each batter. A batter's group is the part of the order they've batted in most often (1 to 3, 4 to 7, 8 to 11), so all their runs are
  in one slice. Those left out of the lists are in “more”, and every slice says who it is when you point at it.</>);
export const night = (d: InsightsPage): ReactNode => d.side?.night && <><p>Every knockout game of the cup picked, the earliest first. The bars are the runs both sides made (in a Test or first-class game over both innings), all on one scale, and the side that went through is lit.</p>
  <p>The best with the bat is the highest score in one innings of that game, the best with the ball the most wickets in one innings' spell (the fewest runs when level), from either side. Balls left are counted in a full one-day or T20 chase, never in one shortened by rain.</p>
  <p>Without a cup picked it's the latest one {d.side.team} played a knockout game in.</p></>;

export const plan = (d: InsightsPage): ReactNode => chartNote(d.up?.plan as never, <>An innings has three stages: new at the crease (before 10), getting set (to 50; 30 in the T20s) and well set. For each one: how often they get there, how often they're out in it, and the way out that works on them more than it does on other top-order batters. “Real” is a
  way that comes up more often than luck would make it; the rest could be chance.</>);

export const situations = (d: InsightsPage): ReactNode => chartNote(d.up?.situations as never, <>The score they walked in at, from the fall of wickets, against every score a batter in the same place has walked in at in that competition: the worst quarter is in trouble, the best quarter on top, and the half between about level. The big figure is their average then, “others” the
  average batter's from the same place, and the label the difference (as usual, when it's no more than luck). “In at” is the usual score they came in at.</>);

export const wheel = (d: InsightsPage): ReactNode => chartNote(d.up?.against as never, <>The slices go round from the side they average the most against to the one they average the least. The dashed ring is their average overall{(d.ticked?.length ?? 1) > 1 ? "; with several competitions ticked, how far a slice reaches is against their own usual in the same ones" : ""}. Green is better than usual,
  gold about the usual, red worse; grey has fewer than {d.up?.against?.few} innings behind it.</>);

export const spellKinds = (d: InsightsPage): ReactNode => chartNote(d.up?.bowl?.kinds as never, <>Up: wickets. Across: runs an over{(d.ticked?.length ?? 1) > 1 ? ", as a share of the usual in the same competition" : ""}; the further left, the tighter. "Usual" is measured by those who are in a side
  to bowl for the wickets, and by everybody's bowling for the runs. Dots that would hide one another are moved up or down a little. Tap one for its match.</>);
export const spellBrings = (d: InsightsPage): ReactNode => chartNote(d.up?.bowl?.brings as never, <>Out of every innings they bowled: how many brought one wicket or more, two or more and so on. The white line is the same share for everybody who's in a side to bowl in the same competition
  {(d.ticked?.length ?? 1) > 1 ? " (several ticked: each innings by its own, then the average)" : ""}. Green: above it, gold: a haul of four or more, red: below it.</>);
export const whoAndHow = (d: InsightsPage): ReactNode => chartNote(d.up?.bowl?.whose as never, <>Every wicket the scorecards give to them alone, by where the batter came in and how they were out. The rows and columns add up to the totals.</>);
export const seasonUsual = (d: InsightsPage): ReactNode => chartNote(d.up?.bowl?.seasons as never, <>Runs given away ÷ wickets each season, beside the same for everybody in the same competition that season (over every season where one had under forty wickets). A season without a wicket has no figure and isn't shown.</>);

// ---------------------------------------------------------------- Insights: is this total enough?
/** The score asked about: runs, or a share of the usual total when several competitions are counted together. */
const asked = (d: InsightsPage) => `${d.score}${d.several ? "%" : ""}`;
export const board = (d: InsightsPage): ReactNode => d.board && <>
  <p>Every finished match in {d.board.label}, seen from the side that batted first: how often it won when its {d.what} was {asked(d)} or more,
    and how often when it was less. A draw counts as not won; a tie is left out, as in every win percentage. {LEFT_OUT}</p>
  {d.several ? <p>Each total is set against the usual first-innings total of its own competition, so a T20's and a Test's can be counted together: 100% is the usual, where
    the box opens; type any other share in the box above.</p>
    : <p>The box opens on the middle {d.what} here ({d.default}); type any other score in the box above.</p>}
  <p>Here: {d.board.line}. {d.board.res}.</p>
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

export const flags = (d: InsightsPage): ReactNode => chartNote(d.flags, <>Every finished match is a dot standing on the first-innings score, dots of about the same score on top of each other: green when the side that made it won, red when it lost
  {d.flags?.strips.some((x) => x.drawn) ? ", grey for a draw (which isn't a win)" : ""}. A tie is left out. {LEFT_OUT} The flags are the three totals above, from the curve through all of these matches; a total more than anybody has made has no flag.</>);

export const against = (d: InsightsPage): ReactNode => chartNote(d.against, <>Each pair of bars is the {d.what}s in that range: how often they won (won ÷ matches; a draw counts as not won, a tie is left out), split by the side bowling first. Teams are ranked by
  their win % in these matches, each counted as if it had already won 2 and lost 2 (so one win from one game isn't “strong”: that's 60%); the stronger half are those above the middle team. The small number is how many matches a bar rests on (one or two is
  a small sample); “–” means no match like it.</>);

// ---------------------------------------------------------------- Insights: score to aim for
export const aim = (d: InsightsPage): ReactNode => d.kind === "multi"
  ? gridNote(<>{poss(d.team)} first-innings total against each side, split by where it was played: the middle total in the games won, drawn and lost,
      with how many games in brackets. The first innings doesn't decide a multi-day match on its own (declarations, the follow-on and draws do), so
      this shows the totals that did instead of one target.</>, d.aim)
  : gridNote(<>For each opponent and each kind of ground, the total batting first that gives {d.team} an even game (wins half the time) and a 70%
      chance (wins seven times in ten). It's fitted to every finished game in the competition: the usual total batting first, how well {d.team} bowl,
      how well each opponent bats and how much home is worth, so a pair that has met only a few times still gets a figure; “few games” marks fewer than 10 behind it, and † a guess beyond the
      totals actually made here.</>, d.aim, extraOf(d.aim));

export const rings = (d: InsightsPage): ReactNode => chartNote(d.rings,
  <>{poss(d.rings?.who)} matches here split by whether they batted first or {d.rings?.multi ? "second" : "chased"}. The ring is how many of them they won (a drawn match is one not won; ties and matches without a result are left
    out), the white mark across it how many the usual side here wins that way. Each match shows the total that mattered: what they made batting first, {d.rings?.multi ? "or the first innings they faced" : "or what they needed"}.
    One way is called better only from ten points apart, and “only a lean” means luck alone could easily do it over so few matches. The totals underneath leave out games cut short by rain. Click a match to open it.</>);

export const groups = (d: InsightsPage): ReactNode => chartNote(d.groups,
  <>Each of {poss(d.team)} matches here in one of three groups by the other side's rating (Elo) just before it: rated above them; level with them or up to 60 below; more than 60 below. 60 points is a small gap, so that
    middle group is close to an even match. The big figures are won–lost (won–drawn–lost where matches are drawn). A no-result isn't rated. Click a match to open it.</>);

// ---------------------------------------------------------------- Insights: chase calculator, home, seasons
export const chase = (d: InsightsPage): ReactNode => <>
  <p>Worked out from every finished chase in this competition (with others of the same length beside them while there are few): how many runs the
    wickets in hand usually still add, set against the runs needed, and how big the target was to start with. The same sums make the win
    chance on every match page.</p>
  <p>The table shows the chance with one wicket more or less down, and how the real chases most like each one ended. The scorecards have no
    overs, so this is runs and wickets only.</p>
  {d.kpis ? <p>Here: {d.kpis.map((k) => `${k.k} ${k.v}`).join(" · ")}. {d.line}</p> : null}
</>;

export const home = (d: InsightsPage): ReactNode => chartNote(d.home,
  <>Each competition's finished matches at home grounds (no-results left out): the share won by the home side (the first-named team on the
    scorecard), the share won by the away side, and the rest (draws; a tie is left out). Games at neutral grounds, such as World Cups, are left out.
    Matches in brackets after each name.</>);

// ---------------------------------------------------------------- Insights: breakouts, fading
const improving = (d: InsightsPage): ReactNode => <>Each season is measured against its own usual, so a year when everyone scored more doesn't make everyone look better. Batters by the runs they add an innings,
  bowlers by the runs they save; all-rounders can be in both. They need {d.min} innings or more in {d.season} and as many before.</>;
export const stars = (d: InsightsPage): ReactNode => chartNote(d.stars, <>The dashed line is the usual player: a bar above it is better, one below it worse. The left bar is every earlier season here, the right one
  {" "}{d.season}; the big number is the step between them. {improving(d)}</>);
export const improved = (d: InsightsPage): ReactNode => chartNote(d.improved, <>Before and now under each name, the step between them on the right and as the line under the box. "Show all" opens up to ten of each. {improving(d)}</>);

export const fading = (d: InsightsPage): ReactNode => d.fading && <>
  <p>Your players this season clearly below their own earlier seasons here, on the same measure as the breakouts ({d.min}+ innings both ways).
    Drop: the change per innings (runs added batting, runs saved bowling).</p>
  {d.fading.note ? <p>{d.fading.note}</p> : <p>{d.fading.none}</p>}
  {d.fading.rows?.[0] ? <p>First row: {d.fading.rows[0].player} ({d.fading.rows[0].team}), {d.fading.rows[0].what}: {d.fading.rows[0].line}; suggested: {d.fading.rows[0].pick}.</p> : null}
</>;

// ---------------------------------------------------------------- Insights: innings by innings, career arc
export const innings = (d: InsightsPage): ReactNode => chartNote(d.innings,
  <>Runs per wicket in the 1st, 2nd, 3rd and 4th innings of every match here (all runs ÷ all wickets in that innings), with the change
    against the 1st. The harder it is than the first innings, the more cracks the pitch has and the darker it is; the hardest is in red. Point at a pitch for the average total and how often the side was all out.</>);

export const lead = (d: InsightsPage): ReactNode => gridNote(<>Every finished match with a first-innings lead, put in a band by the size of the
  lead (each side's first innings against the other's): how often the side that led won, drew and lost.</>, d.lead, extraOf(d.lead));

export const follow = (d: InsightsPage): ReactNode => gridNote(<>How often each situation came up (a follow-on enforced, a declaration) and how the
  side in that row did afterwards.</>, d.follow, extraOf(d.follow));

export const phases = (d: InsightsPage): ReactNode => chartNote(d.phases, <>Seasons with five innings or more count, at what each player is in the side for: an all-rounder is there twice. Their last two seasons, weighed by innings, against all the ones before (somebody with only two: their last against their
  first). Rising or fading means the change is bigger than luck alone usually makes it, going by how much one innings goes up and down here and how many they've played; the rest are holding. An empty place in the little bars is a season they hardly played. The two bright bars are the last two.</>);

export const arcChart = (c: NonNullable<InsightsPage["arc_charts"]>[number], note?: string): ReactNode => chartNote(c,
  <>For every player with two seasons in a row here, the change in their per-innings figure from one season to the next; those changes are
    averaged for each step (1st to 2nd season, 2nd to 3rd…) and added up from the 1st season. New players and those already playing when the
    career began are kept apart, because the second group may have played for years before it. Hover a point for how many players it rests on.</>,
  note ? <p>{note}</p> : null);

export const arcTable = (t: ArcTable, note?: string): ReactNode => <>
  <p>{t.title === "Your players against the usual curve" ? "Your players still in the side" : "Everyone still playing here"}: their own change since
    their first season here against the usual change over the same number of seasons. Their change and Usual are runs an innings (added
    batting, saved bowling); “ahead” means clearly better than the usual curve, “behind” clearly worse.</p>
  {note ? <p>{note}</p> : null}
  {t.rows[0] ? <p>First row: {t.rows[0].player}: {t.rows[0].line}</p> : null}
</>;

// ---------------------------------------------------------------- Analytics
export const means = (d: InsightsPage): ReactNode => gridNote("The usual first-innings total of each competition ticked, and what the share you typed comes to there.", d.means, extraOf(d.means));

export const rae = (d: AnalyticsPage): ReactNode => chartNote(d.rae,
  <>Each innings against what the average batter here made coming in at the same position with the same wickets down (0, 1, 2, 3–4, 5+); the
    differences added up over every innings. {d.par && d.par.boards.length > 1 ? "A board for each competition, with its five furthest above: the big figure is the runs above par, the small one how much more than par that is. A name in gold is on more than one board. All of them together, in average innings, are in the table underneath."
      : "The ten furthest above are on the boards: the big figure is the runs above par, the small one how much more than par that is."}</>);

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
    bowling figures, fewer extras, fewer wickets lost…) is compared between the two sides; the number is how many times in 100 the side that
    did better at it won (games level on it left out). 50 is a coin toss; the greener, the more it decides; ★ is what decides most in that competition. Test cards don't give dot balls. What you can't tell from it is which came first: sides that are winning also lose fewer wickets.</>);

const LUCK = "Deserved wins come from the share of all runs in its games that a team scored (per wicket in multi-day cricket), fitted to these games, out of the games one of the two sides won";
export const luck = (d: AnalyticsPage): ReactNode => chartNote(d.luck, <>{LUCK}{(d.ticked?.length ?? 1) > 1 ? ", each competition apart and then added up" : ""}. The figure is matches won minus matches deserved. Only matches one of the two sides won are counted: a draw or a tie was nobody's to win, so it's nobody's luck.
  Sides with hardly a match stand last in the middle.</>);
export const dial = (d: AnalyticsPage): ReactNode => chartNote(d.dial, <>{LUCK}. The needle is the side you pick: right of the blue part it has won more than one match more than it deserved, left of it more than one fewer. The lists are the four furthest each way, of the sides with enough
  matches.</>);

export const winners = (d: AnalyticsPage): ReactNode => d.winners?.lines ? chartNote(d.winners.lines as never,
  <>Every win of {d.winners.team} here with its player of the match (from the scorecard) and what they did; each player's bar is how many of those
    wins they were player of the match in.</>) : undefined;

export const mwTable = (d: AnalyticsPage): ReactNode => gridNote(<>In every win, the winning side's player with the most impact ({POINTS}); Wins is how often each player was that, and the share is out of their team's wins. No fielding
  counts. Your teams are highlighted.</>, d.table);

export const leans = (d: AnalyticsPage): ReactNode => gridNote(<>For every team, the player whose good days change its results most (5 good days and 5 quiet ones at least; fewer only where nobody in the side
 has as many): the team's win % when they fired ({d.leans_head?.match(/\(([^)]*)\)/)?.[1] ?? "a big score or a haul"}) against when they didn't. Gap: the
  difference in points. Your teams are highlighted.</>, d.leans);

export const styles = (d: AnalyticsPage, which: "bat" | "bowl"): ReactNode => chartNote(which === "bat" ? d.bat as never : d.bowl as never,
  which === "bat"
    ? <>Each dot a batter with {d.least ? `${d.least}+ balls faced` : `enough balls faced: ${d.least_said}`}: across is average, up is strike rate. The four kinds meet at the average batter
        {d.least ? " here" : " of the same formats, so 120 is a fifth better than usual"}. Named: the six with the most runs, and your team's three with the most; your team's dots are gold. Dots at the very edge are further out than the chart goes. Point at one for its figures.</>
    : <>Each dot a bowler with {d.least ? `${d.least}+ balls bowled` : `enough balls bowled: ${d.least_said}`}: across is economy, the cheaper the further right; up is balls per wicket, the fewer the higher, so the best are at the top right. The four kinds meet at
        the average bowler {d.least ? "here" : "of the same formats, so 80 is a fifth better than usual"}. Named: the six with the most wickets, and your team's three with the most; your team's dots are gold. Point at one for its figures.</>);

export const boom = (d: AnalyticsPage): ReactNode => chartNote(d.boom, <>Each batter with 8 innings or more is in one box: how often they were out for under 10, and how often they made a big score, each better or worse than the middle batter{d.boom?.several ? " of the same competitions, format by format" : ""}. The
  figure beside a name is what puts them there: their share of big scores in the top two, of failures in the bottom two{d.boom?.several ? ", as points more or fewer of every 100 innings than that batter" : ""}. A not out under 10 isn't a failure.</>);

export const boomTable = (d: AnalyticsPage): ReactNode => gridNote("The same batters as the chart, the first 25, with their type.", d.boom_table, extraOf(d.boom_table));

export const form = (d: AnalyticsPage): ReactNode => gridNote(<>Players with 12+ innings: runs per innings in their last 8 against all their
  innings before. Strength is the gap measured in the player's own usual ups and downs (how much their scores vary), so a steady player's jump
  counts for more than a streaky one's.</>, d.form, extraOf(d.form));

export const toss = (d: AnalyticsPage): ReactNode => d.toss && <>
  <p>How often the side batting first won the decided games here{d.season ? ` in ${d.season}` : ""}. A clear edge is further from even than
    luck alone nearly ever takes that many games; a slight edge is one luck gives now and then; anything less is no real edge. In multi-day cricket it compares batting first with batting second.</p>
  <p>Here: {d.toss.verdict}. {d.toss.line}</p>
</>;

export const beside = (d: AnalyticsPage): ReactNode => chartNote(d.beside,
  <>The bright bar is how many of their matches {d.beside?.team} have won batting first, and batting second; the grey one under it is how many everybody has won that way
    {(d.ticked ?? []).length > 1 ? " in the same competitions, each counted as often as they have played in it" : " here"}. The box says what to do at the toss by their own record: from ten points apart, and how far to trust it (a clear difference, a slight edge, or only
    a lean that luck could easily give over so few matches). Pick any side above.</>);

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
