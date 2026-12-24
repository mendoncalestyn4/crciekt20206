# How long every page takes to open (the speed work)

The owner, 23 December: "And the speed checks, do u want to do speed checks?", "To make the site faster", "Yeah check this. Save the time", "Make it as fast as fast as u can the lesser the better",
"add the speed works last after everything is done of the charts".

**Before, 24 December, 00:05 IST** (commit e3274ec, the owner's save of 5,365 matches, this machine: 4 cores). Every page of the site (279 addresses: every tab, for England,
Gujarat Titans and Kent, on one format and on three together) opened **for the very first time, with nothing worked out before**: the worst case, right after new matches, before the site has
got its pages ready. (Once a page has been worked out it opens at once, until the next matches.) Measured with `python tools/page_times.py`: every address in its own copy of the program, so no page is helped
by the one before. The full list: `design/speed/2026-12-24-before.json`.

- All 265 answers together: **1,779 s** (30 minutes) of work.
- 7 pages 30 s or more; 45 pages 10 to 30 s; 54 pages 5 to 10 s; 49 pages 2 to 5 s; 44 pages 1 to 2 s; 80 pages under a second.

## Where the speed work stands (24 December, 08:50 IST: half done, stopped at the owner's word)

**The owner, 24 December: "don't start anything (only push what is mid way".** What is below is on the branch but **not in any update yet**: it goes out only after the whole
suite, the 20-season career and the Windows checks have passed on it, and the times have been measured again.

What the version before it takes, on the owner's career (4 cores): the program ready from nothing 338 s; **after one new match: in the career after 6 s, My team new after 47 s, everything
ready after 288 s** (possible newcomers' pages 96 s, the site's own pages 66 s, the inbox 30 s, scouting 12 s, My team 10 s).

Done so far, each compared with the old way on the owner's whole career, not one answer different:

| What | Before | Now |
|---|---:|---:|
| Finding every player's part of the career (at every start and after every new match) | 18.5 s | 0.13 s |
| The form of every player, and whether it is real | 28 to 38 s | about 1.5 s |
| A side's bowlers, match by match, in wins and defeats | 28.4 s | 0.9 s |
| Each player's share of the side's runs and wickets | 5.2 s | 1.2 s |
| The prediction record: a list made again for every match | 26 s of its 55 | made once |
| Who batted together (13,407 innings) | | about 4 times as fast |
| Looking names up in a table's column | | about 9 times as fast |

`tests/test_bygroup.py` holds the quick ways to the plain ones, and reads the code for the slow kind (the same list made again for every item of a loop), so it can't come back.

Left, in this order:

- [ ] `together._form_guide` compared with the old way on the whole career (the others are; this one wasn't seen finishing).
- [ ] The possible newcomers' pages (96 s after a new match) shared out over the processor's cores instead of one after another.
- [ ] The inbox (30 to 45 s) and My team after a new match (47 s), among them: the career read once, not twice, when new matches come in.
- [ ] The site's own pages (66 s), and the win model earlier in the order of getting ready.
- [ ] The small stutter when a player's Batting tab is scrolled.
- [ ] Every page and every start measured again, before against after, in this file.
- [ ] The whole suite, the 20-season career and the Windows checks on the finished version; then the update.

## Every page and tab, the slowest first (its slowest address)

| Seconds | Page | Tab |
|---:|---|---|
| 146.3 | /insights | Prediction record |
| 68.0 | /teams/preview | Match plan |
| 62.0 | /leaders/records |  |
| 29.6 | /seasons/review |  |
| 28.6 | / | scouting |
| 28.0 | /fixtures | Series |
| 23.4 | /matches/(a match) |  |
| 22.3 | /teams/preview | Your best XI v them |
| 20.2 | /players/stories | Pairs |
| 19.7 | /teams/preview | Head to head |
| 19.6 | /leaders/hall | Firsts |
| 18.9 | /teams/preview | About them |
| 18.7 | /teams/(a team) | How they win |
| 18.4 | /matches |  |
| 15.7 | /teams/preview | Side by side |
| 13.9 | /seasons/marks |  |
| 12.7 | /players/stories | Debut classes |
| 12.3 | /leaders/rankings | Players |
| 11.8 | /leaders/rankings | Rankings history |
| 11.5 | /style-guide |  |
| 11.1 | /players/stories | Under pressure |
| 10.6 | /leaders/rankings |  |
| 10.6 | /players/stories | Early and late |
| 10.1 | /fixtures | Schedule |
| 10.1 | /players/stories | After a hundred |
| 9.9 | /players/(a player) | story |
| 9.9 | /players/(a player) | overview |
| 9.9 | /players/(a player) | bowling |
| 9.9 | /players/(a player) |  |
| 9.6 | /teams/(a team) | Overview |
| 9.6 | /players/stories | Partnership breakers |
| 9.3 | /fixtures | Goals |
| 9.2 | /players/stories | Series starters |
| 8.9 | /seasons |  |
| 8.9 | /leaders/hall | Batting duos |
| 8.8 | /players/compare |  |
| 8.4 | /leaders |  |
| 8.2 | /players/stories | Settling in |
| 8.0 | /insights | Breakout players |
| 7.9 | /seasons | Tournament |
| 7.4 | /insights | Career arc |
| 7.3 | /teams/planner | XI lab |
| 7.0 | /insights/analytics | What wins games |
| 6.4 | /players/stories | Badges |
| 6.2 | /settings/data-check | Shared names |
| 6.0 | /teams/planner | Partnerships |
| 5.6 | /leaders/hall | Inductions |
| 5.5 | /settings | All features |
| 5.3 | /seasons/honours |  |
| 5.1 | /insights | Score to aim for |
| 4.8 | /players |  |
| 4.6 | /teams/planner | Bowling plan |
| 4.4 | /settings/data-check | Games left out |
| 4.4 | /players/stories | Upsets |
| 4.2 | /settings/data-check | Copies |
| 4.1 | /teams/planner | Knocking on the door |
| 4.0 | /insights/analytics | Is the form real? |
| 4.0 | /seasons/honours | Trophy cabinets |
| 3.6 | /settings/data-check | Player with two names |
| 3.6 | /players/stories | Win when they fire |
| 3.4 | /teams/(a team) | Squad |
| 3.3 | /settings/data-check | Your changes |
| 3.2 | / | selection |
| 3.0 | /insights/analytics | Match-winners |
| 3.0 | /settings/data-check | Scorecards |
| 2.8 | /insights/analytics | Fair averages |
| 2.8 | /insights | The captain's handbook |
| 2.6 | /players/stories | Quirks |
| 2.3 | /teams/planner | Batting order |
| 2.3 | /players/stories | Form guide |
| 2.2 | / |  |
| 2.2 | /insights | Next landmark |
| 2.1 | /teams/leaders |  |
| 2.1 | /seasons/season | Series tracker |
| 2.1 | /teams/(a team) | Opponents and stages |
| 2.1 | /fixtures | Milestones |
| 2.0 | /leaders/rankings | Team ratings |
| 1.9 | /insights | Chase calculator |
| 1.9 | /insights/analytics | Style maps |
| 1.9 | /insights | Series momentum |
| 1.8 | /insights | Innings by innings |
| 1.8 | /players/stories | Player of the Series |
| 1.7 | /insights | Month by month |
| 1.6 | /insights/analytics | Boom or bust |
| 1.5 | /insights/analytics | Runs above expected |
| 1.5 | /players/stories | Milestones and records |
| 1.5 | /teams/(a team) |  |
| 1.3 | /insights | Season by season |
| 1.3 | /fixtures | WTC race |
| 1.1 | /fixtures | Change or delete |
| 1.1 | /seasons/season | Season progress |
| 1.0 | /players/stories | Match impact |
| 1.0 | /fixtures | Calendar |
| 0.9 | /seasons/season | Calendar |
| 0.9 | /players/stories | Fastest to |
| 0.8 | /leaders/hall | All-round matches |
| 0.8 | /players/stories | Heroes in defeat |
| 0.8 | /insights/analytics | Bat or bowl first? |
| 0.8 | /teams/(a team) | Series and Tests |
| 0.8 | /insights/analytics | Luck |
| 0.8 | /fixtures | Add matches |
| 0.7 | /teams/(a team) | Season |
| 0.7 | /teams/rivalries |  |
| 0.7 | /insights | Is this total enough? |
| 0.7 | /teams/(a team) | Results |
| 0.6 | /insights | Rain games |
| 0.6 | /insights | First-innings lead |
| 0.6 | /leaders/hall | Player of the Match |
| 0.6 | /teams/(a team) | Eras |
| 0.5 | /teams/(a team) | Then and now |
| 0.4 | /teams/planner | Qualification |
| 0.4 | /leaders/rankings | The great race |
| 0.3 | /settings | Your teams |
| 0.3 | /settings | Problems |
| 0.3 | /settings | Logos |
| 0.3 | /settings | Colours |
| 0.3 | /settings | Careers |
| 0.3 | /settings | Backups |
| 0.3 | /players/stories | Batter v bowler |
| 0.3 | /insights | Home advantage |
| 0.2 | /leaders/rankings | Teams by runs and wickets |
| 0.0 | /inbox |  |

## The slowest answers

| Seconds | Address |
|---:|---|
| 146.3 | `/api/insights?tab=Prediction record&section=Tests|ODIs|T20Is` |
| 68.0 | `/api/preview?section=&format=&mine=England&opp=&tab=Match plan&mu=&cur=&htp=` |
| 62.0 | `/api/records?section=Tests|ODIs|T20Is` |
| 55.5 | `/api/insights?tab=Prediction record&section=ODIs` |
| 35.8 | `/api/preview?section=&format=&mine=Kent&opp=&tab=Match plan&mu=&cur=&htp=` |
| 35.3 | `/api/records?section=ODIs` |
| 32.8 | `/api/preview?section=&format=&mine=Gujarat Titans&opp=&tab=Match plan&mu=&cur=&htp=` |
| 29.6 | `/api/review?pick=&points=&wteam=&wcomp=&wview=` |
| 28.0 | `/api/fixtures?team=Kent&tab=Series&season=&section=` |
| 27.5 | `/api/scouting?team=England` |
| 23.4 | `/api/match/98e27fd954ed` |
| 22.3 | `/api/preview?section=&format=&mine=England&opp=&tab=Your best XI v them&mu=&cur=&htp=` |
| 22.1 | `/api/match/7e73f1b244d1` |
| 21.5 | `/api/match/b9d337d783f5` |
| 21.1 | `/api/match/dc96ab347332` |
| 21.1 | `/api/fixtures?team=England&tab=Series&season=&section=` |
| 20.5 | `/api/match/eae032af3596` |
| 20.2 | `/api/stories?tab=Pairs&section=Tests|ODIs|T20Is` |
| 20.2 | `/api/match/953a1fea131c` |
| 19.7 | `/api/preview?section=&format=&mine=England&opp=&tab=Head to head&mu=&cur=&htp=` |
| 19.6 | `/api/hall?tab=Firsts&section=Tests|ODIs|T20Is` |
| 19.0 | `/api/preview?section=&format=&mine=England&opp=&tab=About them&mu=&cur=&htp=` |
| 18.9 | `/api/hall?tab=Firsts&section=ODIs` |
| 18.7 | `/api/team?team=England&section=&season=&venue=&tab=How they win&race=` |
| 18.2 | `/api/matches/best?section=T20Is&team=` |
| 17.5 | `/api/preview?section=&format=&mine=Kent&opp=&tab=Head to head&mu=&cur=&htp=` |
| 17.3 | `/api/preview?section=&format=&mine=Kent&opp=&tab=Your best XI v them&mu=&cur=&htp=` |
| 17.1 | `/api/scouting?team=Gujarat Titans` |
| 16.4 | `/api/preview?section=&format=&mine=Gujarat Titans&opp=&tab=Head to head&mu=&cur=&htp=` |
| 15.7 | `/api/preview?section=&format=&mine=England&opp=&tab=Side by side&mu=&cur=&htp=` |
| 15.1 | `/api/preview?section=&format=&mine=Gujarat Titans&opp=&tab=About them&mu=&cur=&htp=` |
| 14.4 | `/api/preview?section=&format=&mine=Gujarat Titans&opp=&tab=Your best XI v them&mu=&cur=&htp=` |
| 13.9 | `/api/seriesmarks?group=&comp=&series=` |
| 13.3 | `/api/preview?section=&format=&mine=Kent&opp=&tab=Side by side&mu=&cur=&htp=` |
| 13.1 | `/api/scouting?team=Kent` |
| 12.7 | `/api/stories?tab=Debut classes&section=ODIs` |
| 12.3 | `/api/rankings?tab=Players&section=ODIs` |
| 12.3 | `/api/preview?section=&format=&mine=Kent&opp=&tab=About them&mu=&cur=&htp=` |
| 12.3 | `/api/match/2a4645748aae` |
| 12.1 | `/api/stories?tab=Pairs&section=ODIs` |
| 11.8 | `/api/rankings?tab=Rankings history&section=Tests|ODIs|T20Is` |
| 11.6 | `/api/match/d0f17150bf42` |
| 11.5 | `/api/styleguide` |
| 11.4 | `/api/stories?tab=Debut classes&section=Tests|ODIs|T20Is` |
| 11.1 | `/api/stories?tab=Under pressure&section=Tests|ODIs|T20Is` |
| 11.0 | `/api/preview?section=&format=&mine=Gujarat Titans&opp=&tab=Side by side&mu=&cur=&htp=` |
| 10.6 | `/api/rankings?what=all-round` |
| 10.5 | `/api/stories?tab=Early and late&section=ODIs` |
| 10.5 | `/api/rankings?what=bowling` |
| 10.4 | `/api/match/a0e9c005e67f` |
| 10.1 | `/api/fixtures?team=Kent&tab=Schedule&season=&section=` |
| 10.1 | `/api/stories?tab=After a hundred&section=Tests|ODIs|T20Is` |
| 10.0 | `/api/stories?tab=Under pressure&section=ODIs` |
| 9.9 | `/api/player?name=G Beauchamp&section=&season=` |
| 9.7 | `/api/rankings?tab=Rankings history&section=ODIs` |
| 9.6 | `/api/team?team=England&section=&season=&venue=&tab=Overview&race=` |
| 9.6 | `/api/stories?tab=Partnership breakers&section=ODIs` |
| 9.4 | `/api/player?name=D Hall&section=&season=` |
| 9.3 | `/api/fixtures?team=England&tab=Goals&season=&section=` |
| 9.3 | `/api/stories?tab=Series starters&section=ODIs` |
