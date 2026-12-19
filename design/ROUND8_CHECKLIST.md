# Round 8: the owner's picks of 18 December (checklist made before building)

Picked from the audit (both saves checked, each idea tested on the owner's data first): fix 1; ideas 4, 5, 6, 7, 8, 11,
12, 13, 14, 15, 17, 20, 22, 24; and the owner's own requests: World Cup hosts and Last time v them. Not picked: fixes 2
and 3, ideas 9, 10, 16, 18 (dropped by the owner), 19, 21, 23. Dropped after testing: bowler workload, settled XI v
changes, the schedule filling Next up by itself, how many spinners to pick, 5 or 6 bowlers, conditions by month.

Every item: works for every team and competition (national, franchise, domestic); formats apart, tick boxes to combine
where combining means something; each tile with its "What it is / What it's for" lines; hover sums on every average,
rate and share; logos beside names; the fit and alignment checks; no fielding anywhere; a test for each piece and a
check for its whole kind; screenshots on the owner's save looked at before calling it done.

Status (19 December): every piece built, tested and checked on the owner's saves; ticked below with where it is.
Published as version 2026.12.19.196 (every test, the weekly ones too, passing on Windows; the update from the
version before tested for real), the program and guide sent.

## Fix 1 · Honest chances
- [x] Each kind of competition's chances corrected by how well the team ratings have predicted results there in this
      career (measured on every finished game, before each game; each competition on its own once it has 100 decided
      games, else its kind: international, franchise, domestic). Tested 18 December: internationals right as they are
      (said 71%, happened 70–72%); domestic too cautious (said 67%, happened 74–79%); franchise far too sure (said
      65–67%, happened 40–50%).
- [x] Used everywhere a chance comes from the ratings: Opponent preview's predicted result, title and playoff odds
      (Seasons, My team), series chances (Fixtures → Series), goals.
- [x] A line beside each: "In the IPL the higher-rated side has won 47% of games in your career, so these chances lean
      close to 50–50." Few games yet: says so and leaves the chances as they are.

## 4 · Strike rotation
- [x] Runs off the balls that weren't fours or sixes, per 100 such balls (tested: 27 to 75 across the owner's batters,
      usual 50), each against the usual at their batting position in that competition; from 100 such balls.
- [x] Player page → Batting (its own tile); Stat by stat; Compare players; tags "Busy runner" (top quarter of regulars)
      and "Stuck between boundaries" (bottom quarter).

## 5 · Prediction record
- [x] Insights → new tab "Prediction record": per competition, how often the predicted result came true, said against
      happened in bands (50–60%, 60–70%…), the match plan's calls (from How the plan went), whether the score to make
      was enough, the toss calls. Uses fix 1's chances, worked out before each game.

## 6 · Series momentum
- [x] From the career: sides 1–0 up (2–0, 2–1…) went on to win the series X%; 0–1 down came back Y%; by format and series
      length (tested: 1–0 up in 3+ match series won 76%, 427 of 565).
- [x] Shown on Season → Series tracker (each series in play), Opponent preview's series part, Fixtures → Series.

## 7 · Debut classes
- [x] Players → new tab "Debut classes": each competition's players by the season of their first match there: how many,
      who's still playing (played in its latest season), the best of each class (runs, wickets, marks). The career's
      first season is marked "already playing when your career began", not a class.

## 8 · Career wrapped
- [x] Seasons → Season review → "Your career, wrapped", beside the season one, the same slides and Save buttons: games,
      won and lost, titles, the best season, the best players, most runs and wickets, the biggest win, records set, the
      best series; your team and every competition or one.

## 11 · Rain games
- [x] Insights → new tab "Rain games": rain-hit games per competition, how many were decided by the rain rule, who wins
      them (batting first or second), your teams' record in them, and every such game.

## 12 · What a first-innings lead is worth (Tests and first-class)
- [x] Insights → new tab: the result by the first-innings lead (tested: 100–199 ahead won 80%, 200+ ahead 94%, 100–199
      behind lost 75%), each competition on its own (all multi-day together when one has too few games).
- [x] A line on multi-day match pages ("England led by 120: sides this far ahead won 80%") and in the match plan.

## 13 · Finishers
- [x] A chase seen home: not out at the end of a won white-ball chase with real runs: 20 or more in T20 and the Hundred,
      30 or more in one-day cricket (so a bowler on 2* never counts).
- [x] Player page → Batting; Stat by stat ("Chases finished"); Record books ("Most chases finished"); tag "Finisher" (5 or
      more); Team record: who finishes your chases.

## 14 · Your winning recipe
- [x] Teams → Team record → How they win: the few things that change the team's results most in that format (a 50+
      opening stand, a top score of 70+, a 4-wicket haul, a total above the par, keeping them under it, few extras…),
      each with won % with and without (from 10 games each side), biggest difference first (tested: the owner's teams
      in white-ball games, a 50+ opening stand: won 78%, 51% without).
- [x] One line on My team.

## 15 · Inbox tidy-up
- [x] The Inbox opens on this season's news (the last 12 months of the career); older news folded under "Earlier"; the
      unread count counts only this season's; a team you haven't played for in over a season has its news in Earlier.

## 17 · Batting position over the years
- [x] Player page → Batting, beside Where to bat them: a chart of the positions they batted each season (dots sized by
      innings, the usual position joined by a line), for the competitions picked.

## 20 · Milestone races
- [x] Two or more players closing on the same landmark in the same competition, and who gets there first at their
      usual pace (e.g. "Race to 15,000 Test runs: M Gates 14,770 v M Armstrong 13,338").
- [x] Record books (a "Races" tile); My team when one of your players is in one; an Inbox note when a race gets close
      and when it's won.

## 22 · Dry spells
- [x] Batters: innings since their last 50 (and 100 in Tests and ODIs); bowlers: spells since their last wicket, and
      since their last 4-for (white-ball) or 5-for (multi-day); each with their longest ever (tested: A O'Neill, 50 T20I
      innings without a fifty, his longest ever, right now).
- [x] Player page (Form); an Inbox note when one of your players' dry spell becomes their longest ever.

## 24 · Recalls
- [x] My team → Selection review: players brought back after missing 3 or more of the side's games, their first 3 games
      back against their usual; the career's line (tested: 9% below their usual, 33.3 against 36.6).

## World Cup hosts (the owner's request)
- [x] "Hosted in" (up to 3 countries) for any tournament with no home side (World Cups, Champions Trophy, the WTC final,
      neutral tri-series): in Fixtures → Add matches for one to come; on the tournament's own page for one played.
      Kept with the career and its backups.
- [x] Hosts' games count as home for them and away for their opponents (home and away records, home advantage, the toss,
      score to make and the average where the match is); other games: the co-hosts' conditions together.
- [x] Previews for that tournament use the host country's conditions; your players' records there (who travels well);
      hosts' record at their own tournaments; "Hosted by" with the flag on the honours board and tournament pages;
      player pages' country by country include those games.
- [x] Tested with the owner's past hosts (to be sent).

## Last time v them (the owner's request)
- [x] Opponent preview → Match plan: the last series (or last meetings in tournaments) against them in that competition:
      when, the result, your players by their mark out of 10 with what they did (those no longer in your side marked),
      and their best 3.

## At the end
- [x] Settings → All features and What's new (web/src/features.ts, design/WHATS_NEW.json); NEW_SITE_PLAN.md
      section 29, a line for every item above (built, where, how checked).
- [x] The guide (How to use Stats Pack.txt): the new pieces and the version line (2026.12.19.196).
- [x] Every test (and the weekly ones) on Windows; the owner's saves through every new part; one version published
      and the program and guide sent.

## Added during the round (the owner's requests)
- [x] The match rating from the whole match (the owner: "ranked based on the whole match, not just the finish"):
      the finish up to 5 (a super over on top; a win by wickets counts by what the last pair still had to make),
      twists and turns 2, a comeback 1½, the stakes 1 (a late league game in the race to go through), big moments ½,
      a shock result ½; match page (six parts), best games. tests/test_excitement.py, tests/test_round8.py; 1,042 T20Is
      of the owner's save, the same five matches shown to the owner.
- [x] Plan reviews you can click (the owner: "make it like I can click and find which plans worked and which failed
      and how can I improve it"): Opponent preview → Match plan → How your plans have gone; each match's review sorted
      into what didn't work (with a tip under each), what worked and nothing to judge; the Inbox says which calls
      didn't work and links straight there. tests/test_matchplan.py; screenshots on the owner's save sent.
- [x] Speed of the whole site (the owner: "fix the speeds of the whole site … tell me how much faster"): every page
      of the owner's save timed before and after (the old code and the new, opened as the program does, after an
      update and on a normal start); the getting-ready after an update said ready at about 5 minutes (the owner's pick
      "Ready at 5 min"), everyone else's player pages made after in the background. tests/test_speed.py.

