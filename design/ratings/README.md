# The site's own ratings, tested against real cricket (23 December)

The owner: "Logic test of numbers such as match rating z excitement ratings etc etc. Find the numbers which are like these in the site ,
deeply find them and try to fix their logic to be more realistic towards real cricket can we do that!", "Do it and tell me what will u
change uk?", "Now get me the number logic such as the match rating and stuff and how can we improve the logic and show me then done on a
real match from my careers to see the change", "Try to find all rating and numbers and fix their logic to very realistic result".

**The owner's go, 23 December, about 15:10 IST: "Okay if u feel this logic is good move on to the features and finish it".** Shown in eight pictures at 15:01 IST (old logic, new logic, a real England match). **When:** built into the site right
after the features' update, before the charts (several charts draw these numbers). Everything below was measured on the owner's 5,365
matches; the scripts beside this file are the trials (they read the career from the scratchpad: change the paths to run them again).

## What changes

- [x] **1 Match rating** (`ccstats/excitement.py`). Was: parts added up, the finish at most 5, so a usual match got 2.1 and Kolkata 2001
  3.6. New: `drama = 1 - (1 - 0.74 finish)(1 - 0.5 twists)(1 - 0.62 comeback)`; rating `1 + 9.2 drama + stakes (up to 1) + show (up to
  0.5) + shock (up to 0.5)`, what is above 9 counted at 0.6, never over 10. Finish: a win by n runs `1/(1 + ((n-1)/s)^2)`, s 12 (T20), 22
  (one-day), 45 (Tests); a chase by the wickets in hand (one 1, two .8, three .5 ...; Tests .85, .6, .4 ...), halved when few were needed,
  or by the balls left (7 in T20, 15 in one-day for a half), less with many wickets in hand; draws by the wickets down (9: 1, 8: .8, 7:
  .55, 6: .35, 5: .2), in the third innings too when the side was behind or barely ahead, and a rearguard of 90 overs or more; a tie
  1.05, a super over 1.15. Twists: how far the new win chance moved in all (330 points full) and changes of favourite (clear ones: past 55
  and under 45). Comeback: the winners' lowest chance (3%: full, 10%: .78, 20%: .42, 30%: .15), a win after following on full. Tested on
  29 famous matches (`famous_matches.py`; "people say" is my own judgement): off by 2.4 before, 0.6 now. A usual match 4.4 to 4.9, the
  top tenth 8.4 to 8.9, 9.8 or more 1 in 100.
- [x] **2 Win chance** (`ccstats/winprob.py`; the match page, the chase calculator, comebacks, turning points, chapters, B5's twin). Was:
  counted the games most alike, widening until eight were (needing 2 was counted with needing 20: 38% for England at 307/9 chasing 309).
  New: one shape for each innings of each kind of cricket, learnt from every state: chasing, what the wickets in hand usually add
  against what's needed, and the target against the usual one; several days, the overs left too (the 4th innings is `timeleft.odds`);
  each competition's own usual totals, and in multi-day cricket its own leaning (25 to 40 matches' pull). **Every state counts the same**
  (a weight by how many wickets fell later knows the future and made chasers look better than they are). Missed by .628 (.622 leaning)
  against .681, better in every competition; said 23%: 23% (was 22%: 16%), 90%: 89% (was 88%: 93%).
- [x] **3 Player points** (`playerdeep.match_impact`, `players.impact`, `mvp.py`; Player of the Series, match-winners, danger men, awards,
  series' best match). Was: a wicket worth the runs a wicket costs (33 in Tests), a Test bowler's runs not counted. New, one rule for
  every format: a run 1, a fifty +10, a hundred +10 more, a wicket 16, four or more in an innings +20; white-ball: half the runs above
  the usual pace, and the runs saved in full; several days: a quarter of the runs saved. The site's best player is the game's Player of
  the Match in 66% of multi-day matches (29%), 75% one-day (47%), 70% T20 (66%); where the award went to one of the winners, the best of them is
  the same player in 80%, 93%, 85%.
- [x] **4 Player rating out of 20** (`attributes.py`; scout's words, squad depth). Was: the plain mean of six marks, ranked with tail-enders in:
  a third of Test batters "one of the best". New: batters (and all-rounders) ranked among batters, bowlers among bowlers; weights in % for
  run-scoring, tempo, boundaries, consistency, big scores, the best sides: several days 40/5/5/15/15/20, one-day 30/25/5/15/10/15, T20
  25/30/10/15/5/15; wicket-taking, control, pressure, top order, spells, the best sides: 35/20/5/10/10/20, 25/35/10/5/10/15,
  25/30/15/5/10/15. "One of the best": the top tenth.
- [x] **5 Form arrows** (`myteam.form_arrow`, `players.form_guide`, preview's in form). Was: 25% above or below: 57% of batters had one, as many
  as with their innings shuffled, and the next five innings were the usual (+0%, +1%). New: only when the last five are in the best or
  worst tenth of what their own innings give.
- [x] **6 Team rating** (`rankings._team_elo`). Was: a win is a win. New: the points moved are multiplied by `1 + 0.7 (size - 0.6)`, size 0 to
  2 (runs over 25 / 60 / 130; wickets over 6 in a Test; in white-ball wickets over 10 plus 4 times the share of the balls left; an
  innings win 2), and up to double in a side's first 20 matches. Loss .6458 to .6408 (internationals), .6828 to .6812 (domestic); home
  ground, season pulls and other step sizes made it worse or no better.
- [x] **7 Smaller ones:** batting pairs settled by 30 stands in Tests, 120 in white-ball ("chemistry"); easy and close wins by the balls left
  too (`teamdeep.margin_class`, 80 T20 wins off the last over were "comfortable", 7 "a thrashing"); the toss only beyond luck (two standard
  errors: a clear edge; 1.3: a slight one); who a side leans on (five good days and five quiet ones at least, settled); breakouts:
  tried on 3,404 seasons, about a third of a rise lasts into the next season (batters .30, bowlers .35) whatever the number of innings, so
  the order stays and the page says it; the home fortress settled; on pace for mixed with the player's own usual; the best format settled the
  same way (found on 23 December: M Gates's best was "Tour matches", +136% from three matches, over 159 Tests).

## Found while building it (24 December)

- **A new career.** The shapes of the win chance were held so loosely to what is usual that the first few matches could throw them: learnt from ten matches and
  judged on 250 others, the chance missed by .54 (T20Is), .56 (ODIs) and .72 (Tests), after five matches by more than a coin toss; ten famous Tests alone gave a side 474
  behind a 75% chance. Tried with 5 to 640 matches: the shapes are now held firmly to those of thousands of matches (`HOLD`, `LEAN`, and `PULL_ALL`, `PULL_OWN` for the
  last innings), and ten matches miss by .49, .51 and .61; on the whole save it misses by no more than before (.577). The time left is counted from the middle of a
  match, so its square no longer swamps the rest.
- **One new match changes its own competition only.** Everything learnt from the whole career is learnt from a steady part of it (the oldest 100, 110, 121 ... matches:
  `keep.lessons`): every other competition's ratings stay as they are, and a new match is taken in in about three seconds instead of thirty.
- **The page picked its own best format** (the highest score, three tour matches over 159 Tests); it now asks the engine, which wants fifteen matches and settles a lead.
- "It kept swinging from one side to the other" is only said when the favourite really changed.

## What stays, and why

Series marks (batters 5.5, all-rounders 5.6 to 6.1, bowlers 5.6; the winners' best mark is the Player of the Match in 64 to 68% of
matches); grades (evenly spread; runs a wicket goes with winning most: .71 to .76 in internationals, run rate .53 to .69); the chance before a
match (18 December and round 9); the real-or-luck marks; the XI lab, Knocking and the X-ray (round 9, tried on seasons they hadn't seen);
runs above average and runs saved (a wicket at 8 and 14 runs is close to the rain rule's tables); expected wins; player tags.

## At the end

- [x] The famous matches are a test (`tests/famous.py`, `tests/test_excitement.py`), and so is "said against happened" (`tests/test_winprob.py`); every changed number has
  its own; the notes and the glossary say the new rules in plain words; `WHATS_NEW.json`; the frozen answers renewed; old against new shown to the owner in pictures on
  23 December (15:01 IST). Out with the 70 charts: version 2026.12.24.238 (24 December, 08:57 IST).
