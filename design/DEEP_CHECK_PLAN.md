# The deep check: 7 days (19–26 December 2026)

The owner, 19 December (before a week's holiday): "I want a deep deep deep checking of all the site, under very much
stress and very very strict and very precise checking … a plan which can last 7 days." And: "What all checking can u
do?"

**Stopped on 22 December, the owner's word ("Stop the dep checks what I asked you to do"). Never start it again unless
the owner asks.** Days 0 and 1 were mostly done (the board below); the four bugs found are fixed. Still open from it: one
complete run of every test on the last fix (49c37a2), before the next program update; and a no-result game says the side
that never batted "replied with 0/0" (wording, not fixed yet).

This file is the plan, the status board for the week, and the place where each day's results are written.

## The rules for the week

- **Strict means zero.** Every check below has a pass line, and the pass line is zero unless it says otherwise: no
  number different from its recount, no rule broken, no server error, no error in the browser, nothing overlapping,
  cut or split, nothing lost after a crash, no page slower than today's timing.
- **Every bug found:** fixed at its root, given its own test, and given a check that catches its whole kind on every
  page (run on every version, Windows too). Then the full tests run again, and the fix is committed and pushed
  straight away, so nothing is lost if the machine is reset.
- **Nothing needs you.** Anything that is a choice rather than a bug (how something should look or be counted) is
  written under "For when you're back" at the end of this file, never waited on. No new features while you're away.
- **The data:** copies of your two saves (the 2039 save, 5,365 matches; the 2038 save with its World Cups), never
  changed and never leaving this machine; the made-up careers (the 20-season one, and bigger ones made for this week);
  and the test scorecards.
- **Done by me in this session only** (no helpers). Long checks run in the background while I work on the next one;
  anything they find is fixed before the day is called finished.
- **A short note each evening:** what was checked, what was found, what was fixed (the owner's pick, 19 December).
- **One update at the end** (the owner's pick): every fix of the week published once, on day 7; earlier only if a bug
  could lose or damage a career.
- **Check-ins every 3 hours** (the owner's pick): a scheduled task named "Deep check check-in", deleted on day 7.
- **Finding and fixing bugs is the goal, not saving usage** (the owner, 19 December: "ensure saving limits isn't the
  goal, finding and fixing bugs is"): every check-in does real checking work (the next checks of the day, reading
  every result, digging into anything odd), and usage is never a reason to skip, shorten or put off a check.

## Everything I can check (37 kinds)

### A. The numbers are right
1. **A second count from the scorecards.** A separate small reader of the raw scorecard files, sharing nothing with
   the site, counts again every player's and team's basics (matches, runs, balls, outs, fifties and hundreds,
   wickets, runs given, best figures, results, totals) for every competition and season of both saves. Every page's
   figure is compared with it. Pass: not one difference.
2. **Matches worked by hand.** About 50 matches of every kind (Tests, ODIs, T20Is, the Hundred, ties, super overs,
   rain games, follow-ons, declarations, innings wins, retired players): every figure the site shows for them checked
   line by line against the scorecard.
3. **The same number everywhere.** Every fact shown on more than one page (a player's runs on their page, Stat by stat,
   Leaders, Compare, Team leaders, the record books, My team, the Inbox, match pages, Series marks) must be the same on
   all of them. Every page and pick is crawled to find them.
4. **Sums and rules.** Won + lost + drawn + tied + no result = played; every percentage from 0 to 100, and breakdowns
   adding to 100; averages, strike rates and economy worked out again; points tables and net run rate worked out
   again from the results; brackets matching results; champions being the final's winners; ranks in order (ties
   sharing a place); team rating points gained and lost balancing; marks within 0 to 10; win + draw + lose chances
   adding to 100; nothing negative, nothing blank where a number belongs.
5. **Saved answers never out of date.** On your save, the next 30 matches added one at a time; after each, every page
   the running site shows is compared with the same page worked out from scratch. Also: closing and opening again,
   and asking twice, give exactly the same answers.
6. **The order never matters.** The same scorecards read in another order, in batches or all at once, or with a match
   taken out and put back, give exactly the same answers.
7. **Formats ticked together.** Wherever formats can be combined, counts and runs equal the separate formats added,
   and comparisons use each format's own average.
8. **Rare situations on purpose.** Made-up scorecards for every rare case (all out for 0, 10 wickets in an innings, a
   hat-trick, a tied super over, a rain-rule result, an innings full of wides and no-balls, a player for two teams, a
   renamed competition, the Hundred's five-ball sets), each with the right answers worked out by hand.

### B. It never breaks
9. **Broken scorecards.** Thousands of damaged copies of your cards (cut short, saved in parts, doubled, odd
   characters, other languages' dates, renamed teams and competitions, junk files in the folder). Pass: never a
   crash, the problem listed, a half card never counted.
10. **Every page with odd picks.** Every address with wrong, missing or strange values (an unknown player, empty, very
    long, symbols, accents). Pass: never an error page, always a sensible answer.
11. **Every change undone.** Everything you can change (joining or splitting names in Data check, hosts, schedule,
    goals, notes, your teams, size and colours, backups and restore, removing a career) done and undone. Pass: the
    career and settings come back exactly as they were.
12. **Safety.** Names in scorecards that look like code or file paths never run or open anything; the site never reads
    or writes outside its own folders.

### C. Under heavy stress
13. **A week-long run.** The site left running for days, a new match arriving every few minutes (as when you play),
    while a robot browses fast with many tabs. Pass: no errors, memory steady, pages as fast on day 6 as on day 1.
14. **Pulling the plug.** The program killed at 200 random moments (while saving, backing up, updating, getting ready).
    Pass: every restart comes back with nothing lost or damaged.
15. **Trouble with the disk.** A full disk, a read-only folder, a slow folder, the Scorecards folder vanishing and coming
    back.
16. **Huge careers.** Made-up careers 3 and 10 times the size of your save (15,000 to 50,000 matches, 50 seasons and
    more). Pass: still right, and within time and memory limits.
17. **Floods.** 500 cards at once, the same card saved ten times, cards dated far ahead.

### D. The pages look right
18. **Every page, tab and pick in the browser**, at all four sizes, light and dark, three window widths and every logo
    size. Pass: no browser errors, nothing overlapping, cut, spilling or split mid-word, every column lined up under
    its heading, no box shown twice, no page redrawing itself.
19. **Every link and button pressed.** Every name opens the right player, every match the right match; no dead ends.
20. **Smoothness.** The heaviest pages scroll at 60 frames a second, and switching pages never jumps.
21. **My own eyes.** I look at a screenshot of every page for anything odd a robot can't judge.

### E. The words read right
22. **Every sentence on every page** collected and checked: "a" or "an", plurals ("1 matches"), "nan", "None" or
    "undefined", words or spaces doubled, brackets not closed, numbers in a sentence agreeing with the table beside
    it, the same thing always called by the same name, British spelling, every box with its "What it is" and "What
    it's for".
23. **Settings → All features and What's new** match what is really on the site.

### F. The program and Windows
24. **On Windows** (GitHub's Windows machines, free for this public repository): a fresh install from the zip, the update
    from each of the last five versions (careers, notes and settings intact), German dates and numbers, OneDrive,
    accented names, two cores, a nearly full disk, only one copy open, closing cleanly. Every test and the weekly ones.
25. **Speed watch.** Every page, the getting-ready after an update and after a new match, timed each day against
    today's numbers. Pass: nothing slower.

### G. More ways (the owner: "What else can we do … find ways? Screenshot checking?")
26. **Screenshots compared.** A screenshot of every page kept today as the baseline; after every fix, every page shot
    again and compared pixel by pixel. Pass: nothing changed that the fix didn't mean to change.
27. **What's drawn is what was sent.** Every number visible on the screen (charts' labels and hover boxes included)
    compared with the figures the page was given; every chart's bars and points against the table beside it.
28. **Readable everywhere.** Every word's colour against its background, light and dark (nothing faint or invisible),
    nothing smaller than the agreed size, nothing hidden behind something else.
29. **Checking the checks.** Small deliberate mistakes put into the code one at a time (an average divided by innings
    instead of outs, a win counted for the loser, a season off by one); every one must be caught by a test. One that
    slips through shows a blind spot, and a test is written for it.
30. **Random careers.** Thousands of random but valid made-up careers through the second count (1) and the rules (4).
31. **Everything, not samples.** Every player's page (thousands), every team in every competition and season, every
    preview pairing: opened and checked.
32. **The same answers on your PC's setup.** Every page's answer on Windows with your Python and pandas versions
    compared with the answers here. Pass: identical.
33. **A robot let loose.** Random clicking, typing, going back and forward, changing sizes, for hours. Pass: no error.
34. **Pages left open.** Pages left open for a day while matches arrive: they update, never get stuck, and the browser's
    memory stays steady.
35. **Every scorecard's own sums.** For every card of both saves: batters' runs and extras make the total, bowlers' runs
    and byes make the total, wickets match the falls; and what the site does with a card that doesn't add up.
36. **The code read through.** The checking tools that read code for mistakes run over all of it; the parts no test ever
    runs are found and given tests.
37. **The calendar.** The season changing on 1 April, leap days, the year's end, matches dated ahead: "this season", the
    Inbox and the weekly backups at each.

## Day by day (times in IST)

- **Day 0 · Sat 19 Dec (today):** set up. The week's checking tools written into the repository (tools/deepcheck/,
  never with your data); room made on the disk; today's numbers kept as the baseline (every page's speed, the counts,
  a screenshot of every page for 26); the week-long run (13) started in the background; the map of code no test runs
  (36) started.
- **Day 1 · Sun 20 Dec:** the numbers, part 1: every scorecard's own sums (35), the second count from the scorecards
  (1), matches worked by hand (2), rare situations on purpose (8); random careers (30) in the background.
- **Day 2 · Mon 21 Dec:** the numbers, part 2: everything opened, not samples (31), the same number everywhere (3),
  sums and rules (4), formats ticked together (7).
- **Day 3 · Tue 22 Dec:** saved answers and order: the 30 new matches compared with from-scratch every time (5), the
  order never matters (6), the same answers twice, the calendar (37); the same answers on your PC's setup (32)
  with the Windows run.
- **Day 4 · Wed 23 Dec:** it never breaks: broken scorecards (9), odd page picks (10), every change undone (11),
  safety (12); checking the checks (29) and the code read through (36) start, running into day 6.
- **Day 5 · Thu 24 Dec:** heavy stress: pulling the plug (14), disk trouble (15), huge careers (16), floods (17); pages
  left open (34); the week-long run's halfway report (13). Windows run.
- **Day 6 · Fri 25 Dec:** pages and words: every page, tab and pick in the browser (18 to 21), screenshots compared
  (26), what's drawn is what was sent (27), readable everywhere (28), the robot let loose (33), every sentence
  (22, 23), screenshots looked at.
- **Day 7 · Sat 26 Dec:** the program and Windows: install and update from older versions (24), speed watch (25), the
  full tests and weekly ones on Windows; the final report; one update published with every fix of the week, with the
  guide, if anything was fixed.

Running all week in the background: the week-long run (13), and the full tests after every fix. Windows: every day
there was a fix.

## How I keep working while you're away

Scheduled check-ins into this session every few hours, ending by themselves after day 7. Each picks up from the board
below. If the machine is ever reset, every tool and fix is safe in GitHub; your saves exist only on this machine, so if
they ever vanish the checks carry on with the made-up careers and the test scorecards, and the evening note says so.

## Status board

- [x] Day 0 · set up: tools in tools/deepcheck/ (second count, week-long run, screenshots, page list), disk room (45 GB
  free), baseline numbers (yesterday's speed of all 308 pages) and screenshots (305 pages, no errors), the week-long run
  started (restarted the same day to behave like real use: matches in bursts, a person's pauses, a ten-minute flood every
  three hours; the first version asked nonstop, so the site never got the quiet moments it uses to get ready), the
  code map (36) running
- [ ] Day 1 (stopped here) · [x] 35 scorecards' own sums · [x] 1 second count (both saves) · 2 matches by hand (some) · 8 rare situations · [x] 30 random careers (8 made, no differences)
  - 35 and 1, done on day 0 on both saves (11,162 cards; 308,660 batting lines, 142,904 bowling lines, 227,655 falls of
    wickets, every total, extra, result, margin and player of the match): no difference left but the 16 the site
    already puts right and lists on Data check (a batter the game reprints "retired hurt", runs or balls the game left
    off the bowlers), each looked at. Found one bug (below).

### Found and fixed

1. **Follow-on games kept in the wrong order** (day 0, second count). In 8 drawn games on the 2039 save (and none on
   the 2038 save) the side batting second followed on and then declared; the site kept the innings in the printed order
   (team by team), so their declaration, the fourth innings and the chase went to the wrong side (team pages'
   follow-on and declaration counts, fourth-innings figures). Root fix: in a draw the side batting last is the one
   that could have (not bowled out and not past the other side's runs). Its own test, the whole kind checked on every
   test card and on both saves (every four-innings game in an order that fits its result: 87 and 119 games moved, all
   fit). Commit cf07de4.
2. **A partnership the scorecard can't name read " & : 21"** (day 1, hovering the match page's charts). The
   scorecard gives the fall of wickets but not who was out at each, so about a third of stands can't be named; the
   match page's partnership chart then showed blank names around "&". It now says "6th wicket (the scorecard can't
   tell who)", as the team page and the season wrap already did. Its own test, and the whole kind: every chart's
   tooltips on a match page (all three tabs), a player's page and a team's page swept with the mouse, none with a
   name missing, nothing after a colon, or undefined/null/NaN (fails on the old build). Commit 84be659.
3. **The win chance after a follow-on, and two sentences about it** (day 1, matches by hand). In 8 to 14 games with a
   follow-on, the last two innings had only other follow-ons to learn from, so the line jumped 30 points on one wicket.
   Every chase now counts together, seen from the side batting. "The turning point came at India 164/7" read as if a
   wicket had cost the side bowling: it now names the stretch ("between India 97/6 and 164/7"); and "Start of innings 1"
   is said in words. Tests for each, and every match page of the test career swept. Commit 2bd073c.
4. **A super-over win didn't count in the series score** (day 1, matches by hand). South Africa won a tied T20I in the
   super over and the report said "level at 0–0". One rule now counts it in every series score: the match report, the
   series list, the match plan, the series story and the team page. Its own test, every one of those places against a
   separate count. Commit 49c37a2 (its own and related tests passed; the full run is still to do).
- [ ] Day 2 · 31 everything opened · 3 same number everywhere · 4 sums and rules · 7 formats together
- [ ] Day 3 · 5 saved answers never out of date · 6 order never matters · 37 calendar · 32 your PC's setup · Windows
- [ ] Day 4 · 9 broken scorecards · 10 odd picks · 11 every change undone · 12 safety · 29 and 36 start
- [ ] Day 5 · 14 pulling the plug · 15 disk trouble · 16 huge careers · 17 floods · 34 pages left open · 13 halfway · Windows
- [ ] Day 6 · 18 every page in the browser · 19 every link · 20 smoothness · 21 screenshots · 26 compared · 27 drawn = sent · 28 readable · 33 robot · 22 words · 23 features list
- [ ] Day 7 · 24 Windows install and updates · 25 speed watch · full tests on Windows · final report · update published

## For when you're back

(Choices found during the week that are yours to make; none waited on.)

## The evening notes

(One short block a day: checked, found, fixed.)
