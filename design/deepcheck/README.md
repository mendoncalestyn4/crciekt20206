# The 77 deep checks: where they stand

What each one does is in `design/CHECK_LIST.md`; the owner's yes for all of them: 24 December, about 15:43 IST. Then they waited for the owner's yes to the list of page times, which came at about 22:55 the same evening
("do it as fast as u can but do not skip a test or just fix a bug on top top , fix it to the root"), **to be finished by the morning of 30 December**. In the order written there.
Every find is put right at its cause, with its own test and a check for its whole kind; then the check runs again until it finds nothing. Each check's own page here (`NN.md`) says what was run,
on what, what it found and what was done about it.

**The version they began on:** 2026.12.24.258 (the speed update, out at 23:18 IST on 24 December; the checks began the same minute).

**State:** `done` (ran to the end on the version named, nothing left), `running`, `next`, or empty (not begun).

| No. | Check | State | Found and put right |
|---|---|---|---|
| | **1. Everything that is new first** | | |
| 62 | Pages got ready early are right | **done** | 40,498 pages compared after real batches arriving in bursts, 0 different at the end; found on the way: a past season's match impact 1 point off, and eight more (`62.md`) |
| 66 | Real batches | 25, 26, 27 done; all 28 on the final version | see 62 |
| 1 | A second count | running | Every page of the career counted again from the cards by separate code; the same on made-up careers (whole ones and ones of one to three matches), with random clicks: finds.md 1 to 90 |
| 3 | The same number everywhere | running | with 1 |
| 64 | All 70 new charts (with 11) | running | every one of the 70 counted again (`tools/deepcheck/charts*.py`), one and several formats |
| 12 | Who batted together | **done** | 116,317 stands told again, 0 different |
| 63 | The new ratings, by separate code | **done** | what a player is worth: 1,519,736 figures of 39 competitions, 0 different; to run once more on the final version |
| 68 | Every forecast and countdown | running | the schedule, the season ahead, milestones and goals (finds 88 to 90) |
| 69 | Every suggestion makes sense | **done** | 428 sides asked for everything the site suggests: an eleven with nobody to keep wicket, players gone for years, a kind of error the site hid from itself (`69.md`, finds 178 to 180); to run once more on the final version |
| 73 | The owner's own rules on every page | running |  |
| 74 | Every window shape | running | the owner's find of 24 December: the side bar cut short on their PC |
| 76 | Everything the owner ever asked for | | |
| 37 | Every page, tab and pick in the browser | running |  |
| 40 | My own eyes | begun | pictures looked at with each fix |
| 42 | What's drawn is what was sent | running |  |
| 44 | Charts squeezed and stretched | running |  |
| 45 | Charts with extreme numbers | running |  |
| 52 | Every sentence on every page | running | with every find: words are read as well as numbers |
| 53 | Words against numbers | running | with 1 |
| 77 | Would a reader believe it? (the owner's find of 25 December: "721% above average") | running | finds 60 to 65, 77, 82, 85: from two and a half times the usual on it's "6.4×" |
| 59 | Small mistakes put in on purpose | running | 1,844 of the first mistakes slipped through, 1,228 with the newer checks; a round of 31 December proved nothing (one of its tests failed with no mistake put in) and is thrown away: the tool now leaves such a test out and says so; to run again |
| 60 | The code read through | begun |  |
| | **2. The rest of the numbers, then the stress** | | |
| 2 | Matches worked by hand | running | 150 drawn scorecards read back: 38,194 figures, a batter who retired hurt was "not out" (find 168) |
| 4 | Sums and rules | running |  |
| 5 | Saved answers never out of date | **done** | 62 careers grown a few cards at a time, every kept answer beside the same one worked out from nothing: find 215, then 0 different (`5.md`); to run once more on the final version |
| 6 | The order never matters | **done** | to run once more on the final version |
| 7 | Formats ticked together | running | with 1: `charts_several.py`, `charts_analytics.py`, `charts_whole.py` |
| 8 | Rare situations on purpose | **done** | careers with a third of the innings gone wild (all out for 0, 1,383 in an innings, ten wickets to one bowler): 216 million figures of 226 of them counted again, 0 different; finds 192 to 199 and 202 to 208 (`8.md`); to run once more on the final version |
| 9 | Every scorecard's own sums | **done** | 5,366 cards read by a second reader: nothing that isn't listed on Data check (`9.md`); to run once more on the final version |
| 10 | Random careers | running | over 1,000 whole made-up careers and 5,400 tiny ones on GitHub's machines so far; from seed 64000 on with the game's own tournaments |
| 13 | Going back in time | **done** | to run once more on the final version |
| 14 | Swap the sides | **done** | to run once more on the final version |
| 15 | One match in, and only that changes | **done** | one match put in, and every page about something else stays the same to the letter: on made-up careers and on the owner's own cards (`15.md`); to run once more on the final version |
| 16 | Odd numbers looked at | **done** | the strangest figure of every kind, and the rules nearly always kept: finds 263, 271, 284, 285 (`16.md`); to run once more on the final version |
| 17 | Are the chances honest? | **done** | season chances were too sure (finds 169 to 172); now every band within luck (`17.md`); to run once more on the final version |
| 18 | The rules of each competition | **done** | World Cups by their own stages, the plate group, no phantom games (`18.md`); to run once more on the final version |
| 19 | Awards and team of the year | **done** | every best eleven and award picked again by separate code: several formats together mixed raw averages (`19.md`, find 177); to run once more on the final version |
| 28 | The long run | **done** | two careers grown for five hours each, 72 new cards apiece in bursts, pages opened all the while: memory level, no problem, every page ready within 45 seconds of a burst |
| 29 | Pulling the plug | **done** | `plug.py`: every change the site can make, stopped at every one of its steps, the program closed or the computer switched off: 792 stops, finds 225 to 229, now nothing is ever left half done (`29.md`) |
| 30 | Trouble with the disk | **done** | a full disk, a file held by another program: 828 stops, find 230, nothing lost (`29.md`) |
| 31 | Huge careers | **done** | 60 seasons, 18,212 matches: find 260, then nothing (`31.md`); to run once more on the final version |
| 32 | Floods | **done** | 3,037 cards at once, the same ones again under other names, cards dated far ahead: each counted once; to run once more on the final version |
| 33 | A weak computer | **done** | two cores, 4 GB left, a browser six times slower: ready in 4 minutes, half a second a page (`31.md`); to run once more on the final version |
| 34 | 50 tabs at once | **done** | `reopen.py --stay --tabs=50`: fifty pages of every kind open, new matches coming in while all of them ask, each saying in the end what a fresh page says: finds 235 and 238; to run once more on the final version |
| 35 | Room on the disk over years | | begun: what's kept no longer grows for ever (24 December) |
| 36 | Restarted under an open page | **done** | `reopen.py`: the program closed and opened again under open pages, three careers, five rounds each: every page right again by itself (find 232); to run once more on the final version |
| 65 | Loading on a weaker PC | running | with 31 and 33: 12 seasons on 4 cores with 8 GB left, 12 bursts of matches: 3.9 GB held at most |
| 67 | The number check, checked | **done** | 0 false alarms on 40 careers; about 31,000 wrong numbers put in one at a time, finds 236, 237 and 249, now each is found (`67.md`); to run once more on the final version |
| 70 | The Inbox and the alerts | running | `news.py`: careers taken in bunch by bunch, every alert that should pop up worked out again by separate code, and the Inbox: 2,494 alerts of 90 careers right, finds 203, 204 and 219; to run once more on the final version |
| 71 | Sorting, filters and search | running | the search: every player, team and competition of the owner's career looked for in seven ways (`found.mjs`), finds 217 and 218; the orders and filters of the pages with 1 and 7 (every pick a click can make) |
| 72 | The right logo and colours beside every name | running | with every page looked at (`eye.py`): the logo beside every name is a side they've played for |
| | **3. Everything else** | | |
| 20 | Broken scorecards | **done** | `hard.py`: 4,480 damaged cards (cut short, doubled, lines missing or changed places) in careers 65214–65225: the career always opens, only whole cards count (finds 163, 164); to run once more on the final version |
| 21 | Every page with odd picks | **done** | 15,104 addresses with wrong, missing and strange picks: never an error of the server; to run once more on the final version |
| 22 | Every change undone | **done** | 5,877 pages asked before a change, and after it was undone: the same (find 165); to run once more on the final version |
| 23 | Safety | **done** | careers never share a folder, long and odd names (finds 153 to 155) |
| 24 | Two careers side by side | **done** | 13,526 pages asked while two careers were switched: each answer the right career's; to run once more on the final version |
| 25 | A career from nothing | running | careers grown one card at a time, 16,200 pages and 3.7 million figures counted: finds 480 to 498 came partly from here; to run again on the mended version |
| 26 | Joined and split names | **done** | with 22: names joined and split and put back, a joined name gone from every page; to run once more on the final version |
| 27 | Every backup restored | **done** | with 22: backups put back whole; to run once more on the final version |
| 38 | Every link and button pressed | **done** | `press.py`: six careers, about 310 pages and 4,700 presses each, every link opened: one look too early by the check itself, nothing else; to run once more on the final version |
| 39 | Smoothness | | |
| 41 | Screenshots compared | running |  |
| 43 | Readable everywhere | | |
| 46 | Colour-blind eyes | **done** | every two colours of a chart in all 32 looks, for the three kinds of colour blindness: find 251 (`colourblind.py`, now a test), and whole pages looked at as such eyes see them |
| 47 | "Save picture" on every chart | **done** | every chart of every page saved and read back in Chrome, letters compared by where they stand: clean |
| 48 | Long and odd names | running | careers where nearly everybody has the longest and widest name a card has room for: find 292 |
| 49 | Browser zoom | | |
| 50 | Edge and Firefox | running | every page in Edge on Windows and in Firefox: finds 293 and 297 |
| 51 | Keyboard only | **done** | with 38: everything that can be clicked can be reached with Tab (find 201); to run once more on the final version |
| 54 | All features, What's new, the tour, every ⓘ note | running | every note and the list of features read against the code: find 253 (`54.md`); the tour and What's new with the last update |
| 55 | On Windows: fresh install, updates | | |
| 56 | Your PC's set-up | **done** | the same careers on Windows and on Linux, three pairs of runs, the last one 9,537 answers of four careers: 0 different; to run once more on the final version |
| 57 | Speed watch | | begun: every page timed on 24 December (`design/SPEED_TIMES.md`) |
| 58 | The calendar | **done** | leap days, New Year, the 1st of April: finds 261 and 262, then nothing (`58.md`); to run once more on the final version |
| 61 | Everything, not samples | | |
| 75 | One whole evening like the owner's, with the real program on Windows | | |
