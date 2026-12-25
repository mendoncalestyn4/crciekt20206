# What the deep checks found (from 24 December, 23:10 IST)

Every find: what was wrong, where, how many times in the owner's career when it was counted, what was done, and the test that keeps it right. "To do" until it's put right.

| No. | Check | What was wrong | State |
|---|---|---|---|
| 1 | 53 | Player → Batting, Where the runs come from: the line under the chart rounded the share by itself ("fours: 2,160 (47%)") and the ground beside it said 46% | right: `server/playerlook.py`; `tests/test_player_charts.py` (the ground) |
| 2 | 11 | Player → Batting, golden ducks: a run out without facing a ball was counted as one (67 times in the career) | right: `ccstats/analysis.py`; `tests/test_analysis.py` |
| 3 | 73 | Teams → Overview, Discipline: with several formats ticked, extras a match were compared across sides that play different formats (England "+60%, 24 of 25" beside sides that only play T20Is) | right: each format against its own usual, your side always among the twelve; `server/teampage.py`; tests (three sides as good as each other in different mixes read level) |
| 4 | 73 | Teams → Overview, the table of every team: runs a wicket and run rates across different mixes of formats | right: % of the usual in each; the same test |
| 5 | 73 | "In trouble" was judged by three different rules on three pages, one of them the same number for every format | right: one rule, the lowest quarter of this career's own scores at that wicket in that competition (`ccstats/walkin.py`); `tests/test_round9_numbers.py` |
| 6 | 12 | When a wicket falls with the last ball of an innings, a stand of 0 that nobody batted in was added for the next wicket (427 innings) | right: `ccstats/partnerships.py`; tests (every stand had two batters in it) |
| 7 | 40, 73 | Compare, the fight card: the owner's player in blue and the other in gold | right: `server/comparepage.py`, `web/src/kit/insights.tsx`; test |
| 8 | 40, 72 | Record books, Record timeline: the holders of a team record have no logo | right: `server/leaderspage.py`; test |
| 9 | 52 | Teams → Overview, Who carries the team: "29904" without its comma | right: `server/teampage.py`; a test reads every sentence of every page (numbers in the middle of a sentence have their comma) |
| 10 | 77 | **The owner's find:** "Runs above average 721.6" on the fight card: a whole career's total read like something above an average of 37.5. And it counted speed only: staying in was worth nothing (M Gates, who averages 33.7 where 21.4 is usual, got 0.9 an innings), though a bowler's wickets count in "runs saved", and Team v team's own chart counted both | right: "Runs added", one rule for the whole site (`stats.UsualBatter`, `stats.runs_saved`): against the usual batter in the same place in the order, a wicket kept worth 8 runs in a T20 and 14 in a one-day game; on the fight card for each innings, the total small beside it. Tried on 3,853 matches: it says the total batting first better than speed alone did (r .232 against .207 in T20s, .255 against .246 in one-day games) and the winner too (.239 against .210; .258 against .253); tests to write |
| 11 | 77 | Who's fading and "ahead of the usual curve": fixed bars of 2 to 10 runs an innings called 34% of Test bowlers fading and 4.5% of one-day batters | right: by how much an innings goes up and down in this career (`arc.wobble`) and how many they've played: about the same share in every format; test |
| 12 | 77 | Career arc: a player whose latest season lies past the end of the usual curve was measured at one season and set against another | right: `ccstats/arc.py`; test |
| 13 | 36, 11 | **A crash:** two pages asked for in the same moment could stop one with "dictionary changed size during iteration" (once in 13,000 pages) | right: all five places of its kind (`ccstats/few.py`, `bygroup.py`, `keep.py`, `server/cache.py`, `playerpage.py`, `styleguide.py`, `catalogue.py`); `tests/test_many_at_once.py` |
| 14 | 77 | Several formats ticked: what a figure is was said for the most common one only ("Chases finished" gone when Tests are the most) | right: `stats.stat_definitions`; test (`tests/test_worth_in_runs.py`) |
| 15 | 77 | Fight card, "The clearest round": a figure round nought was always the clearest, whatever the gap ("+2% to +0%") | right: `server/comparelook.py`; test |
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
| 27 | 11, 53 | The biggest swing of a match left out its last stretch (a chart that ended with 81 points named one of 40): wrong in 691 matches of the 5,361 | right: `winprob.THE_END`; test |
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
| 39 | 73, 77 | "The usual" of a thin place in the order was one innings' own figure when it was looked at innings by innings (a number eleven's usual fourth innings) | right: the places beside it go with it there too (`ccstats/byinnings.py`); test |
| 40 | 3, 40 | A player's five greatest matches (30G): a tied one, or one without a result, was marked as a draw | right: T and NR; test |
| 41 | 4 | Coach's handbook: a tie after a follow-on was counted as a defeat for the side that enforced it | right: `ccstats/handbook.py` |
| 42 | 11, 64 | "b Hasan" in a side with both A Hasan and H Al Hasan was left as "H Al Hasan or A Hasan" (41 wickets), though the game prints a surname whole ("b Al Hasan" all 1,003 times) | right: `parser.resolve_candidates`; test |
| 43 | 52 | The player's card: the best of the last ten innings had lost its * when not out | right; test over every player |
| 44 | 53 | A headline read "129 and 5 set up a 15-run win" | right: a second score under 20 is left out; test |
| 45 | 53 | "1 time", "Best their side batted first" | right: once, twice, 3 times (`stats.often`); "Best when their side batted first" |
| 46 | 63 | **A bowler's bad series was marked on a few runs with the bat**: "1 wkt at 220.0" beside a mark made by 57 runs (1,333 of 33,821 marks) | right: a bowler is marked on the bowling and a batter on the batting, the other half only when it was good and better (`marks._marked_on`); test |
| 47 | 63, 53 | "Best match" of such a series was a batting one for 860 bowlers ("1 of Australia's 281"); and a batter run out without facing a ball "did little" | right: the best match, the line and the mark all speak of the same half; test over every series |
| 48 | 63 | **The rankings lost most of their players every 2 January**: "the last two seasons" was then a year and a day (ODI batters, 2 January 2029: 57 ranked, about 170 the day before), and somebody was No. 1 only because the rest were gone; on a league's opening day only the two sides who had played had anybody ranked | right: two seasons are two years (`ranking._inside`): 141 that day; tests. The whole list was worked out again by separate code: every competition, batting, bowling and all-round, the list and the history: 154,580 figures, 0 different |
| 49 | 35, 7 | **A crash:** Insights → Innings by innings, when a career's only fourth innings was won without losing a wicket (3 of 569 made-up careers; it could happen on the first evening of a new one) | right: it's left out and said; test. And several competitions together called it "0%" |
| 50 | 7 | **A drawn final settled on run rate had no champion** on My team, gave no "Title won!", no cup in Fixtures, and was the winner's "first super-over win" (one final in the owner's career) | right: one rule, `stats.went_to`; test |
| 51 | 7, 64 | A follow-on in such a final kept the printed order, so the third innings, the chase and the declaration were the wrong side's | right: `parser._fix_follow_on`; tests |
| 52 | 77 | Insights, the three totals to aim for: with few games far too sure (159 even, 176 nine in ten; 328, 328 and 329 in a made-up league), or 1,292 to be nearly home | right: how steeply winning goes with runs leans on every competition of its length (measured: nearly all that sets two apart is luck), and more than anybody has made is said "612+"; tests |
| 53 | 63 | Two players with the same average impact, or the same season's points, could get two places (the last digit of a sum) | right: `.round(7)` before a place is given; `tests/test_everybody_twice.py`: a career in which everybody has a double who played the same matches in the opposite order, every place on every player's page the same for both |
| 54 | 68 | The site's own number check would have called a rain-ruined drawn final a tie, and listed a problem that isn't one | right: `ccstats/secondcount.py`, `server/numbercheck.py` |
| 55 | 77 | Preview, your best XI v them: strike rate 0 for somebody run out without facing a ball | right: "–" |
| 56 | 7, 63 | **Stat by stat with several formats ticked** ranked averages, strike rates, economy and shares with everything thrown together (whoever plays Tests led on average), though its title said "each against its own average" | right: each against its own usual, added up; what's only counted stays a count; the title says which; tests |
| 57 | 77 | Its opening minimum was 60 balls whatever had been played: the best ODI average of all was 255.0, from two innings | right: it goes by this career (the balls in a third of the innings one player in six has had: 250 in ODIs now); test |
| 58 | 63 | The finishing list named two level players 1st and 2nd, and "find a player" gave a place the chart beside it didn't | right: level ones share it; tests |
| 59 | 68 | The site's own number check listed one of two players of the same printed name as a problem when only one of them had bowled | right: `ccstats/secondcount.py`; test |
| 60 | 37, 63 | **A crash:** Stat by stat → Bowling → Stands broken with one season picked was an error in place of the page (the version of 24 December has it) | right: the change since the season before is taken from the same table; a test asks for every figure with nineteen sorts of pick |
| 61 | 7, 63 | "Chases finished" with ODIs and T20Is ticked: "Fewer than three batters qualify" (426 do) | right: how often a chase is usually seen home was never worked out; test |
| 62 | 63 | "Stands broken" left out home or away, which innings, against whom, and wins or defeats: a bowler's stands "in wins" were those of every match | right: under every pick; the usual is everybody's there, as for every other figure; test |
| 63 | 77 | "Bottom 0%" for the last of more than a hundred, and every "bottom" share a point low; 12th of 25 was "top 49%" | right: rounded up on both sides (`deep.top_text`); tests at 25, 300 and 430 players |
| 64 | 77 | With "Anyone" as the minimum, players who were never in to bat were among the worst, with 0 | right: only those with an innings; test |
| 65 | 63 | Level players stood in the order of the last digit of a sum, not of the rule (fewer balls first) | right in the ranking, the three charts under it and the share of players beaten; test. Stat by stat with 2,000 picks at random, 1.3 million figures: 0 different |
| 66 | 7 | Team v team, the tale of the tape with several formats ticked and a ground picked: "Win % batting first" and "chasing" counted every ground | right: `teamplay.bat_first_table(…, venue)`; test |
| 67 | 77 | Teams → Squad, the best eleven: "0 wkts at nan, SR nan" for the best of those left without a wicket yet, and an average for somebody never out | right: "no wicket yet, 51 runs given away", "without being out"; test |
| 68 | 7 | League table, places moved: everybody was "new" when the games of the days before fell into groups of who had met whom | right: the same table as it stood then (`tables.league_tables(…, groups)`), on the match report too; test |
| 69 | 4, 7 | A super over's winner had won the match on the Season calendar, in its tallies and on the year's poster, and tied it on every other page | right: a tie in every record (`fixtures._outcome`), a win only in a series' score, a points table and a goal of wins (`fixtures._counted`); test |
| 70 | 37 | **A crash:** Stories → Heroes in defeat with several competitions ticked and a season only one of them was played in | right: a season is about the competitions played in it; a test asks for every tab of four pages that way |
| 71 | 35, 37 | **A crash:** Teams → How they win, chasing by target, for a competition of long cricket without a last innings | right; see 74 |
| 72 | 15, 77 | Fight card: two that read the same ("2.5×" and "2.5×") had a winner | right: `stats.as_read`; test |
| 73 | 7 | "Who did the work" with several formats: a washout weighed as much as a match | right: only games with a ball bowled; test |
| 74 | 35, 37 | **A crash:** Insights → The captain's handbook for a competition without a last innings (9 of 1,332 careers of three matches) | right, and its whole kind: a table made of no rows had no yes/no columns, so picking rows by one picked columns. They have their types; `tools/deepcheck/tripwire.py` stops at the very place in every test and every random click |
| 75 | 35, 37 | **A crash:** Stories → Pairs for a competition whose only games had no stand in them | right: the same kind (`partnerships.TYPES`); test |
| 76 | 77 | Analytics → Luck: "won 0 of 0, expected nan" for a side with nothing but washouts | right: a side without a result isn't there; "No games with a result yet."; test |
| 77 | 77 | Insights → A side up close: "usually nan%" for a side that hasn't made a run yet; "The average home side here wins –" and "– won at home (0–0)" when no home game has a result | right: said in words; tests |
| 78 | 77 | Stories → Batter v bowler: "Verdict: bowler on top" for anybody out four times in ten, whatever is usual for two like them, with "could be luck" beside it | right: it goes by what is usual for the two and only when it's more than luck; "even so far", "too early to say"; test |
| 79 | 3, 73 | The captain's handbook, long cricket: "when one bowler takes 5 or more, their side wins 85% of the time" left the draws out, as no other win % does; and "the side rated higher has won 62% of 1,200 matches" didn't say that only those with a winner are counted | right: a draw is a match not won (the one rule of find 16); said; test |
| 80 | 35, 37 | **Planner → Knocking on the door couldn't be worked out** for a career of nothing but washouts | right: `stillplaying.seen` has its dates with nobody in it; the random clicks on that career are in the tests |
| 81 | 63 | Rivalries: somebody who has played for both sides was in the list twice, with a part of their runs each (82 and 80 where the top had 154: 162 is the most of all) | right: one player, one row, with both sides; test |
| 82 | 77 | Lists of changes against the usual still said "+408%", "+898% on the average of 35.5" in twelve places | right: "5.1×", "10.0 times the average of 35.5" (`stats.on_usual`, `beside_usual`) everywhere |
| 83 | 1 | Preview → Match plan: a batter or bowler who changed sides lost what they did for the earlier one (253 runs in 5 innings, really 405 in 6), though the page says "each judged on its whole record here" | right: every side they've played for (`matchplan._theirs`); who came on when is counted in the whole innings first; test |
| 84 | 12 | Honours board, a series' line and the year's review: of two level on most runs or wickets only the first by name was named | right: both, up to three, then "4 players" (`stats.on_top`); test |
| 85 | 77 | "+150%" stood beside "2.5×" with the same place: the switch went by the number before rounding | right: by the number as it's read, so two that rank alike are written alike; test |
| 86 | 1 | Compare → Plays like: "the competition they've played most in" counted games they never batted in | right: innings batted (spells bowled); test |
| 87 | 2 | The usual for main bowlers could differ from one Python version to the next: exactly a tenth of the balls was in or out by the last digit of a sum | right: a tenth is a tenth (`byinnings`) |
| 88 | 8 | Fixtures → Goals, an average: "on course" though the matches left were too few for it ever to count | right: it can only be on course while enough are left; test |
| 89 | 9 | The same goal in a season that's over still said "needs 4 more matches to count", and "1 more matches" | right: "too few to count (it takes 5 matches)", "1 more match"; test |
| 90 | 9 | Fixtures → Schedule, the toughest run: "(Sep 2039 to Sep 2039)" | right: "(Sep 2039)"; test |
| 91 | 7 | Analytics in a season only one of the ticked competitions was played in: percentages of the usual where that one's own figures belong | right: by the competitions with a match there; my counts agree |
| 92 | 37 | Player → Against each team: the shelf names were white on white: a newer chart styled the same names | right: each chart its own names; a test on every style name, and the visitor reads how well every word stands out |
| 93 | 37 | Honours board on a laptop: names ran under the last five scores | right: three widths, the name keeps 180 |
| 94 | 37 | Who finishes the job?: a batter whose side has no logo stood in the logo's place, one letter a line | right |
| 95 | 37 | Names broken in the middle ("HANGARGEK / AR", "NOVEMB / ER", "WELLINGT / ON") in eleven charts | right: a name too wide for its place is drawn smaller (`fit.ts`, unsplit), never broken |
| 96 | 37 | Stand by stand, the two honours boards, series marks: a long name lay over what's beside it | right: smaller till it fits, then on two lines (`fit.ts`, squeeze); in series marks it wraps |
| 97 | 74 | A window narrower than 1,280 (Windows at 150% or 175%): the page scrolled sideways | right: the size gives way till the page fits (`zoom.ts`, fitting) |
| 98 | 74 | A very short window: the menu's foot was out of it | right |
| 99 | 52 | "-11%", "-30" with a hyphen for a minus, "+0%" | right: `sgn` everywhere, every axis of numbers; test |
| 100 | 52 | Summary card of a match: "4-17" for 4/17; fall of wickets "1-0 (+0)" | right: 4/17, 1–0 (0) |
| 101 | 52 | "1 wickets" (Debut classes), "1 runs between the wickets"; the best of a class named one of several level | right; every sentence of every answer is read in the click runs now |
| 102 | 52 | Fixtures → Match by match: **Save changes** with its stars | right: bold; the visitor looks for such marks |
| 103 | 53 | Against each team: "Best against: nobody has got them out yet" of somebody out four times | right: "nobody yet: only once against each" |
| 104 | 8 | The season's calendar: "★ best" on the only month played | right: from two months on |
| 105 | 37 | Season by season: "20" on the axis over the word Average; the usual curve's figures over each other; win chance's "1%" over the scores under it | right |
| 106 | 37 | The race, wicket by wicket: the note over a score, the last score cut at the edge | right |
| 107 | 37 | The ground: the bars cut at the right, "230 runs between the wickets" under the 36% | right |
| 108 | 37 | Ratings over time: the names on top over "Elo rating" | right: short names when there isn't room |
| 109 | 37 | How sure was it?: two circles over each other | right |
| 110 | 37 | One box's ⓘ open stretched every box beside it | right |
| 111 | 37 | Match by match, and anything a click brings into the page, reached over its box's edge | right: fitted after a click too |
| 112 | 37 | Seven ladders: logos up to 7 out of line by the width of the place before them | right |
| 113 | 37 | Style maps: the axis's words and its top figure over the edge | right |
| 114 | 2 | What home is worth: two sides level in another order from one computer to the next | right: by name |
| 115 | 21 | An address with a country the site doesn't know (?nation=...): every page blank for ever | right: your own colours; test |
| 116 | 52 | "1 matches", "1 runs", "1 wins" in ten more notes and charts put together on the page | right: `plural` |
| 117 | 24 | While you switch careers, an answer still on its way got the other career's teams beside its players' names | right: an answer is dressed with the career it was worked out on; test |
| 118 | 52 | "batting -4", "Average -3 a match": a hyphen for a minus in the review and the match's impact | right |
| 119 | 20 | A card that had lost one name in an innings was counted without a word (the player simply hadn't played) | right: every card is checked for eleven names a side, the same eleven in both innings, and bowlers who are among them; test. Your career: none |
| 120 | 52 | "−0 impact a match", "-11 impact a match", "batting -0" on the player's story, the review and the poster | right: one way to write a figure (`plain`), everywhere |
| 121 | 52, 5 | Records within reach: a player who had gone past the best season there was still "chased" it and "needs -83" | right: they hold it now, the others chase them; test |
| 122 | 52 | "Most runs in a Test series: 1008. E Dutta would need about 1008 a game over 1 to beat it" | right: only when somebody has ever made as many in a match, and one more than the record; test |
| 123 | 52 | No comma in 1,060 runs of a series' story, 1,218 in the season review, 1,022 in Honours, 1,591% in fair averages, 1,056% in team v team | right |
| 124 | 52 | "9.00 in 1 overs"; "They have met 3 time(s)"; "Your  squad against ..." with a hole for the season | right |
| 125 | 52 | The best of the five greatest matches lost its nought: "(51 & 0,  for 115)" | right |
| 126 | 2 | Rankings' level innings sorted another way from one computer to the next | right |
| 127 | 35 | Two of the site's own small files read without saying the letters used (Windows takes others) | right; a standing test for every file the site, the program and the tools open |
| 128 | 52 | Seasons: a season with games in one month only said "Best month: No results yet." | right: that month and its record; test |
| 129 | 2 | "Better than the average side: 4 sides" counted one that was level but for a hair of the computer's | right |
| 130 | 37, 45 | A side without a logo: its letters in the white disc couldn't be read on a dark page (1.2 to 1) in some twenty charts | right |
| 131 | 52 | "-10" with a hyphen for a minus wherever the page itself writes the figure | right: one writer for them all |
| 132 | 37 | The race, wicket by wicket: two sides level at a wicket had their scores on top of each other | right: one above, one below |
| 133 | 40 | The greatest matches of somebody with three or four: a third of the box empty | right |
| 134 | 52 | "1 of the 3 were won" | right |
| 135 | 21 | **A crash:** Teams by runs and wickets with a nonsense date in the address ("?date=NaN") | right: one reader for every date from outside; test |
| 136 | 77 | An unbeaten 6 in a won chase counted as a failure in Boom or bust, the "Boom or bust" tag, the lean spells, the poor runs and "out of form after a match" | right: a failure is being out for it, as elsewhere on the site; test |
| 137 | 12 | Opening pairs of a team: an innings in which no ball was bowled counted as one of theirs | right; test |
| 138 | 4 | Who came in and who went out: two series against the same side in one month were put together as one | right; test |
| 139 | 20/32 | One damaged scorecard changed the good ones beside it: a side misprinted by one letter ("Welsh aolves") became a side of its own, and all eleven of its players split the real ones in two on every other card | right: a side is spelt the way most of the card (then the career) spells it, and two "sides" sharing six names in a season are never told apart; tests |
| 140 | 20/32 | A name two players share: the plain name was with whoever had played more, so it passed from one to the other as matches came in (the owner's 62 shared names: 312 times), and with it goals, alerts and milestones | right: it stays with the one who had it when they were first told apart; test |
| 141 | 32 | Letters nobody can see (a nought byte, a zero-width space) made new sides and new players | right: taken out when a card is read; test |
| 142 | 32 | Damaged cards counted without a word: more balls faced than bowled, more than two not out, no bowlers at all, too few dots for the maidens, a missing title or innings heading, a catcher or a bowler nobody has, a line below the end of the batting | right: each is a self-check now (none of the owner's 13,591 innings breaks one); tests |
| 143 | 32 | The economy on the card was never compared with the bowler's figures, though the page about it said so; and a dismissal that fills its column ("b Viyaskanth38") was flagged as misread on two of the owner's cards | right; test |
| 144 | 41/44 | Long team names ("Trinidad and Tobago Red Force Cricket Club") ran off the edge or over the bars and logos: Find a match, Most runs, Discipline, the rank race, two-innings scores in a series, bat or bowl? with a long competition name | right: names take two lines or get smaller, figures never leave their place |
| 145 | 41/44 | A table with one very long name was drawn so small that its logos and figures were hard to see | right: the long name goes on two lines first |
| 146 | 44 | A list opened at the right edge (Leaders, Teams) made the whole page wider, with a scroll bar along the bottom | right: it opens inside the window |
| 147 | 40 | The Inbox's "Earlier" line was squeezed into a narrow column (it shared a style with My team's earlier reports) | right |
| 148 | 40 | Small ones on top of each other: players' names over a corner's words (Style maps), "even" under the first figure (Win chance), "29" on "May" (Rating over time), the usual over what's needed (What it would take), "with the ball" over the ✕ (XI lab), "📍 at home" under the logo (Every fixture), the count over the Inbox's picture in a short window, a two-innings score on two lines | right |
| 149 | 77 | "Honest all the way" said after 7 games | right: under 20 games it says it's too few to tell |
| 150 | 60 | An error in the alerts, a goal's chance, the next match's battle or the news was caught and thrown away: all it showed as was news that never came | right: noted in Settings → Problems, and every check now stops at one; test |
| 151 | 12 | "Nobody has been out in a innings yet" (the number was lost on 25 December, my own slip, caught by its test) | right |
| 152 | 13 | "How the plan went": "had to prove themselves" was judged on today's marks and jobs, not those of that day (other players named in 7 of 12 past matches) | right: the whole plan is worked out on the career as it stood that morning; test; `lookback.py` goes back to random days (ratings, records, firsts, chances before a match, plans) |
| 153 | 23 | Two careers whose names make the same folder ("My/career" and "My_career"; on Windows also "England" and "ENGLAND"): the second was written over the first | right: each has a folder of its own, its backups too; test |
| 154 | 23 | A career's name of 300 letters: "Something went wrong"; one called "con" or "nul" can't be a folder on Windows | right; test |
| 155 | 23 | What a chart says under the mouse was written as a page with the names in it: a player printed as "<img …>" would have been run | right: names are only words; test in the browser |
| 156 | 1 | Rankings, Team ratings: a side still on its starting rating read "Surrey, 1500 (0)", and with one drawn match "X lead on 1500 (0); Y are lowest on 1500 (0)" | "1500" alone, "level on the 1500 every side starts on", "Nothing between them yet"; test |
| 157 | 1 | A scorecard's own check said "the economy of 1 runs off 6 balls" | "1 run"; the site's one way to count things is used |
| 158 | 77 | Beside a bowler who had got a batter out 3 times: "Too early to say: 4 times so far" (it was counting their meetings) | "3 times in 4 meetings so far, and at least 8 meetings are needed"; the same for two sides' games; counted again on every player's page |
| 159 | 52 | Two numbers running into each other: "out for under 15 5 times in a row", "CSA One-Day Cup · Division 1 346 v Knights", "Division 1 8.7 (10 inns)" | "out 5 times in a row for under 15", "Division 1: 346"; a rule reads every sentence for the kind |
| 160 | 3 | My team ended a lean spell with a small score unbeaten; the alerts and the selection review didn't | one rule: it's no failure, and ends no lean spell |
| 161 | 2 | A Hundred match's bowling card said "as printed" but worked the economy out for six balls (10.20 where the game prints 8.50) | every five balls, as printed, and the note says so; every card's drawn lines are set beside the printed ones (`tools/deepcheck/drawncard.py`) |
| 162 | 20 | A damaged name on a card ("I Broa#", "e Topley", "T S arkar") was counted as a new player without a word | Data check says the file is damaged; test |
| 163 | 20 | A damaged name joined by itself with the whole one gave its own spelling to every card of that player ("V N##gidi") | the whole name always stays; test |
| 164 | 20 | A file cut short in its result line ("won by 9 wick") was a win with half a margin, or none, without a word | said on Data check; test |
| 165 | 22 | A goal set for a player stayed under the old name after two names were joined (or one split), and never moved again | the goal follows its player, on the page and in the alerts; an undone join has the old name back; test |
| 166 | 17 | Match preview with every format ticked gave a predicted result from no format's ratings at all (two sides at "1500 v 1500") | says "Pick one format for a predicted result"; a chance is worked out for one competition at a time, asked for several it refuses; test |
| 167 | 17 | A side that went up or down a division was still judged by the division it left (predicted result, series to pick) | the competition it plays in now: its latest season's; tour matches only when there's nothing else; test |
| 168 | 2 | A batter who retired hurt stood as "not out" on the drawn scorecard | says "retired hurt" as printed; 38,194 figures of 150 drawn cards read back |
| 169 | 18 | Tournaments with a second group stage (T20 World Cup's Super Eight, ODI World Cup's Super Six, Asia Trophy's Super Four, Syed Mushtaq Ali's Super League) had both stages in one table: wrong places, points, races and leaders | each stage its own table, the one being played first (`ccstats/shapes.py`); a Super Six brings its points along as the game does; every place, race, goal and My team line follows; 7,493 figures of 77 competition pages counted again by separate code, 0 different; 15 tests |
| 170 | 17 | Season chances were too sure: sides given 94% for the knock-outs made it 74 times in 100, and 191 times something "certain" didn't happen (the second stages, no doubt about a side's strength, net run rate drifting in groups already over) | every stage played out the way the game does; each side's strength drawn around its rating; run rates by real margins. On 63 finished seasons every band now within luck; 6,234 chances worked out again by separate code, 0 off |
| 171 | 17 | On the first days of a season the few sides that had played shared the whole title (100% after one match) | the sides still to come are last season's, and groups that can't be told apart yet are drawn several ways; honest from the first day |
| 172 | 17 | The Blast's games between groups were played as more games inside the group; a game washed out without a scorecard was played again in a season long over | both as they really are; tests |
| 173 | 17 | A country's title goal ("win the T20Is 2037") counted every T20I of the year, series too | tournaments are goals under their own names, a goal ends once the side is out, World Cups under way are suggested; test |
| 174 | 18 | The plate group's final (Ranji, Vijay Hazare, Syed Mushtaq Ali) counted as a league game, and its sides had title chances | a final of its own; "Plate Group" by name; no title for it; test |
| 175 | 17 | "About 0 wins from 1 to reach the usual cut" on the planner's Qualification | "already on course for a place" |

Looked at and left: MAX_SOLUTIONS in `ccstats/partnerships.py` (the first 400 orders of dismissals were enough; never once named a wrong pair, now all 1,024 there can be are looked at).
