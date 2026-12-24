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
| 16 | 11, 77 | "Win %" was worked out two ways: out of every match played (a tie or a washout counted as not won), and out of those won, lost or drawn | right: one rule, `stats.win_pct`; `tests/test_deep_finds.py` (24) |
| 17 | 53 | Record lists, the nearest miss: counted in runs whatever the record ("Most chases finished: 16 by A Kureshi (1 run short)") | right: each list its own unit (`seasonal.NEAR_UNIT`); a test that every list, a new one too, has one |
| 18 | 53, 77 | Match plan: a record against a side didn't say which matches it was out of, and left out what the player did for an earlier side | right: said beside each, and every side they've played for counts; tests (26, 27) |
| 19 | 53 | Series momentum: "level at 1–1, the side named first won 55%" said nothing to anybody | right: told for the side at home; test (28) |
| 20 | 52 | Signs, commas and "−0" put in by hand in 40 places | right: `stats.signed_num`, `plain`, `num`, `counted` everywhere; `tests/test_deep_finds.py` |
| 21 | 77 | Somebody never out in a group was given their runs as an average (a 43* read "average 43") in seven places | right: `stats.average`: none, shown "–"; tests (29) |
| 22 | 77 | Lists of players led by three lucky innings ("+864%" after a hundred, in clutch games, in a tight spot) | right: how many innings a list asks for comes from the career itself (`stats.enough`); tests |
| 23 | 77 | A place in the order few have batted at was measured against everybody: a new competition's number eleven marked down for not being the average batter | right: thin places go together with their neighbours (`stats.places_together`, `batterlook.Every.rate`); tests |
| 24 | 77 | "Best when drawn: 294.0 (+546%)" from two innings; "Best format: 1,256% better" from two matches | right: a best and a worst only from parts with enough innings (`playerpage.fair_parts`), and said "so far" with few; tests |
| 25 | 77 | Preview and Fixtures: "Pick" from two innings right beside "could be luck" | right: a pick (or a think again) only when it's more than luck, the same on both pages (`round9.picks`); test |
| 26 | 77 | A strike bowler called from one spell | right: five spells and five wickets; test |
| 27 | 11, 53 | The biggest swing of a match left out its last stretch (a chart that ended with 81 points named one of 40) | right: `winprob.THE_END`; test |
| 28 | 52 | Hyphens in ranges and figures ("1-2", "3-67") in 566 places | right: "1–2", and "3/67" for bowling, everywhere; `tools/deepcheck/words.py` looks for them |
| 29 | 53 | "Less run than usual" (of quick runners), a usual average shelved as "Enjoys them", a lead of "0–49" | right; tests |
| 30 | 3, 11 | **A tie still counted as "not won"** in the recipe, the map, the toss, the chases, the totals that win, since the last cup, the best season, follow-ons, home advantage, what happens next, the three totals, the first-innings leads (called a draw) and the hosts' record | right: all by the one rule; a test turns four wins into ties, then into washouts, and compares every share of matches won on every tab of Team, Insights and Analytics |
| 31 | 4 | Teams → thrashings: a tie settled by a super over was a win there and a tie in the record above it (103 against 102) | right: a tie; test |
| 32 | 4 | Teams → Eras: "won, lost, the rest" left the washouts out (39 matches, 38 told) | right: won–drawn–lost, tied, no result; test |
| 33 | 52 | "They are 6 of 10, their best was 1"; "Batted first / Chasing / Batting second" | right: "6th of 10 … 1st"; "Batted first / Chased / Batted second" |
| 34 | 4 | Competitions, league table: "Won batting 1st" and "Won chasing" didn't add up to the wins (a super-over win was in neither), and a washout counted as a chase | right: they add up to the wins, and to the matches with a result; test |
| 35 | 18, 53 | Competitions, bilateral one-day records: "ordered by wins, then fewest defeats" went by net run rate first | right: the words' order; test |
| 36 | 4 | Competitions → Tournament: a washout was in no column (P 14, 13 told), and a super-over tie was a tie there and a win in the league table | right: the same record on both tabs; test |
| 37 | 53 | Competitions, series: Player of the Series explained by the rule before 23 December; a "Drawn" column that is always 0 in one-day cricket, and nothing said of ties and washouts | right: the points rule; "Not won: 1 drawn", "1 tied, 1 no result" |
| 38 | 12 | An innings where a batter left hurt had no names for any of its stands, though those before they came in are certain (324 stands) | right: `ccstats/partnerships.py`; test. Who batted together was worked out again by another method in all 116,317 stands: 0 different |

Looked at and left: MAX_SOLUTIONS in `ccstats/partnerships.py` (the first 400 orders of dismissals were enough; never once named a wrong pair, now all 1,024 there can be are looked at).
