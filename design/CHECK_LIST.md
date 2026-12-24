# The deep checks (76: 61 kinds, 4 added on 24 December, 8 more the same day, and 3 that evening)

**24 December, about 15:43 IST, the owner: "Add the ones missing do all the checks".** All 73 are to be done, in the order at the end of this list, starting by
themselves right after the speed update is out. No other word is needed.
**About 20:50 IST the same evening: "Stop before going to 73 checks ill need to approve the time of pages".** So they wait: first the list of every page's time, then their yes.
**About 22:55 IST: the yes** ("Okay I approve the changes , please resume the big fixes ... do not skip a test"), and by when: "30th morning I reach so finish it by then".

The owner, 22 December: "instead of 37 checks I wanna do more 60 ish very deep check super stress checks", then "rest the
checks, all the deep checks you tell me morning, we choose them and the features". So this is only the list.
Nothing here was to run until the owner picked; they picked all of them on 24 December (above).

How to read it:
- **What it does** is what I would do, **What it catches** is the kind of bug it finds.
- **Size:** *short* runs in minutes, *medium* takes an hour or two, *long* runs for many hours in the background.
- **⭐** marks the ones I'd do first now, because fifteen charts and the "who batted together" names are new.
- **Done before** says what the stopped check (19–22 December) had already finished. New charts mean it would run again on them.

Every check has the same rule: the pass mark is zero. Every bug found is fixed at its root, gets its own test, and gets a
check that catches its whole kind on every page, on Windows too.

## A. The numbers are right

| No. | What it does | What it catches | Size |
|---|---|---|---|
| 1 ⭐ | **A second count.** A separate small reader counts every player and team again straight from the scorecards, for both saves, and every page is compared with it. Done before, no difference left. | A wrong total anywhere | long |
| 2 | **Matches worked by hand.** About 50 matches of every kind (ties, super overs, rain, follow-ons, declarations, innings wins), every figure checked line by line. Some done before; found 2 bugs. | A rule read wrongly | medium |
| 3 ⭐ | **The same number everywhere.** Every fact shown on more than one page must be the same on all of them. | Two pages that disagree | medium |
| 4 | **Sums and rules.** Won + lost + drawn = played, percentages from 0 to 100, points tables and net run rate worked out again, ranks in order. | Sums that can't be true | medium |
| 5 | **Saved answers never out of date.** 30 more matches added one at a time; after each, every page is compared with the same page worked out from scratch. | A page showing yesterday's numbers | long |
| 6 | **The order never matters.** The same scorecards read in another order, or all at once, give exactly the same answers. | Answers that depend on luck | medium |
| 7 | **Formats ticked together.** Every mix of formats equals the separate formats added up. | A wrong mix | short |
| 8 | **Rare situations on purpose.** Made-up cards: all out for 0, ten wickets in an innings, a tied super over, a hat-trick, a player for two teams, each with the answer worked out by hand. | Things that happen once in 1,000 games | medium |
| 9 | **Every scorecard's own sums.** Batters and extras make the total, bowlers' runs make the total, wickets match the falls. Done before on 11,162 cards. | A card read wrongly | short |
| 10 | **Random careers.** Thousands of random but possible careers put through checks 1 and 4. Partly done before. | Bugs no real save has met yet | long |
| 11 ⭐ | **Every new chart counted again.** For every match, player and team of your save: the chapters, face to face, the race, the meter, the rings, the battery, the scoreboards, the skyline, the danger meter, the podium, the rank race, the months and the landmarks, each number drawn against the scorecards. | A wrong number inside a new chart | long |
| 12 ⭐ | **Who batted together.** The most likely pairs checked against every card that settles it, and against thousands of made-up innings where the truth is known. | A name that can't be right | medium |
| 13 | **Going back in time.** The career rebuilt as it was on 20 past dates: form, records, rankings and milestones must say what was true that day. | A page that looks into the future | medium |
| 14 | **Swap the sides.** Team v team, previews and rivalries asked both ways round: everything must mirror. | A figure given to the wrong side | short |
| 15 | **One match in, and only that changes.** Add one match and check exactly which numbers moved on every page, and by how much. | A match counted twice, or not at all | medium |
| 16 | **Odd numbers looked at.** Every figure on the site compared with its usual range; the strangest 200 looked at one by one. | A number that is possible but silly | medium |
| 17 | **Are the chances honest?** Every prediction against what happened, competition by competition: things said to be 70% should happen about 70% of the time. | Chances that are too sure | short |
| 18 | **The rules of each competition.** Points, bonus points, net run rate, who goes through, tie-breaks, hosts and home games, one competition at a time. | A table in the wrong order | medium |
| 19 | **Awards and team of the year, picked again** by separate code. | A wrong winner | short |

## B. It never breaks

| No. | What it does | What it catches | Size |
|---|---|---|---|
| 20 | **Broken scorecards.** Thousands of damaged copies of cards: cut short, doubled, odd letters, junk files in the folder. | A crash, or a half card counted | long |
| 21 | **Every page with odd picks.** Wrong, missing or strange values in every address. | An error page | medium |
| 22 | **Every change undone.** Everything you can change, done and undone: names joined or split, hosts, schedule, goals, notes, teams, sizes, backups. | Something that doesn't come back | medium |
| 23 | **Safety.** Names that look like code or file paths never run or open anything; the site never leaves its own folders. | A dangerous file name | short |
| 24 | **Two careers side by side.** Switching between careers fast, with pages open in both. | One career's numbers showing in the other | short |
| 25 | **A career from nothing.** A new career grown one match at a time to 300, every page opened after each of the first 50. | Pages that only work on a big career | medium |
| 26 | **Joined and split names.** After every Data check choice, the old name must be gone from every page. | An old name left behind | short |
| 27 | **Every backup restored** and compared with the career it was made from. | A backup that isn't whole | short |

## C. Super stress

| No. | What it does | What it catches | Size |
|---|---|---|---|
| 28 | **The long run.** The site left running for days while matches arrive and a robot browses with many tabs. It ran from 19 to 22 December, until it was stopped. | Slowing down, memory filling up | long |
| 29 | **Pulling the plug.** The program killed at 200 random moments: saving, backing up, updating. | A career damaged by a crash | medium |
| 30 | **Trouble with the disk.** Full, read-only, slow, or the Scorecards folder vanishing and coming back. | Lost saves | medium |
| 31 | **Huge careers.** 15,000 to 50,000 matches, 50 seasons and more. | Too slow or too big later on | long |
| 32 | **Floods.** 500 cards at once, the same card ten times, cards dated far ahead. | A match counted twice | short |
| 33 | **A weak computer.** Everything six times slower than normal, with two cores. | Pages that hang on a slow PC | medium |
| 34 | **50 tabs at once,** all asking at the same time while a new match comes in. | Mixed-up or missing answers | short |
| 35 | **Room on the disk over years.** How big the kept pages, backups and logs grow after 10,000 matches. | A folder that never stops growing | medium |
| 36 | **Restarted under an open page.** The program closed and opened again while pages are open: they must recover by themselves. | A page stuck for ever | short |

## D. The pages look right

| No. | What it does | What it catches | Size |
|---|---|---|---|
| 37 ⭐ | **Every page, tab and pick in the browser,** all four sizes, light and dark, three window widths, every logo size. | Words cut, overlapping or out of line | long |
| 38 | **Every link and button pressed.** Every name opens the right player, every match the right match. | Dead or wrong links | long |
| 39 | **Smoothness.** The heaviest pages scroll at 60 frames a second and never jump. | Stutter | short |
| 40 ⭐ | **My own eyes.** I look at a screenshot of every page. | Anything odd a robot can't judge | long |
| 41 | **Screenshots compared.** Every page before and after each fix, pixel by pixel. | A fix that breaks something else | medium |
| 42 ⭐ | **What's drawn is what was sent.** Every number on the screen, hover boxes too, against the figures the page was given. | A chart that draws a wrong bar | medium |
| 43 | **Readable everywhere.** Every word's colour against its background in all 32 looks (every national side's and the night look), nothing under 12 pixels. (Known already: the 12-pixel floor holds at 100% and 90%; at 80% and 70% ordinary words are 10 to 11.9 pixels, as everything there is evenly smaller. Say if they should stop shrinking at 12.) | Faint or tiny words | medium |
| 44 ⭐ | **Charts squeezed and stretched.** Every chart at 12 widths from a small laptop to a big screen. | Labels on top of each other | medium |
| 45 ⭐ | **Charts with extreme numbers.** One match, 900 innings, a score of 400, all out for 0, everything level. | A chart that only works on normal numbers | medium |
| 46 | **Colour-blind eyes.** Every chart seen as the three kinds of colour blindness see it. | Two sides that look the same | short |
| 47 | **"Save picture" on every chart** compared with what's on the screen. Done on 23 December for the main pages: it found saved pictures breaking words over two lines, fixed, and the comparison is kept as a test. | A saved picture with parts missing | short |
| 48 | **Long and odd names** on every page and chart: the longest teams, two players with one surname, accents, apostrophes. | Names running over things | medium |
| 49 | **Browser zoom from 80% to 150%** and Windows' own 125% and 150%. | A layout that falls apart when zoomed | medium |
| 50 | **Edge and Firefox,** not only Chrome (on GitHub's Windows machines). | Something only one browser gets wrong | medium |
| 51 | **Keyboard only.** Every page used without a mouse. | Parts you can't reach | short |

## E. The words read right

| No. | What it does | What it catches | Size |
|---|---|---|---|
| 52 ⭐ | **Every sentence on every page** collected and read: plurals, "a" or "an", doubled words, blanks, British spelling. Begun on 23 December on 56 one-match careers: "1 matches" and the like in 44 places, fixed. | Bad English, "None", "1 matches" | long |
| 53 ⭐ | **Words against numbers.** Every number in a sentence compared with the chart or table beside it. | A sentence that says something else than the chart | medium |
| 54 | **All features, What's new, the tour and every ⓘ note** against what is really on the site. | Help that's out of date | short |

## F. The program and Windows

| No. | What it does | What it catches | Size |
|---|---|---|---|
| 55 | **On Windows:** a fresh install, and the update from each of the last five versions with careers, notes and settings intact. | An update that loses something | medium |
| 56 | **Your PC's set-up.** Every page's answer on Windows with your Python, compared with the answers here. | A number that is different on your PC | medium |
| 57 | **Speed watch.** Every page timed against the last numbers. | Something that got slower | medium |
| 58 | **The calendar.** 1 April, leap days, the year's end, matches dated ahead. | "This season" being the wrong one | short |

## G. Checking the checks

| No. | What it does | What it catches | Size |
|---|---|---|---|
| 59 ⭐ | **Small mistakes put in on purpose,** one at a time; every one must be caught by a test. | Blind spots in the tests | long |
| 60 ⭐ | **The code read through.** Tools that read code for mistakes over all of it, and tests for the parts no test ever runs. Begun on 23 December on the new charts' code only: it found series scores that left out a super-over win in 16 places, so I'd now put it with the first ones. | Bugs waiting in rare paths | long |
| 61 | **Everything, not samples.** Every player's page, every team in every season, every preview pairing opened and checked, and a robot clicking at random for hours. | The one page in 10,000 that breaks | long |

## H. Added on 24 December (told to the owner; they asked whether anything new was wanted)

| No. | What it does | What it catches | Size |
|---|---|---|---|
| 62 ⭐ | **Pages got ready early are right.** Every page, tab and player's page is now worked out before it's opened, by helpers and from kept sums: each one compared with the same page worked out from scratch, after opening the site, after a new match, and after another format is picked. | A page made ahead of time that says something else than a fresh one | long |
| 63 ⭐ | **The new ratings, by separate code.** Every match's rating and excitement, every player's marks, rankings and Hall of fame points of the new logic (23 December: `design/ratings/README.md`) worked out again by code written on its own, and looked at against real cricket. | A rating rule built differently from what was agreed | medium |
| 64 ⭐ | **All 70 new charts,** not only the first fifteen: checks 11, 42, 44 and 45 on every one of them. | A new chart that draws a wrong figure | long |
| 65 | **Loading on a weaker PC.** Everything ready in time, and the memory it takes, with two cores, with four, and with 8 GB of memory; the busiest pages opened while it loads. | A PC brought to its knees by the loading | medium |

## I. Added on 24 December (the owner's yes, about 15:43 IST)

The owner: "Does it cover all the things or u need more ? Answer me deeply check what's more needed". Every page and tab of the site was gone through against the list: these had no check
of their own. (Told with it: about 180 hours of machine time one after another, 16 long, 31 medium and 18 short; two or three side by side, so about four days, day and night.)

| No. | What it does | What it catches | Size |
|---|---|---|---|
| 66 ⭐ | **Real batches.** The career grown the way it really arrived: 28 batches, 170 cards in the middle one, always with Tests, ODIs and T20Is among them; after each, every page against the same page worked out from scratch. A season replayed and a card saved again with another ending too. | A page left behind when many competitions change at once | long |
| 67 | **The number check, checked.** A wrong number of every kind put in, on every kind of page it looks at: each one found, put right or told in one line that says all of it; and thousands of right careers without one false alarm. | A checker that misses, or cries wolf | medium |
| 68 ⭐ | **Every forecast and countdown.** Goals, milestones, record chases, title and WTC races, "on pace for", counted again by separate code from the matches played and the ones still to come; with a full schedule, half of one and none. | A forecast that forgets the schedule | medium |
| 69 ⭐ | **Every suggestion makes sense.** Best XI, who to bring in, XI lab, bowling plan, scouting, for every side and format: eleven different players who can play, a keeper, enough bowlers, nobody over the limit, nobody suggested who's in already or gone, never a bowler for their runs. | Advice no captain would take | medium |
| 70 | **The Inbox and the alerts.** Every one true, said once, none missing: counted again from the cards for the whole career. | An alert for something that didn't happen | medium |
| 71 | **Sorting, filters and search.** Every table by every column (numbers as numbers, blanks last), every filter and "Show all" against the rows it should leave, every player, team and competition found by name, by part of it and with a slip. | A table sorted as words | medium |
| 72 | **The right logo and colours beside every name,** on every page, after names are joined, teams changed and careers switched. | Another side's logo (one such fault was put right on 24 December) | short |
| 73 ⭐ | **The owner's own rules on every page:** bowlers by their bowling, each format against its own usual, no fielding, the competition order, your side gold, "they", straight lines of logos, long lists short, the three lines under every chart. | A rule kept on most pages, not all | medium |

## J. Added on 24 December, evening (told to the owner at about 22:15 IST, when they asked "is any other bug check you want to do to fix it all?")

| No. | What it does | What it catches | Size |
|---|---|---|---|
| 74 ⭐ | **Every window shape.** Every page in short, tall and small windows, at Windows' own 100%, 125%, 150% and 175%, with the site at each of its four sizes: the menu from top to bottom, nothing cut at any edge, the last thing on every page reachable. Begun with the owner's own find: the side bar cut short on their PC. | Something only a screen of another shape shows | medium |
| 75 ⭐ | **One whole evening like the owner's,** with the real program on Windows (a made-up career): opened, matches coming in in bursts, pages opened meanwhile, formats picked, a name joined, the schedule and a goal set, closed, updated, opened again; after each step every page as it should be. | What only goes wrong when things happen one after the other | medium |
| 76 ⭐ | **Everything the owner ever asked for:** every request and every bug since the start (the plan, the checklists of every round, this conversation), each looked at again on the final version. | A wish or a fix lost on the way | long |

## K. Added on 25 December, just after midnight (the owner, of 721.6 "runs above average" on the fight card: "How is it 721 above average see if this is a bug fix it", "If it's a Bug add it to the checks haha")

| No. | What it does | What it catches | Size |
|---|---|---|---|
| 77 ⭐ | **Would a reader believe it?** Every figure that sums a player or a side up ("added", "saved", "impact", "points", "rating", "luck", "index"): its name can't be taken for something else; a big total says how many innings it's from, or is shown for each; one rule for it on every page; both sides of the job count in it (a batter's speed and staying in, a bowler's runs and wickets); over a whole competition what everybody added comes to nothing. And every bar that calls somebody "clearly" ahead, behind, fading, unlucky or better: by how much luck alone makes over so many innings in this career, so the same share of players is called that in every format. | A right sum nobody can believe, and a bar that calls one in three bowlers "fading" and one in twenty batters | medium |

## The order (told to the owner on 24 December; their yes the same afternoon)

1. **Everything that is new first:** 1, 3, 11 (as part of 64), 12, 37, 40, 42, 44, 45, 52, 53, 59, 60, 62, 63, 64, and of the added ones 66, 68, 69, 73, 74, 76, 77.
2. **The rest of the numbers, then the stress:** what's left of A (2, 4 to 10, 13 to 19), all of C (28 to 36), 65, and 67, 70, 71, 72.
3. **Everything else:** B (20 to 27) and what's left of D (38, 39, 41, 43, 46 to 51), E (54), F (55 to 58), G (61) and 75.

Two or three run side by side. Each one: run, every find put right at its cause with its own test and a check for its whole kind, then run again until it finds nothing; an evening note says
what was done and found. What each found is written in `design/deepcheck/` as it ends. 57 (the speed) was begun by the speed work; 1 and 62 have a head start from 24 December.
