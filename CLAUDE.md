# Working on Stats Pack: the owner's standing rules

Read these at the start of every session. They come from the owner and hold until they say otherwise.

## Ask first
- **Before any extra work that wasn't asked for, ask.** That includes checks to "be sure", setting up another
  environment, a different approach, or anything meant to make the work easier. Say what you'd do, why, and roughly
  how long it takes, give the choices, and wait for the answer.
- When the owner says "stop", "no wait" or "don't make anything", stop.
- **No need to ask (approved 31 October; say afterwards what was done):** fixing bugs found by checks (wrong numbers,
  crashes, errors on the new site; crashes on the old one), updating tests that an approved change made outdated,
  fixing layout problems found by the fit check, and running the owner's saves through every page to find bugs.
- New features always need a yes.
- **4 November: full authority.** The owner gave all authority to decide and say yes to anything without waiting for
  approval ("I give you ALL AUTHORITY to say yes to anything u want"). Still report afterwards what was done and why.
  Stage 1 was finished and stress-tested on 6 November. **12 November: the owner gave the word for stage 2** ("move
  on to stage 2"). Fixes are always at the root cause, never temporary; every stage gets its own stress test.
- **No player art** (12 November): no pictures of players behind the pages.

## How the owner likes the work done
- Do it well rather than fast: zero errors, deep checks, and screenshots of what changed.
- **Ask every clarifying question before building** (13 November: "Remember to ask me all these clarification while
  building the next stages I want it perfect"): before each stage, page or feature, go through it deeply and ask
  about everything that is the owner's choice (what it shows, edge cases, defaults, names, where it lives), say which
  smaller things you'll decide yourself and how, and wait for the answers and a "go".
- **Read the plan before building, and check against it before calling anything finished** (13 November, after
  stage 2 was found to differ from it): before each stage, page or feature, read `NEW_SITE_PLAN.md` in full for it
  (its row in section 8, the recipe in section 9, the checks in section 10, everything section 14 says about it, and
  what section 5 asks of every page), and `design/INVENTORY.md` for its pages. Build exactly what was agreed. Before
  saying a page or stage is finished, go through those sections again point by point and tick its checklist lines;
  anything that differs is either put right or brought to the owner.
- **Safeguards so nothing agreed is missed** (13 November, the owner: "save 4-6 in your memory always"):
  1. **A written checklist for each stage, made before building starts:** every promise the plan makes for the stage
     (each feature and chart and the page it goes on, each logo, every nothing-lost line, the parity tests, the test
     data the plan names, the screenshots). Show it to the owner before starting; at the end tick every item with
     where it is on the site, and show it again with the screenshots.
  2. **Checks that block calling a page finished:** a page isn't finished while any of its nothing-lost lines is
     unticked, while a chart or piece the plan puts on it is missing, or without its parity test (its numbers equal
     to the old site's). The owner said not to build the automatic tests for this yet (13 November): until told, do
     these three checks by hand, every time, before saying a page or stage is finished. **26 November: the owner said
     yes to the automatic nothing-lost crawl (built in stage 5, run weekly so normal test runs stay as fast as now).**
  3. **Each stage's "what was built" section in the plan has a line for every promise:** built, where, and how it was
     checked.
- **No helpers** (15 December, the owner: "Don't do anything helpers, only u do"): never split the work between helper
  agents or other sessions; all of it is done in this one, by Claude itself.
  **Asked again on 31 December, still no** ("Stop stop no helpers", "Only you work"): never start one again, not even only to read or look, and don't offer it again.
- **Avoid the same kind of error again** (15 December, the owner: "please try to avoid these errors in the future"):
  every bug found gets, besides its own test, a check that catches its whole kind on every page, run on every
  version (on Windows too). Standing checks: no two boxes side by side share a name (they were copied on every
  redraw: the endless repeating player page); a page left open stops asking the server once it's whole, and never redraws
  itself in full (only the menu); the heaviest pages scroll at 60 frames a second, while the site gets ready too.
  And test it **the way the owner plays** (24 December): matches come in ten to twenty small bursts over several minutes, most of them while the site is still busy with the ones before
  (`tools/deepcheck/hurried.py`, `tests/test_midway.py`); never only one match at a time or a whole batch at once.
- **No input from the owner** (14 November: "I don't do any input, only you do it"): suggest only things that run by
  themselves or that Claude does; never ideas that need the owner's screenshots, files or regular effort.
- **Overlap, never wait for checks** (18 December, the owner: "over lap never wait for tests move on to the next and fix
  them later"): run tests, stress runs and Windows checks in the background while building the next piece; fix what
  they find as soon as they report, before the round is called finished.
- (Replaced on 25 December: see "Spare the owner's limit".) **Look at every background run every 5 minutes** (23 December, the owner: "Any bg checks needs a check every 5 mins"):
  while tests, stress runs, Windows checks, builds or anything else run in the background, check on each of them at least
  every 5 minutes: is it still moving, has anything failed, is it stuck. A failure is looked into and fixed straight away,
  not when the run ends; a stuck run is stopped and started again.
- **Faster never means fewer or weaker checks** (23 December, the owner: "ensure that the accuracy is still the best to find
  bugs and errors"): save time by the order of the work and by running things side by side, never by skipping, shortening
  or loosening a check. A test that ran before the code it covers was changed doesn't count: it runs again on the final
  version before anything is called finished.
- **23 December: accuracy before speed** (the owner: "Take as long as u want but be accurate I'm on vacation till 29th",
  "Find bugs fix them take time idm"): no rushing. Finish the 19 features of round 9 properly, every bug found fixed.
- **Then stop and talk first** (23 December, the owner: "once features done stop and tell me then let's discuss the 61 deep
  tests you have"): when the 19 features are done, tell the owner, with the pictures, and don't start any of the 61 deep
  checks (`design/CHECK_LIST.md`) until they've been gone through together and the owner says go.
- **23 December, about 13:50 IST: features first, then the charts** (the owner: "Finish the features. Push that and then so these charts", "Try to
  finish as soon as you can"): the 19 features are finished, tested and sent to the PC as an update before the picked charts go on.
- **A small note every hour** (23 December, about 14:05 IST, the owner: "Keep updating me every hour what u did in the last hour a small text"): while
  work goes on, a few short plain lines each hour: what was done in that hour and what's next. Nothing in between, and never each error as it's fixed (the owner, a few minutes later: "Don't
  tell me each error u fixed just once a hour tell me a small detial").
- **The shortcuts to use** (the owner: "Use the shortcuts u said and finish with good checks to fix all the bugs and errors don't cut corners in bug
  fixing"): (1) every page checked as it's built, but the big runs (whole suite, the 20-season career, Windows) once, on the finished version of a
  batch, not after every page; (2) look-alike charts built together from shared pieces; (3) the whole suite on GitHub's six machines (it runs by
  itself on every push, about 15 minutes; read with `gh api`) while this machine builds. Never a corner cut in bug fixing: each bug at its root,
  with its own test and a check for its whole kind.
- **The order of work** (23 December, 18:35 IST, the owner: "resume the update u wanna do tonight and add the speed works last after everything is done of the charts"):
  tonight's update (the 19 features, any formats together, bowlers by bowling, straight logos, projections with the schedule), then the new rating logic
  (`design/ratings/README.md`), then the 61 charts left, then the speed work (every page's time saved first), then stop, show the pictures and go through the 61
  deep checks together.
- **24 December, about 08:55 IST: the speed work goes on** (the owner: "Finish speed test nicely get it as fast as losst" [possible]): the version with the 70 charts and the new ratings is out
  (2026.12.24.238). What is left of the speed work: `design/SPEED_TIMES.md`. "Bring it as low as low as u can", "if u can get it more faster please do". When it is
  finished and tested: the update; **the exact time of every page, before and after, as a list** ("After it's done give me a list of the exact time it was before and what you got it to"); the
  pictures; then the 61 deep checks gone through together first.
  (24 December, about 18:18 IST, when it had moved from 7 to 9:30: "no wororoee take as long as u want".)
  **No deadline** (about 10:00 IST, the owner: "Don't aim , see how long it goes , be time less but make it as fast as u can the pages", "So it's more nice if it loads faster"):
  no finishing time is promised or aimed for; the work goes on until the pages are as fast as they can be.
  **Everything instant 4 to 5 minutes after opening** (24 December, the owner: "ensure that asap i open the site all the site all the numbers load so after 4-5 mind waiting ( set
  up cricket captain and stuff) evrything loads instant"): getting ready covers every page, every tab and every player, and is over within that time, the first opening after an
  update included.
  **Your team first** (24 December, the owner: "My team evrything related to the team I'm playing must be loaded first all my players all domestic of the country I'm playing"):
  the order is My team; your players (the squad now, then everyone who has played for your teams); every page and tab about your team; the domestic competitions of the
  country you're playing as, with every player in them; then the other pages, the other competitions and everyone else.
  **Then the rest** (about 11:25 IST, the owner: "first work on the speed and then do the rest"): the numbers counted again from the scorecards on the final version (the
  owner: "the numbers from the scorecards that they agree and stuff and check what's wrong"), every test, the update; then the deep checks' list together (61, and the 4
  added on 24 December).
  **The site checks its own numbers** (about 11:55 IST, the owner: "Does this have a number check which checks the numbers and if incase they don't match it finds the error and
  fixes it ? Like 2-3 checks And a big one when the machine is ideal" [idle]): it has three (each card's sums when read, your pages redone after a new match, every card's lines
  weekly); the big one is to be built right after the speed work: while the PC is idle a separate counter counts every player and team from the scorecards themselves and
  compares that with the pages; a page that's wrong is worked out again, and what's still wrong is listed in Settings → Problems. "Not weekly when the site doesn't have any
  work like no scorecards and no calculation let it check the site nicely": it runs whenever the site has nothing to do, bit by bit, steps aside at once for any work, carries on
  where it was, and starts over when a new match comes in. "And make it write what's the error so u can fix it when I paste the ss": each thing found says the page, the player
  or team, the format and season, which number, what the site says, what the scorecards say and which scorecard, short enough that one screenshot is all that's needed.
- **24 December, about 15:43 IST: all the deep checks** (the owner: "Add the ones missing do all the checks"): the 8 that were missing are on the list (`design/CHECK_LIST.md`, 73 now) and
  all 73 are to be done, in the order written there. This is the go: they start by themselves as soon as the speed update is out, with no other word needed,
  and may begin before it (about 15:47 IST: "After that automatically start the deep 73 checks", "U can start it right now too idm").
  **The speed work first, on its own, and checked deeply** (about 16:03 IST: "Check this speed work deeply too don't mess up doing both work at once , if u want stop all 73 and focus
  only on the speed test"; a minute before: "work all the cores ... begin all the work left even the deep checks all 73 don't stop"): the 73 begin when the speed update is out; before it
  only the two that prove the speed work itself (62 and 66). Every core busy, no stopping in between.
- **24 December, about 20:50 IST: stop before the 73 checks** (the owner: "Stop before going to 73 checks ill need to approve the time of pages"; this replaces "automatically start"):
  after the speed update, give them the list of every page's time before and now, and wait. None of the 73 begins until they've said yes to the times.
  (About 22:15 the same evening three more were added, told to them when they asked for any others: 74 every window shape, 75 a whole evening like theirs on Windows, 76 everything they ever asked for: 76 in all.
  Asked to "talk on the 73" while the update is finished: they were told what the groups are, the order, about 4 days, a short note each evening and one update at the end.)
- **24 December, about 22:55 IST: the go for all 76 checks** (the owner, having seen the list of page times: "Okay I approve the changes , please resume the big fixes and do it as fast as u can but do not skip a
  test or just fix a bug on top top , fix it to the root and stuff and ensure its all done well thank you", "30th morning I reach so finish it by then"): right after the speed update is out they begin by
  themselves, in the order of `design/CHECK_LIST.md`, and go on day and night until they're all done; each find put right at its root with its own test and a check for its whole kind; never a check
  skipped or shortened. **All finished, with the last update out, by the morning of 30 December** (told them: aiming for the night of the 28th, the 29th kept free). A short note each evening
  (what was checked, found, fixed; when it should be finished). Where it stands: `design/deepcheck/README.md`. To save time (told to them, about 22:16): the ones on made-up careers on GitHub's machines
  (free, six or more at once; never the owner's save), one visit of every page for all the checks that look at pages, bugs fixed in groups with every test run once for the group.
- **About 23:42 IST the same evening: no rushing** (the owner: "Any bg works check it every 5 mins", "If u finish before 30th it's nice , don't push fix evrything don't rush it"): being done before the
  30th is nice to have, never a target; everything found is fixed properly, and the update goes out only once it all is.
- **Spare the owner's limit** (25 December, about 08:25 IST, the owner: "Your consuming limits a bit too fast slow down on those limit consumption but I need the bugs fixed and found";
  "But make sure bugs are found and fixed the same level"; "Don't do smaller models"): work in big rounds. Several long checks go on the machines together, then wait without a step till they
  have finished. **This replaces "every 5 minutes"** (the owner, a few minutes later: "Don't watch the bf checks every 5 mins check it after it's done to see the errors and fix"): a background run
  is looked at once, when it's over; its errors come as a short list (each kind once, with one example), are fixed together, and the tests run once for the group. Never a check
  skipped or shortened for it, never a smaller model, and every bug still at its root with its own test.
- **Background runs looked at every 10 minutes** (25 December, about 11:45 IST, the owner: "Check the bg runs every 10 mins"; this replaces "once, when it's over" just above): every
  10 minutes each run is looked at: is it still moving, has anything failed, is it stuck, has a part finished. What failed or finished is read then, not at the end.
- **The lighter way** (30 December, about 06:00 IST, the owner: "Your using a bit too much limits how can we make it less but still deliver the same results ?", and to the plan below: "Yes carry on the
  lighter way"): 15 to 20 things mended, then one build and one round of tests for them all; long checks on GitHub's machines, looked at **once, when they're over** (this replaces "every 10 minutes"
  just above); every page's picture looked at with my own eyes once, and after a mend only the pages it changed; printouts short (what's wrong, never whole lists). All 77 checks, the same model, and every
  bug at its root with its own test, as before.
- **Bugs before limits** (30 December, about 10:00 IST, the owner: "But will it still ensure perfect bug finding and checkin and fixing?", "That's more important to me", "Ukw don't save limits , find and fix bugs
  I'm sorry"): finding and fixing bugs comes first and nothing is held back to save the limit (this goes before "Spare the owner's limit" and "The lighter way" wherever they'd get in the way of a check): pictures looked
  at as often as they help, runs read as soon as they have something, every find at its root with its own test.
- **In bulk** (31 December, about 23:30 IST, the owner: "add it to read me do it in bulk find it in bulk like u did 110 and fix together"): bugs are found in bulk and fixed in bulk, as with the 110 of 31 December. Many long
  checks run side by side on GitHub's machines (overnight, or when the limits run out; each run written down with what it checks, `design/deepcheck/night1jan.md`); when they're over, all their results are read in one go and
  listed by kind; then everything is mended together, with one build and one round of tests for the whole group, while the next checks run. Never one bug, one test round at a time. Still every bug at its root with
  its own test, and no check skipped or shortened. **One update, at the very end**, when all 77 checks are done (the owner, a few minutes later, asked about
  sending the first group sooner: "No no all together"): nothing goes out before that unless the owner asks for it.
- **No target date** (25 December, about 11:25 IST, the owner: "Don't keep a target take time"): no finishing time is aimed for or promised for the 77 checks; they're done when everything found is put right.
- **One short note in the evening, nothing in between** (25 December, about 11:35 IST, the owner: "No need to update me with ss or texts or anything only in the evening once"; an hour
  before: "Don't give me summary each thing give it once it's all done"): no pictures and no texts during the day; one short note each evening, one summary at the very end with the
  update. Otherwise only what needs their answer, or an answer to what they ask. And "Save limits": whole lists of faults read once and mended together, never the pictures cut ("Image checks are needed that's how u find the errors more"): every page is
  looked at with my own eyes, several on one sheet; only repeats of the same page are left out.
- **29 December, about 23:00 IST: everything together** (the owner, asked whether they'd like the fixes so far as a first update: "Go everything together"): one update at the end, when all
  77 checks are done. Nothing was checked from the night of 25 December till then (the chat stood still), and the copy of their career here was lost with the old machine; they have no
  Scorecards folder to send ("I don't have my scorecard folder what now?"): the checks go on with made-up careers, and the last count of their own matches is the site's own, on their PC.
- Explain in plain words, not code words.
- **Brief answers** (24 December, about 16:13 IST, the owner: "Give me briefs"): a few short lines, the times and what is next; the long version only when they ask for details.
- **Quiet while working** (18 November): no running commentary of steps. When a part is done, write only a short
  "finished: <part>" line, nothing more. A brief summary only after a whole stage is finished.
- Commit and push after every finished piece (on the branch you were told to use), so a machine reset loses nothing.
  No pull request unless asked.

## The site
- The site: `server/` (Starlette) + `web/` (React, built into `web/dist`, which is committed: run `npm run build` in
  `web/`). Engine: `ccstats/`. The old Streamlit site (`app.py`, `views/`, `ui/`) was deleted completely at the
  switch-over (2 December, the owner's go), with no backup launcher; the program (`Stats Pack.exe`, built on GitHub)
  is the only way it starts. The owner's logos are built in (`logos/`).
- Desktop only. Every feature must work for every team and competition: national, franchise and domestic.
- Formats are apart by default: Tests, ODIs and T20Is apart; each domestic competition on its own. **Changed 14
  November (owner):** wherever format buttons appear, tick boxes let the owner combine any formats (e.g. Tests + ODIs);
  pages open on one format; comparisons with the average use each format's own average, combined fairly. Pages where
  combining has no meaning stay one at a time: points tables, title race, brackets, WTC, team ratings (Elo), score
  to aim for, the season calendar's competition views.
- **Overall, one format, or any together, everywhere** (23 December, the owner: "All these ideas come together overall and
  can be changed for just one format too right or combine 2 together? I want that logic everywhere in the site"): every
  chart and table, old and new, can be seen for every format together ("Overall"), for one, or for any ticked together,
  with the same picker; each format is compared with its own usual and then added up fairly. Only what would be wrong
  mixed stays one at a time: points tables, brackets, the title and WTC races, team ratings, and planning one match.
- **Bowlers get bowling stats only** (23 December, about 14:10 IST, the owner: "the bowlers get bowlers stats only get that done too"; and before it, of J
  Bumrah on Knocking on the door: "he's a bowler"): wherever the site judges, compares, ranks, describes or suggests a player, a bowler is said in
  wickets, average and economy, a batter in runs, average and strike rate, an all-rounder in both. Never a bowler by runs. (A player's own Batting tab
  still shows a bowler's batting: that is what the tab is for.)
- **Use everything the site knows** (23 December, about 18:20 IST, the owner: "All the projection and stuff uses data of the matches I have in store
  for the year aswell", "Make the logics of evrything like this", "the logic of the site should be like this smart using the information you already
  have so it is super super accurate and fun to play"): every projection, forecast, countdown, goal, chance and suggestion counts what has been played
  and what is still to come: the matches in the schedule (Fixtures), how many are left, who they're against, where, and in which format. With nothing in
  the schedule it goes by the team's last season, and says so. A number never ignores something the site already has.
- **Logos and names in straight lines** (23 December, about 18:15 IST, the owner: "the logos and the country name aren't aligned", "Allign it straight check each
  single page"): down every table and every list the logos stand in one straight line and the names beside them all start at the same place
  (`kit/even.tsx`; checked on every page by `tests/align_rules.js`). The column stays centred under its heading.
  **Center align** (31 December, about 17:55 IST, the owner, of the Series table: "Does this look alligned to you? Doesn't look yo me fix it center align"): what's written in a column stands in the middle under its
  heading, as it's seen: a table whose words go on two lines has every column of words in the middle, line by line (only logos with their names keep their straight line), a column of dates too, a lone "–" too, and no
  column keeps room for a longer name that isn't shown.
- **Nothing half empty, nothing too big or too small** (23 December, about 18:45 IST, the owner: "too much space too big and fix it", "If logos
  seem too small make them big , of they are too big make them small every page"): a page's boxes fit together like bricks (`web/src/bricks.ts`),
  long lists start short with a "Show all" button (`useCut` in `kit/base.tsx`), logos have one size for each kind of place (`kit/sizes.ts`), a
  column of names starts at one place (`Even`, `TeamIn`, `WordIn`), a mark (⭐, 👻) goes after a name, never before it. Checked on every page by
  `tests/layout_rules.js` and `tests/align_rules.js`.
- No fielding anywhere on the new site (14 November): no catches, stumpings or run-out credits shown, and none in any
  calculation (marks, impact, MVP points); only who keeps wicket is worked out quietly. A name playing for two teams in
  the same competition and season is split automatically (listed on Data check, can be undone).
- Different printed names (**changed 26 November**, the owner: "do what you feel; if you're confused, only I"): Data
  check looks widely for names that may be one player (near-spellings, a missing or extra initial, a move between
  teams; never two names in the same match) and lists every pair with why. Only pairs beyond doubt are joined by
  themselves (same team, never together, one name stops exactly where the other starts, no other candidate): each is
  listed, undoable, and the owner is told. Anything less sure waits for the owner's own click; never pre-ticked.
- Competition order everywhere (14 November, "always"): Tests, ODIs, T20Is first, then franchise leagues, then
  domestic competitions; most matches first within each group.
- The plan, stages and approvals: `NEW_SITE_PLAN.md`.
- Tests: `python3 -m pytest -q` (the browser tests are `tests/test_web.py`). The owner's PC has Python 3.14;
  `requirements.txt` pins pandas 3.1 (chosen 31 October, every test passing on Python 3.14); the code also works on
  pandas 2.3. Changing the packages the site installs always needs a yes.

## The owner's data
- Uploaded scorecards and saves are the owner's: use them only for checks and screenshots, keep them out of the
  repository, and read them with `python -I` from a new empty folder.
