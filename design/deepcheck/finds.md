# What the deep checks found (from 24 December, 23:10 IST)

Every find: what was wrong, where, how many times in the owner's career when it was counted, what was done, and the test that keeps it right. "To do" until it's put right.

| No. | Check | What was wrong | State |
|---|---|---|---|
| 1 | 53 | Player → Batting, Where the runs come from: the line under the chart rounded the share by itself ("fours: 2,160 (47%)") and the ground beside it said 46% | right: `server/playerlook.py`; `tests/test_player_charts.py` (the ground) |
| 2 | 11 | Player → Batting, golden ducks: a run out without facing a ball was counted as one (67 times in the career) | right: `ccstats/analysis.py`; `tests/test_analysis.py` |
| 3 | 73 | Teams → Overview, Discipline: with several formats ticked, extras a match were compared across sides that play different formats (England "+60%, 24 of 25" beside sides that only play T20Is) | right: each format against its own usual, your side always among the twelve; `server/teampage.py`; test to write |
| 4 | 73 | Teams → Overview, the table of every team: runs a wicket and run rates across different mixes of formats | right: % of the usual in each; test to write |
| 5 | 73 | "In trouble" was judged by three different rules on three pages, one of them the same number for every format | right: one rule, the lowest quarter of this career's own scores at that wicket in that competition (`ccstats/walkin.py`); `tests/test_round9_numbers.py` |
| 6 | 12 | When a wicket falls with the last ball of an innings, a stand of 0 that nobody batted in was added for the next wicket (427 innings) | right: `ccstats/partnerships.py`; test to write |
| 7 | 40, 73 | Compare, the fight card: the owner's player in blue and the other in gold | right: `server/comparepage.py`, `web/src/kit/insights.tsx`; test to write |
| 8 | 40, 72 | Record books, Record timeline: the holders of a team record have no logo | right: `server/leaderspage.py`; test to write |
| 9 | 52 | Teams → Overview, Who carries the team: "29904" without its comma | right: `server/teampage.py`; a check for every sentence to write |
| 10 | 77 | **The owner's find:** "Runs above average 721.6" on the fight card: a whole career's total read like something above an average of 37.5. And it counted speed only: staying in was worth nothing (M Gates, who averages 33.7 where 21.4 is usual, got 0.9 an innings), though a bowler's wickets count in "runs saved", and Team v team's own chart counted both | right: "Runs added", one rule for the whole site (`stats.UsualBatter`, `stats.runs_saved`): against the usual batter in the same place in the order, a wicket kept worth 8 runs in a T20 and 14 in a one-day game; on the fight card for each innings, the total small beside it. Tried on 3,853 matches: it says the total batting first better than speed alone did (r .232 against .207 in T20s, .255 against .246 in one-day games) and the winner too (.239 against .210; .258 against .253); tests to write |
| 11 | 77 | Who's fading and "ahead of the usual curve": fixed bars of 2 to 10 runs an innings called 34% of Test bowlers fading and 4.5% of one-day batters | right: by how much an innings goes up and down in this career (`arc.wobble`) and how many they've played: about the same share in every format; tests to write |
| 12 | 77 | Career arc: a player whose latest season lies past the end of the usual curve was measured at one season and set against another | right: `ccstats/arc.py`; test to write |
| 13 | 36, 11 | **A crash:** two pages asked for in the same moment could stop one with "dictionary changed size during iteration" (once in 13,000 pages) | right: all five places of its kind (`ccstats/few.py`, `bygroup.py`, `keep.py`, `server/cache.py`, `playerpage.py`, `styleguide.py`, `catalogue.py`); `tests/test_many_at_once.py` |
| 14 | 77 | Several formats ticked: what a figure is was said for the most common one only ("Chases finished" gone when Tests are the most) | right: `stats.stat_definitions`; test to write |
| 15 | 77 | Fight card, "The clearest round": a figure round nought was always the clearest, whatever the gap ("+2% to +0%") | right: `server/comparelook.py`; test to write |

Looked at and left: MAX_SOLUTIONS in `ccstats/partnerships.py` (the first 400 orders of dismissals were enough; never once named a wrong pair, now all 1,024 there can be are looked at).
