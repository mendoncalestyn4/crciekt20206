# Round 9: the owner's 19 picks of 23 December (checklist made before building)

The owner: "N1 N3 N4 / N7 N9 N10 N11 N14 N15 N16 / B1 B2 B3 B4 B5 B7 B9 B10 B11", "Build these and check this deep check",
"Then resume the mega 60 deep checks", "Lmk how it looks with ss once done". Each is explained in
`design/FEATURE_IDEAS.md`; every number in it was worked out on the owner's scorecards first, so the site has to show the
same (or this list says why not).

Not picked, so not built: N2 Wins added, N5 Gears, N6 Declaration helper, N8 Succession plan, N12 Build your own table,
N13 Ask in plain words, B6 Plus or minus on the scorecard, B8 Three things to know.

**The owner's answers, 23 December:**
- N1: **mark both.** The real ones get a bright "✔ real", the others a small grey "could be luck". Nothing disappears.
- N3: **anyone.** Your squad first, then any player in the career, domestic too; someone new to that level gets a fair
  guess from their domestic record.
- The 61 deep checks come after these features. The update with the 15 charts goes to the PC now, this round later.

**Every item:** works for every team and competition (national, franchise, domestic); formats apart, tick boxes where
combining means something; each tile with its "What it is / What it's for" lines and its ⓘ; the sums on hover; logos beside
names; nothing under 12 pixels, right at all four sizes, light and dark; nothing by fielders; "too early to say" instead of a
guess on a new career; its own tests, a check for its whole kind of mistake, a line in All features and the search, a line in
`design/CHART_LINES.md`, a note in What's new; screenshots on the owner's save looked at before it's called done.

## New

### N1 · Real or luck?
- [x] One test for the whole site (`ccstats/realluck.py`): a player's record against an opponent, in a country, at a place in
      the order (and so on) is set against what their own innings would give dealt out at random; against an opponent, that
      opponent's strength is taken out first. "✔ real": luck alone would give it less than one time in twenty, after allowing
      for how many things were looked at. Fewer than 8 innings: "too early to say".
- [x] Player page: beside every "best at…" and "weakest at…" (batting and bowling). (first or second, home or away, countries, every opponent, places in the order, who gets whom out)
- [x] Opponent preview: favourite opponents, bogey sides, who gets whom out.
- [x] Stories: Batter v bowler, Win when they fire, and the others that say a player is better in one thing.
- [x] The words say what the mark means wherever it stands.

### N3 · The XI lab
- [x] Teams → Planner, a new tab: your side, the opponent, the competition, home or away; it opens on your last XI (or the
      suggested one).
- [x] Pick any eleven: your squad first, then anyone in the career, domestic players too, found by typing.
- [x] Your chance of winning, and how it moves with every swap.
- [x] The best swap for every place.
- [x] What each player is worth to the side: the chance without them.
- [x] Someone new to that level: a fair guess from their domestic record, and it says so.
- [x] How well it has done so far, tested on seasons it hadn't seen, beside the team ratings. (the eleven alone: 64% of Tests, 62% of ODIs, 63% of T20Is; the ratings 62%, 64%, 64%)
- [x] A line when the eleven has no wicketkeeper or fewer than five bowlers.
- [x] Opponent preview → Your best XI v them: the same numbers for the suggested XI, with a button to open it in the lab.

### N4 · Team X-ray
- [x] Eight jobs (openers, no. 3, nos. 4–5, nos. 6–7, the tail, the new ball, first change, the rest) ranked against every
      other side: average, and in short formats strike rate or economy.
- [x] My team and the team page; the last two seasons to start with, any seasons to pick.
- [x] The weakest job said in words, and a link from each weak job to who could fill it.

### N7 · Bat or ball: why you lost
- [x] Every match: whether the batting or the bowling was mainly behind it.
- [x] The share over a season and over the career, defeats and wins apart.
- [x] My team, the team page (How they win), and a line on each match's page.

### N9 · The captain's handbook
- [x] Insights, a new tab: the rules this career has proved, in plain sentences, each with how sure it is and how many matches
      it rests on; worked out again after every match.
- [x] When to declare, what total is enough, what a lead is worth, the follow-on, what a wicket is worth, a bowler's four
      wickets, how long to stay patient with a player, how new players start; for each kind of cricket.
- [x] A rule there isn't enough for says how many matches are still needed.

### N10 · Best stretches ever
- [x] Leaders → Record books: the best 20, 30 or 40 innings in a row, batting and bowling, each competition, everyone or one
      team.
- [x] A line on the player's page: their own best stretch, when, and where it stands.

### N11 · New faces since you last met
- [x] Opponent preview → Match plan, beside "Last time": who has come in and who has gone since your last meeting, and how good
      the new ones are.

### N14 · Since the last World Cup
- [x] My team: the record in that format since the last World Cup, against each side; which jobs are settled and which aren't.
      League sides: since the last final of their league.

### N15 · The world map
- [x] The team page: each country in the colour of how often you win there; click one for the games. Franchise and domestic
      sides: the cities of their own country.
- [x] England, Scotland, Wales and Northern Ireland apart; the West Indies together. Works without the internet.

### N16 · The great race
- [x] Leaders → Rankings, a new tab: the leading run-scorers or wicket-takers as bars, season by season: play, pause, a slider;
      any competition, any team.

## Made better

### B1 · The predicted result knows your XI
- [x] Opponent preview: the chance uses the eleven as well as the ratings, form, meetings and ground, and says which players
      move it most. It changes when the side changes. The weighing by how well such chances have come true stays.

### B2 · "Is the form real?" says what usually happens next
- [x] What happened after every slump like this one (the next 10 innings), there and in the Inbox's selection alerts.

### B3 · Who gets whom out: only the real ones
- [x] How many times you'd expect, beside how many times it was, and only the pairs beyond luck marked: the preview, the match
      plan, Batter v bowler, the player pages.

### B4 · Best pairs to bat together
- [x] Planner → Partnerships: the stand to expect from the two batters, beside what they have added; every pair in the side,
      not only those who have batted together. It says how much a pair's own record counts (built: hardly at all;
      measured again, pairs differ by about 4 runs a stand in Tests and T20Is and not at all in ODIs).

### B5 · The chase calculator knows how much time is left
- [x] Multi-day games: the overs left as a third number; the chance of a win, a draw and a defeat with it.

### B7 · Scouting that checks itself
- [x] What a domestic average turns into, for each competition.
- [x] The score of past call-ups: how each did against what was expected, and how far to trust it.
- [x] How new players start (their first five innings against the usual).

### B9 · A real bowling plan
- [x] Planner → Bowling plan: who takes the new ball, who comes on first change, how many overs each, and about how many runs
      it should cost. The table of today stays under it.

### B10 · Knocking on the door that can be trusted
- [x] Short records pulled towards the usual; domestic players too; each with how many matches it rests on.

### B11 · Clutch and rescue acts, made one
- [x] One list of who scores when the side is in trouble, for every competition.
- [x] Clutch, Bouncing back, Carried the team and the best rescue innings in the same place, nothing lost, old addresses still
      opening.

## The formats rule, on the whole site (the owner, 23 December, 9:30: "All these ideas come together overall and can be changed for just one format too right or combine 2 together? I want that logic everywhere in the site", "after all this just check the standing rule of the formats we made")
- [x] Every chart and table, old and new, has the same picker: Overall (every format together), one format, or any ticked
      together. A list of every page and tile with what each can do now, then the missing ones built
      (`design/FORMATS_LIST.md`; the season pages and the Fixtures calendar were the last two without it).
- [x] Each format compared with its own usual first, then added up fairly (never a Test average mixed raw with a T20 one).
- [x] One at a time only where mixing would be wrong: points tables, brackets, the title and WTC races, team ratings, planning
      one match (XI lab, match plan, score to aim for). Each says so in a line.
- [x] A test that opens every page Overall, on one format and on two together, and one that no page is without the picker
      unless it's on the list above.
- [ ] Every redesigned chart (16 to 55) built with it (with the charts, after this update).

## Bowlers get bowling stats only (the owner, 23 December, about 14:10: "The standing rule that I can tick between features and stuff and the bowlers get bowlers stats only get that done too"; both rules go into this update)
- [x] A list of every place that judges, compares, ranks, describes or suggests a player, and what it shows for a bowler, a batter and an all-rounder
      (`design/BOWLERS_LIST.md`).
- [x] Each one put right: a bowler by wickets, average and economy; a batter by runs, average and strike rate; an all-rounder by both.
- [x] A test over those places: no bowler described in runs alone, no batter in wickets alone.

## At the end
- [x] Every new number counted again another way (`tests/test_round9_*.py`, `test_ahead.py`, `test_in_their_own_terms.py`, `test_together.py`); the ideas'
      "on your save" numbers found again.
- [x] Every page on the owner's save: 279 addresses (every tab; England, Gujarat Titans and Kent; one format and three together) at 1280 and 1440 wide in light and
      1920 in dark, no words cut off, nothing crooked, no half-empty box, no error; the fourth size (1600) by the browser tests. 1,058 more addresses walked for a
      bowler judged by runs, a page that answers for another format, or an error (23 December, 21:00 to 23:40).
- [x] The whole suite on Windows, the frozen answers of both careers (163 addresses each, every tab), the tiny careers and every scorecard as a career of its own
      (24 December: they found "the 1 games with a winner" and "249 for 11", put right with a check for each whole kind).
- [x] How long every page takes to open, saved for the speed work (`design/SPEED_TIMES.md`).
- [x] Pictures to the owner (24 December, about 1 am IST), with the update itself: version 2026.12.23.233, built from `b9142e7`; the update from the version before to this one was tried for real on Windows.
- [ ] Then the 61 deep checks (`design/CHECK_LIST.md`).
