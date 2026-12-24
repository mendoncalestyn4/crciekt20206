# How long every page takes to open (the speed work)

The owner, 23 December: "To make the site faster", "Make it as fast as fast as u can the lesser the better"; 24 December: "Finish speed test nicely get it as fast as losst" [possible], "After it's done give me a list of the
exact time it was before and what you got it to", "Once speed tests are done and pushed give me details how long it took and how long it takes rn".

Everything here was measured on the owner's save of 5,365 matches, on this machine (4 cores), set up as on the PC. **Before**: the version of 23 December (commit e3274ec). **Now**: the version of the evening of 24 December (commit d5472a0 and the menu's fix after it).

## Waiting

| | Before | Now |
|---|---:|---:|
| A new match: My team (from the moment the game has saved the scorecard; now with the site open on it, before with nobody looking) | 47 s | 19 s |
| A new match: everything (every page, tab and player ready again; the middle of two runs, 1 min 27 s and 1 min 43 s) | 4 min 48 s | 1 min 35 s |
| A whole batch: everything (233 matches in 19 bursts, as you step through the game; counted from the last one) | not measured | 3 min 53 s |
| From nothing (a new career, or the first opening after a big update; My team is there after about 30 s) | 5 min 38 s | 4 min 43 s |
| Opening it again (with nothing new since you closed it) | not measured | 3 s |

## Every page and tab, the slowest first

Three times for each, in seconds (its slowest address: England, Gujarat Titans and Kent, one format and three together): **before**, opened for the very first time with nothing worked out; **now**, the same;
and **as you open it**: once the site has got itself ready, which it does by itself after opening and after every match. The first two were measured with `python tools/page_times.py` (every address in its own copy of the
program, so none is helped by the one before; My team and the players' pages are sent in parts, and it's their first parts that are timed): `design/speed/2026-12-24-before.json` and `2026-12-24-after.json`.
The third with `python tools/open_times.py`, in the browser, from the click until the last piece of the page is on the screen (`2026-12-24-opened.json`; charts then grow into place for up to a second). A side that
isn't yours isn't made ready ahead, and is left out there: the first time, most of its pages take one or two seconds and its Match plan five to nine.

| Page | Tab | Before | Now, from nothing | As you open it |
|---|---|---:|---:|---:|
| Insights | Prediction record | 146.3 | 27.4 | 0.03 |
| Opponent preview | Match plan | 68.0 | 20.2 | 0.12 |
| Record books |  | 62.0 | 14.3 | 0.32 |
| Season review |  | 29.6 | 8.6 | 0.15 |
| My team | Scouting | 28.6 | 16.3 | 0.07 |
| Fixtures | Series | 28.0 | 11.8 | 0.10 |
| A match |  | 23.4 | 9.2 | 0.10 |
| Opponent preview | Your best XI v them | 22.3 | 7.8 | 0.07 |
| Player stories | Pairs | 20.2 | 5.4 | 0.10 |
| Opponent preview | Head to head | 19.7 | 7.7 | 0.08 |
| Hall of fame | Firsts | 19.6 | 17.1 | 0.05 |
| Opponent preview | About them | 18.9 | 8.5 | 0.14 |
| A team | How they win | 18.7 | 7.5 | 0.06 |
| Matches |  | 18.4 | 4.3 | 0.23 |
| Opponent preview | Side by side | 15.7 | 7.0 | 0.05 |
| Series marks |  | 13.9 | 8.8 | 0.15 |
| Player stories | Debut classes | 12.7 | 7.4 | 0.06 |
| Rankings | Players | 12.3 | 10.5 | 0.08 |
| Rankings | Rankings history | 11.8 | 11.1 | 0.12 |
| Player stories | Under pressure | 11.1 | 3.9 | 0.23 |
| Rankings |  | 10.6 | 10.6 | 0.05 |
| Player stories | Early and late | 10.6 | 3.1 | 0.08 |
| Fixtures | Schedule | 10.1 | 4.6 | 0.12 |
| Player stories | After a hundred | 10.1 | 4.1 | 0.06 |
| A player | Bowling | 9.9 | 3.7 | 0.14 |
| A player | Overview | 9.9 | 3.7 | 0.23 |
| A player | Story | 9.9 | 3.7 | 0.07 |
| A team | Overview | 9.6 | 6.6 | 0.33 |
| Player stories | Partnership breakers | 9.6 | 4.6 | 0.07 |
| Fixtures | Goals | 9.3 | 5.2 | 0.06 |
| Player stories | Series starters | 9.2 | 2.8 | 0.09 |
| Seasons |  | 8.9 | 6.6 | 0.75 |
| Hall of fame | Batting duos | 8.9 | 5.0 | 0.10 |
| Compare |  | 8.8 | 4.2 | 0.07 |
| Leaders |  | 8.4 | 4.8 | 0.09 |
| Player stories | Settling in | 8.2 | 2.8 | 0.08 |
| Insights | Breakout players | 8.0 | 2.6 | 0.07 |
| Seasons | Tournament | 7.9 | 4.3 | 0.25 |
| Insights | Career arc | 7.4 | 2.4 | 0.08 |
| Planner | XI lab | 7.3 | 3.5 | 0.09 |
| Analytics | What wins games | 7.0 | 4.8 | 0.05 |
| Player stories | Badges | 6.4 | 3.8 | 0.05 |
| Data check | Shared names | 6.2 | 1.2 | 0.08 |
| Planner | Partnerships | 6.0 | 3.8 | 0.07 |
| Hall of fame | Inductions | 5.6 | 3.2 | 0.06 |
| Settings | All features | 5.5 | 2.2 | 0.03 |
| Honours |  | 5.3 | 3.9 | 0.06 |
| Insights | Score to aim for | 5.1 | 2.2 | 0.18 |
| Players |  | 4.8 | 1.7 | 0.18 |
| Planner | Bowling plan | 4.6 | 2.8 | 0.09 |
| Data check | Games left out | 4.4 | 1.4 | 0.09 |
| Player stories | Upsets | 4.4 | 0.64 | 0.06 |
| Data check | Copies | 4.2 | 1.2 | 0.03 |
| Planner | Knocking on the door | 4.1 | 2.9 | 0.11 |
| Analytics | Is the form real? | 4.0 | 1.2 | 0.06 |
| Honours | Trophy cabinets | 4.0 | 3.1 | 0.15 |
| Data check | Player with two names | 3.6 | 1.3 | 0.04 |
| Player stories | Win when they fire | 3.6 | 1.3 | 0.06 |
| A team | Squad | 3.4 | 2.0 | 0.13 |
| Data check | Your changes | 3.3 | 0.83 | 0.02 |
| My team | Selection | 3.2 | 2.0 | 0.07 |
| Analytics | Match-winners | 3.0 | 3.5 | 0.07 |
| Data check | Scorecards | 3.0 | 0.84 | 0.02 |
| Analytics | Fair averages | 2.8 | 1.4 | 0.05 |
| Insights | The captain's handbook | 2.8 | 1.6 | 0.04 |
| Player stories | Quirks | 2.6 | 1.1 | 0.04 |
| Player stories | Form guide | 2.3 | 0.89 | 0.09 |
| Planner | Batting order | 2.3 | 0.73 | 0.09 |
| My team |  | 2.2 | 0.93 | 0.34 |
| Insights | Next landmark | 2.2 | 1.1 | 0.03 |
| Team leaders |  | 2.1 | 0.78 | 0.11 |
| Your season | Series tracker | 2.1 | 2.3 | 0.06 |
| A team | Opponents and stages | 2.1 | 1.7 | 0.19 |
| Fixtures | Milestones | 2.1 | 1.1 | 0.06 |
| Rankings | Team ratings | 2.0 | 0.94 | 0.20 |
| Insights | Chase calculator | 1.9 | 3.4 | 0.03 |
| Analytics | Style maps | 1.9 | 1.1 | 0.12 |
| Insights | Series momentum | 1.9 | 0.62 | 0.03 |
| Insights | Innings by innings | 1.8 | 0.67 | 0.05 |
| Player stories | Player of the Series | 1.8 | 1.1 | 0.08 |
| Insights | Month by month | 1.7 | 0.80 | 0.04 |
| Analytics | Boom or bust | 1.6 | 0.88 | 0.14 |
| Analytics | Runs above expected | 1.5 | 1.4 | 0.08 |
| Player stories | Milestones and records | 1.5 | 0.75 | 0.07 |
| Team v team |  | 1.5 | 1.1 | 0.11 |
| Fixtures | WTC race | 1.3 | 0.59 | 0.07 |
| Insights | Season by season | 1.3 | 0.94 | 0.05 |
| Fixtures | Change or delete | 1.1 | 0.48 | 0.06 |
| Your season | Season progress | 1.1 | 0.87 | 0.03 |
| Player stories | Match impact | 1.0 | 0.81 | 0.07 |
| Fixtures | Calendar | 1.0 | 0.62 | 0.08 |
| Your season | Calendar | 0.94 | 0.70 | 0.06 |
| Player stories | Fastest to | 0.88 | 0.64 | 0.13 |
| Hall of fame | All-round matches | 0.85 | 0.55 | 0.06 |
| Player stories | Heroes in defeat | 0.80 | 0.59 | 0.06 |
| Analytics | Bat or bowl first? | 0.79 | 0.51 | 0.05 |
| A team | Series and Tests | 0.78 | 0.65 | 0.04 |
| Analytics | Luck | 0.76 | 4.8 | 0.09 |
| Fixtures | Add matches | 0.75 | 0.34 | 0.22 |
| A team | Season | 0.74 | 0.45 | 0.11 |
| Insights | Is this total enough? | 0.73 | 0.54 | 0.07 |
| Rivalries |  | 0.73 | 0.78 | 0.10 |
| A team | Results | 0.70 | 0.65 | 0.05 |
| Insights | Rain games | 0.64 | 0.25 | 0.04 |
| Insights | First-innings lead | 0.60 | 0.49 | 0.03 |
| Hall of fame | Player of the Match | 0.58 | 0.39 | 0.06 |
| A team | Eras | 0.56 | 0.39 | 0.04 |
| A team | Then and now | 0.50 | 0.48 | 0.04 |
| Planner | Qualification | 0.43 | 0.21 | 0.07 |
| Rankings | The great race | 0.38 | 0.38 | 0.04 |
| Player stories | Batter v bowler | 0.30 | 0.30 | 0.16 |
| Insights | Home advantage | 0.30 | 0.40 | 0.04 |
| Settings | Backups | 0.30 | 0.19 | 0.01 |
| Settings | Problems | 0.30 | 0.19 | 0.01 |
| Settings | Careers | 0.30 | 0.19 | 0.01 |
| Settings | Logos | 0.30 | 0.19 | 0.01 |
| Settings | Your teams | 0.30 | 0.19 | 0.01 |
| Settings | Colours | 0.30 | 0.19 | 0.01 |
| Rankings | Teams by runs and wickets | 0.20 | 0.25 | 0.05 |
| Inbox |  | 0.00 | 0.00 | 0.02 |

All 120 together: 956 s before, 402 s now from nothing, 11 s as they are opened.

## How

- **Every sum once.** Each is worked out for one competition by itself and kept, in memory and on the disk, under exactly the matches it's made of. After a new match only its own competition's are made again; an update keeps every sum whose own code it didn't change.
- **Every core.** The PC's other cores work beside the site, each staying with the competition whose sums it has just made, so nothing is made twice; you and your open page always come first.
- **In your order.** My team, your squad and everyone who has played for your teams, every page about your team, the cricket of your country, then everything else; and what you'd pick next.
- **The page you have open comes before everything.** After a match it's worked out on its own; the list of all there is to do is put together once it's there, and the helpers begin meanwhile on what every match changes.
- **Nothing again that didn't change.** A page the new matches changed nothing for is carried over as it is. Only pages shown to rest on nothing else are, and after each match some of them are worked out from nothing on a spare core and compared.
- **Matches as they really come.** A batch is saved in ten to twenty bursts over several minutes. Each is seen within two seconds and read on its own; what was going on for the career as it was stops at once.
- **The slowest sums written anew**, each compared with the old way on the owner's whole career, not one answer different:

| What | Before | Now |
|---|---:|---:|
| Finding every player's part of the career (at every start and after every new match) | 18.5 s | 0.13 s |
| The form of every player, and whether it is real, one format or several ticked | 28 to 38 s | about 1.5 s |
| A side's bowlers, match by match, in wins and defeats | 28.4 s | 0.9 s |
| Each player's share of the side's runs and wickets | 5.2 s | 1.2 s |
| The news of a batch of 233 matches (goals, milestones, streaks, ranking moves) | 22 s | 3 s, by a helper |
| The prediction record: a list made again for every match | 26 s of its 55 | made once |
| Noticing a new scorecard while the site is busy | up to 25 s | under 2 s |
| Who batted together (13,407 innings) | | about 4 times as fast |
| Looking names up in a table's column | | about 9 times as fast |

`tests/test_bygroup.py` holds the quick ways to the plain ones and reads the code for the slow kind (the same list made again for every item of a loop), so it can't come back; `tests/test_kept_sums.py` works out every kept sum that's used again and compares it.
