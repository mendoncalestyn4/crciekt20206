// What each number is, for Team v team's picked charts (the ⓘ beside each title), with this page's own numbers.
import type { AddedT, DuelsT, TossT } from "../api";
import { plural, rnd } from "../format";

const pc = (v: number | null) => (v == null ? "–" : `${rnd(v)}%`);
const way = (x: { won: number; decided: number; pct: number | null }, how: string) => (x.decided ? `${x.won} of ${x.decided} ${how} (${pc(x.pct)})` : `none ${how} yet`);
export const toss = (t: TossT) => <><p>For each format, how many of the games with a result were won batting first and batting second (a draw is a game not won; ties and no-results are left out). The dashed mark is how often every side there wins that way.</p>
  <p>One way is called better only from 5 games each way, when it's 5 points or more ahead and more than luck alone would usually make of so many games.</p>
  <p>{t.rows.map((r) => `${r.section}: ${way(r.first, "batting first")}, ${way(r.second, r.multi ? "batting second" : "chasing")}`).join(" · ")}.</p></>;
export const duels = (d: DuelsT) => <><p>{plural(d.bat.length, "batter")} and {plural(d.ball.length, "bowler")} a side, most runs and most wickets first, each against the one opposite. The better average wins the duel{d.one ? "" : "; with several formats together it's how much better than the usual average in each (+20% is a fifth better), so nobody gains from playing more of one"}.</p>
  <p>Batters are here for their runs and bowlers for their wickets; all-rounders can be in both. With the bat {d.score_bat[0]}–{d.score_bat[1]}, with the ball {d.score_ball[0]}–{d.score_ball[1]}.</p></>;
export const boards = (d: DuelsT) => <><p>The same players on two scoreboards. The two boxes beside a name are {d.heads.bat[0]} and average for a batter, {d.heads.ball[0]} and average for a bowler; gold when it's better than the player's on the same row of the other board.</p></>;
const how = (many: boolean) => <><p>With the bat, runs added against the usual batter in the same place in the order: in multi-day cricket the runs, less the usual average there for every time out; in a one-innings game the runs, less what's usual off the balls they faced, and a wicket kept or lost more than usual counts too. With the ball, runs saved against the usual bowler here, wickets counted in runs.</p>{many ? <p>Several formats: each against its own usual, then added up.</p> : null}</>;
export const best = (many: boolean) => <>{how(many)}<p>Batters and all-rounders with the bat, bowlers and all-rounders with the ball. The label is the whole side added up, everybody counted.</p></>;
export const sum = (d: AddedT, many: boolean) => <>{how(many)}<p>Everybody who played for either side here, {plural(d.together.length, "player")}: the two added together, the most first.</p></>;
