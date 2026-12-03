# Stage 5: where we stopped (27 November, 2:51 pm IST)

The owner paused for their usage limit and sends the new scorecards (the save played to about 2038) when we resume.

## Done today (all pushed)
- The program closes 61 s after its window shuts (was 186 s): helper processes are stopped at once on closing.
- Every sort keeps level rows in a fixed order, so every page is the same on every computer (level rows came out in
  another order on GitHub's Windows machines). The Preview's competitions follow the agreed order.
- Team v team test checks all 16 teams in two competitions (it picked one at random and added up the wrong thing).
- Ranji Trophy: the first-innings lead in a drawn match follows the real rule; one shared points rule for the table,
  the title race and the season's points; the points note says how level teams are split.
- World Test Championship: teams level on PCT split by more finished series won, then runs per wicket.
- The packaged program ends itself once the site has stopped and everything is kept (Python's own tidying-up hung
  on Windows after an update), with two safety nets and a note in program.log if anything was still running.
- Full test run here: 1,597 passed. Windows: the normal runs green; the heavy run 5 of 6 green at the stop.

## 1 December: built at the owner's request (plan section 23)
The Tournament tab on Competitions (best player, batter, bowler and all-rounder; every team ranked; who's batting and
bowling best; openers, batting and bowling pairs), a bilateral series at a glance, and the player page's series and
opponent filters with Clear filters. Tested (tests/test_tournament.py, tests/test_web_tournament.py, the page list in
tests/test_web.py, both frozen copies). **The machine was reset before this: the owner's save (zip and unpacked copy)
is gone; it must be sent again** for the deep test, which then also covers the new tab and filters.

## 1 December, evening: the save came back; the seven new features; deep test steps 4 and 5
- The owner sent the save again (5,796 scorecards, 2026-2040; read in: 5,769 matches, 0 problems, 3 guesses, 307
  splits). The zip holds the scorecards only (no game save file).
- Built at the owner's go (plan section 24): boundary balls %, balls per boundary, balls per dismissal (Boundary %
  renamed Boundary runs %); how a player does after a failure, starting a series, in a first season and early or late
  in a season (player page Story tab, four Player stories tabs); chase comfort (Teams page). Tested, browser-tested,
  frozen copies kept.
- **Step 4 done** (every page, tab and choice on the save, in parts side by side; the checker now tested itself with
  faults put in on purpose, tests/test_deep_checker.py): 69,961 answers (pages and choices 29,020; every team 1,465;
  every competition, season, Tournament tab and match 6,253; every player with three filter choices 15,096; your
  teams England, Gujarat Titans, Titans 18,127). One fault found and fixed: a win-chance sentence printed "nan%" where
  no earlier game reached a spot (tests/test_winprob.py). The server's own error log empty everywhere.
- Step 5: the ODI World Cup 2035 Australia finding was the check's, not the site's (a tie won in a super over is a
  win in the table, as the competitions count it); the check fixed, the table's note says it, permanent test. 5a: all
  8 same-number checks pass on the save. Pressure test passed: 2,228 pages asked calmly, then three rounds by 16
  visitors at once (6,684 answers, every one identical, no errors); a new match taken in under pressure with no errors
  and nothing mixed after it (its first run's setup watched the wrong folder: fixed). 5b (every whole-career check on
  the save): failures each looked into: one real fault fixed (Fixtures: an undated tournament for a side knocked out
  before the final pointed at the finished edition); checks too narrow for a real save fixed (unclear catches, home
  advantage, boundary balls %, close games, records broken in a season); the rest written for the test cards only
  (named cards, players and hand-worked figures not in the save) or the old site too slow under full load.
- Step 6 (by hand, on the save): every unusual match (15 super-over ties, 7 other ties, 66 no results, 103 rain games,
  137 follow-ons, 341 declarations, 52 innings wins, 76 finals, 103 with a batter retired hurt) has its card's result
  and totals on its page, three of each read by hand; the 4 "out, how not printed" are the game reprinting "retired
  hurt" where the card proves the wicket (listed on Data check). Every record book counted again (393 tables, 41
  competitions, all equal), every Fastest-to milestone (388, all equal), every league table's played, won, lost and
  points (910 rows) and net run rate (401, seasons without rain), all equal. Built (the owner's yes of 27 November,
  agreed for step 6 but not built before): Data check lists the 189 names at teams of two countries for the owner's
  click (13 played for both on one day: two players), Keep apart or One player, either undone.
  The Inbox for 8 teams (140 messages: milestones to go, tournament results, series scores, knocking-on-the-door and
  replacement figures) counted again from the cards: all equal. The alerts as matches arrive are checked in step 7
  (the save replayed match by match).
- Step 7 (trying to break it, on the save): the last 300 cards added one at a time, as while playing, end exactly
  equal to reading all 5,796 at once (every table, games left out, splits, problems); a restart, and a backup put back
  through Settings, leave 492 pages identical. Messy files in the watched folder (empty, a text file, a card
  half-written then finished, the same card saved twice, a card renamed, a card deleted) break nothing and count
  nothing twice. 200 mistakes planted in 30 of the owner's cards (8 kinds): all caught; one gap found and fixed (a
  wrong margin in a two-innings match was taken for a rain-rule one).
- The checks tested themselves (deep test o, tools/deeptest/mutants.py): 18 small mistakes put into the site's own
  working-out one at a time (averages, strike rate, economy, boundaries, points, stands, balls to spare, the new
  patterns, win chance, Fixtures, super overs, margins, two countries, the tournament's order): 17 made a test fail
  at once; the one that didn't (which way a blank win chance is filled) got its own test, and now fails too.
- A season's end replayed live (the last 60 cards into the watched folder, one at a time): all 60 matches arrived once,
  the career equals reading every card at once, 25 alerts, none said twice for the same news (M Cole's "into the top
  10" came twice because he went 10th, 12th, 10th, 11th, 10th: each a real return to the top 10, by the rule).
- Full quick test run: 1,651 passed; the 7 failures fixed (an outdated tab list; a test leaking the kept-answers
  folder into later test files).

## Left, in order (updated 27 November, 9:55 pm IST: the owner said "stop right now"; everything was stopped)
1. **Look into the one real finding so far** (step 5, `deep5a.py`): on the ODI World Cup 2035 points table,
   Australia's W column doesn't equal the wins in Australia's own record (tests/test_same_number.py,
   test_the_points_table_is_the_teams_own_record). Find the cause (a tie won in a super over counted as a win, a
   game set aside, or a real fault), fix it at the root with a test.
2. **Run again what was stopped part-way**, from an empty folder (`python3 -I tools/deeptest/<script>.py …`):
   - `deep4.py`: step 4's crawl had reached 9,200 answers (pages with every choice, two levels deep, done; every team
     under way), 0 real findings (its 174 flags were all sentences starting "None of your players", a false alarm of
     the checker: filter those out, or teach the checker to skip `.none` messages).
   - `deep4b.py`: the "your team" crawl (England, Gujarat Titans, Titans set as the owner's teams), barely begun.
   - `deep5b.py`: every check in the test suite that takes a whole career, on the save: 8 passed when stopped.
   - `pressure.py`: never started (it runs after both crawls).
   - `deep5a.py` finished: 8 same-number checks, 7 passed, 1 failed (item 1).
3. **The last update test** (Build the program run started after commit faeed07, publish + update test): read its end;
   it must say "OK: … intact". The update itself already passed on Windows (the old version installed the new one
   and reopened as it, careers intact, backed up first); only the report's arrow failed to print before that fix.
4. **Deep test step 5 must end clean**, then stop and report to the owner (the owner: "stop after 5th").
5. Then, only when the owner says go: steps 6 to 12 of the deep test (NEW_SITE_PLAN.md item 15 and (a) to (y), except
   (p)), the switch-over, the final checks and screenshots, and stage 6.

## How to resume
1. Read this note and the plan (NEW_SITE_PLAN.md item 15) first.
2. The owner's save: unpacked in the session scratchpad (`save2038/Scorecards`, 5,796 cards, file times kept) with the
   read-in career in `save2038/career.pickle`. If the scratchpad was cleared, unpack the owner's zip again (kept in
   the session's uploads as "…1_nov_2026-rjc_v_utk_ranji_-_group.zip"), keeping each file's modified time, into a new
   empty folder, and run `python3 -I tools/deeptest/load2040.py <folder>` from an empty folder; if the zip is gone too,
   ask the owner to send it again. Never put the save in the repository.
3. Read the logs if they're still there (`deep4.log`, `deep4b.log`, `deep5a.log`, `deep5b.log`, `pressure.log`); if
   not, run the same scripts again from an empty folder (`python3 -I tools/deeptest/<script>.py <save folder> …`).
4. Check the last update test on GitHub (Build the program, publish + update test) ended with "OK: … intact".
5. Fix, test, commit and push each finding; then report to the owner and wait for their go.

## Deep test on the owner's save (5,796 scorecards, 2026-2040), from 27 November evening
- Step 1 done: crash doubles (two crashes in Aug-Oct 2035). Fault fixed: a Test begun before a reload moved the
  reload point back and set aside 2 genuine games (the LPL 2035 Qualifier 1); 26 crashed-try cards set aside, none
  counted twice; permanent test.
- Step 2 done: 57 problems -> 0 (50 false alarms: long team names, "1st InningsR"; 6 guessed figures reported twice;
  1 card the game printed impossibly, now left out by itself, the owner's choice). 3 guesses checked by hand; 307
  automatic splits right.
- For step 6 (the owner's yes, 27 November): names that may be two players in different competitions (about 90, e.g.
  M Khan for Pakistan and a Bangladeshi domestic side) listed on Data check with the reason, for the owner's click;
  nothing changed by itself.

## 2 December: the owner's requests during the deep test (stage 5 fixes)
- **Every table column centred** ("I want each thing center aligned", from a screenshot of the IPL table): every column of
  every table, words as well as numbers, centred under its heading; only the first column (the team or player) reads
  from the left; notes lists and forms keep their sentences left. "Last 5" kept on one line. Checked by the alignment
  rule on every page.
- **The owner's logos built in** (sent 2 December; "put them rn"): the 288 pictures and the game's two lists in `logos/`
  and inside the program, looked for last so a logo changed in the game still shows at once. The repository is public:
  told to the owner, who chose to put them in now and make the repository private later. The 32 looks the owner picked
  (18 and 23 October) are unchanged and land on these pictures; Namibia and Herat have no picture in the game's files.

## Stopped 2 December, about 2:00 pm IST (the owner's usage limit). Left, in order:
1. Rerun from an empty folder (all stopped part-way): `deep8a.py <save> 0 2 <repo>/logos` and `1 2` (every page with the
   logos and the centred tables), the browser tests, `deep10b.py <save> /api/stories` (nonsense addresses: 0 crashes in
   15,370 so far), `deep8c.py <save> 200 25 80` (the long run, on a quiet machine).
2. Speed on a quiet machine; the final pass (full tests, browser tests, frozen copies, every page once more) and the
   frozen copy of the save; the sign-off list. (No screenshots at the end: the owner, 2 December.)
3. The owner's save (`save2038`) and logo zip are in the session scratchpad; if it was cleared, unzip both uploads again.

## 2 December, evening: stage 5 and the switch-over finished
- Every test here 1,763 passed with the old site's packages hidden (the two left failing opened the old site: moved to
  the new site); Tests on Windows and Build the program green on the final version.
- Every page of the save with the owner's logos (both halves, 2,404 looks at every width, in the owner's colours, dark,
  night and every team's look): 0 problems.
- The long run (29 matches arriving over 1.4 hours while pages open): 0 problems; the career exactly the one reading
  every card at once gives; memory settled at about 2.1 GB. Pages grew slower as matches kept arriving: stage 6's
  (the owner, 2 December: slow pages are stage 6's job), with every slow page timed in plan section 24 and the check
  for it kept (tools/deeptest/deep8d.py). The speed check moves to stage 6 with it.
- Found and fixed on the way: two old-site tests moved to the new site; three lines the switch-over had dropped (Data
  check's name files line and "No name is used by two players", My team's link to Fixtures; every other sentence the
  old pages built in lists checked: none else missing); Hall of fame → Firsts taking three minutes on first open
  (the rankings history in one pass, every list the same, tested).
- The frozen copy of the save kept outside the repository (176 answers of the final stage 5 version, 0 errors), for
  stage 6's speed work to be checked against.

## 3 December: the six checks left from the deep test (the owner's pick: "build the 6")
1. **A new user on Windows, from the zip** (tools/newuser_check.py, on GitHub's Windows machine after every build):
   a user with an accent and an apostrophe in their name, Documents inside OneDrive, the zip unpacked into a folder
   with spaces and accents; the game's folder found by itself, the career added, the team picked, every page's
   numbers equal to the frozen copy, every page opened in Edge with nothing in its console, a new match arriving by
   itself, a backup made and put back. Passed. Found and fixed on the way: careers went into the user folder's own
   Documents, not the OneDrive one Windows shows (now the real Documents folder; careers already in the old place
   stay there; tests/test_home_folder.py).
2. **Different Windows set-ups:** German dates and numbers on two cores only, passed; the careers' folder on a nearly
   full disk, passed once fixed: a full disk while adding a career, backing up or uploading now says so plainly with
   what to do and leaves nothing half made (tests/test_disk_full.py); when the program can't start, the message says
   in plain words what happened and what to do (it showed "FileExistsError: [WinError 183]").
3. **Careers made by an earlier version:** a career made by the published version (27 November) and one made today,
   both opened by today's code: 176 page answers, 0 different.
4. **A read-through with cricket sense** of every kind of sentence on the save's pages: about 15 kinds put right
   (team names lower-cased, "Best X (+0%)" with one group, -0%, Elo change off by one from the two ratings shown,
   missing thousands commas, "Titans's", "England's an innings win", a pair's team said twice, records written two
   ways in one line, "Furthest above … worse", "Most wickets: 0", "With you at away", a wicket's worth for one format
   only, a % figure without its %). No number moved; both frozen copies saved again (wording only).
5. **A read of the code that works out the numbers** (batting and bowling sums, marks out of 10, rankings, the
   Tournament awards, the score to aim for, the World Test Championship table): no logic mistake found.
6. **The save replayed match by match** on the running program (tools: the replay in the session's scratchpad):
   after each match every page equals a program started fresh on the same cards, and pages of competitions the match
   wasn't in change only in the competition picker's match count.
- Tests on Windows and Build the program (with the three new-user checks) green on a46a4b2; every test here passed
  (the speed test failed once only while two other checks shared the machine, and passed alone).
- **Stage 5 finished (3 December, about 9:15 am IST):** the final page check of the save with the owner's logos on the
  finished version, 2,404 looks at every width and look, 0 problems; the stage 5 checklist ticked. Stage 6's
  checklist made (design/STAGE6_CHECKLIST.md); waiting for the owner's go.

## Stage 6: stopped 3 December, about 10:50 am IST (the owner's usage limit). Where it stands:
- Done and pushed: the site at 90% with a Size choice in Settings → Colours (100/90/80/70%); each place's logos at the
  owner's pick (My team, team page, league tables, opponent preview 175%; match summary 125%; matches list, fixtures,
  team v team, trophy cabinets 250%; team leaders 300%) with their room growing and a clear gap; the chart hover read
  in the chart's own pixels at any size (web/src/zoom.ts); tests in tests/test_web.py.
- Written and pushed but NOT yet built or checked: a 12-pixel floor for the words that were too small at 90% (the
  owner: "if the words seem too small, just those things make it bigger"): styles.css (end), look.ts ts()/sc(),
  index.html, Program.tsx (--z).
- Next, in order: `npm run build` in web/; re-measure the small text on the save (the scan script in the scratchpad:
  probe/smalltext.py); fix what's left; the browser tests (tests/test_web*.py, test_logos.py, test_browser_sync.py);
  every page of the save at every width with the logos (deep8a 0 2 and 1 2); push; then the speed work, the notes,
  the final checks and the new version (design/STAGE6_CHECKLIST.md).
