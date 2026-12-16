# Round of 15 December: the owner's bugs and features

Every promise of this round, made before building (CLAUDE.md safeguards). Each line is ticked at the end with where it
is on the site and how it was checked.

## Bugs (first)
- [x] Player page repeating its boxes without end and jumping while scrolling: three boxes shared one name (React's
      key), copied on every change of the formats behind the page (going from player to player). Fixed with a name each.
      Checked: old site 1→7 copies in eight switches, fixed site always 1; React's own warnings 14 → 0.
- [x] Never again, the whole kind: React's development check on every page and tab (`test_no_page_has_boxes_sharing_a_name`),
      going from player to player (`test_going_from_player_to_player_never_copies_a_box`), every kind of page back
      and forth (`test_every_kind_of_page_back_and_forth_shows_every_box_once`), idle pages stop asking and scrolling
      never jumps (`test_every_page_left_open_stops_asking_and_scrolls_without_jumping`, weekly and before each version).
      Checked by hand first on the save slice: 0 findings in every family; the test passed (14 min).
- [x] Pages still filling in ease off asking (½ s for 5 s, then 1 s, then 2 s): `askAgainIn` in web/src/main.tsx.
- [x] Smooth: the heaviest pages scroll at 60 frames a second (measured, fixed, kept as a check). Measured on the save
      slice at a quarter speed: no frame over 16.7 ms once ready. While the site got ready, frames dropped: every
      progress step (every 2 s) gave the settings every page reads a new copy, so each page redrew in full (16-22% of it
      at every step); fixed (web/src/shell/Shell.tsx), now only the menu redraws (1-2%), and no frame drops while getting
      ready either. Also: tables are explained again only where they changed. Checks:
      `test_a_page_left_open_never_redraws_itself_in_full` (every run; fails on the old site) and
      `test_the_heaviest_pages_scroll_at_60_frames_a_second` (weekly and before each version).

## Opponent preview, rebuilt in the owner's order (main tab; other tabs stay)
All in Teams → Opponent preview → Match plan (the first tab, `server/matchplanpage.py`, `ccstats/matchplan.py`,
`web/src/pages/MatchPlan.tsx`); one Home / Away / Neutral pick drives every venue part. Checked: `tests/test_matchplan.py`
(every number counted again from the scorecards; every part there for Tests, ODIs, T20Is, IPL, T20 Blast, Ranji
Trophy; no fielding), screenshots on the save slice (Australia v Namibia, T20Is).
- [x] The opponent: their record and last 5 (the banner above the tabs) and current form (both sides "in form").
- [x] Toss: bat or bowl first, from this format at this kind of venue for both teams ("At the toss").
- [x] Batting first: the score to aim for; bowling first: what to keep them to, by venue; Tests: the first-innings
      totals that won there and the 1st and 2nd innings averages ("Score to make, total to keep them to"; the full
      score-to-aim box folded under "More").
- [x] Their key batters to get early, and their weakest (top 6 only, their side as picked now: last series or last 5).
- [x] Their average first-innings score, and what they keep teams to bowling first ("their usual totals").
- [x] The average where the match is ("The average where the match is"; Tests 1st and 2nd innings).
- [x] Their best and weakest bowlers, and their lower order ("their best and weakest").
- [x] Your players in the recent XI who need to prove themselves (a series mark under 4.0 in 2+ games, or a lean last 5).
- [x] Head to head (in short, with a button to the Head to head tab).
- [x] Collapses and their tail; fast scorers v anchors; their openers both ways; who gets whom out ("Ideas for the match").
- [x] Series state ("The series", when the next match is part of one).
- [x] Records within reach, last.
- [x] How the plan went, after the match: the match page ("how the plan went", for your teams) and the Inbox (one
      message for each of your last 5 matches). Checked: `test_how_the_plan_went_judges_the_plan_made_before_the_match`.
- [x] Suggested XI: batting order, openers, the new-ball pair, balanced like the recent XIs, from the side as it is now
      (matched 7.5 of 11 picked on average over Australia's last matches in the save slice).
- [x] Who to bowl at whom; your own weak spots; best new-ball and opening pairs ("Ideas for the match").
- [x] (Asked during the round) A weak spot is only ever one of the 1st to 6th wickets, everywhere it's named
      (`ccstats/preview.py` WEAK_UPTO; `test_a_weak_spot_is_never_the_tail_anywhere`).

## Player figures
- [x] Best batting position: Batting tab, "At each batting position" (already built; ★ marks the best).
- [x] By innings: Batting and Bowling tabs, "Innings by innings" (already built; Tests 1st-4th, one-day 1st/2nd).
- [x] New ball or later: Bowling tab, Innings by innings → New ball (already built).
- [x] A short "where to bat / when to bowl" summary near the top of the Batting and Bowling tabs, linking down ("Where
      to bat them", "When to bowl them").
- [x] New ball view: strike rate, wickets an innings, top-order wickets, and a one-line verdict
      (`test_new_ball_or_later_says_its_verdict`).
- [x] Leaders → Stat by stat: a pick for the innings (batting/bowling first or second; Tests 1st-4th), next to the
      batting position pick (`test_the_innings_pick_counts_only_that_innings_of_the_match`).
- [x] Team pages (Squad): each player by innings and by position ("Batting innings by innings", "Bowling innings by
      innings"; `test_squad_shows_each_player_innings_by_innings`).

## Series marks
- [x] Fairer marks: one match at most 8.5, two 9.3; quality of wickets, breaking partnerships, runs when others failed,
      match situation (`ccstats/marks.py`; `tests/test_marks.py`).
- [x] Seasons → Series marks: every series played, every player's mark with why, both teams (`test_series_marks_page`).
- [x] Player page: every series of a player with the new marks (one decimal: "Marks out of 10 · every series").
- [x] Team of the series and the most improved player (Series marks page).

## Player tags
- [x] On the player page card: what kind of batter and bowler each is, each with why
      (`test_player_tags_say_what_kind_of_player_and_why`).

## More ideas picked
- [x] Selection alerts in the Inbox before a series (`test_selection_alert_before_the_next_series`).
- [x] Season projections for your players (My team → "Season projections"; `test_season_projections_are_your_players_on_pace`).

## At the end
- [x] Settings → All features lists every new page and part; What's new (design/WHATS_NEW.json).
- [x] The guide; full tests, the checks on the owner's saves, Windows, one version published (2026.12.16.159), the program and guide sent.

## The plan for the rest (agreed 16 December, starting 11:00 IST; finish around 12:30–1:30 pm IST)
Check-ins every 10 minutes (the owner, 16 December).
- [x] Speed (done: My team whole in 26 s, the Inbox's count at 48 s; `test_work_done_behind_waits_for_the_page_being_worked_out_and_gives_way_between_its_steps`; 137 tests for the changed parts and the frozen answers pass): the first page on a fresh start (92 s, now 56 s after the work in progress pushed as f55e84e) to about
      20–25 s: the work still running beside My team moved out of its way. Then the tests for the parts changed run
      here, and the frozen answers checked unchanged.
- [x] (older save: 94 pages, every tab and pick, 0 findings) At the same time (side by side, not one after the other): the full tests, normal and weekly, run by the Windows
      build on GitHub, testing and publishing in one run (publish only once every test passes; a failure is fixed
      and the one run started again), while the deep owner-like check of the older save ("Save 2040") runs here,
      every bug it finds fixed at the root with its test.
- [x] The guide's version line, What's new, this checklist; the program and the guide sent to the owner (2026.12.16.159).

## Last super stress test (16 December, the owner's ask)
- [x] The owner's whole new save from nothing, the folder watched: 120 fast page switches while it got ready with 150
      new matches arriving (one saved in two halves): 0 errors; all 5,365 matches in; 115 pages opened whole and looked
      at as screenshots: no errors, wrong words or server errors.
- [x] Found and fixed (each with its test or rule): logos rescanned the Scorecards folder on every logo; "No. 7.0" in
      the Squad tab (every page now checked for a decimal position); best format and best batting spot from too few
      games (Planner included); a long series name squeezed in its picker (a fit rule for every page); two wordings.
- [x] Full Windows tests (normal and weekly) passed; version 2026.12.16.165 published and sent.
