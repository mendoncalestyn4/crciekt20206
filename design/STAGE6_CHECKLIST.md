# Stage 6 checklist (made before building, 3 December)

Every promise the plan makes for stage 6 (`NEW_SITE_PLAN.md` section 8's row 6, section 24 and the owner's answers in
section 25). Each line is ticked at the end with where it is and how it was checked. Nothing is built until the owner
says go. Order (the owner's answer): speed, then sizes, then notes; the size pictures are shown first so the owner
picks while the speed work goes on, and the notes are built once per kind of box (the owner's picks of 3 December).

## A. Speed (as fast as reasonably possible; every number exactly the same)
- [x] 1. Saved work kept after an update (each saved sum stamped with only the code it uses; the read-in scorecards
      kept unless the code that reads them changes), from the parked patch `design/parked/stage6_speed_first_open.patch`
      — ✓ `ccstats/keep.py` (version_of per module, on_disk, by_matches); tests/test_speed.py: heavy sums survive a
      restart and an update to other code, worked out afresh when their own code changes, never shared between
      different scorecards, the read-in scorecards kept across an update, and (9 December) cards read before still
      reach the disk
- [x] 2. The page you open goes first (the background getting-ready waits) — ✓ server/app.py (ASKING: the warm-up
      waits while a page is being answered); at a start, every player of your teams is ready before anyone else's
      (checked on the new save: all 161 first, ~231 s from a fresh start)
- [x] 3. The slowest sums made quicker (timed on a copy of the owner's career; every page in section 24's list) — ✓
      excitement ratings on all cores (Tests 17 s -> 7 s), partnerships from plain lists (2.7 s -> 1.0 s), text
      lookups each item once (one lookup 2.3 s -> 0.02 s, `ccstats/fastisin.py`), games, collapses, tracked fixtures,
      team report and the rankings window worked out once; each checked equal to the old answers on the owner's save
- [x] 4. The page shown at once, each heavy chart saying "working…" until its numbers are final (no number shown before
      it's final) — ✓ server/progress.py and `Working` in web/src/kit/base.tsx; My team's first tiles in under a
      second on the old save, the rest filling in; tests/test_progress.py
- [x] 5. Scorecards read on all the computer's cores (full speed always, also while the game runs: the owner's answer)
      — ✓ ccstats/readcards.py; tests/test_speed.py: read on all cores gives exactly what reading one at a time gives;
      a few new cards are read without helpers
- [x] 6. Smaller answers sent to the browser — ✓ every answer squeezed (gzip) and written compactly; measured on the
      owner's save: the biggest page 69 kB as sent (Players), My team 14 kB, most pages under 10 kB
- [x] 7. The heavy sums for a new match done the moment the save folder changes — ✓ the folder checked every 2 s, the
      new cards taken in the quick way (checked against a full redo: tests/test_speed.py), then your team's pages got
      ready at once; sums kept by their own matches, so only what the new match touches is worked out again. The
      play-20-matches test on the new save: My team ready in about 0.3 s after each new match
- [x] Pages never grow slower the longer you play (the long run's slowdown, found with `tools/deeptest/deep8d.py`) —
      ✓ deep8d on the new save, 20 matches added one at a time (with other checks running): no page grew steadily
      slower from the first matches to the last (My team 0.33 s -> 0.24 s, Records 24 s -> 19 s, a player 7.6 s ->
      8.7 s, the rest within noise); then Records 17 s -> 4.8 s and Rankings 14 s -> 7.9 s after new matches (9 December)
- [x] The very first page after a cold start (187 s on the owner's save) and every first open in section 24 timed
      before and after, the seconds reported — ✓ old save, fresh start: My team's first tiles 0.9 s, the whole page
      42 s (was 187 s); after a normal restart every page about 0.1 s. New save (5,441 matches): the career open in
      11.5 s, My team whole in 31 s; after a restart, open 0.3 s and every page 0.2 s or less. After 25 new matches
      (isolated): My team 25 s -> 18 s, Records 17 s -> 5 s, Rankings 14 s -> 8 s; with the site's getting-ready
      finished, My team 0.3 s after each new match
- [x] No limit on the saved work's disk space (the owner's answer) — ✓ nothing in keep.py trims the saved work; only
      the server log is moved aside past 1 MB
- [x] Checks: every page on a copy of the owner's career worked out the fast way and from scratch, every number equal;
      a saved sum used only for exactly the same scorecards, Data check choices and code; the frozen copy of the
      owner's save (stage 5) equal; a speed guard test; the full tests and the Windows run — ✓ 9 December: the new
      save opened from a career grown in batches against one made from scratch, 238 answers, 0 different; the old and
      the new save together, the old added in five batches, each batch's pages against a fresh read: 0 different;
      tests/test_speed.py (a changed card or choice never given old answers, sums never shared between scorecards or
      between counting fielding or not, the speed guard); the frozen copies equal (only the new match links moved,
      saved again with the reason); the full tests 1,824 passed; the Windows tests and the program build passing

## B. Sizes
- [x] Pictures of the site at different sizes (fonts, numbers, tiles, gaps; the match summary and the Player of the
      Match panel named by the owner), for the owner to pick from — ✓ 3 December: four pages at 100/90/80/70%; the owner picked 90%
- [x] The picked size (90%) everywhere, with a choice in Settings (100, 90, 80, 70%), logos keeping their size next to the text, checked at every screen width (fit and
      alignment rules) in every look — ✓ Settings → Colours → Size (100, 90, 80, 70%; 90 to start), kept with the
      program's settings; tests/test_web.py `test_the_size_picked_in_settings` and the logo sizes per place
      (`test_each_places_logos_at_the_size_picked`); the fit and alignment rules in the browser tests at every width,
      dark and light (304 passed, 9 December), and on the owner's save at 1280 to 2560

## C. A note for every section
- [x] Every section on every page (the innings-by-innings tile's sections too) gets a note behind a small ⓘ beside its
      title: a full explanation of what it shows, every column and number, with the owner's own numbers on that page —
      ✓ 9 December: written out in `web/src/notes/` (myteam, player, insights, leaders, stories, preview, common) and on
      each page; a box holding a table or a chart with its own three lines gets its note from them automatically
      (`kit/base.tsx`, Tile: each column's meaning, the first row read out, the table's own remark), so no box is left
      without one. Checked by opening every ⓘ on every page in the browser on the owner's save (`notes_all` probe):
      the only boxes without a note are the pickers at the top of pages and boxes with nothing to show
- [x] The three lines under each chart (What it is / Who's best / What it's for) stay; the ⓘ adds the rest — ✓ the
      lines are untouched; each chart's note adds how it's read and worked out
- [x] A switch in Settings to hide the notes (on to start) — ✓ Settings → Colours → Notes (Show / Hide), kept with the
      program's settings (`/api/program` "notes"); tested in `tests/test_program.py`
- [x] Every note checked against what the page shows (no note saying a number the page doesn't), for every team and
      competition kind; no fielding anywhere — ✓ every rule a note states was read from the server and engine code
      first (wrong first drafts put right: Elo/strength/depth, the score to aim for's fit, "Expected" meaning different
      things in different tables); every "Here" and "First row" number is read from the box's own data. The probe read
      every note on national (England, India), franchise (IPL, Gujarat Titans) and domestic (CSA Titans v Knights)
      pages for blanks, wrong dates, run-together words, gendered words and fielding: found and fixed a date shown as
      2039-09-07, three run-together words, "Titans's" possessives, and two shared column meanings that were wrong
      for one table

## D. Final checks
- [x] The stage 6 stress test: every check run again on the final version, here and on Windows (full tests, the frozen
      copies, the new-user checks, every page of the owner's save with the logos at every width) — ✓ 9-10 December:
      full tests 1,824 passed here; the Windows tests, the frozen copies and the new-user checks (German dates, two
      cores, a nearly full disk) passing on GitHub; the new save: junk addresses 21,206, every page and choice for 400
      players 21,659, the match-link crawl 603 pages and tabs, every page at 1440 and 1600 in light and dark (520 pages,
      one label fixed); both saves as one career (11,237 matches): five batches against a full redo 0 different, every
      split 27,443 records, junk 21,206, every page and choice 22,075, the match-link crawl 606: 0 problems; the
      server's problems list empty after each
- [x] A new version of the program published with everything (the owner's answer: only after stage 6), and the
      update from today's version checked on Windows — ✓ 10 December: version 2026.12.10.114, then 2026.12.10.117 with the last fix, published (built and
      started on GitHub's Windows machine, the new-user checks with German dates and two cores, the nearly-full disk);
      the real update test there: the version before found it by itself, backed the career up, installed it and
      reopened as 2026.12.10.114 with the career as it was. The owner's own update from the 27 November version: on
      their PC
- [x] This checklist ticked, each line with where it is and how it was checked — ✓ 10 December; the plan's section 26
      has the same, a line for every promise
