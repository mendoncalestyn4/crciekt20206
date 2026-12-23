# Bowlers in bowling, batters in batting: every place that judges players (23 December)

The owner's rule: "the bowlers get bowlers stats only". What a player is in a side for is worked out once (`ccstats/whatfor.py`): a **bowler** is said in
wickets, average and economy, a **batter** in runs, average and strike rate, an **all-rounder** in both. The other half of anybody is said only when it was
really something (a fifty by a bowler, three wickets by a batter; over a series 150 runs or eight wickets). A player's own Batting tab still shows a bowler's
batting: that is what the tab is for.

| Place | What it does | A bowler | A batter | An all-rounder |
|---|---|---|---|---|
| My team: squad, marks after a series, who to bring in, depth | form, marks, suggestions | wickets | runs | both |
| My team: season projections; Records: on pace for | where they'll end up | wickets only | runs only | in both lists |
| My team → Scouting, Inbox "Keep / Bring in" | struggling, who could come in | average and economy | average and strike rate | what they're worse at |
| Inbox: hot streaks, lean spells, dry spells | form | wickets | scores | both |
| Fixtures: players to watch, suggested side, goals | who to look at | wickets | runs | both |
| Player page: tags, card, ratings, scout report, best format, form | describes them | bowling | batting | the better of the two, and both |
| Series marks, team of the series, most improved | marks out of 10, what they did | wickets | runs | both |
| Seasons: award tables, Season review, team of the year | who did best | by their wickets | by their runs | by both together |
| Match page and match plan: in form, must prove themselves, last time, new faces | who to watch | wickets | runs | both |
| Opponent preview: key batters / best and weakest bowlers | who to get early, whom to go after | in the bowlers' list only | in the batters' list only | in both |
| Suggested eleven, XI lab, Knocking on the door | what they're worth, who for whom | runs saved, a bowler for a bowler | runs added, a batter for a batter | both, and like for like |
| Planner: batting order, bowling plan, the fringe on plain averages | who for what | bowling plan | batting order | both |
| Player stories: form guide, win when they fire, under pressure, series starters, settling in, early and late, debut classes, match impact | who does what when | bowling lists only | batting lists only | both lists |
| Analytics: runs above expected, fair averages, style maps, boom or bust, is the form real, match-winners | judged against the usual | bowling lists only | batting lists only | both lists |
| Insights: breakout players, career arc, next landmark | who has got better, what's next | wickets | runs | both |
| Leaders: Stat by stat, Rankings, Hall of fame | the best at one thing | bowling figures | batting figures | also all-round |
| Teams: who carries the team, squad in and out, then and now, team leaders | a side's players | share of the wickets (runs only from a tenth of the side's) | share of the runs | both |

Checked by `tests/test_in_their_own_terms.py`: what each player is in a side for counted again, and every row of every table of every page and tab read for a
bowler given batting figures or a batter bowling ones where a list judges, ranks or suggests.
