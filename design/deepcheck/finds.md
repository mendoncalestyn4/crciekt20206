# What the deep checks found (from 24 December, 23:10 IST)

Every find: what was wrong, where, how many times in the owner's career when it was counted, what was done, and the test that keeps it right. "To do" until it's put right.

| No. | Check | What was wrong | State |
|---|---|---|---|
| 1 | 53 | Player → Batting, Where the runs come from: the line under the chart rounded the share by itself ("fours: 2,160 (47%)") and the ground beside it said 46% | right: `server/playerlook.py`; `tests/test_player_charts.py` (the ground) |
| 2 | 11 | Player → Batting, golden ducks: a run out without facing a ball was counted as one (67 times in the career) | right: `ccstats/analysis.py`; `tests/test_analysis.py` |
| 3 | 73 | Teams → Overview, Discipline: with several formats ticked, extras a match were compared across sides that play different formats (England "+60%, 24 of 25" beside sides that only play T20Is) | to do |
| 4 | 12 | When a wicket falls with the last ball of an innings, a stand of 0 that nobody batted in was added for the next wicket (427 innings) | to do |
| 5 | 40, 73 | Compare, the fight card: the owner's player in blue and the other in gold | to do |
| 6 | 40, 72 | Record books, Record timeline: the holders of a team record have no logo | to do |
| 7 | 52 | Teams → Overview, Who carries the team: "29904" without its comma | to do |

Looked at and left: MAX_SOLUTIONS in `ccstats/partnerships.py` (the first 400 orders of dismissals were enough; never once named a wrong pair, now all 1,024 there can be are looked at).
