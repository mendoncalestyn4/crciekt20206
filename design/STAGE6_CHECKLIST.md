# Stage 6 checklist (made before building, 3 December)

Every promise the plan makes for stage 6 (`NEW_SITE_PLAN.md` section 8's row 6, section 24 and the owner's answers in
section 25). Each line is ticked at the end with where it is and how it was checked. Nothing is built until the owner
says go. Order (the owner's answer): speed, then sizes, then notes; the size pictures are shown first so the owner
picks while the speed work goes on, and the notes are built once per kind of box (the owner's picks of 3 December).

## A. Speed (as fast as reasonably possible; every number exactly the same)
- [ ] 1. Saved work kept after an update (each saved sum stamped with only the code it uses; the read-in scorecards
      kept unless the code that reads them changes), from the parked patch `design/parked/stage6_speed_first_open.patch`
- [ ] 2. The page you open goes first (the background getting-ready waits)
- [ ] 3. The slowest sums made quicker (timed on a copy of the owner's career; every page in section 24's list)
- [ ] 4. The page shown at once, each heavy chart saying "working…" until its numbers are final (no number shown before
      it's final)
- [ ] 5. Scorecards read on all the computer's cores (full speed always, also while the game runs: the owner's answer)
- [ ] 6. Smaller answers sent to the browser
- [ ] 7. The heavy sums for a new match done the moment the save folder changes
- [ ] Pages never grow slower the longer you play (the long run's slowdown, found with `tools/deeptest/deep8d.py`)
- [ ] The very first page after a cold start (187 s on the owner's save) and every first open in section 24 timed
      before and after, the seconds reported
- [ ] No limit on the saved work's disk space (the owner's answer)
- [ ] Checks: every page on a copy of the owner's career worked out the fast way and from scratch, every number equal;
      a saved sum used only for exactly the same scorecards, Data check choices and code; the frozen copy of the
      owner's save (stage 5) equal; a speed guard test; the full tests and the Windows run

## B. Sizes
- [x] Pictures of the site at different sizes (fonts, numbers, tiles, gaps; the match summary and the Player of the
      Match panel named by the owner), for the owner to pick from — ✓ 3 December: four pages at 100/90/80/70%; the owner picked 90%
- [ ] The picked size (90%) everywhere, with a choice in Settings (100, 90, 80, 70%), logos keeping their size next to the text, checked at every screen width (fit and
      alignment rules) in every look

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
- [x] A switch in Settings to hide the notes (on to start) — ✓ Settings → Size → Notes (Show / Hide), kept with the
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
- [ ] The stage 6 stress test: every check run again on the final version, here and on Windows (full tests, the frozen
      copies, the new-user checks, every page of the owner's save with the logos at every width)
- [ ] A new version of the program published with everything (the owner's answer: only after stage 6), and the
      update from today's version checked on Windows
- [ ] This checklist ticked, each line with where it is and how it was checked
