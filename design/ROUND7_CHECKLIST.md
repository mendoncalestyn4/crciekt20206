# Round of 15 December: the owner's bugs and features

Every promise of this round, made before building (CLAUDE.md safeguards). Each line is ticked at the end with where it
is on the site and how it was checked.

## Bugs (first)
- [x] Player page repeating its boxes without end and jumping while scrolling: three boxes shared one name (React's
      key), copied on every change of the formats behind the page (going from player to player). Fixed with a name each.
      Checked: old site 1→7 copies in eight switches, fixed site always 1; React's own warnings 14 → 0.
- [ ] Never again, the whole kind: React's development check on every page and tab (`test_no_page_has_boxes_sharing_a_name`),
      going from player to player (`test_going_from_player_to_player_never_copies_a_box`), every kind of page back
      and forth, idle pages stop asking, scrolling never jumps (the churn check, made a test).
- [ ] Pages still filling in ease off asking (½ s for 5 s, then 1 s, then 2 s).
- [ ] Smooth: the heaviest pages scroll at 60 frames a second (measured, fixed, kept as a check).

## Opponent preview, rebuilt in the owner's order (main tab; other tabs stay)
- [ ] The opponent: their record (won, lost) in this format, and their current form.
- [ ] Toss: bat or bowl first, from this format at this kind of venue (home, away, neutral) for both teams.
- [ ] Batting first: the score to aim for; bowling first: what to keep them to (by venue; Tests: 1st and 2nd innings).
- [ ] Their key batters to get early, and their weakest batters (top 6 only), from their current players.
- [ ] Their average first-innings score, and what they keep teams to bowling first.
- [ ] The average where the match is (home or away in this format; Tests 1st and 2nd innings).
- [ ] Their best and weakest batters and bowlers to keep an eye on.
- [ ] Your players in the recent XI who need to prove themselves (very poor last series).
- [ ] Head to head.
- [ ] Collapses and their tail; fast scorers v anchors; their openers both ways; who gets whom out.
- [ ] Series state (when the match is part of a series).
- [ ] Records within reach, last.
- [ ] How the plan went, after the match (match page and Inbox).
- [ ] Suggested XI: batting order, openers, the new-ball pair, balanced like the recent XIs.
- [ ] Who to bowl at whom; your own weak spots; best new-ball and opening pairs.

## Player figures
- [x] Best batting position: Batting tab, "At each batting position" (already built; ★ marks the best).
- [x] By innings: Batting and Bowling tabs, "Innings by innings" (already built; Tests 1st-4th, one-day 1st/2nd).
- [x] New ball or later: Bowling tab, Innings by innings → New ball (already built).
- [ ] A short "where to bat / when to bowl" summary near the top of the Batting and Bowling tabs, linking down.
- [ ] New ball view: strike rate, wickets an innings, top-order wickets, and a one-line verdict.
- [ ] Leaders → Stat by stat: a pick for the innings (1st-4th) and the batting position.
- [ ] Team pages (Squad): each player by innings and by position.

## Series marks
- [ ] Fairer marks: one match at most 8.5, two 9.3; quality of wickets, breaking partnerships, runs when others failed,
      match situation.
- [ ] Seasons → Series marks: every series played, every player's mark with why, both teams.
- [ ] Player page: every series of a player with the new marks.
- [ ] Team of the series and the most improved player.

## Player tags
- [ ] On the player page card: what kind of batter and bowler each is.

## More ideas picked
- [ ] Selection alerts in the Inbox before a series.
- [ ] Season projections for your players.

## At the end
- [ ] Settings → All features lists every new page and part; What's new; the guide.
- [ ] Full tests, the checks on the owner's saves, Windows, one version published, the program and guide sent.
