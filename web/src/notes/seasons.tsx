// The Information button's notes of the Seasons pages' picked charts (30 December): the road to the cup (63A), who wins the title (56F) and the road to the trophy (56G).
import type { ReactNode } from "react";
import type { CompPage, ReviewPage } from "../api";
import { plural } from "../format";

export const road = (d: CompPage): ReactNode => { const r = d.knockouts?.road; return <>
  <p>{`The knockout games of the ${d.event} ${d.season}. The final is in the middle under the cup; beside each side in it hangs the game that brought them there, and beside that one the games before it. In a play-off week a side can lose Qualifier 1 and still come back through Qualifier 2: the words under the picture say who did.`}</p>
  <p>The side that went through is lit. That's the winner, or in a drawn or washed-out knockout the side the rules sent on. The gold line is the way the winners of the cup went. "Was the best" is the player of the match on the scorecard. Balls left are counted in a full one-day or T20 chase, never in one shortened by rain.</p>
  {r ? <p>{plural(r.games, "game")} on it. Click one for its scorecard.</p> : <p>Click a game for its scorecard.</p>}</>; };

export const whoWins = (d: CompPage): ReactNode => { const t = d.race?.race?.title; return <>
  <p>{`The ${d.event} ${d.season} on the match day you pick: slide, or step with the two arrows. The bar on top is the whole title, shared out by each side's chance of it that evening. Gold is the side picked in "Team in colour".`}</p>
  <p>Under it a row for each side: its chance that evening, the line of its chances from the first match day, the best it ever had, how far it moved since the match day before, and what moved it: its own game that day, or the biggest of the others' when it didn't play. "Out" is said only when nothing in the games left can bring it back.</p>
  <p>The chances come from playing the rest of the season out 4,000 times, on every match day again, the knockouts too. So a move of one point can be luck of the draw, and is shown as no real move.</p>
  {t && t.plate > 0 && <p>{`The plate group's ${t.plate} sides play for a final of their own, so they aren't in this race.`}</p>}</>; };
export const trophyRoad = (d: CompPage): ReactNode => { const r = d.race?.race?.road; return r && <>
  <p>{`${r.team} in the ${d.event} ${d.season}, one stop for each game they played. The number in the ring is their chance of the title after that match day; the road climbs and falls with it. Pick another side under "Team in colour".`}</p>
  <p>The green and red figures between two stops say how far the chance moved from one to the next. Other sides' games in between count in it too, so a side can win and still slip back. The sentence under the picture goes by the match day alone.</p>
  <p>Click a game for its scorecard.</p></>; };

const HOW: Record<string, string> = { ipl: "IPL MVP points: 3.5 a wicket, 1 a dot ball, 2.5 a four and 3.5 a six, without the fielding the IPL counts too.", impact: "Impact points: the match impact of the Player stories page, added up over the season." };
export const mvpBoard = (d: ReviewPage): ReactNode => { const m = d.mvp?.mvp; return m && <><p>{`${HOW[m.points]} Gold is what a player did with the bat, blue with the ball; the last figure is their points a match.`}</p>
  <p>Overs that cost more than usual take impact points off: the hatched red piece at the end of a bar is what that player's bowling (or batting) took off the rest.</p>
  <p>The first ten are shown, "Show all" opens the first fifteen. A gold ring marks your team's players. A name that plays for two teams in one season is two players.</p></>; };
export const mvpThree = (d: ReviewPage): ReactNode => { const m = d.mvp?.mvp; return m && <><p>{`${HOW[m.points]} The first list ranks what each did with the bat alone, the second what they did with the ball alone.`}</p>
  <p>With both: players who got at least a third of their points from each, ranked by all their points together. All the bars are on one scale.</p></>; };
