# The new Stats Pack website: the plan

**Status:** stage 0 approved (27 October); stage 1 (core pages) built (1 November), checked (3 November), stress-tested and finished (6 November);
stage 2 started on your word (3 November), stopped on 4 November until stage 1 was finished, and going again on your word (12 November: "move on to stage 2"); stage 2 built and stress-tested (12 November),
**reopened 13 November**: checked against this plan, it (and stage 1 in places) differs from what was agreed; the gaps
are listed at the end of section 16 and are being put right before stage 3.
**You said:** build it without waiting for answers; screenshots come at the end of each stage.
**27 October:** you've stopped using the current site, so it gets no more work (it stays as it is until the
switch-over). The zip comes once the whole new site is done. Screenshots of other teams' colours go in a set of their
own. In your three-season save you play as India and Mumbai Indians.
**27 October, stage 1 choices:** My team opens on whichever of your teams played last (a switch at the top changes
it). Adding and changing fixtures stays in stage 4; until then "Next up" reads the fixtures you've already entered.
**Branch:** `claude/cricket-captain-rebuild-c8v4dp`

---

## 1. What we're building, and why

A completely fresh website for the Stats Pack:

- one of the five page styles from the mock-ups;
- new charts in the chart style you pick, with pie and donut charts wherever something is a share of a whole;
- a cool look that is easy to understand.

**Everything the current site does carries over, and nothing is lost.**

### Why a new site instead of restyling the current one

The current site is built with Streamlit. Streamlit is quick to build with, but it holds the design back:

- one colour scheme for the whole program;
- the whole page reloads on every click;
- fixed menus and layout pieces;
- no custom shapes or animations.

The bold styles need full control, which only a website of our own gives. Those are Broadcast, Scoreboard and Game menu.

### Ground rules (yours, kept throughout)

- **Desktop only.**
- **Colours:** your national side's colours as approved (India: light-brown sidebar on dark blue; England: navy on light blue; Australia: dark green on yellow; New Zealand: black on light grey; all 31 nations covered). With no national side picked, the site uses the dark look.
- **Backgrounds:** clean and plain, with no stripes or patterns.
- **Logos:** exactly as you approved them, team by team.
- **Checks:** zero errors, with deep checks before anything is shown to you.
- **Approvals:** screenshots for your approval at the end of every stage. Nothing replaces the current site until you say so.
- **Old site:** the current site keeps working, as it is (no more work on it), until the switch-over.
- **Parked ideas (31 October, to ask about again after stage 1 or 2):** EA FC style player cards with an overall
  rating per format; Team of the series and Team of the season; board confidence (results against what the ratings
  expected) and season awards.
- **Finishing stage 1 (your choices, 1 November):** the nothing-lost checklist ticked for My team, Players and Matches
  (small missing pieces rebuilt as part of stage 1; anything big, or anything that might be better dropped, listed for
  your yes first); player names inside charts and sentences open the player menu too; a **Scouting tab on My team**
  (every struggling player in each of your teams and formats, with replacement options and their stats); the plan and
  README brought up to date; then the stage-end screenshots for your approval. B to E below come after stage 1.
- **To do list (31 October; A is built, B to E wait for your "build it", after stage 1):**

  **A. Figures innings by innings, for batting and for bowling: BUILT 31 October** (`ccstats/byinnings.py`, the
  "Innings by innings" tile in the Player page's Batting and Bowling tabs, so a bowler's page opens on the bowling one;
  `tests/test_byinnings.py`; checked on both your saves, every figure recounted another way: 0 problems). Settled while
  building: in one-day and T20 cricket the line says "Better batting first: … Chasing: …" (two sides, not a best and a
  weakest); a competition with too few games to measure takes the shortest of three, four or five days its longest
  game fits in (Tests always five), so three-day tour games aren't given four days.
  **Sections, 31 October (your choice):** the tile opens on Normal (their own figures and the best and weakest), with
  buttons to switch to each comparison on its own: Other innings (their own average in the other innings), The usual
  (part-timers, who bowl under a tenth of the overs, left out), and for bowlers Same pitches (team-mates in those very
  innings and the other side's bowlers in those matches), Over the match (Tests and first-class: do they get better as
  the pitch wears, against how much everyone does), New ball (the 1st or 2nd bowler on, against later) and Dot balls
  (T20 only; its cards print them). Ticking "bowls spin" was scrapped: a fair "usual" would need every spinner marked.

  The plan as agreed (you liked all five parts). On the Player page, in its
  own tile: a batter's page shows the batting half, a bowler's page the bowling half, an all-rounder's both. The tile
  has two sections (your choice, 31 October): **Normal**, the player's own figures innings by innings and nothing else;
  and **Compare**, each figure against the usual (and against the player's own overall), with "better" or "worse" and
  by how much, and the summary line. *Open choice:* whether Compare can also put another player alongside.
  Your choices for Compare (31 October): **batting** puts each innings against the player's own average in the other
  three innings, e.g. "4th innings: 52.1 (his other three: 38.7), 13.4 better"; in **ODIs and T20s**, bowling first
  against bowling second, each also against the usual for that side (bowling second is a little cheaper for everyone,
  so the two sides can't share one usual).
  1. **Tests and first-class: the match's 1st, 2nd, 3rd and 4th innings apart.** Batting: innings, not-outs, runs,
     average, strike rate. Bowling (the innings the bowler bowled in): innings, overs, wickets, average, economy,
     strike rate (balls a wicket) and five-wicket hauls.
  2. **Against the usual** for that innings in the same competition: batting "30 (the usual: 22)"; bowling "average 21.4
     (the usual: 33.0)", with "better" or "worse" written out, since a lower bowling figure is the better one. The
     scorecards don't say who bowls spin or pace or which hand anyone bats with (checked on both your saves, 31
     October). A stumping is the only sign of spin: about 3 in 10 regular bowlers in your saves have one, and they open
     the bowling far less often than the rest, so it's a fair sign, but a spinner without a stumping can't be told
     apart. Which other comparisons Compare shows is your choice (ideas given 31 October).
  3. **Few innings:** beside every figure, innings and not-outs (batting) or innings and overs (bowling), and a note when
     there are under 5 innings, so one big score or one big haul can't mislead.
  4. **The 4th innings split in two.** Batting: chasing to win, and batting to save the match. Bowling, the same innings
     seen from the other end: defending a total (the other side chasing), and bowling to win (the other side batting to
     save). Proposed rule, from your saves (31 October): a target that needed 3 or more an over in the time left counts
     as batting to save (sides chasing at that rate won only about 1 in 9; under 2 an over they won about 3 in 4). The
     time left uses each competition's own match length, taken from its longest games (Tests, 4-day games and 3-day
     tour games differ). Examples are shown to you before it's fixed.
  5. **A summary line with the details:** the best and the weakest innings. Batting: "Best in the 4th innings, chasing:
     averages 38 (9 innings, 3 not out) against the usual 22 in Tests. Weakest in the 1st innings: 24 against the usual
     33." Bowling: "Best in the 4th innings, bowling to win: 23 wickets at 17.8 (7 innings, 2 five-wicket hauls),
     economy 2.4, against the usual 29.5 in Tests. Weakest in the 1st innings: 38.6 against the usual 31.2."
     An innings is only called the best with enough innings behind it (settled, like the best batting position).
     Bowlers are ranked on bowling average, except in T20 cricket, where economy decides (runs saved matter most there).
  6. **ODIs, T20Is and domestic one-day and T20:** batting first against chasing; bowling first against defending a
     total; the same usual, counts and summary line. Each format and each domestic competition stays on its own.

  Checks: hand-worked numbers locked into the tests, every player's page still whole, the fit check, and screenshots.
  About 1 to 1½ days.

  **B. Hand-worked matches locked into the tests** (idea 6, approved). About 5 tricky scorecards already in the project
  (rain and a tie with a super over, a T20I super over, a rain-hit Hundred game, a county declaration, a follow-on if
  there is one), every number worked out by hand and locked in. ½ to 1 day. *Waiting on:* if none of the 66 has a
  follow-on, make one up in the game's format, or skip that case.

  **C. "Does it add up" check** (idea 7, approved). Every innings: batters' runs + extras = total, bowlers' runs + byes +
  leg-byes = total, wickets = batters out, bowlers' wickets = their dismissals, overs, fall of wickets, the result and
  margin. At least everything the old Data check catches. Tried on all 66 scorecards and on your saves. ½ day.
  *Waiting on:* is a note on the match page, a list in Settings and an alert for a new match the right places?

  **D. Faster: only redo what a new match changed** (idea 1, approved). Each competition gets a fingerprint; a new match
  only redoes the competitions whose fingerprint changed (safe even when a new match moves an earlier final into another
  division); anything unlabelled is redone as today. Proved by comparing every kept number with a fresh rebuild, and
  timed before and after on your 2032 save. About 1 day.

  **E. Faster: remember the sums between starts** (idea 2, approved). Saved in the career's own folder, with a
  fingerprint of the scorecards, your fixes and the site's code: anything different, or a damaged file, and it's
  rebuilt as today, so old numbers can never show. ½ day. *Waiting on:* Python's built-in format (no new package; my
  pick) or the pyarrow package. *Seen in the stage 2 stress test (12 November):* in the first minute after a start,
  while the site works out your own teams' pages ahead of time, a Competitions page that hasn't been opened yet can
  take up to about 17 seconds on your 2032 save (Python does one sum at a time, so it waits its turn); once that
  head start is done it opens in 1 to 2 seconds, and at once after that. E is the cure (no head start needed after
  the first start).

  Suggested order: B, C, D, E, then A (the tests guard the numbers before the speed changes).
- **Ask first:** before any extra work that wasn't asked for (checks to be sure, another set-up, anything to make the
  work easier), ask, with the choices; new features always need a yes. (31 October; also in `CLAUDE.md`.)

---

## 2. Decisions made

The style is **idea 4** from the mock-ups (`design/mockups/mix.html?idea=4`). It's the reference for every page.

1. **Base: Bento.** The sidebar rail and rounded tiles in a 12-column grid, in your team's colours (India: light-brown
   rail on dark blue).
2. **Look: Scoreboard (idea 2) exactly.**
   - Tile titles in Bebas Neue, spaced, with the two-tone line on top of each tile.
   - Gold numbers, glowing W/L lamps and the date chip in the header.
   - No slanted TV banners, gold tabs or Broadcast fonts.
3. **Charts: the ones on the pages you liked, no new chart types.**
   - Broadcast's: the player page, the "Most runs / Most wickets in the series" tables and the leaderboard bars.
   - From idea 1: solid innings bars, a bar for each percentile, a plain form line, solid bars in top-player lists, and
     the "Latest" results strip.
   - Donuts where something is a share of a whole.
4. **Fonts.**
   - Player and team names: Bebas Neue (Scoreboard).
   - Numbers: Space Grotesk (Bento).
   - Other text: Inter.
5. **Sizes.**
   - Words about 45% bigger than the first mock-ups, and numbers about 5% bigger.
   - A little extra room between words in names.
   - Nothing may go outside its tile, chart or the page. `design/mockups/check_fit.py` checks every page, and the
     site itself shrinks a number, name or table just enough when it wouldn't fit.
6. **Player of the match story.**
   - Almanack's summary: a headline worked out from the scorecard, then the engine's match report.
   - Shown on the site's own colours.
7. **Match page.** It follows your TV photo:
   - The match summary comes first: a band for each innings with the top batters and bowlers (three each in one-day
     games, one each in a Test), the result, and the player of the match story.
   - Then the scorecard, one innings at a time (bowling, then batting), with buttons to switch innings.
8. **England's badge:** look B, "a light tint of its own colours" (`STYLES` in `ccstats/logos.py`). Its navy no
   longer vanishes on dark blue.
9. **Name:** the site stays "Stats Pack".

---

## 3. How it will work

```
Your PC
 ┌──────────────────────────┐   ┌───────────────────────────┐   ┌──────────────────────────┐
 │ Cricket Captain          │   │ The engine (kept as is)   │   │ The stats server (new)   │
 │ Scorecards folder        │──▶│ reads every scorecard and │──▶│ answers the website's    │
 │ (autosaved by the game)  │   │ works out every number    │   │ questions, watches the   │
 └──────────────────────────┘   └───────────────────────────┘   │ folder for new matches   │
                                                                └────────────┬─────────────┘
                                                                             ▼
                                                                ┌──────────────────────────┐
                                                                │ The new website (in your │
                                                                │ browser): pages, charts, │
                                                                │ menus, team colours      │
                                                                └──────────────────────────┘
```

### Installing and running

- **Same install as now:** double-click `Start Stats Pack.bat`. It needs Python only. The website comes ready-built inside the zip, so there is nothing extra to install.
- **Works offline:** fonts, the chart library and logos are all inside the zip.
- **Only on your PC:** the server listens on your own computer and nothing else can reach it.

### Your saved data

- Careers, settings, notes, schedules, goals and backups stay in the same folder: `Documents\Cricket Captain Stats Pack`.
- The files stay the same too, so the new site opens your existing careers with nothing to convert.

### Old and new side by side

While the new site is being built, `Start Stats Pack.bat` still starts the current site, and
`Start new Stats Pack (preview).bat` starts the new one. Both read the same careers, so you can open either. At the
switch-over (stage 5) the new site becomes `Start Stats Pack.bat` and the old site is deleted completely, with no
backup launcher (your choice, 31 October): `app.py`, `views/`, `ui/`, the tests that only check it, the preview
launcher, and Streamlit and Plotly from `requirements.txt`. Any engine checks inside those tests move to other test
files first, so nothing goes unchecked.

---

## 4. The new site map

There are nine clear sections instead of 22 pages in a long list. Every current page has a place.

| New section | What's in it | From today's pages |
|---|---|---|
| **1. My team** (home) | Banner, after the match, next up, season so far, stars, alerts, squad, headlines, milestones, how you win, rivals, trophy cabinet, history, notes | Home (My team) |
| **2. Players** | Player profile (career card, all formats, batting, bowling, fielding, danger zones, conversion, match impact, rank over time, milestones, badges, firsts, quirks, compare seasons), Compare players, Player stories | Players, Compare players, Player stories |
| **3. Matches** | Find a match, scorecard, match report, best and worst, partnerships, how the wickets fell, match notes | Matches |
| **4. Teams** | Team record (all the team analyses: ratings, best XI, squad changes, chasing, close games, targets, comebacks, fortress, revenge, league race, deciders and more), Team vs team, Opponent preview, Team planner, Rivalries | Teams, Team vs team, Opponent preview, Team planner, Rivalries |
| **5. Competitions and seasons** | Points tables, title race and odds, knockout brackets, series, World Test Championship, season calendar, series tracker, season progress, season review and MVPs, honours board, trophy cabinets | Competitions, Season, Season review, Honours board |
| **6. Fixtures** | Schedule, add matches, change or delete, series, calendar, WTC race, milestones, goals | Fixtures |
| **7. Leaders and records** | Stat by stat leaders, records with timeline, hall of fame, rankings (player ratings, history, team Elo) | Stat by stat, Records, Hall of fame, Rankings |
| **8. Insights** | Score chances, par by opponent (every team, home and away), chase calculator, runs above expected, fair averages, what wins games, expected wins, match-winners, style maps, boom or bust, form, bat or bowl first | Insights, Analytics |
| **9. Settings and tools** | Careers (switch, add a Scorecards folder, upload files or a zip or a career file, download a career file), your teams, logos folder, backups and restore, data check (merges, splits, catch credits) | Sidebar, Home set-up, Data check |

**On every page:**
- search for players, teams, matches and sections, with Ctrl K from anywhere;
- live "new matches added" and "New record!" alerts;
- your team's colours.

---

## 5. Nothing lost: the checklist

Every one of these must work on the new site before it replaces the old one.

**Every bit of information, line by line: `design/INVENTORY.md`.** Made by `tools/inventory.py`, it lists everything the
current site shows, in two ways:
- **From the code:** every heading, label, option, help text, explanation, table column, chart text and message written in
  `views/`, `ui/` and `app.py`, page by page and part by part. This includes what appears only for some choices, sections
  or teams.
- **From the live site:** every page opened on the test career, with what it actually shows: text, tiles, tables and
  their columns, charts with their titles, axes and series, choices with their options, tabs, expanders, buttons and
  downloads. The Player and Match pages are opened again with a player and a match picked, and Home with no team.
- **Saved on your PC:** every file in `Documents\Cricket Captain Stats Pack`, everything inside a career file (your
  scorecards and your data-check fixes), every setting saved with a career, and every preference.

Today that is **4,474 lines**: 3,036 from the code, 1,409 from 27 live page visits (all of them opened with 0 errors)
and 29 saved items. Run `python3 tools/inventory.py` to make it again.

It is a **hard gate**:
1. A page isn't finished until every line for it is ticked (shown on the new page in the new style) or marked with
   where it moved and why, for example "now in the hover text".
2. Nothing is dropped silently. Leaving anything out needs your yes, written next to the line.
3. At the switch-over, the same crawl runs on the new site and the two lists are compared. Any line missing on the new
   site stops the switch-over.

**Matches coming in**
- [ ] Folder watching about every 20 seconds. Only new or changed scorecards are read, and deleting old files never loses matches.
- [ ] A "new matches added" message, and any files that couldn't be read are listed.
- [ ] "New record!" alerts when a record is broken.

**Getting started and careers**
- [ ] The "Which teams do you play as?" question on first start, saved with the career, and the My team picker.
- [ ] Add a career from a Scorecards folder (with the normal Windows Browse… window), from .txt files or a .zip, or from a saved career file.
- [ ] Download a career file.
- [ ] Weekly backups, with restore that can be undone.

**Your own fixes and notes**
- [ ] Data check: merge two names, split one name, credit a catch. Manual only: nothing changes until you confirm.
  **Your rule (14 November): different printed names are never merged** ("they could be different people"):
  N Kumar Reddy and N Reddy stay two players with their own numbers. The site never joins names by itself, on
  either site; only your own click on the Data check page can, and a pair that played in the same match can never
  be joined. A test checks that no name is ever joined without your saved choice.
  **And names shared by different players are split automatically (your answer, 14 November: "yeah, split them"):**
  when one printed name plays for two or more teams in the same competition and season (A Benkenstein for Paarl
  Royals and Pretoria Capitals in the SA20 2028/29; A Khan for Afghanistan, India and the UAE in ODIs), those are
  different men, so the site splits them by itself, the usual way: the name stays with the team it played most for,
  and the player at each other team gets the team added ("A Benkenstein (Pretoria Capitals)"). Each split is listed
  on the Data check page and can be undone there. A name that changes team only between seasons (a transfer) stays one
  player. On your new set: 63 names, 216 competition-seasons. Done in the fix round, in the engine (both sites).
- [ ] Notes on matches and series, goals, and schedule edits with undo.

**Charts and tables**
- [ ] Under every chart: "What it shows" (with its numbers) and "What it's for".
  **Changed 14 November (your choice):** every chart on every page, My team's included, has three lines under it:
  **What it is** (one short sentence on what the chart draws), **Who's best** (the leader with their number; on a
  chart with no player or team at the top, the top thing, labelled for it: "Best month", "Most often", "On top"...)
  and **What it's for**. The old "What it shows" line becomes "Who's best". All three are written by the server.
  Your answers (14 November): the lines are **always shown**, small and dim like notes; **charts only** (bars, rings,
  lines, calendars, ladders), tables keep their notes; on a chart of your team against everyone, "Who's best" names
  **the top of all, then where your team is** ("Australia, 1,412 · India 3rd, 1,288"). Decided by me and told to you:
  lower-is-better charts name the lowest; ties name up to three, then "and N others"; the chart's own minimum to
  qualify applies; a one-player chart names that player's top thing (their best season); names open the player menu;
  one short sentence a line; a saved picture includes the lines; an empty chart shows its "not enough yet" message
  instead; the style guide and the stage 3 pages follow the same rule; the old site gets nothing.
  Also your answers (14 November): **no samples first**, every chart done in one go; at the end of the fix round,
  screenshots of **only what changed**: one picture of each new or reworked thing, sent in the chat, once it's all done. Decided by me: the chart lines
  are done first, so every later check covers them; the tests are also run on your PC's set-up (Python 3.14.7, from
  your screenshot of 31 October, with pandas 3.1.0) in a separate place on this machine, once, with the other remaining
  checks (14 November: no extra runs).
- [ ] Save any chart as a picture, and download tables as CSV.
- [ ] One stat per chart, top-N limits and a minimum to qualify. Baselines always come from the section, and sections are never merged.

**Logos and colours**
- [ ] Logos: your looks picked team by team, the competition logo on scoreboards, the Pamir and Maiwand pictures swapped back, and the logos folder setting.
- [ ] Team colours for all 31 national sides, and the dark look when you play as no national side.

**Safety and data**
- [ ] A part that can't be shown never breaks the rest of the page.
- [ ] Every data fix already made stays, because it lives in the engine. That covers rain games, super overs, declarations, playoff stages and replayed seasons, real names, overwritten files, uncertain catches and wrong margins in the game's files.

---

## 6. Logos: moved over exactly as you approved them

The logo work you approved moves over exactly as it is: the code that finds the pictures, matches names and draws the looks is reused, not rewritten.

**Where the pictures come from (unchanged)**
- Your Cricket Captain editor files: the `emblems` and `complogos` folders, with `editemblems.txt` and `editcomplogos.txt`.
- They're looked for in this order:
  1. the folder you chose;
  2. the game folder above each Scorecards folder you watch, and the Scorecards folder itself;
  3. the Steam install folder;
  4. a `logos` folder in the Stats Pack's own folder.
- Change a picture in the game and the site picks it up straight away.

**Which picture goes with which name (unchanged, `ccstats/logos.py`)**
- The name the scorecards print comes first, so "Delhi" (the game's IPL name) can never take "Delhi CC"'s picture.
- A real-name fallback never takes another team's picture.
- A competition two countries share is matched only with its country.
- A team with no picture shows no logo, never someone else's.
- Pamir Legends and Maiwand Champions, whose pictures your game files have swapped, are swapped back automatically.

**How each logo is drawn (unchanged, `ccstats/logo_look.py`)**
- Your look picked for every IPL, Hundred, Big Bash and international logo is reused as is (the `STYLES` list): plain, white inside the outline, the whole badge on white, a soft edge line, or dark parts made visible. Every other logo is shown as it is.
- On a light page every logo is shown as in the game.
- The pictures are drawn by the same code and served as images from your own PC. They're stored once, so pages stay fast.

**Where logos appear (all kept)**
- **My team:** your team's badge in the banner, and both teams plus the competition logo on the latest result.
- **Every scoreboard (Matches, Fixtures, My team):** both teams' badges. The World Test Championship logo appears on every Test; World Cup logos appear only on their own games.
- **Competitions:** the logo in the heading, and every team's badge in the tables.
- **Fixtures:** each opponent in the list, and the heading of the next match and of each series.
- **Teams, Team vs team and Opponent preview:** the team badges in the headings and tiles.
- **New places the chosen style adds:** leaders, rankings, series and player pages, as in the mock-ups.

**Sizes:** the same relative sizes as now (big in headings, medium on scoreboards, small in tables and lists), scaled to the new design. Every logo of a size keeps the same square frame, so logos line up.

**The logos settings:** the "Logos" box (which folder, how many team and competition logos were found, choose another folder) moves to Settings.

**Proof it's right**
- The logo tests move over unchanged.
- Three logo stress tests are run again on the new site:
  - all 366 team names and 60 competition names matched to the right picture;
  - all 288 pictures drawn in every look and size;
  - odd and missing names.
- A browser check opens every page with logos and fails on a missing or broken picture.
- You get logo screenshots in stage 0 and stage 1 to approve.

**Still missing:** Namibia and Herat show no logo, because `namibiaem.png` and `heratem.png` aren't in the game's emblems folder. Adding them to the game fixes it.

**Decided:** England's navy badge gets look B (a light tint of its own colours), chosen from ten options. It's in
`ccstats/logos.py` with a test, so the current site gets it too.

---

## 7. Everything that transfers: part by part

The rule is simple. **Anything that works out a number or makes a decision moves into the engine, with tests, before its page is rebuilt.** The new website only shows things.

| Part of today's site | How it moves to the new site |
|---|---|
| **The engine:** `ccstats/` (31 files: parser, loader, stats, players, teams, fixtures, odds, records, rankings, logos, logo looks…) | **Reused as is.** Every data fix lives here, so it comes along automatically. |
| **Your saved data:** careers, settings, notes, schedules, goals, forecasts, remembered choices, preferences (last teams, logos folder) and backups, in `Documents\Cricket Captain Stats Pack` (`ccstats/local.py`) | **Same files, same code.** The new site reads and writes exactly what the old one does. |
| **Folder watching** (`Watcher`) and the **Windows folder window** (`ui/pick_folder.py`) | **Reused** by the server. |
| **Team colours** (31 nations: sidebar, page, buttons, highlights, readable text) in `ui/theme.py` | **Moved** to `ccstats/colours.py` with their tests, then applied to the new style. |
| **Logo finding and display choice** (`ui/logos.py`: where to look, the light-page rule, the logos box) | **Moved** into the engine or server (see section 6). |
| **Site memory** (`ui/state.py`): current career, my teams, the first-start question (not now / don't ask again), home and away taken from your schedule, notes, remembered selections | **Moved** to the server with tests, so behaviour is identical. |
| **Search** (`ui/search.py`: players, teams, sections, matches) | **Moved** to the server, with the box in the new design (Ctrl K). |
| **Logic inside today's pages** (`views/*.py`, for example parts of Fixtures, Teams and the Player page) | **Moved into the engine page by page**, with a parity test, before the page is rebuilt. |
| **Chart explanations** ("What it shows" and "What it's for", with the numbers) | **Moved** to the server, so every new chart keeps its explanation. |
| **Charts** (`ui/charts.py`: Plotly) | **Rebuilt** in your chosen chart style (ECharts). The numbers come from the same engine. |
| **Page layouts** (`views/`, `ui/myteam_view.py`, `ui/calendar_view.py`, `ui/xi.py`) | **Rebuilt** in your chosen page style, following each page's checklist. |
| **Tests:** 1,021 today | **Engine and logo tests carry over unchanged.** Tests that drive the old pages become server and browser tests that check the same things. |
| **Test data:** generated scorecards, the 477-match test career, your 89 real scorecards, and the rain, super-over, declaration and name fixtures | **Carried over** and used for every stage. |
| **Launcher and zip** (`Start Stats Pack.bat`: first-start set-up and updates) | **Same steps.** It starts the new server instead of Streamlit, and `Start old Stats Pack.bat` stays until the switch-over. |
| **README and ROADMAP** | **Updated** for the new site at the switch-over. |

---

## 8. The stages

Each stage ends with the same steps:
1. All tests pass.
2. I send screenshots of every page in that stage.
3. You approve or ask for changes before the next stage starts.

| Stage | What gets built | About |
|---|---|---|
| **0. Foundations** | The server (careers, settings, folder watching); the website shell in your chosen style (menu, search bar, team colours, fonts); logos served exactly as approved, with the logo tests carried over; the chart kit (your chosen chart style as reusable pieces); the launcher and zip; the test set-up. **You see:** the shell, plus a "style guide" page with every chart piece drawn from your data. | 2–3 days |
| **1. Core pages** | My team home, Player profile, Match (scorecard and report). Your national side and franchise together. New: a player's share of the team's runs and wickets, wicket by wicket in every innings (section 14) | 4–5 days |
| **2. Teams and competitions** | Teams, Team vs team, Opponent preview, Team planner, Rivalries, Competitions, Season, Season review, Honours. New: who carries the team, your usual score at each wicket, collapses, the score to aim for against your next opponent, home or away, your season wrapped (section 14) | 5–6 days |
| **3. Leaders, records and insights** | Stat by stat, Records, Hall of fame, Rankings, Insights, Analytics, Player stories, Compare players. New: every team ranked by runs and wickets up to any date, best stand for each wicket, the score to aim for against every team, home and away, "plays like" on Compare players, Team leaders (each team's top two by share of its runs and of its wickets), and
every share of the team counted on runs off the bat (section 14) | 5–6 days |
| **4. Fixtures and tools** | Fixtures (all 8 tabs, the biggest page), careers and uploads, backups, Data check, the first-start question, live alerts | 4–5 days |
| **5. Final checks and switch-over** | Full test runs, stress tests (including the three logo stress tests), a new-user install test from the zip, speed checks, and screenshots of every page and tab. **Changed 14 November (your choice): the Stats Pack becomes one program (.exe) with its icon** (no Python needed, no
install, no black window), built automatically on GitHub's Windows machines; Windows may warn "unknown publisher"
once, as it isn't signed. Until then the .bat stays, for testing the preview only. **And (your yes, 14 November):** Streamlit and Plotly come off the install list then, with
everything else of the old site; only what the new site needs is bundled. Stage 4 comes first, so adding careers,
uploads, your teams, backups, Data check and Fixtures are all on the new site before the old one goes. Then the new site becomes that program (in place of `Start Stats Pack.bat`), the old site (Streamlit) is deleted completely with no backup launcher (your choice, 31 October), and the README is rewritten. | 3–4 days |
| **6. A note for every section (added 31 October; done last, after stage 5)** | Every section on every page gets a plain note saying what it is and how to read it, every column and number included, so each one is understood well (the innings-by-innings tile's sections too). **Dropped (2 December, the owner: "leave out colour on light team look"):** ~~the colour for numbers and chart bars on light looks.~~ On a light
team look (Australia's yellow) the approved gold is too faint to read, so the site darkens it automatically and it
turns a muddy brown (nobody chose it). ~~In stage 6 you're shown side-by-side pictures of the choices before deciding:
the team's own main colour, a rich amber gold, or as it is now.~~ (Stays as it is.) **Also (added 14 November, your request after trying the preview on your PC): everything smaller** (the fonts,
the numbers, the tiles, the gaps) so more fits on the screen at once. Named by you as too big (14 November): the match summary (its innings rows and headings) and above all the
Player of the Match panel (the huge name, the giant figures, the long report). How much smaller, and whether it's one setting
or a choice in Settings, is asked before it's built; checked at every screen width so nothing gets cut off. Not before stage 6. **Also (added 25 November, your request after the preview took a long time to open the first time): the first open much faster, every number exactly the same.** All of it, in this order: (1) saved work kept after an update (each saved sum stamped with only the code it uses, and the read-in scorecards kept unless the code that reads them changes; half built, parked in `design/parked/stage6_speed_first_open.patch` with its tests and the stuck-test fix); (2) the page you open goes first (the background getting-ready waits); (3) the slowest sums made quicker (timed on a copy of your career, the five or so slowest rewritten); (4) the page shown at once, each heavy chart saying "working…" until its numbers are final (no number shown before it's final); (5) scorecards read on all the computer's cores; (6) smaller answers sent to the browser; (7) the heavy sums for a new match done the moment your save folder changes. Checks before anything is pushed: every page on a copy of your career worked out the fast way and from scratch with every number equal; a saved sum used only for exactly the same scorecards, Data check choices and code; a speed guard test (the home page ready within 5 seconds after an update, to confirm at stage 6); the full tests and the Windows run. You get before and after times in seconds. (Every slow page timed on your save, 2 December: section 24.) (Player art behind the pages was tried as mock-ups on 6 and 7 November and dropped on 12 November, your choice: no players in the background.) | to size then |

**Total:** about 4 weeks of work (3½ to 5), plus the time you take to approve each stage. After stage 1 you can already use the new Home, Player and Match pages next to the old site.

---

## 9. How every page gets built (the same recipe each time)

**Added 14 November (your picks), for stages 3 to 6, to go faster while finding errors as well as before:**
helper copies build independent pages side by side, each checked and combined by me (pages sharing parts are built
one after another); every page's checks are written before it's built (its nothing-lost lines, its parity test
against the old site, its numbers counted another way) and it's built until they pass; every new page and option
joins the full sweeps as it's built, so the stage-end sweep runs side by side with no extra setup; and every page gets
a self-review with cricket sense on your scorecards before you see it (misleading figures, wrong emphasis such as a
bowler's page leading with batting, match versus innings figures, odd layout). **Stages are never overlapped (your rule, 14
November: "it'll cause errors in the end"):** each stage is finished, checked and approved before the next begins.

1. **List what the old page shows:** that page's part of `design/INVENTORY.md` (every number, table, chart, option, help text and explanation, from the code and from the live page). This is the checklist for that page.
2. **The server answers with exactly those numbers,** straight from the engine. The website never does its own cricket maths.
3. **A parity test proves the numbers match.** For the same career, the new server's numbers must equal the old site's numbers, so nothing can change by accident.
4. **Build the page** in your style, with charts from the chart kit. Pies and donuts are used where something is a share of a whole.
5. **A browser test** opens the page with every section, season, team and option, fails on any error, and takes screenshots.
6. **Your approval** from the screenshots.

---

## 10. Testing and checks (zero errors)

**Tests**
- **Engine tests:** the current 1,021 keep running unchanged.
- **Server tests:** every question the website can ask, for every section, season and team in the test careers.
- **Parity tests:** new numbers against the old site's for the same inputs. They must be identical.
- **Browser tests:** a real browser clicks through every page, tab and filter. Any error on the page, or hidden in the browser's console, is a failure. Each run also takes screenshots.

**Data it's tested on**
- the 940 generated scorecards;
- the 477-match test career;
- **your 89 real scorecards;**
- **your three-season save** (1,544 matches, 15 competitions), which is also the speed test for big careers.

**Before the switch-over**
- **Nothing-lost check:** `tools/inventory.py` crawls the new site the same way it crawled the old one. Every line in `design/INVENTORY.md` must be found on the new site or marked with your yes.
- **New-user test:** unzip on a clean machine, double-click, answer the first-start question, add a folder, and see a new match arrive by itself.
- **Speed targets:** changing page in under half a second on a 500-match career, and first start in under 5 seconds.
- **Big careers:** the slow sums (every match's excitement rating, the ratings, the records) are worked out once in
  the background when a career is opened or new matches arrive, and kept on disk, so a page on your 1,544-match save
  opens in under a second once that's done.
  **Not built yet; you asked for it on 14 November** ("I want everything built before so it's all instant"), after
  trying the preview on your PC and finding every page very slow. Measured here on your 2032 save from a fresh start:
  My team 17 seconds and Season review 18 seconds the first time, 0.04 seconds the second; closing the site forgot
  everything, so every start was slow again. **Your answers:** built **right after the fix round** (before stage 3);
  the first time a career is opened (or after an update) **the site can be used meanwhile**: My team and your players
  are prepared first, a small progress bar shows how far it is, and a page not ready yet says "Getting this ready…"
  and fills in by itself. Everything worked out is kept on disk, so every later start is instant, and a new match
  redoes only what it changes. Goal: every page and option under a second after that one-time preparation, checked on
  your biggest save and on your PC.
  **Also in the speed work (your picks, 14 November):** every page and option timed on your biggest save and the slow
  sums fixed at the root (no repeated work for every team or match); the one-time preparation using every core of
  the processor; the site starting in a second or two (a ready-to-read copy of the careers on disk); a page fetched as
  you point at its link, and each page loading only its own part of the website. Not picked: the shorter install list
  (the first install stays as it is for now).
  **More, also picked by you (14 November):** a page shows at once with the last numbers your browser kept and
  updates quietly a moment later if anything changed, and the pages you usually open next are prepared while you
  read; logo pictures made once and kept (on disk and by the browser); long lists draw only the rows on screen;
  a quicker-to-read copy of the career (made by Python itself, nothing new to install) for a near-instant start;
  pages sent squeezed; and a speed guard in the tests: any page over a second on a big test career fails, so the
  site can't quietly get slow again.
  **Accuracy kept exactly the same (your question, 14 November; ticked before the speed work counts as done):**
  (1) every page's numbers recorded on your new scorecards before the work (every team, competition, season, tab and
  option) and again after: they must match to the last decimal, apart from the agreed bug fixes, each listed for you;
  (2) everything kept on disk is stamped with the exact scorecards and the site's version, and redone before use when
  either changes (a new match, a Data check choice, an update), so old numbers are never shown as current; (3) "redo
  only what changed" compared with a full redo from scratch after matches are added one by one: identical, as an
  automatic test; (4) the instant last-page view is marked "updating…" until the fresh answer replaces it completely;
  (5) the parity tests, the counted-another-way checks and the full test suite all run on the faster site; the speed
  guard only adds a time limit.
  **More accuracy checks (your picks, 14 November; built in the fix round's checks, before the speed work, so they
  guard it):** (1) the same number on every page: a player's or team's figure is identical wherever it shows, and
  totals are built from their parts (career = seasons = innings; a points table = its results; a team's record = its
  matches), for everyone in your career; (2) every scorecard checks itself: batting plus extras = total, overs =
  balls, the fall of wickets climbs to the total, and the printed result and margin match the scores, on every
  scorecard and on each new match the day it arrives, anything odd on the Problems list; (3) about ten of your real
  matches of every kind worked out by hand, every figure locked into permanent tests; (4) a library of odd cases from
  your own scorecards (tie, super over, rain, abandoned, follow-on, declaration, retired hurt, a shared name, a renamed
  team), each with its correct answers saved as a test.
  **And (your picks, 14 November):** (5) an impossible-value guard (more than 11 batters or 10 wickets in an innings,
  a bowler over his format's overs, an innings longer than the format allows, a match dated before the career began
  or in the future), anything found on the Problems list; (6) a match saved twice under different file names (same
  teams, date and scores) counted once, the copy listed on the Data check page; (7) a small "checked ✓" mark on each
  match page when its scorecard passed every self-check, or a warning saying what didn't (a small new feature, your
  yes). Not picked: comparing with the game's own statistics screens; looking for a full-names file in the game.
  **Reliability, also picked by you (14 November):** a second, separate counter for every main figure, compared after
  every change; "how it's worked out" on every number; the same "few games" note everywhere; every scorecard read back
  and compared line by line with the original, with an alarm for anything unfamiliar and every rare dismissal tested;
  shortened names matched to exactly one player or flagged; a browser test that every number on screen equals the
  site's own figure; one name, unit and meaning per stat everywhere ("–" doesn't apply, 0 is zero).
  **New matches the moment they land (your decision, 14 November: "as soon as the match hits the folder I want it
  inside the site, not wait for batches"):** the folder is watched live (not every 20 seconds), so a new scorecard is
  picked up within a second or two; the match itself appears at once (about 1 s: its scorecard and summary, the
  result in your season and on My team, the inbox message, the alert); the deeper numbers it affects (totals, ratings,
  records, charts) follow within seconds in the background. When many arrive together each still appears as soon as
  it's read, and the deeper update never waits for a batch to end: it takes in every match that has landed by the time
  it runs, so no work is done 30 times over. Pages stay usable ("updating…", then the new numbers by themselves).
  Tested in the speed work with 1, 10 and 30 of your matches dropped in: each visible within seconds, the final
  numbers identical to a full redo from scratch, all timed.
  **And (your picks, 14 November):** finished seasons are locked: once a season is over its numbers are stored as
  final and never redone, new matches redo only the current season, and career totals are the stored past plus this
  season (checked identical to a full redo); the page on your screen gets its new numbers first when matches arrive.
  Not picked: lowering the site's priority while the game runs.
  **Keeping stored numbers right over time (14 November, "do what you feel is best": both added):** a weekly full
  recheck, run only while the site is idle: everything worked out again from scratch and compared with what's stored;
  any drift (a bug in an update, a file changed outside the game) caught, put right automatically and noted on the
  Problems list; and every stored file sealed with a fingerprint, so a damaged one (a crash mid-save, a disk problem)
  is noticed on opening and simply worked out again instead of being shown.
  **When something doesn't fit (your question, 14 November): never guess, never hide, keep everything else
  working.** While building: a failed check blocks the change, the cause is fixed at the root and becomes a test. On
  your PC: a scorecard that doesn't read back exactly keeps what was read for certain, loses its ✓, shows "⚠ something
  in this scorecard couldn't be read for sure" and goes on the Problems list with the exact line; an unfamiliar line
  or dismissal is flagged word for word and the rest counts; a shortened name that could be two players gives the
  credit to neither (team totals stay right) and is flagged; a scorecard that doesn't add up is corrected only when it
  proves the answer itself, otherwise flagged with ⚠ on its figures; a figure from very few games carries the
  "few games" note. Nothing is needed from you; the Problems list keeps the record for the next fix.
  **And these four (your picks, 14 November):** each tile loads on its own (a page appears at once and its tiles
  fill in as each is ready, so quick parts never wait for slow ones); the heavy preparation runs in its own lane,
  separate from your clicks, so the site never feels stuck; tabs you haven't opened and tiles far down are worked out
  only when you go there; and starting the Stats Pack opens the browser at once on a small "starting…" screen that
  becomes My team when ready.
  **And (your picks, 14 November):** the browser keeps the site's own files between starts (refreshed only after an
  update), so the screen appears at once; each page is sent exactly the numbers it shows; and the site learns which
  pages you open most and refreshes those first after each new match. Not picked: starting with Windows by the clock.
  **Faster sums while keeping pandas (14 November, your go-ahead after the risks were explained):** (1) each
  competition's tables cut out once and shared, handed to pages read-only, rebuilt when a match arrives, with quick
  lookups that never line figures up by label by mistake; (2) player, team and competition names stored as short
  codes, with tests for no ghost rows, A-to-Z order kept and new players added safely, on pandas 2.3 and 3.1;
  (3) whole-table sums only where timing finds a slow spot (ties, never-out batters, empty groups and rounding
  checked); not pyarrow (it changes how pandas treats text, and would need a new package). Each change only counts
  as done when every page's numbers on your scorecards are identical before and after, the hand-worked matches and
  odd cases still give their saved answers, and every test passes, on Windows too; every step can be undone.

**Bug found by you (14 November, trying the preview): scouting advice "Replace T Head with A Sharma".** The scorecards
print only initials and surname, so "A Sharma" is several men in your save (an Indian international, a Victoria
player, others). Scouting rightly took the Victoria man as Australian (Australian domestic sides take no overseas
players), but then counted every "A Sharma" game in the Big Bash as his, though those runs may be the Indian's
(franchise sides take overseas players). The advice named a possibly wrong man with two men's numbers mixed. To be
fixed **in the fix round**, first thing after your "go" (your choice), with a test that a shared name's franchise
games are never counted for the wrong country. How exactly (asked, not answered yet): 1) count only the games that are
surely that country's man and suggest him only if that's enough, marked "shared name" (my suggestion), or 2) never
suggest a shared name. **Your answer (14 November): make it 100% safe, all of it together, and check whether the player
plays for any other international team.** The rule for suggesting a player to a national side: (1) a name that has
played for any other national side is never suggested (A Sharma has played for India and the UAE, so never for
Australia); (2) a player who has only played in franchise leagues is never suggested for a national side (they take
overseas players, so that can't prove the country; the old "going by the league" guess goes); (3) for a name shared
by two uncapped players, only games that prove the country count (domestic sides that take no overseas players),
franchise games of a shared name count for nobody, and a suggestion is marked "shared name". A player must pass all
three. The cost, told to you: a player who switched countries is never suggested. Franchise and domestic sides you
manage aren't affected (overseas players are allowed there). Tests: the A Sharma case and each rule.
  **Checked on your saves (14 November, read only, nothing changed):** every player offered to every national side,
  and every "replace X with Y" suggestion. 2029 save: 40 suggestions, 3 unsafe (Australia T20Is: T Head and
  D H'nboezem -> A Sharma, a name that played for India and the UAE; India ODIs: W Sundar -> A Shukla, a name that
  played for Hong Kong). 2032 save: 51 suggestions, 5 unsafe, one of them the main advice (South Africa T20Is: O Bacher
  -> C De Freitas, a name that played for Ireland; the others: Bangladesh -> A Sheikh (Nepal), India Tests -> S Ahmed
  (Oman) and S Sharma (Canada), South Africa Tests -> A Zadran (Afghanistan)). All 8 are stopped by rule 1, the
  other-national-side check. Among everyone offered (not only the suggestions): 2029, 68 caught by rule 1, 35 by
  rule 2, 63 by rule 3 of 2,607; 2032, 129, 64 and 117 of 3,701 (a player can be caught by more than one).

**Keeping the site up to date, flawless, fast and smooth (your picks, 14 November; nothing needs input from you:
"I don't do any input, only you do it"):** (1) every change I push is tested automatically by GitHub on a Windows
machine with Python 3.14.7 and pandas 3.1 (your set-up), so a breaking change never reaches you (fix round, with the
checks); (2) from stage 5 the program updates itself: it offers "Update" and does it all, backing up your careers
first; (3) whenever new matches arrive, every scorecard check and the speed guard run by themselves and anything odd
goes on the Problems list (with the speed work); (4) smooth to use: pages never jump while tiles fill in (space kept
for each), the site reopens where you left off (same page and picks), page changes without a flash of empty screen;
and a safety copy of your careers is made automatically before every update and every Data check change (with the
speed work, and stage 4 for Data check).

**After the fix round, a clean package for your PC (your request, 14 November):** one zip, built and tested here
first, that opens the preview on your new scorecards with a single double-click (its own career folder, nothing old
mixed in, no career to pick); with it, the short list of what to try on your PC.

**Batting on the left, bowling on the right (your request, 14 November, on the match scorecard):** the scorecard
shows each innings' batting card on the left (still the wider side) and the bowling card on the right; the same order
everywhere batting and bowling sit side by side on the site. Done in the fix round, checked at every screen width.

**Player of the match highlighted only where he earned it (found by you, 14 November):** on the scorecard the
award shaded M Beardman's 0 off 1 in Australia's batting card, though he won it with 9 wickets (5/40 and 4/66). His
bowling rows are shaded when he took wickets, his batting row when he made runs (both for an all-rounder), and
anywhere else he gets just a small 🏆 by his name (your choice: 🏆 for the Player of the Match, so it isn't confused
with the ★ below). **And a ★ by the best of every innings (your choice):** each innings' top run-scorer and its best
bowler get a ★ by their name on every scorecard. Decided by me: ties go to more runs then fewer balls (equal on both,
both get one); the best bowler has the most wickets, then fewest runs, then fewest balls; in an innings where nobody
took a wicket, the cheapest bowler who bowled at least a fifth of its overs. Done in the fix round.

**No blue highlight on double-click (your request, 14 November):** double- or triple-clicking anywhere on the site
(names, numbers, tiles, buttons, tabs, menus) never selects text; dragging across text still selects it, so a name or
number can still be copied. Done in the fix round, checked in the browser test.

**Combining formats (your decision, 14 November):** "formats are never mixed" becomes "apart by default": wherever
format buttons appear, tick boxes let you combine any formats ("tick any formats", "in all buttons where these formats
are mentioned"); pages open on one format, and comparisons with the average use each format's own average, combined
fairly. Pages where combining has no meaning stay one at a time: points tables, the title race, brackets, the WTC,
team ratings (Elo), the score to aim for and the season calendar's competition views. Stage 3's pages are built with
it (your earlier answers 11 and 17, dropping "Combine sections" and the Batter v bowler switch, are replaced by these
tick boxes). Done in the fix round for stages 1-2.

**Competition order, your rule (14 November, "always"):** everywhere competitions are listed (tables such as the
Player page's "every competition", pickers, buttons, chips, search), **Tests, ODIs, T20Is always come first**, in that
order; then the **franchise leagues** (IPL, Big Bash, The Hundred...), then the **domestic** competitions (Sheffield
Shield, Marsh Cup, County Championship...); within each group, the most matches first. One shared order in the
engine, so every page follows it; done in the fix round, with a test that checks it on every page that lists
competitions.

**Player page tabs, found by you (14 November, trying the preview):** clicking Batting, Bowling or Fielding showed
the same page, because about ten shared tiles (every competition, every format, match-winners, big games, country by
country, bounce-back, marks, career journey) came first on every tab and the tab's own content sat far below. **Your
answer:** "if I select bowling I want to only see his bowling stats, around the world bowling, everything bowling,
and batting the same way". So: the name card stays on top of every tab; then each tab shows only its own kind of
stats, everything of that kind: **Batting**: the batting totals, last 10 innings, batting in every competition and
every format, batting country by country ("around the world"), in big games, bouncing back after a low score, and
everything the tab already had; **Bowling**: the same, all bowling (bowling totals, every competition and format,
country by country, big games, bouncing back after a wicketless game...); **Fielding**: catches, stumpings and the
fielding parts; **Story**: as now; and an **Overview** tab for what is neither (match-winners, marks out of 10,
career journey, badges, the totals of both). The page **opens on the player's main job** (a batter on Batting, a
bowler on Bowling, as you asked on 30 October; an all-rounder on Overview). Nothing is lost: every tile is on one of
the tabs. Done in the fix round.

**Team logos a little bigger in matches and tables (your request, 14 November, trying the preview):** about a
third bigger: in tables 28 to 36 pixels, in match lists 30 to 40, in the knockout bracket 20 to 26, and on the match
page's innings headers and summary 34-40 to 44-52; rows grow only as much as the logo needs, checked at every screen
width so nothing gets cut off. In stage 6, when everything gets smaller, logos keep this size next to the text. Done
in the fix round.

**Two playthroughs counted together, found by you (14 November, trying the preview; wrong numbers):** My team's
Season tile showed 16-22 in 38 matches for April 2028 to March 2029, while the format tiles beside it showed 2032 and
the "latest result" was 27 March 2029 though the strip above showed December 2032. Cause: you played the 2029 save,
then loaded an older save and played on to 2032 in the same game, so one Scorecards folder holds both playthroughs.
A replayed match with the same file name replaces the old file, but where the replay brought different fixtures the
old playthrough's files stay, and the site counted both (38 games in that season; your 2029 save alone has 32, the
2032 save 32). The engine already sets aside leftovers from an earlier playthrough, but only for knockout games.
**The fix (in the fix round, in the engine, so both sites get it):** spot leftovers of every kind of match from the
files' saved times: when the game went back in time and played on, every file from before the rewind that the new
playthrough didn't replace is left out of all figures and listed on the Data check page, where it can be counted
back. Tested on your saves and on a made-up folder mixing two playthroughs; then My team's tiles checked to add up
(the Season tile, the format tiles, the latest result and the strip all from the same playthrough). **And the format tiles on the same season (your answer, 14 November):** My team's T20I, ODI and
Test tiles count the same April-to-March season as the Season tile (not each competition's own season label), so
their wins and losses always add up to it; checked by a test.
**Your new set of scorecards (sent 14 November, read only):** 2,720 scorecards, 28 March 2026 to 8 July 2031, every
one read (none rejected): 1,097 international (465 ODIs, 359 T20Is, 273 Tests), 261 franchise (IPL 148 in 2026-27,
Big Bash 44, SA20 34, The Hundred 34, Lanka Premier League 1) and 1,361 domestic (each domestic competition for one or
two seasons only: India's three 2026-28, South Africa's 2028-29, Australia's 2029-30, England's 2030). Five
scorecards don't add up in the game's own files (listed on the Problems list as usual). **Two things found that
shape the fix above:** (1) the file times in the zip are when the files were copied (all this morning, in no match
order), not when the game saved them, so a zip can't show a rewind by its times; (2) Afghanistan played a Test v
South Africa (9 Sep 2027) and Asia Cup ODIs on 9 and 11 September with 9 of the same 11 players, and two ODIs on
18 September with all 11 the same: impossible in one playthrough, so either one is a leftover or the game
double-booked them. **Your answer (14 November): "use them as double"**: the game double-booked them, so both
matches count. So the same players in two matches at once is never treated as a leftover: only proof from the
game's file times (a rewind) sets a game aside.
**The five scorecards that don't add up (your request "try to fix", 14 November):** found why, in the game's own
files. (1) **Four are one game mistake:** a batter who retired hurt in the 1st innings is printed "retired hurt"
again in the 2nd (S Singh, Jharkhand v Maharashtra 1 Nov 2027; K Rashid Reddy, Andhra v Saurashtra 16 Nov 2027;
T Ward, Queensland v Tasmania 15 Oct 2029; A Vaughan, Kent v Somerset 10 Apr 2030), while the total, the fall of
wickets and the bowlers' figures all count him out, with no run-out to explain it. Of the 79 retired-hurt innings in
your scorecards, the other 75 are genuine. In each of the four exactly one bowler has one more wicket in his figures
than the batting list credits (V Manoj, P Karia, T da Silva, M Cohen), so who got him out is certain; how (caught,
bowled...) isn't printed. **Fix (in the engine, so both sites get it):** when a batter is printed retired hurt but
the total, the fall of wickets and the bowlers' wickets all count one wicket more than the batting list's
dismissals, and exactly one bowler has one wicket more than he's credited with, the batter counts as out to that
bowler ("out, how not printed"); the scorecard is then corrected, not a problem, and the correction is listed on the
Data check page. (2) **One can't be put right:** Cape Town v Joburg Super Kings (SA20, 27 Dec 2028): Joburg's bowlers
add up to 112 of 114; the gap is exactly the 2 no-ball runs, which the game left off the bowlers' figures, and the
scorecard doesn't say who bowled them. The total and the batting are right. **The fix (14 November):** those 2 runs
are recorded as "no-balls not charged to any bowler" in that innings, so the scorecard adds up (112 + 2 = 114) and it
becomes a corrected scorecard listed on the Data check page, off the Problems list; no bowler is given runs he may
not have conceded, so every bowler's figures stay exactly as printed. The same rule for any innings where the
bowlers' runs fall short of the total by exactly its no-balls or wides. Done in the fix round, with tests on these
five scorecards.

**Competition logo on every franchise and domestic match (your request, 14 November):** the scorecard and the
summary of every franchise and domestic game (IPL, Big Bash, Sheffield Shield, County Championship...) show that
competition's logo, from your game's own pictures in the chosen look, as the team logos are; checked on every
franchise and domestic competition in your saves, with a list of any competition the game has no logo picture for
(none is ever borrowed from another). Done in the fix round.

**No fielding anywhere on the site (your decision, 14 November):** catches, stumpings and run-outs are removed from
everything shown (the Player page's Fielding tab, the catches and stumpings columns in every table, "most catches"
records and leaders, Stat by stat's Fielding option, Hall of fame's catcher-and-bowler pairs, danger men's fielding,
fielding badges and every other place) **and from every calculation** (your answer): marks out of 10, match impact and
MVP points count batting and bowling only, and the IPL MVP points too, so they differ from the IPL's own formula.
**Kept quietly (your answer):** who keeps wicket is still worked out from stumpings and catches, never shown, so the
best XI has a keeper and scouting finds keepers. **Removed (your answer):** the Data check page's list of catches
printed with only a surname. The Player page's tabs become Overview, Batting, Bowling and Story. Stage 3's pages are
built without fielding. The old site is left as it is. Done in the fix round, with a check of every page that no
catch or stumping number shows anywhere. **Kept (your answer):** the scorecard exactly as the game printed it ("c Smith b Jones") and
the how-batters-get-out charts (caught, bowled, lbw): that's how the batter was out, not fielding stats; no catch
counts for any fielder anywhere. The fielding lines of the nothing-lost checklist are marked "removed by your choice,
14 November".

**Colours, found by you (14 November, trying the preview):** on Australia's light look the boxes inside tiles
(scorecard rows, Player of the match, cards) were a muddy olive-yellow, because their shade mixes a little of the
team's main colour (green) into the page colour (yellow). **Your answers:** inner boxes take **the page's own
colour** (the bright background you like), with a thin edge so they still stand apart from the tile; **on every
team's light look** (one rule for all 31 nations, checked on each). Done in the fix round, after the shared-name fix.

---

## 11. Risks, and what we do about each

| Risk | What we do |
|---|---|
| Losing one of the many small fixes | The engine is kept as it is, logic in today's pages moves into the engine first, numbers are checked by parity tests, and every page has its checklist (sections 5 and 7) |
| A logo going wrong in the move | The logo code is reused unchanged, the logo tests and stress tests are run again, and you approve logo screenshots in stages 0 and 1 (section 6) |
| It takes longer than planned | Each stage delivers finished pages, and the old site keeps working |
| Windows quirks (folder window, paths, antivirus, a port already in use) | Keep today's Windows folder window, run only on your own computer, try another port if one is busy, and do the new-user test |
| Fonts or charts missing without internet | Everything is inside the zip |
| A big career being slow | The server keeps each career ready in memory and only re-reads it when files change |
| England's navy logo hard to see on dark styles | Solved: look B, as you picked |

---

## 12. What I need from you

1. ~~Your pick of page style and chart style.~~ Done: idea 4.
2. A yes (or changes) at the end of each stage, from the screenshots.
3. Optional: your latest scorecards zip near the end, for the final real-data test.

---

## 13. Stage 0: what was built

**In the engine** (shared by both sites, with tests):
- `ccstats/colours.py`: the 31 national palettes and the night look (moved from `ui/theme.py`).
- `ccstats/matchstory.py`: the player-of-the-match headline and the series story. Every headline in the tests was read
  against its scorecard. A chase says exactly what was left ("13 balls", "more than 12 overs"), never rounded.
- `ccstats/search.py`: everything the search box lists (the current site's search uses it too, unchanged).
- `ccstats/logos.py`: where logos are looked for, and how one is drawn on a light or dark page (moved from `ui/logos.py`).

**The stats server** (`server/`, `python -m server`):
- careers kept in memory until their file changes, the one on screen, your teams;
- your colours (`server/theme.py`): India's are the approved mock-up's exactly; any other dark page gets the same steps
  from its own colour;
- logos as pictures in the look for the page;
- the style guide's numbers;
- search;
- the folder checked every 20 seconds, with new matches, records and unreadable files sent to every open page.

**The website** (`web/`, built into `web/dist`, about 1.4 MB with its fonts and chart library):
- **The shell:** the rail with the nine sections, the page head (title, where you are, choices, the date in your career,
  search), Ctrl K search, live news of new matches, your colours.
- **The chart kit**, every piece of the approved mock-up, in the designs picked on 26 October (section 14):
  - leaderboard bars, innings bars, percentile bars, rings with their list beside them, the season ring, the form
    line (the share of the last five won, with the results as lamps under it), the season calendar (twelve month
    tiles, April to March);
  - where the team ranks, the series score (the tug of war, and the ladder for the analysis), partnerships, ratings
    through the season, every team's rank;
  - the six new charts: our score v theirs, batting first or chasing, against stronger and weaker sides, home, away
    and neutral, runs of results, match-winners (the "every match by margin" chart is gone);
  - lamps, the last five innings, the TV table, the latest-results strip, top-five lists;
  - the player of the match's card and story, the TV match summary, the scorecard, the squad table, match-by-match rows.
  The style guide shows each one, and next to the six new charts the pages and stages each goes to.
- **The style guide** (Settings, or `/style-guide`): every piece drawn from your career.
- **The other sections:** what each will hold and in which stage, so every link works.
- **The fit rule:** checked on every page at 1280, 1366, 1440, 1600 and 1920 wide, in dark and light colours: 0 problems.

**Choices made while building it (all kept, 26 October):**
- **The rail's fifth section is "Seasons":** "Competitions" is too long for the rail at the approved size. The page
  itself is "Competitions and seasons".
- **Light pages:** 30 of the 31 national sides have a light page. On a light page the gold numbers become a deep gold,
  and the lamps and bars a shade darker, so they read on a light tile. Bright gold on white would be hard to read.
- **Chart labels shrink to their room:** a chart in a narrow tile, or with many bars, makes its labels smaller rather
  than letting them touch. A donut's ring gets smaller to keep its labels inside.
- **Dates across seasons:** when a chart runs over more than one year, its dates carry the year ("11 Jun ’27").
- **T20 scorecards:** the bowling table shows dot balls ("0s") where the game prints them instead of maidens.

---

## 14. Added since stage 0 (your requests)

**Your teams.** Every national side works next to a franchise or domestic side you also play as (for example India
and Mumbai Indians). Every page can switch between your teams; the colours always come from the national side.
**Every feature works for every team in every competition:** national sides, franchises and domestic sides alike
(27 October). Each stage is checked with every team that has matches in the test careers, not just your own.

**A player's share of the team** (stage 1, Player profile; again in stage 2 on the team page as "who carries the
team"). For each format and each year: how many of the team's runs the player made and how many of its wickets they
took, with the share ("A Sharma: 419 of India's 1,980 T20I runs in 2026, 21%").

**Teams ranked by runs and wickets** (stage 3, Leaders). Every team, most to least: runs scored and wickets taken,
counted from the start of the career up to any date you pick on the calendar, for each format. Seasons (stage 2) gets
a small "where your team ranks" tile from it.

**Wickets and scores.** Only what the scorecards record exactly: the score at each wicket, the partnerships and who
batted, the total overs. The game doesn't save the over in which a wicket fell, or the runs in each over, so there is
no over-by-over chart.
1. **Wicket by wicket** (stage 1, Match): every innings as a climbing bar per wicket, with the score at the fall, the
   partnership and who was in ("2-171: Gill & Iyer added 156").
2. **Your usual score at each wicket** (stage 2, Teams): across a format or a season, the team's typical score at the
   fall of each wicket ("in ODIs India are usually 48/1, 97/2, 152/3…"), against the opponents', with the best and
   the worst.
3. **Collapses and big stands:** innings where several wickets fell for few runs, with your team's worst collapses
   (stage 2, Teams), and the best stand for each wicket (stage 3, Records).

**The score to aim for, against each team, home and away.** How many to make batting first to win, against that
team, at home, away or on a neutral ground (going by the host country, as the scorecards don't name the ground), for
each format.
1. **Opponent preview** (stage 2): for your next match, the total that makes it 50/50 and the total that gives you a
   70% chance ("v England, away, T20I: 175 for an even game, 194 for 70%"). Then, for when you bowl first, the score
   they usually set against you there. Your real matches against them there, each total and result, sit underneath.
   The My team "next up" tile shows the same line.
2. **Insights** (stage 3): the full table, every team at home, away and neutral in each format. The current "is it
   enough against a good side?" (the stronger and weaker half) stays as a second view, so nothing is lost.
3. **How it's worked out:** your own games against one team are too few on their own (India have played England 5
   times in T20Is, all in England), so it learns from every team's games in the format:
   - the chance of winning against the total made batting first, from every finished game without rain, with how
     fast it rises shared by all formats of the same length (T20Is with the IPL, the Blast and the Hundred);
   - what playing at home is worth, in runs, from every team's home and away games; it starts near nothing and grows
     only as the games show it (in your career so far: about 1 run in T20Is, 5 in ODIs);
   - how well that team bats, and how well you bowl, in runs above or below the usual total, pulled towards usual
     until there are enough games (5 games count half).
4. **How sure it is:** every target says how many games it rests on, with a "few games, treat with care" note when
   they are few. The page also shows how often it would have called your past games right (each game predicted
   from all the others). Checked on 25 October on your career and the 477-match test career: it matched or beat
   "the total alone" in all four checks (T20Is and ODIs in each). A version that let home and away and the teams count
   for as much as the few games suggested did worse than it in all four, so it isn't used.
5. **Tests:** draws mean no single target makes sense, so Tests show the first-innings totals that won, drew and lost
   against that team, home and away, instead.

**Every team from the start (fixed on the current site, 25 October).** In a new save a team that hadn't played yet
was in no list. Now the game's own list of teams (all 235, with each team's country) says which competitions each
plays in. That covers the international formats (only the 12 Test sides in Tests), every franchise league (IPL, BBL,
SA20, CPL, PSL, BPL, LPL, the Hundred) and the domestic competitions every side of a country plays: the County
Championship, Blast and One-Day Cup; the Ranji, Vijay Hazare and Mushtaq Ali; the Shield and Marsh Cup; and the
Plunket, Ford Trophy and Super Smash. These pages offer those teams from the start, marked "no games yet":
- My team (any franchise or county can be picked before its first match, as a country could);
- Team vs team, Teams, Opponent preview and the home page's next opponent;
- Fixtures (a franchise's whole league, a county's fellow counties);
- search.

A page then says plainly that the team hasn't played there yet, and where it has. A County Championship division, a
tour side, Afghanistan's sides and competitions only some sides play show their teams once they've played, because
who is in them isn't certain. A team renamed in the game is listed by its new name, and its scorecards from before
the rename aren't counted as a second team. The new site uses the same list.

**The features above, checked (25 October).** For each one: is there a version on the current site already, does
its logic hold on your career and the 477-match test career, and what the new site does better.

| Feature | Already on the current site? | Logic check | New site |
|---|---|---|---|
| Your teams (national + franchise) | Yes, but only countries could be picked before their first match | Fixed: every team can (above) | Same list |
| A player's share of the team | Partly: Stories, "who carries their team" (runs only, over all seasons, the innings they batted) | Correct for what it says | Runs and wickets, each format and year, of the whole team total |
| Teams ranked by runs and wickets to a date | No (team tables rank by results) | – | New |
| Wicket by wicket | Yes: Match page, with a par line | Correct; the par for a late wicket comes only from innings where it fell, which the new page's note will say | Climbing bars with the stand and who was in |
| Usual score at each wicket | Yes: the Match page's par line | As above | Your team against the opponents, best and worst |
| Collapses | Yes: Teams (4 or more wickets for 30 or fewer) | Correct (checked by hand); one per innings, the longest | Also big stands |
| Best stand for each wicket | Records only as alerts, Teams as "best" | **Wrong on the Teams page**: stands still unbroken at the end weren't counted, so the best was wrong in 30 rows of your career and 91 of the test career (England's best 5th-wicket ODI stand showed 46; it was 91*). Fixed: unbroken stands count, the average is over the stands that were broken (as cricket counts them), and Opponent preview's weak spot counts the same way | Records by wicket |
| Score to aim for | Partly: Insights, "is it enough against a good side?" (stronger and weaker half) | **Weak**: the halves went by raw win %, so one win in one game made a side "strong" (Ireland were a stronger Test side after one Test). Fixed: each side counts as if it had already won 2 and lost 2 | Every team, home and away (above) |
| Our score v theirs, bat first or chase, stronger and weaker sides, home and away, streaks, match-winners | Tables of each on Teams, Insights and Opponent preview | Correct (bat first or chase, home and away, streaks, match-winners checked on both careers) | The six new charts, on the pages you pick |

**New features (suggested 25 October, each tried on your two careers first; decided 26 October).** All exact from
what the scorecards record (no overs for wickets, no grounds, no toss).
1. **Plays like** (stage 3, Compare players): the three players most like the one you pick: average (3 dismissals at
   least), strike rate, share of runs in fours and sixes and where they bat, in the same length of game, each with
   how alike they are, to start a comparison from. Checked: a player's three nearest bat within a place of him on
   average (0.3 to 0.8 places, against 3.3 for any three players). Your career: S Gill (ODIs) plays like P Nissanka
   98%, Y Jaiswal 92%, T Head 90%.
2. **Your season, wrapped** (stage 2, Seasons · season review): the season in nine slides you can save as a picture:
   record, top run-scorer and wicket-taker, highest score, best bowling, biggest stand, longest winning run, biggest
   win, player of the season. Your 2026: 22 matches, won 12, lost 10; S Gill 830 runs; A Singh 34 wickets; S Gill
   163; K Yadav 5/28; Gill and Jaiswal's 225 for the first wicket; won by 201 runs v Afghanistan.

3. **Team leaders** (stage 3; agreed with you on 13 November, to be built when you say): each team's two biggest
   contributors to its runs and to its wickets, just to see, not to compare.
   - A section of its own, called **Team leaders**, under Teams in the menu.
   - **Format buttons:** Tests, ODIs, T20Is and each domestic competition apart, never mixed.
   - **Season picker:** All time, then each season on its own (2029, 2030...), named as the game prints them
     (2028/29 for Australian domestic seasons).
   - **Teams:** tick the teams to see (opens with your team ticked), or the **All teams** button for every team in
     that format. One block per team. Switching format keeps the ticked teams that play it; if none do, it opens on
     your team there, or the first team.
   - **In each block, runs:** the **top 2 by share of the team's runs**, counting **runs off the bat only** (extras
     are nobody's, so they aren't in the team total and the batters' shares add up to 100%). **Wickets, apart:** the
     **top 2 by share of the wickets the team's bowlers took.** No threshold: the top two, whoever they are.
   - **Each row:** rank, name, share, their runs (or wickets) and matches for that team in that format and season
     (matches played, batted or not).
   - **No longer playing:** a name is **crossed out** when the player played no game for that team in the last
     finished season and none so far in the current one (in every view, judged against the latest seasons). A
     season that has only just started never crosses anyone out on its own; a player who comes back is shown
     normally again. No other marking, and no note on teams with few games.
   - Smaller rules: equal shares go to more matches, then A to Z; a team with no wickets yet says so; super overs
     don't count; a player who played for two teams counts for each separately.
   - **With it, the share everywhere is on runs off the bat:** the Player page's share of the team and "Who carries
     the team" on Team record change to match, so a player's share is the same on every page (wickets unchanged).
     The old site is left as it is.

**Stage 3: your answers (13 November, asked before building, as your rule asks).**
1. Every team ranked by runs and wickets up to any date: a **tab on Rankings** (next to Team Elo).
2. Insights and Analytics stay **two pages**.
3. Player stories: **all 15 tabs kept, in the same order** (asked again in plainer words; "do what you feel is best").
4. Team runs in that ranking: **off the bat** (extras left out).
5. Beside the totals: **matches, and runs and wickets per match**.
6. Picking the date: **a calendar opening on the latest match, plus "End of 2029 season"-style buttons** (asked again
   in plainer words; "do what you feel is best").
7. The score to aim for in Insights: **your team (or any team picked) against every opponent**, home, away and
   neutral, even game and 70%; Tests the totals that won, drew and lost.
8. Records: **the best stand for each wicket**, with "show top 5" to open each.
9. Records: **the best games ever** (the new excitement rating), per competition, with the Top 5/10/20 picker.
10. Records: **one team's streaks chart** (opening on yours) and every team's longest runs as a table.
11. Stat by stat: **"Combine sections" goes**. Every competition stays apart: the IPL apart, the Blast apart, each
    domestic competition apart (as Tests, ODIs and T20Is are).
12. Compare players: clicking a "plays like" player **adds them to the comparison** (up to 4).
13. Team leaders with "All teams": **your team first, then A to Z**.
14. Charts: **stronger and weaker sides on Rankings and Insights; batting first v chasing on Insights; the
    match-winners chart on Analytics**.
15. "Plays like" matches players **inside the same competition only** (a T20I batter with T20I batters, an IPL batter
    with IPL batters), not across the same length of game as first planned on 26 October (14 November).
16. "Plays like" **works for bowlers too**, when Compare is on Bowling: average, economy, strike rate and when in
    the innings they bowl (new ball or later, from the bowling order) (14 November).
17. Player stories, Batter v bowler: the **"Every competition" switch goes**; a batter's meetings with a bowler are
    counted one competition at a time, like the rest of the site (14 November: "no, separate").
**More answers (19 November):**
18. Stat by stat and Records **get the format tick boxes** like every other page (combine any formats, e.g. Tests +
    ODIs; each format against its own average); they open on one format. (This replaces "Combine sections goes" in 11
    for combining formats; every competition is still its own choice.)
19. Hall of fame: **real inductions** (a player inducted when he reaches a milestone in a competition, with the date,
    the match it happened in and his best moments on a plaque), **best batting duos** (the pairs with the most runs
    together, in place of Deadly duos) and **a firsts timeline** (your career's first hundred, first five-for, first
    title...), with the Player of the Match and All-round matches tabs kept.
20. Fielding pieces on these pages (Deadly duos, most catches, any fielding tab): **taken out**, nothing in their place.
21. Rankings: **the same marks out of 10 as the Player page** (one meaning per rating, how it's worked out on hover);
    **three lists** like the official world rankings (batters, bowlers, all-rounders); each player's **peak** (best
    ever and when) and **time at No. 1**; **movement** since the last match; the rankings history chart kept; teams
    ranked up to any date (1).
22. Compare players: **the format tick boxes too** (up to 4 players; "plays like" stays inside one competition).
23. Hall of fame inductions, per competition, growing with the length of game: T20 1,500 runs, 75 wickets or 10 Player
    of the Match awards; one-day 2,500 runs or 100 wickets; Tests and first-class 4,000 runs or 150 wickets; and
    all-rounders with 1,000 runs and 50 wickets in any format.
24. Rankings, all-rounders: **batting mark × bowling mark** (as the official rankings), so only players good at both
    rise.
25. Rankings, who appears (all three, for a fair view, not one or two good series): at least 10 innings in the last two
    seasons in T20, 8 in one-day and in Tests and first-class (bowlers: the same in bowling innings); **from at least 3
    different series or tournaments** (in a domestic league, which is one long season, from both seasons); and a small
    **"not ranked yet"** list under the table: players close to the minimum, with what they still need.
26. Firsts timeline: **your team's and your players' firsts first**, with a switch for any team.
27. Every list, dropdown and tick-box row with formats: **Tests, ODIs, T20Is first, then the rest** (the standing rule;
    checked on every page 19 November: all 10 such lists in order).
**More answers (24 November, before building):**
28. Rankings: a player's score is his marks out of 10 for each series in the last two seasons, **recent series
    counting more and older ones fading** (a series a year old counts half), as the official rankings do.
29. The old "International rating" tab is **replaced by the format tick boxes on Rankings**: tick Tests, ODIs and T20Is
    for one combined list, the format a player plays most counting most.
30. Firsts timeline, what counts. **Your team:** first match and first win in each format; first series win; first
    title; first total over 300 (ODI), 200 (T20) or 500 (Test); first win by 100+ runs or 10 wickets; first tie or
    super-over win; and (picked from my extra ideas) first win against each opponent; first series win away, and in
    each country; first clean sweep; first 300+ chase in an ODI and first 300+ fourth-innings chase in a Test; first
    time bowling a side out for under 100; first final reached; first time top of the team ratings. **Your players:**
    first fifty, hundred and double hundred; first five-for; first 10 wickets in a match; first Player of the Match;
    and (picked) first hundred in each format; first hundred on debut; first 150; first 100 and first 200
    partnership; first 1,000 runs or 50 wickets in a format; first Player of the Series; first time No. 1 in the
    rankings; first Hall of fame entry. Not picked: first innings win in a Test; a hundred and a five-for in the same
    match.
31. Hall of fame: **a "next in" list** under each list: the closest players and what each still needs.
32. Batter v bowler **follows the format tick boxes** (ticking Tests and ODIs adds their meetings up); the IPL and the
    other leagues stay on their own ("do what you prefer").
33. Screenshots **once, when the whole stage is finished and fixed**.
34. Building order: Leaders (Stat by stat, Records, Hall of fame, Rankings), then Insights and Analytics, then Player
    stories and Compare players, then Team leaders.
Decided by me, told to you: rankings movement is since before the competition's last match; The Hundred uses the T20
thresholds; Hall of fame all-rounders (1,000 runs and 50 wickets) count inside one competition; Teams ranked by runs
and wickets gets the tick boxes; Compare players with four picked says "remove one first" for "plays like"; every new
page joins the search and the background preparation.

Decided by me, told to you (14 November): the pages sit where section 4's site map puts them (Stat by stat, Records,
Hall of fame and Rankings under Leaders and records; Insights and Analytics under Insights; Compare players and Player
stories under Players; Team leaders under Teams); Compare players compares players inside one competition and season,
as the old page does; Stat by stat keeps "each season's own average" and the competitions inside a section (an ODI
World Cup apart from bilateral series), as those stay inside one competition; every chart gets the three lines (What
it is / Who's best / What it's for).
Everything else as in stages 1 and 2 (remembered picks, nothing lost, What it shows / What it's for, save picture,
badges, donuts for shares, parity tests, sums in the engine, layout checks, stress test, screenshots). Stage 3 starts
once the stage 0-2 fix round is approved.

On hold: the scouting shortlist (you have another plan for it; it waits in the README under "Ideas on hold").
Dropped: fantasy points, how hard your players have worked, the career quiz, "on this day", a team "nemesis" list.

**The season calendar's year (decided):** April to March, with every competition in the year its season belongs to.
The IPL starting on 29 March stays whole in that season's calendar (with a small "29 Mar" mark at the start), never
split from the rest of its tournament, so its record matches its points table.

**Chart changes picked:** donuts with their list beside them (no words on the ring); the season calendar as twelve
month tiles, April to March (every match on its day, each month's record, the best month lit up); the series score
as a tug of war on the main pages (above the line you lead, below it they do) and as the scoreboard ladder (the series
score after every match, the decider marked) in the analysis. The "every match by margin" chart is dropped (it only
repeats each result); six new charts take its place (below).

**The six new charts, and where each goes (picked 26 October):**

| Chart | Pages | Stages |
|---|---|---|
| 1. Our score v their score (both totals on one line, green won, red lost; a Test's innings each on its own line) | Matches, My team | 1 |
| 2. Batting first v chasing (record each way, the score you usually set, totals defended, lost with, chased down, failed to chase) | Opponent preview, Team vs team, Insights | 2, 3 |
| 3. Against stronger and weaker sides (by the ratings just before each match) | Teams, Leaders · rankings, Insights | 2, 3 |
| 4. Home, away and neutral (then country by country, by the host country) | My team, Teams, Opponent preview | 1, 2 |
| 5. Streaks (every match in order, the longest runs marked, the run you're on) | My team, Teams, Leaders · records | 1, 2, 3 |
| 6. Match-winners (who won your wins, and what they did each time) | My team, Players, Seasons · season review | 1, 2 |

**The form line (final, 26 October):** the line is the share of the last five matches won,
on its own 0 to 100% scale, and the results sit under it as lamps (the first version stood win and loss bars on the %
scale, so a win looked like "90%"). The first four matches are dashed until there are five to count (no more "high
100%" after one win; best and worst count only full fives); each series is marked over its matches with its score; "now"
says whether it's up, down or level on five matches before; a format with fewer than five matches shows its results
and says when the line starts.

**Match excitement (26 October).** The current site's 0–10 score is too flat: the tightest normal finish is worth
only 3 to 4 points (a 1-wicket win is exactly 3.0), balls left in a chase count for nothing (West Indies' 3-wicket win
off the last ball scored 1.7), and nothing in your career scores above 5.2. A fixed rating was tried on your matches:
the finish worth up to 6 points (balls left count, no cliffs), drama up to 2 (a comeback under 25%, the lead really
changing hands), stakes up to 1 (finals, semi-finals, series deciders) and big performances up to 1; with each match's
rank and clearer reasons. You found it still too low for the closest games (England's 1-wicket Test win after
trailing by 115 got 6.7), so it was reworked (27 October) and checked on your three-season save (1,544 matches):
- **The finish, up to 7:** a tie 7, a tie and a super over 8; a 1-run, 1-wicket or last-ball win 7; otherwise smoothly
  less. A draw with the last pair holding on, or the chasers just short, up to 7.
- **A comeback, up to 2, read from the scorecard:** in the last innings, the runs still needed against what the wickets
  left usually add (from the section's own partnerships); in a Test, a first-innings deficit turned round; or the
  win-chance model's comeback, only where it rests on 8 matches or more.
- **The stakes, up to 1:** a final or series decider 1; a semi-final, qualifier or eliminator 0.7; levelling a series 0.5.
- **Big moments, up to ½:** a hundred, a big haul, both sides scoring big, a big chase.
- England's 1-wicket Test is now 9.6, West Indies' last-ball T20I win 9.3; every 1-run and 1-wicket win is 7 or more;
  New Zealand's 231-run win stays at 0.2. In `ccstats/excitement.py`, with its tests; the pages use it from stage 1.
- **Where (picked):** Matches (the best games list and the score on each match page, stage 1), Seasons · season review
  (the season's best matches, and a "best game" slide in Season wrapped, stage 2), Leaders · records (the best games
  ever, stage 3). Not on My team.
- **The current site** keeps its score as it is; the new rating comes with those pages, stage by stage.

**The series score (confirmed 26 October):** the tug of war on the main pages, the scoreboard ladder in the analysis,
as decided above.

---

## 15. Stage 1: what was built

**The pages** (each for every team and competition: national, franchise and domestic):
- **My team:** your team's season (every format), the latest result, what it changed, what's next, the inbox's newest
  messages, the marks out of 10 after the latest series with "Who to bring in", form in every format, runs of results,
  our score v theirs, home, away and neutral, the series this season, match-winners, where you rank; then one
  competition in detail (so far, report card, stars, top run-scorers and wicket-takers, how you win, squad, squad
  depth, headlines, milestones, rivals, trophy cabinet, records, season by season, your match notes) and the whole
  career (its numbers and the latest headlines anywhere). **Season | Scouting** at the top: Scouting shows every
  competition the team plays, with anyone poor for two series running or three, and the best three to come in.
- **Inbox:** results, struggling players, players knocking on the door, milestones; read ones shaded darker, ✕ to
  remove, saved with the career; the unread count on the menu.
- **Players:** find anyone, your squads, then one player in full: career card, every competition's tables, every
  format side by side, share of the team, matches they won, marks in every series, career journey, attributes out of
  20 and the scout report; batting, bowling, fielding and their story for one competition, including runs at each
  batting position and the innings-by-innings tile (Normal, then each comparison in its own section).
- **Matches:** find a match, the best games (rated out of 10), and each match's summary, rain note, report and
  excitement, notes, win chance, top scores, best bowling, best and worst, scorecard, and wicket by wicket.
- **Everywhere:** tap any player's name, in a list, a sentence or a chart, for a menu (their page, batting, bowling,
  story); search (Ctrl K); live news of new matches.

**The nothing-lost checklist** (`design/INVENTORY.md`): 943 lines of the current site's My team, Players and Matches
ticked with where each is on the new site; 99 marked with the later stage they go to (stage 4: adding careers, uploads,
backups, the first start, Data check; stage 2: the table of every competition, Opponent preview). Gaps closed: the
whole-career part on My team (the old Everything tab), the line under the Players competition picker, and how
international matches are grouped.

**Checks (1 November, the final round):** on both your saves, every figure worked out a second way and compared (the
marks, inbox, struggling players and every pick, squad depth, attributes, every innings-by-innings figure and
comparison, the whole-career numbers, the Scouting tab): 0 problems; every address asked for many teams, players and
matches (222 and 289 requests): 0 problems; every stage 1 page at 1280, 1440 and 1920 wide in dark and light (246
views on each save): 0 layout problems; the full test suite: 1,181 passed. Fixed along the way: the Rank over time
line (it named a season the player sat out, and a bowler's peak by runs), the Rank over time labels and a long
competition name in "When X fires". The only gap between the game's totals and the batters out is retired hurt (the
game counts it as a wicket, cricket's law doesn't, and the players' figures follow the law).

**Choices made while building it (all yours):** the struggling rule (two series running at 4 or less, or three
averaging 4 or less; one bad series doesn't count); domestic players compared with the same format (first-class with
Tests, one-day with ODIs, T20 with T20Is); the Scouting tab on My team; spin ticking scrapped; the section notes left
for stage 6.

---

**Finished 3 November (your answers of 1 November):** Scouting never brings one man in for two players: when two
struggling players share a best pick, he goes in for the one he'd improve on by more, and the other is shown their next
best pick, with a line saying why (it happens in your 2032 save, e.g. Lions in the CSA 4-Day Series). The best format
on the Player page goes by what a player is picked for in each competition (a batter's batting, a bowler's bowling, an
all-rounder's better of the two): Gill's star moves from ODIs (six part-time wickets) to the IPL; about 6 in 100
players' stars move; the line says "46% worse" rather than "-46% better". The Inbox shows only your own players'
milestones (now locked by a test); What changed keeps everyone's. The pair badge stays. Cleared along the way: two
warnings in the site's log and eight places that filled an empty number column with text, which pandas 3.1 (your PC)
warns a later pandas will refuse; each answers exactly as before (463 pages compared on the two saves).
**Checks, 3 November:** every figure worked out a second way on both saves: 0 problems; 222 and 289 site requests: 0
problems; every stage 1 page at three widths, dark and light, on both saves: 0 layout problems; the full test suite on
this machine and on Python 3.14 with pandas 3.1 (your PC's set-up, with any future-pandas warning counted as a
failure): every test passed; the old site's browser test passes too.

---

**The stage 1 stress test (4–6 November), and what it found:** every page of every made-up odd save (empty, one
match, abandoned games, odd names, county only, IPL only, no team, messy) on the server and in the browser; every page
of your new career's three seasons (England and London Spirit, then Paarl Royals; New Zealand and Antigua and Barbuda
Falcons): 530, 892 (twice) and 1,214 matches; on the 2029 and 2032 saves, every player, match and team page, 40 pages
asked for at once, read pressed 50 times at once, every player in every competition and season, the finder, search
and junk input; fast clicking through the pages in the browser, dark and light; stage 0's switching, folder bursts,
live news and every nation's colours and logos. Found and fixed at the root, each with a test:
- **A side with a long name lost every innings** ("Trinidad and Tobago Red Force - 1st InningsR": the game leaves no
  gap before the columns once the name is long): 9 matches in season 3, which also left the career's runs 151 short of
  the batters' runs plus extras. Careers re-read their scorecards on opening, so saved careers correct themselves.
- **Long names cut short** in Find a match ("Lucknow Super Giants won by 7 wickets" at 1280) and in the search box
  (at 1366): they wrap now.
- **My team for a team not in this career** (an old link, or the back button after switching careers) gave "not
  found" and a dead end on the home page: now it shows your own team, with a note saying why.
- A Scouting test that had quietly skipped since 30 October now checks every team (and can't skip).
- Earlier rounds: a broken logo picture listed as a logo; Scouting on an empty career; a long match name running into
  the next column; a one-season rank label on the year; two warnings; "-46% better".
Not a fault: two innings where a batter retired hurt and the game's own total counts him as a wicket ("231/9" with 8
out); the site shows the score as the game prints it.
**Added (your request, 4 November): Settings → Problems.** Every problem the site hits while you use it (a part of a
page that couldn't be worked out, a question the server couldn't answer, a page that broke in the browser, a scorecard
that couldn't be read) is kept once with how often and when, shown at the top of Settings with a red count on Settings
in the menu, and copied as a plain report with "Copy for Claude".
**Final checks, 6 November:** every innings of the 5,653 scorecards in your saves added up (batters and extras,
bowlers, balls, wickets, fall of wickets): all agree, but for 9 innings where the game itself printed no bowlers
(matches abandoned after a few balls, chases won off the first ball); the longest team and player names through every
page they're on at 1280, dark and light (298 pages): 0 problems; the 2032 save's round two (every player in every
competition and season, 5,857 pages, the finder in 28 competitions, search, junk): 0 problems; every test site's
problems list and log: empty; the full test suite on this machine and on Python 3.14 with pandas 3.1: every test
passed (1,232, and the Scouting test above now runs too). **Stage 1 is finished.**
**Noted for the speed work (to-do 1 and 2, and stage 5's speed checks):** the very first player pages after the site
starts, while it's still working out the season's tables, took up to a minute under the stress test's load; later
ones come at once.

---

## 16. Stage 2: progress

Built so far (each with its numbers checked against the engine in tests, every tab and choice tried on both your
saves, and the fit check at three widths in dark and light):
- **Teams · Team record** (`/teams`, a team at `/teams/<name>`): one team in one competition and season, overall, home
  or away, with every part of the current Teams page in seven tabs: Overview (against the average team, top
  run-scorers and wicket-takers, batting depth, stands, opening pairs, collapses, how they play, discipline, every
  team), How they win, Opponents and stages, Season (the league race), Series and Tests, Squad (best XI, who came in and
  went out) and Results.
- **Teams · Team v team** (`/teams/vs`): two teams, against each other or each against anyone, at any ground: each
  side's record, the tale of the tape, every meeting, both sides' batters and bowlers as dots, every player's runs above
  average and runs saved, the top performers.
- **Teams · Opponent preview** (`/teams/preview`): opens on your next match (or your latest game): their record and
  form, the predicted result (home, away or neutral), the game plan, then head to head with who gets whom out, about
  them, side by side, and your best XI against them.

- **Teams · Team planner** (`/teams/planner`) and **Teams · Rivalries** (`/teams/rivalries`), as the current site's.
- **Seasons · Competitions** (`/seasons`): one competition in one season: the league table, the title race, the
  knockouts, every series and the World Test Championship.
- **Seasons · Season** (`/seasons/season`): the season's calendar, the series tracker (with each side's chance of
  winning a live series) and how far each competition has got.
- **Seasons · Season review** (`/seasons/review`) and **Seasons · Honours** (`/seasons/honours`), as the current
  site's.

The new pieces (section 14), each checked against the scorecards counted by hand in tests:
- **Who carries the team** (Team record, Overview): each player's share of the team's runs and wickets, counted as on
  the Player page (checked to agree for every player and season).
- **The usual score at each wicket** (Team record, Overview): the typical score when each wicket fell, against the
  opponents in the same games, with the highest and lowest; wickets that fell in at least 30% of innings.
- **Collapses** were already on Team record's Overview (4 or more wickets for 30 runs or fewer).
- **The score to aim for** (Opponent preview): batting first, the total for an even game and for a 70% chance, at
  home, away and on a neutral ground, against the team you're about to play; what they usually set against you there;
  and your games against them there. Worked out from every finished game in that one competition where a side batted
  first (formats never mixed; rain games, ties and no-results left out), allowing for the two sides' ratings when
  those help, and where it was played. It needs 30 such games; not for multi-day cricket, where the first-innings
  total doesn't decide the match.
- **Your season, wrapped** (Season review): one team's season in ten slides in the team's colours (the record, the
  top run-scorer and wicket-taker, the highest score, the best bowling, the biggest stand, the longest winning run,
  the biggest win, the best game and the player of the season), one at a time or all on one picture, each saved as
  a picture. International years are one format at a time.
- The small "where your team ranks" tile was left to stage 3, where every team ranked by runs and wickets up to any
  date is already planned.

**Stage 2 stress test (12 November):** every Teams and Seasons page, with every choice it offers (every competition,
season, team, ground, opponent, format, tab and month; Season wrapped for every team), through the running site:
your 2029 save (9,090 answers) and 2032 save (13,019), your new career after each season (4,098, 6,064, 6,064 and
7,189), and eight made-up odd saves (no matches at all, one match, only abandoned games, odd names, county only, IPL
only, no team picked, a messy folder; about 22,000 answers); the 2029 and 2032 score to aim for for every pair of
teams (12,662 pairs); the pages in the browser for every odd save, at two widths in dark and light; the stage 2
pages clicked through fast (every tab, switch and picker, Season wrapped flicked through and saved, back and forward)
at two widths; the full tests on this machine and on your PC's set-up (Python 3.14, pandas 3.1, pandas' warnings as
errors): 1,272 passed on each, none skipped; every problems list and server log read. Found and fixed at the root:
- Honours broke on a career with no matches yet (an empty career's tables had no column types, so a yes/no column
  picked columns instead of rows; empty careers now get the full career's types, on both pandas versions).
- Opponent preview, Team planner and Rivalries said "No career is open yet" on a career with no matches; they now say
  "No matches yet".
- Knocking on the door worked a typical score out of nothing when all of a team's games were abandoned.
- In the checks themselves: the run on your PC's set-up wasn't really treating pandas' warnings as errors, and one
  browser test had been skipping itself; both now do their job.
Each fix has a test that fails without it.

**Checked against this plan (13 November, your request): what differs from what was agreed.** Stage 2 is not
finished until each of these is put right:
1. **The nothing-lost checklist (section 5, a hard gate) was never ticked for stage 2's pages:** Teams (103 lines),
   Opponent preview (88), Team vs team (35), Team planner (34), Season review (26), Honours (21), Competitions (19),
   Season (19), Rivalries (16): 361 lines, plus the lines stage 1 left for stage 2 (the table of every competition,
   Opponent preview).
2. **The score to aim for was built another way** than section 14 says: per competition with the two sides' ratings,
   instead of the slope shared by formats of one length, home worth in runs grown from nothing, each side's batting
   and bowling in runs pulled to the usual, how sure it is (games behind it, the "few games" note, how often it would
   have been right), the Tests view (first-innings totals that won, drew and lost), and the same line on My team's
   "next up" tile.
3. **The six new charts (section 14) aren't on the pages picked for them:** batting first v chasing (Opponent preview,
   Team vs team), against stronger and weaker sides (Teams), home, away and neutral (Teams, Opponent preview), streaks
   (Teams), match-winners (Season review; and Players, stage 1), our score v theirs (Matches, stage 1). Each is built
   and on the style guide; My team has its four.
4. **The series score** (tug of war on the main pages, the scoreboard ladder in the analysis) is on no page.
5. **The season calendar** isn't the agreed twelve month tiles: each month's record, the best month lit up and the
   "29 Mar" mark for an IPL that starts in March are missing.
6. **The new match excitement rating** (section 14) isn't used in Season review's best matches or Season wrapped's best
   game; they use the current site's old score.
7. **Parity tests (section 9, step 3):** stage 1 and 2 numbers are tested against the engine, not against the old
   site's own pages, which hold logic of their own in places.
8. **Saving a chart as a picture** (section 5, "Charts and tables") isn't on the new site's charts.

## 17. Stage 3: what was built

Every promise of stage 3 (section 8's row, your answers 1-34) with where it is on the site and how it was checked.
Each page's nothing-lost lines are ticked in design/STAGE3_CHECKLIST.md with where each old line now lives.

**Leaders and records** (menu: Leaders; chips Stat by stat, Records, Hall of fame, Rankings)
- Stat by stat (/leaders): every stat ranked, where everyone sits, the full figures with role; every competition its
  own choice, any ticked together, each against its own average (answers 11, 18); each season's own average and the
  competitions inside a section kept. Checked: tests/test_stage3_leaders.py (the old page's numbers, the leaders
  counted again, combining counted again).
- Records (/leaders/records): every record group with near misses and 🆕, on pace, the record timeline; new: best
  stand for each wicket with top 5 (answer 8), best games ever with Top 5/10/20 (answer 9), one team's streaks and every
  team's longest runs (answer 10); no fielding records (answer 20). Checked: stands and runs counted again from the
  fall of wickets and the results (same test file).
- Hall of fame (/leaders/hall): real inductions with plaques at the agreed milestones (answers 19, 23), next in (31),
  Player of the Match, best batting duos (in place of Deadly duos), all-round matches, the firsts timeline with your
  team and players first and any team (26, 30); fielding pieces out (20). Checked: tests/test_stage3_hall.py
  (inductions counted again match by match in played order, duos from the stands, firsts checked against the matches).
- Rankings (/leaders/rankings): the marks out of 10 as the Player page, recent series counting more (a year old counts
  half, answer 28), batters, bowlers and all-rounders (24), who's ranked and "not ranked yet" (25), peak, time at
  No. 1 and movement (21), the history chart, team ratings with stronger and weaker sides (14), every team by runs and
  wickets up to any date (1, 4-6); International rating replaced by ticking formats (29). Checked:
  tests/test_stage3_rankings.py (marks equal the Player page, every rating counted again from its series).

**Insights** (menu: Insights; chips Insights, Analytics)
- Insights (/insights): all seven tabs of the old page; new: the score to aim for of your team (or any team) against
  every opponent at home, away and neutral, even game and 70%, Tests the first-innings totals that won, drew and lost
  (answer 7), with batting first v chasing and stronger and weaker sides for that team (14); "is it enough against a
  good side?" kept on its tab. Checked: tests/test_stage3_insights.py (board, bands, home advantage, season by season,
  innings by innings and breakouts counted again; every target equal to Opponent preview's and put back into the fit
  for exactly 50% and 70%; the chase calculator's similar games counted again).
- Analytics (/insights/analytics): all nine tabs; new: the match-winners chart with a team dropdown (14). Checked:
  tests/test_stage3_analytics.py (runs above expected, fair averages' sums, luck, match-winners, style corners and the
  toss record counted again).

**Players** (chips Find a player, Player stories, Compare players)
- Player stories (/players/stories): all 15 tabs in the same order (3); Batter v bowler adds up the competitions
  ticked (32), the "Every competition" switch gone (17); no fielding (20). Checked: tests/test_stage3_stories.py.
- Compare players (/players/compare): up to 4 players, the competition dropdown with tick boxes (22), every stat as a
  chart with the average, career curves; plays like inside one competition (15), for bowlers too (16), click to add
  (12), "remove one first" at four. Checked: tests/test_stage3_compare.py (plays like worked out again by hand).

**Teams** (new chip Team leaders)
- Team leaders (/teams/leaders): each team's top two by share of its runs off the bat and of its wickets, one
  competition and season (All time first), yours ticked, All teams with yours first then A to Z (13), crossed out when
  no longer playing. Checked: tests/test_stage3_teamleaders.py.

**Every page:** dropdowns for every choice (your choice of 24 November), the three lines under every chart, competition
order, no fielding, remembered picks, the background preparation (the warm-up asks for each new page), the browser
checks (tests/test_web.py PAGES: every tab of every new page) and the fit check.

**Decided by me, told to you (stage 3):**
- All-rounders on Rankings show √(batting × bowling), the same order as batting × bowling but on the same 0-10 scale.
- Insights, Analytics and Player stories are one competition at a time (a total, a chase, a style map or a pitch
  wearing means nothing across formats); Batter v bowler, Stat by stat, Records, Rankings, Compare and Hall of fame's
  lists take several. Team leaders one at a time, as agreed.
- The stronger and weaker half stays on "Is this total enough?" (with its season picker); the score to aim for tab
  points to it.
- On pace (Records) is the old engine's projection, which can be jumpy after two matches.

**Stage 3 stress test (25 November):** every new page with every choice it offers (every competition, season, tab,
discipline, stat, kind, team, player pair and typed figure) through the running site: your 2,720 cards (all 24
competitions, two sweeps meeting in the middle, about 5,000 answers, 0 problems, 0 server errors) and eight made-up odd
saves (no matches, one match, only abandoned games, odd names, county only, IPL only, no team picked, a messy folder:
8,472 answers, 0 problems after the fix below); the full tests here (1,463 passed, none skipped or failed) and every
browser check (218, every new page and tab at two widths, dark and light), and the Windows run on GitHub.
Found and fixed at the root, each with a test:
- Hall of fame's firsts broke on a one-match career won by runs: a number column with no number in it at all was read
  as empty values, not numbers; number columns are now always numbers, whatever the career.
- Compare's career chart put "Total runs" against its numbers; Team leaders' long names ran past the tile edge at
  1280 wide (wickets now sit under runs).
Slow the first time only (worked out in the background before you open them): Records for the biggest domestic
competitions (20-35 s while the stress test was running alongside), Hall of fame's firsts for Tests (23 s).

**Found and fixed on the way (each with a test):**
- The chase calculator's "similar games" widened to thousands of runs (the band grew with each wider wicket spread):
  it now starts again from the usual band, and says plainly when there are too few close chases. The same sum draws the
  match pages' win chance line, which is now right too.
- The rating gap ("rated 10 above them") could differ by one from the two ratings shown beside it; a gap of nought now
  says "level with them".
- Two chart parts the site needed were never switched on (labels kept apart, words drawn on a chart).
- A stray escape in the browser checks' script.

## 18. Stage 4: your answers (26 November)

Asked before building, as questions with the answers written out (your choice); the checklist is
`design/STAGE4_CHECKLIST.md`.

1. Fixtures keeps all 8 tabs with the old names.
2. Schedules are made only for your teams; every other team's matches come from the saved scorecards by themselves.
3. A franchise or county schedule: pick the competition, opponents from that league only (new, your yes).
4. All four ways to add matches stay (series form, tournament form, "type your whole year", the match-by-match table).
5. Undo: a list of recent changes, each with its own undo.
6. Goals: the old four, plus (new, your yes) win a title, reach the playoffs / top N, unbeaten at home, reach No. 1 in
   the ratings, beat a rival, win an away series, win streak, top scorer / top wicket-taker, season average target,
   hundreds or five-fors. Not picked: Player of the Series, win X% of matches.
7. Both calendars stay (your team's on Fixtures, each competition's on Seasons).
8. Settings in tabs (Careers, Your teams, Backups, Logos, Colours, Problems); Data check its own page there.
9. A career added all four ways (folder, uploaded folder, files or a zip, a career file), and downloaded as a file.
10. Rename and remove a career (new, your yes), a backup made first.
11. The first-start screen kept, with the demo league.
12. "Which teams do you play as?" kept, offering all 235 of the game's teams.
13. Backups weekly, newest 8, plus a copy before every Data check change and every update; and (your extra ask) one
    button that deletes every backup and every career on the PC, a full reset asked twice (the game's Scorecards
    folder is never touched).
14. Every career on the PC gets its weekly copy.
15. Data check's six tabs: Shared names, Player with two names, Games left out, Scorecards, Copies, Your changes (Team
    catches goes: no fielding).
16. Pairs that look like one player are shown, never pre-ticked; only your click joins them.
17. A small "Worth a minute of your time → Data check" line on My team when something needs you.
18. While a Data check change re-works every number: the message and the progress bar, the site usable.
19. New alerts (your yes): Goal reached!, Series won, Milestone reached.
20. More picked (new, your yes, 26 November): **the weekly full recheck** built now (while the site is idle, every
    number worked out again from scratch once a week and compared; anything off put right and listed on Problems);
    **a fix preview** on Data check (before a split or join, how it changes each player's runs, wickets and matches);
    **goals suggested each season** (at the start of each season, from your schedule and squad, across every goal
    kind, one click to add); **a daily summary** (the first time you open the site each day: what happened since last
    time, matches, records, milestones, goals). Not picked: the rest and rotation planner, the clash warning, next
    season's schedule suggested, the season-over alert, looking inside a backup, comparing two careers, career at a
    glance, new since your last visit.
21. A second batch picked (new, your yes, 26 November): **alerts** for a career best (a player beats his own best
    score or best bowling), streaks (your winning run reaching 3, 5 or 10, a losing run reaching 3) and ranking moves
    (your team to No. 1 in a format, one of your players into the top 10 of the ratings); on **Fixtures**, how good
    the predictions are (every match's chance recorded before it's played, then how often the favourite won, by
    format), the last time v each upcoming opponent (result, top scorer, best bowler) and the tournament path (games
    left, what you need to reach the knockouts, who you'd likely meet); for **safety**, backups that test themselves
    (each opened in the background to check it restores; a broken one made again and noted on Problems) and a low
    disk warning before a backup. Not picked: the folder-missing warning, renamed teams spotted, undo a restore for a
    day, the changes log.
22. **Names that may be one player** (your answers of 26 November, changing answer 16 and the rule of 14 November):
    Data check looks wider: besides the same initial and surname on the same team, a missing or extra initial, and on
    the same team a surname one letter apart (Harmer/Harper) or different only in its vowels (Mohammed/Muhammad); a
    move between teams (one name's games all before the other's) only with the very same surname and never between
    two national sides; never two names that played in the same match, and never a "Jr." with a name without one. Each pair says why it was listed, with both names'
    numbers side by side. **Pairs beyond doubt are joined by themselves**: same team, never in the same match, one
    name's last game for the team followed straight away by the other's first (at most two of the team's games of
    that format between), and neither name has any other candidate. Each automatic join is listed on Data check
    (Player with two names, and Your changes) with an Undo that keeps the two apart for good, and an alert says so
    when it happens. Anything less sure is only listed, never pre-ticked: your click joins it.

## 19. Stage 4: what was built

Built 26–27 November to your answers (section 18) and checked against `design/STAGE4_CHECKLIST.md`, every line ticked
there with where it is. Built by me one piece at a time, as in stage 3 (your choice, 26 November: no helper copies).

- **Fixtures** (`/fixtures`; engine `ccstats/fixtures.py`, `planning.py`, `goals.py`, `winprob.py`; server
  `server/fixturespage.py`): all 8 tabs with the old names (answer 1); schedules only for your teams, everyone else's
  matches from the scorecards (answer 2); a franchise or county picks its competition, with that league's opponents
  (answer 3); all four ways of adding (answer 4); a list of recent changes, each with its own undo, an older undo
  keeping the later changes (answer 5); the old four goals and ten new kinds, and goals suggested each season (answers
  6 and 20); both calendars (answer 7); how good the predictions are (each match's chance worked out from only the
  matches before it, so the record is full from day one), the last time against each upcoming opponent, the tournament
  path (answer 21). Checked: 19 tests (each new goal counted again by hand; the chance before a match equal to the
  site's own chance on a career cut just before it; parity with the current site's page).
- **Settings** (`/settings`; `server/settingspage.py`, `ccstats/local.py`): the tabs Careers, Your teams, Backups, Logos,
  Colours, Problems (answer 8); careers added four ways with the old warnings word for word, downloaded, renamed and
  removed with a backup first (answers 9, 10), the full reset asked twice that never touches the game's folders (answer
  13); the first start with the demo league (answer 11); "Which teams do you play as?" with all 235 teams (answer 12);
  every career backed up weekly, before every Data check change and every update, each backup read back to check it,
  a warning instead on a nearly full disk (answers 13, 14, 21). Found and fixed: two backups made in the same second
  shared one file, so a failed check could delete the good one. Checked: 14 tests.
- **Data check** (`/settings/data-check`; `ccstats/datacheck.py`, `server/datacheckpage.py`): six tabs (answer 15);
  pairs shown, never pre-ticked, joined only by your click and never in the same match (answer 16); the line on My
  team only when something needs you (answer 17); every change made in the background after a backup, the site usable
  and other career changes waiting meanwhile (answer 18); the fix preview (answer 20). Checked: 10 tests, including
  that nothing is ever joined without your saved choice and parity with the current site.
- **Names that may be one player** (answer 22; `ccstats/lookalike.py`, joined while reading in `ccstats/loader.py`,
  Data check · Player with two names and Your changes, an alert in `ccstats/alerts.py`): the wider search, each pair
  with why; pairs beyond doubt joined by themselves, each listed with "Undo: two players" (the numbers before and
  after first) and joined again from Your changes; an alert once when it happens; the rest wait for your click. On
  your career it lists 2 pairs (N Reddy / N Kumar Reddy at Andhra; R Ali Shah / R Shah) and joins none; a first try
  listed 23, mostly two different players (Bird/Broad), so the rules were tightened. Found and fixed on the way: "Jr."
  was read as a surname and hyphenated surnames were split (the old finder too); an empty list lost its column types;
  the alerts' memory was cut alphabetically at 3,000, so a goal reached could have been said again (lasting ones are
  now kept for good). Checked: 9 tests, including every number with a player printed two ways and joined by itself
  equal to one name all along, and a browser click-through (joined, kept apart, joined again).
- **Alerts, the daily summary, the weekly recheck** (`ccstats/alerts.py`, `server/site.py`, `server/app.py`): Goal
  reached!, Series won (and titles), Milestone reached, Career best, Streaks, Ranking moves, for your teams only, each
  said once and nothing old on the first run (answers 19, 21); what happened since you last looked, once a day; once a
  week while idle every number read afresh and compared, anything different put right and listed on Problems (answer
  20). Checked: 6 tests.
- **Checks at the end:** the browser checks on every new page and tab at every width, dark and light (254 passed); your
  career and the 8 odd saves through every new page and form (0 problems, 0 server errors); the stress test (20 adds
  and 24 reads at once with none lost, 25 undos at once, a Data check change while browsing, a restore while reading,
  a folder that vanishes and comes back, the full reset on a copy: 0 problems); the full test suite (1,781 passed) and
  the Windows run (passed, 26 November, after two Windows-only fixes: the season-ahead chart's labels in the site's
  own font, and a test that waited on the real folder window). The deep round of 26 November also found and fixed: a
  series with no printed length stopped the alerts; a player menu that closed itself while a page filled in; two
  tests that expected new scorecards in one batch. On a copy of your career, a Data check change and its undo left
  all 101 pages checked identical, three times, and a restore gave back the same career.

## 20. Stage 5: your answers (26 November)

**Stage 4 signed off and stage 5 started (26 November, the owner: "Start stage 5").**

Stage 5 starts only when you say so ("I'll tell you when to start"); stage 4 stays open until then.

1. **Updates** come from a second, public GitHub repository that holds only the finished program (no code, no data),
   created under your account; your repository stays private.
2. **The program** is a folder with `Stats Pack.exe` and its parts inside (unzip once, double-click; opens in about 2
   seconds), not one single file.
3. **Closing:** the program stops by itself a minute after the last Stats Pack tab is closed (no icon by the clock; no
   watching for new matches while it's closed; new matches are read when it opens).
4. **An update** is offered with a button when the program opens ("Update ready: what's new"); one click backs up
   your careers, updates and reopens on the same page.
5. **The install list:** Streamlit and Plotly off (as agreed), Pillow listed by name (the new site draws the logos with
   it; until now it only came with Streamlit), openpyxl off (only the old site used it).
6. **The icon:** you sent it (see 10).
7. **Speed:** stage 5 times every page and the first start on your biggest save and reports the seconds; the speed work
   stays in stage 6 as agreed.
8. **The name:** "Cricket Captain Stats Pack" (the program and its updates repository, `cricket-captain-stats-pack`).
9. **Extras picked (26 November):** its own app window (no address bar or tabs; closing it closes the program); only one
   copy runs (opening it again brings the open window forward); safe updates (each download checked complete and
   unchanged before it's installed, else the version you have stays and it tries again later); "What's new" in plain
   words after each update; a clear message window if it can't start (what happened and what to do). Not picked:
   desktop and Start menu shortcuts, going back one version.
10. **The icon:** your design ("Cricket Stats Pack": navy tile, faint charts, red ball and bat), redrawn sharp: the
    full design at the big sizes, the ball and bat alone at the small ones (shown 26 November; your yes still to come).

## 21. Stage 5: more added (26 November)

New pieces go into stage 5 (your choices of 26 November). **Checked against the site the same day:** five of the ideas
first offered were already there, and are not built again: the opponent preview (Teams · Opponent preview: opens on
your next match with form, the predicted result, a game plan, head to head and your best XI against them); batting
under pressure (Player page · When they came in, with their rescue innings); big-match players (Player page · Big
matches); batting pairs (Player stories · Pairs); risers (Insights · Breakout players). What's left, each asked about in
full before it's built, with its checklist lines, tests and screenshots (stage 5 about 8–9 days):
1. **On the opponent preview, the missing pieces:** your in-form players and the records your players could break in
   that match (instead of a separate briefing page).
2. **Who's fading:** beside Breakout players, your players whose numbers are clearly dropping season on season, each
   paired with a suggested replacement from the scouting list.
3. **Then and now:** your team now against the same team 1, 3 or 5 seasons ago, side by side (batting, bowling,
   results, the players who've changed).
4. **Selection review** (My team): every XI you picked, from your scorecards: who was dropped straight after a good
   score, who kept their place through a poor run, and how often you change the side compared with other teams.
5. **Records within reach:** career and all-time team records your players could break soon ("140 runs off England's
   Test record"), on My team (the Fixtures page already lists series records in reach).
6. **Stat by stat, two more filters:** against one chosen opponent, and by result (in wins, in defeats, chasing only).
7. **A career years from now:** a made-up 20-season career (about 15,000 matches) joins the checks, so every page is
   shown correct and quick as your career grows.
8. **Partnership breakers:** which bowlers end big stands (50 and more), from the fall of wickets: who to bring on when
   a pair gets set.
9. **Player form alerts:** a pop-up when one of your players is on a hot streak (three fifties in a row, say) or in a
   slump (five low scores in a row), beside the team streak alerts.
10. **Career arc:** how players usually develop over their 1st, 2nd, 3rd seasons and on, and each of your players
    against that curve.
11. **Your eras:** the stretches when your team was strongest by its ratings, named ("the 2029–31 era"), with that
    era's key players and results.
12. **On this day** (My team): what happened on this date, by the game's calendar, in earlier seasons of your career.
13. **A short guided tour on first start:** the first time the program opens, about five pop-up tips point out the main
    sections (My team, Players, Fixtures, Data check, the search bar); "Show me around again" in Settings.
**To go faster (your yes, 26 November):** every question for every new piece asked in one sitting before building
starts (ready-written answers to pick from); the program built on GitHub's Windows machines while the pages are built
in the waits; during building only each piece's own tests, with a full run here and on Windows after each group and
before anything is called finished; quiet while working. The stage 5 checklist and the questions are prepared while
stage 4 is with you. About 6–7 days.
14. **Data check · Scorecards, your answers (26 November: "if the issue is fixed don't show; if it can't be fixed just
    fix it somehow"):** a scorecard the site has put right isn't listed on Data check at all (the tab reads
    "Scorecards ✓", with no count). One the card itself can't settle is put right by the site's best fair guess, by
    itself: runs the game left off every bowler (uncharged no-balls or wides) are shared between that innings' bowlers by
    overs bowled; any other gap is closed the same way, the closest fair answer the card allows, and the totals always
    add up. A quiet note stays on that match's scorecard page ("figures put right by the site") so any number can be
    traced. Only a file that isn't a scorecard at all (empty or broken) is still named, since there's nothing in it to
    count.
15. **A stop for your new scorecards, then a full deep test on them (your plan, 26 November):** when stage 5's
    building is finished, work stops and you're told. You send your newest scorecards (a fresh save), and everything
    is tested on those alone, the saves used until now left aside: every page, tab, choice and chart for every team
    and competition in it, every new piece, Data check, Fixtures, the program itself (opening, updates, the tour), the
    numbers counted again by hand and against the current site, with every problem found fixed at the root and
    tested again until none is left. Only then stage 5's final checks, screenshots and your sign-off.
    **Also in that deep test (your "all", 26 November), all on the new scorecards:** (1) a second, separately written
    reader recounts 30 random matches of every kind, and both must agree on every run, ball and wicket; (2) the same
    number everywhere (each player's runs and wickets equal on every page that shows them); (3) every number against the
    old site, so the old site is deleted only after this test; (4) the career built up one scorecard at a time ends
    exactly equal to reading it all at once; (5) a season replayed live through the watched folder (every match arrives,
    each alert once, nothing lost or counted twice); (6) a restart and a restore leave every page identical; (7) every
    kind of Data check change and its undo leave every page identical; (8) messy files mixed in (half-written,
    duplicate, renamed, empty) break and double-count nothing; (9) an update from today's version keeps every career
    intact; (10) a run of several hours with matches arriving (no slowdown, no memory creeping up); (11) every page at
    every width, dark and light, in every team colour in the save; (12) a read-through with cricket sense for anything
    misleading; (13) the program installed fresh on GitHub's Windows machine, every page opened there. About 2 days, up
    to 3 if it finds many problems.
16. **Accuracy checks kept for good (your "add everything", 26 November), run by themselves on every change:** a
    frozen copy of every number on every page of the test careers (any number that moves fails, unless meant and said
    why); the second, separately written scorecard reader on every test scorecard; the same number on every page,
    the new ones included; a career built one match at a time equal to reading it all at once; test scorecards with
    deliberate mistakes put in, every one of which the site's checks must catch; the nothing-lost crawl, automatic
    (your yes, replacing the hand check of 13 November); and a weekly full run on GitHub even with no change, to catch a
    new library version breaking something before an update reaches you. **Without slowing anything (your condition):**
    none of it runs inside the program, so the site is no slower; the quick checks join the usual run on small test
    careers, and the heavy ones (the nothing-lost crawl, the frozen copy on the big careers) go in the weekly run, so a
    normal test run takes no longer than now (timed before and after, and said).
**The deep test made deeper (your "super duper deep check, very deep, to cover it all", 27 November):** on top of
the 13 checks above, all on your new scorecards and nothing needed from you but the save:
(a) the second reader on **every** match of the save, not 30; (b) every page, tab and choice for **every** team and
competition and every season up to the one in progress (no samples), with every link and player name followed to
where it leads; (c) the same answers on every computer: every page worked out here and on GitHub's Windows machine,
identical; (d) the sums agree up and down: players add up to their team, matches to their season, seasons to the
career, and formats ticked together equal each format added; (e) what a chart draws equals the table beside it, and
every sentence ("who's best", "what it shows") says what the numbers say; (f) every unusual match found in the save
(ties, super overs, rain, no results, follow-ons, declarations, retired hurt, playoffs and finals) checked by hand on
every page that shows it; (g) every record, milestone, alert and inbox message checked against a fresh count; (h)
every pair of names that may be one player checked against the cards; (i) deliberate mistakes put into copies of real
cards, every one caught; (j) odd careers: empty, one match, the first match of a new season, a career switched or
restored mid-season, several careers at once; (k) the program on Windows from scratch: install, first start, the tour,
What's new, one copy, closing, backups and restore, and an update, with every page opened there; (l) speed at your
real size (first opening, then every page under a second); (m) the nothing-lost crawl on your save; (n) at the end, a
frozen copy of every number of your save, kept for good. **And ways to find what no one thought to check (27 November,
"to ensure all errors can be found"):** (o) the checks tested themselves: small mistakes put into the site's own
working-out on purpose, one at a time, and every one must make a check fail (any that doesn't shows a blind spot,
and a check is added for it); (p) dropped (your choice, 27 November: no made-up
scorecards needed, your save played on to about 2038 covers it); (q) a third, separately
written working-out of the key numbers (averages, strike rates, economy, points tables, net run rate, ratings),
compared on every player and team; (r) every answer scanned for the impossible (blank, "NaN", negative counts, more
than 100%, more wickets than balls, an average that can't come from its runs and outs); (s) the save replayed match
by match, and after each match every page compared with before it: only what that match touched may change; (t) the
competition rules checked by hand (points, bonus points, net run rate, tie-breakers, who goes through); (u) every page
opened in the browser with its error console watched, and the server's error log, both must stay empty; (v) a
screenshot of every page checked by itself for overlaps, cut-off text and empty charts; (w) a careful read of all the
site's code from start to end looking for logic mistakes; (x) different Windows setups, as a real PC may have
them (27 November, my suggestion, your yes): Documents inside OneDrive, a Windows name with spaces or accents, very
little disk space, a slow two-core PC, a non-English date setting; (y) careers made by today's version open with
every number identical after all the fixes, with nothing rebuilt. **Everything on Windows too (27 November: "the checks
should be tried on windows too ... I want it perfect", time no object):** every one of these checks that can run on a
machine runs both here and on GitHub's Windows machines, and both must agree: on the made-up careers (the test
scorecards and the 20-season career, built to cover every kind of match and competition) and the program itself.
Your own save goes there too (your answer, 27 November: "Upload it, I don't mind", knowing the repository is
public): uploaded only for the test run, never into the repository's files, and deleted when the test is done. **When problems are fixed (27 November, your question; my
recommendation):** each one as soon as it's found, at the root, with its own test added at once so it can't come back;
anything that would change how something looks or works by choice (not a wrong number) is asked about first. Then,
at the end, every check run again from the start, here and on Windows, on the final version, so nothing is signed
off on a version that wasn't fully checked. Then the screenshots and your sign-off. However long it takes.

Not picked: compare two careers, the colour-blind check. Stage 5's list is locked here (your choice, 26 November); more
ideas wait for your review after stage 6.

Not wanted (26 November): finding next year's game by itself, keyboard shortcuts, table downloads, Windows
notifications, a second safety copy, self-repair, the window remembered; nor bowler workload watch, record book
history, a printable season report, search everything. Also checked in stage 5 (your choice of 14 November): the site
reopens where you left off.

**After stage 6 (your plan, 26 November):** you review the whole finished Stats Pack, and anything you find is fixed
then, at the root, with the same checks as every stage.

## 22. Stage 5: the questions answered in one sitting (26 November)

**The program:** your icon as redrawn (approved); an update looked for each time it opens; "What's new" only in
Settings (no pop-up; a small "Updated" mark in the menu leads to it); the first-start tour points out every section
(all ten menu items and the search bar), with Next and Skip.

**The new pieces:**
- **Who's fading:** this season clearly below their own earlier seasons in the same competition (the measure Breakout
  players uses), at least 5 innings or 5 bowling matches in both; your teams' players only, each with a suggested
  replacement.
- **Then and now:** a tab on the Teams page for any team, with 1, 3 and 5 seasons ago (only those the career has).
- **Selection review** (a tab on My team): a good score is 50+ in Tests and ODIs, 40+ in T20s, or 4+ wickets (5+ in
  Tests), then left out of the next match; a poor run is 5 innings in a row under 15 (T20s under 10), or 5 matches
  without a wicket, and still picked.
- **Records within reach:** one good match away (100 runs in Tests, 75 in ODIs, 50 in T20s; 5 wickets, 3 in T20s);
  career and all-time team records, your players, on My team.
- **Partnership breakers:** in both places: a tab in Player stories and a new stat on Stat by stat (stands of 50+
  ended), plus a line on each bowler's Player page.
- **Form alerts:** hot is 3 scores of 50+ in a row (T20s 30+) or 3 matches in a row with 3+ wickets (T20s 2+); a
  slump is 5 innings in a row under 15 (T20s under 10) or 5 matches without a wicket; your players, each said once.
- **Career arc:** an Insights tab with the usual curve by season of career, and a line on each Player page (ahead of,
  on or behind the usual curve).
- **Your eras:** a tab on the Teams page (any team), stretches of 2+ seasons near the top of the ratings, named by
  years, with key players and results; your current era also a line on My team.
- **On this day:** shown only when something happened on that exact date in an earlier season; otherwise hidden.
- **Stat by stat · against an opponent:** tick boxes, any number of opponents together.
- **Opponent preview additions:** the 3 most in-form players on each side (last 5 innings or matches) and every record
  within reach in that match.
- **Scorecards put right by the fair guess:** only the quiet note on that match's page.

**Decided by me (said here so you know):** the exact layout, wording and chart type of each new piece (in the site's
style, with its three lines under every chart); how the updates repository is laid out; which old tests move or go;
the README's wording; the order of building (the program first, the pages in its waits).


## 23. Tournament view and player filters (your request of 1 December)

**What you asked for:** for any tournament (a World Cup, the IPL, any competition in a season), the best player, best
batting and best bowling; every team ranked with its stats; who's batting and bowling best; the best openers, batting
pair and bowling pair. On a player's page: season, opponent and series choices, any number of series ticked together,
and a way back to everything.

**Your answers (1 December):** (1) a Tournament tab on Competitions, for every competition and season, and a bilateral
series gets the same, with Player of the series; (2) the best player picked by the site's impact points (runs, plus each
wicket worth the tournament's runs per wicket: the same as Player of the Series; no fielding); (3) pairs shown with total
runs and the average stand; (4) a bowling pair is two bowlers of one team over the matches both bowled in (the cards
don't show who bowled in tandem); (5) "clear filters" goes back to everything, and several series can be ticked; (6) built
now and put through the deep test.

**Decided by me (said at the time):** pairs ranked by total runs, average beside it, 3 stands or more to be listed; a
bowling pair needs 3 matches together; best batter = the most points from runs, best bowler = from wickets, best
all-rounder = the most in all with at least a quarter from each; teams ranked by the average of four ranks (runs per
wicket and run rate made, runs per wicket and economy given away); the tables show the top 25 batters and bowlers and the
top 10 pairs; a "series" on the player page is a bilateral series or a tournament in one season; with series ticked those
matches count whatever the page's competition and season, with none the page's competition and season do; opponents
narrow either. The rest of the player page stays on its competition and season, and a "His record with these filters"
section shows the picks.

**Checklist (each line: built, where, how checked):**
- [x] Tournament tab on Competitions (Seasons → Competitions → Tournament): `server/comppage.py` `tournament()`,
  `ccstats/tournament.py`; browser test `tests/test_web_tournament.py`; every page list `tests/test_web.py`; frozen copy.
- [x] The best of the tournament: Player of the tournament, best batter, best bowler, best all-rounder, with points;
  checked: the most points each (`test_the_awards_are_the_most_points_and_agree_with_player_of_the_series`).
- [x] Player of the series equals the Series table's Player of the Series (same test).
- [x] Every team ranked, with its batting and bowling and each rank; checked against each team's own record
  (`test_team_ranks_are_each_teams_own_record`).
- [x] Who's batting best / who's bowling best: every batter's and bowler's figures; the totals add up to the cards, and
  equal the Players page's for a whole competition season (`test_batting_and_bowling_tables_…`,
  `test_a_tournament_is_the_competition_page_…`).
- [x] The best openers and batting pairs: total runs and average stand; each equal to the stands they shared, and worked
  by hand for the IPL (`test_pairs_are_the_stands_they_shared`, `test_the_ipl_by_hand`).
- [x] The best bowling pairs: equal to their figures in the matches both bowled in (`test_bowling_pairs_…`).
- [x] A single bilateral series at a glance (in "One series, match by match"); browser test `test_one_series_at_a_glance`.
- [x] Player page: Series (tick any number) and Opponent (tick any number) beside Competition and Season, and Clear
  filters; "His record with these filters": totals, series by series, opponent by opponent, every match (opens its
  scorecard); `server/playerpage.py` `filtered()`, `ccstats/playerfilter.py`, `/api/player_filtered`.
- [x] Every series and opponent filter adds up, for the 25 busiest players (`test_every_series_and_opponent_filter_adds_up`);
  junk picks in the address left out (`test_the_player_filter_answer`); a bug found and fixed while building: a
  tournament's name was split by the "|" that joins the series ticked (its key now uses "~").
- [x] Browser: ticking two series, an opponent, then Clear filters (`test_the_player_filters`); everything fits.
- [ ] On your save: the deep test's crawl covers the new tab for every competition and season and the filters for every
  player (`tools/deeptest/deep4.py`), when your save is sent again (the machine was reset and it was lost).

## 24. Seven new figures and views (your requests of 1 December; your go the same day: "add those first then do checks")

**Your answers (1 December):** the two boundary figures get their own names ("Boundary runs %" for the old share of
runs, "Boundary balls %" for the share of balls); a failure is out for under 10 in any format (a not-out never), and for
bowling a match with no wicket; a series starter is the first match of a bilateral series and of a tournament or league
season; chase comfort "whichever is best" (both balls to spare and wickets in hand). Asked for as dot-ball %: the
scorecards print only runs, balls, 4s and 6s for a batter, and your zip holds the scorecards only (no game save file),
so a dot-ball count is impossible.

**Decided by me (said at the time):** where each goes (below); 3 innings (bowling: matches) each way to be listed on
Player stories; a series counts for a player when they played it at least twice; the season halves are the Teams page's
(the first half has the odd game, knockouts left out); a first season counts only when the career saw that competition
before it; chase comfort leaves out a chase cut short by rain (the cards don't print the shortened overs: my earlier
note said they'd be measured against their own overs, which the cards can't give) and a tie won in a super over; "the
last over" is the last 6 balls (the Hundred's last 5); "comfortable" is 5 overs (30 balls) or more to spare.

**Checklist (each line: built, where, how checked):**
- [x] Boundary balls %, balls per boundary and balls per dismissal: the player page's batting tables (by format and by
  season, formats ticked together too) as "Bdry balls %", "Balls/bdry", "Balls/out"; Stat by stat as "Boundary balls %"
  and "Balls per dismissal" (with their dot charts); the Tournament tab's batting and the player filters' record as
  "Bdry balls %". `ccstats/stats.py`, `server/playerpage.py`, `server/comppage.py`, `ccstats/playerfilter.py`. Checked:
  every batter in every competition against the cards, and the same figure on all three pages
  (`tests/test_new_figures.py`); the chart's shaded side (`tests/test_charts.py`).
- [x] The old "Boundary %" renamed "Boundary runs %" ("Bdry runs %" in tables) on Stat by stat, Leaders, Compare players
  and the player page's comparison; the browser test of one name per stat now flags a plain "Boundary %".
- [x] Bouncing back, series starters, settling in, early and late in the season: the player page's Story tab ("How they
  respond", batting and bowling, each ticked competition on its own) and four new Player stories tabs (every player,
  batting and bowling). `ccstats/patterns.py`, `server/playerpage.py` `_patterns`, `server/storiespage.py` `_pattern`.
  Checked: each situation worked out again independently, player by player, and the figures equal to the sums of the
  cards (`tests/test_new_figures.py`).
- [x] Chase comfort: the Teams page, How they win ("Chase comfort", the team against every team in the competition).
  `ccstats/teamplay.py` `chase_comfort`. Checked by hand (New Zealand's chase in the 1st ODI, Bangladesh v New Zealand, 17 April 2026: 245 balls of 300,
  55 to spare, 4 wickets in hand) and every winning chase counted once (`tests/test_new_figures.py`).
- [x] On the owner's save: every new tab worked (Tests: 3-4 seconds the first time, kept after).
- [ ] Browser tests (every new page opens, fits, lines up, one name per stat), the frozen copies, then the deep test.

Offered, exact, not picked: strike rotation (runs per ball off the balls that weren't 4s or 6s).

Already on the site, so nothing to build: close games (Teams, How they win; big-game players, Clutch) and "Who each team
leans on" (Insights and the Opponent preview).

Removed as not exact (checked against the real scorecards, 1 December): makes partners better, shepherding the tail,
match swing and wicket bursts. The cards print the fall of wickets as scores only, so who batted together can be told
for certain in only about 65% of stands (every stand of an innings in 9% of innings), who fell at each wicket likewise,
and each batter's share of a stand never.

## Appendix: technical outline

**Kept**
- `ccstats/` (the engine, about 12,700 lines), with small additions only:
  - team colours move from `ui/theme.py` to `ccstats/colours.py`;
  - a few helpers that return plain data.
- `CareerStore`, `CareerSettings` and `Watcher` from `ccstats/local.py`, used as they are, with the same files on disk.

**New: the server (`server/`)**
- **Framework:** Starlette with Uvicorn, on 127.0.0.1 only. (FastAPI was the first idea; Starlette, which FastAPI is
  built on, is enough here and adds nothing new to install: Streamlit already brings both. They're listed in
  `requirements.txt` all the same, so the new site keeps working when Streamlit goes.)
- **Only your computer:** it answers only to the names 127.0.0.1 and localhost, and takes changes only as JSON, so a
  web page elsewhere can't reach it or change anything.
- **Careers in memory:** each career is cached, keyed by its files' modified times.
- **Watcher:** a background task runs the existing `Watcher` about every 20 seconds and pushes events (new matches, new records, unreadable files) to the browser over Server-Sent Events.
- **Logos:** served as PNG images from `ccstats/logos.py` and `ccstats/logo_look.py`, cached by path, size and look.
- **Questions the website can ask (draft):**
  - `/api/careers`, `/api/careers/{name}`, `/api/careers/{name}/sections`
  - `/home`, `/players/{player}`, `/compare`, `/stories`
  - `/matches`, `/matches/{id}`
  - `/teams/{team}`, `/h2h`, `/opponent`, `/planner`, `/rivalries`
  - `/competitions/{event}`, `/season`, `/review`, `/honours`
  - `/leaders`, `/records`, `/hall-of-fame`, `/rankings`, `/insights`, `/analytics`
  - `/fixtures` (get, add, change, delete), `/notes`, `/goals`
  - `/settings`, `/backups`, `/data-check`, `/search`
  - `/logo/team/{name}.png`, `/logo/comp/{name}.png`, `/events`

**New: the website (`web/`)**
- **Tools:** React with TypeScript, built with Vite; Apache ECharts for charts (radar, sunburst, Sankey, calendar, treemap, pictorial bars, gauges); React Router; TanStack Query for loading and caching data.
- **Styling:** CSS variables for team colours and the chosen style. Fonts are bundled.
- **Shipping:** the built files (`web/dist`) go into the zip, so your PC never needs Node.

**Testing tools:** pytest for the engine and server (a real server on a free port, asked over HTTP), and Playwright
(Chromium) for whole-site browser tests and screenshots. TypeScript runs in strict mode. (Vitest comes in when the
website has logic of its own worth testing apart from the pages.)

**Launcher:** `Start new Stats Pack (preview).bat` (the same set-up steps) runs `python -m server`, which picks a free
port from 8601 and opens the browser. At the switch-over it becomes `Start Stats Pack.bat`, and `Start old Stats
Pack.bat` starts Streamlit.

**After the switch-over:** `app.py`, `views/` and `ui/` (the old site) and the Streamlit dependency are removed. Their tests become server and browser tests.

## 24. Stage 6: every slow page, timed on your save (2 December, your request: "keep all this timing of slow sites for stage 6 so we can fix it all")

Timed on a copy of your career (5,574 matches) during the final checks of stage 5, on a 4-core machine with two
checks running at once, so your PC may be a little faster. Each is the first time the page was opened after the
program started (later opens are quick: the answer is kept). Stage 6's "first open much faster" (section 8, steps 1 to
7) works through every line here, and each is timed again before and after, with every number the same.

**First opens after the program starts**

| Page | Seconds |
|---|---|
| The first page of all (My team), while the whole career is read and the getting-ready starts | 187 |
| Hall of fame → Firsts, India | 107 (**fixed 2 December: now about 22**; the rankings history is worked out in one pass, 0.5 s a competition instead of up to 40, every list the same. What's left is shared with other pages: the honours board 18 s, partnerships 17 s, Hall of fame inductions 7 s) |
| Record books, ODIs | 26 |
| Fixtures → Series | 24 |
| A player's Story tab, ODIs + IPL ticked (S Gill) | 22 |
| Record books (your first competition) | 22 |
| A player's page (B Goodis 22, J Bethell 21, E Gordon 6, S Ranith 6, K Rabada 6) | 6 to 22 |
| England → How they win | 16 |
| Record books, ODIs + T20Is, 2026, top 5 | 16 |
| Rankings | 9 |
| Style guide (in each look) | 8 |
| My team in a team's colours (34 looks) | up to 7 |
| A season: T20 Blast 2026, Ranji Trophy 2032/33 | 6 to 7 |
| My team for another team (Titans, Gujarat Titans) | 6 to 7 |
| Record books, Ranji Trophy | 6 |
| A player against one opponent (S Gill v West Indies) | 6 |
| Teams | 6 |
| Hall of fame → Batting duos, ODIs + T20Is | 6 |
| Stat by stat, bowling runs saved, ODIs + T20Is | 5 |
| Hall of fame | 5 |

**While you play (the long run: a new match arriving every few minutes while 15 pages are opened over and over)**

| When | Pages: typical | Worst |
|---|---|---|
| Matches 1 to 5 (the getting-ready still running) | 4.7 s | 58 s |
| Matches 6 to 10 | 0.4 s | 33 s |
| Matches 11 to 15 | 3.4 s | 88 s |
| Matches 16 to 20 | 6.9 s | 41 s |
| Matches 21 to 25 | 13.5 s | 51 s |

The long run's end checks passed (29 matches in 1.4 hours, the career exactly the one reading every card at once gives,
memory settled at about 2.1 GB), but pages grew slower as matches kept arriving. **For stage 6** (your word, 2 December: the slow pages are stage 6's job): find which pages slow down and why, with `tools/deeptest/deep8d.py` (every page timed after each new match, noting whether the getting-ready is still running), and fix it at the root so a page never gets slower the longer you play. A new match makes the pages be worked out again for the bigger
career; step 7 (the heavy sums for a new match done the moment the folder changes) and step 2 (the page you open goes
first) are what this needs. The aim: a new match never makes the page you're on wait.

## 25. Stage 6: your answers (3 December)

- **Section notes:** behind a small ⓘ beside each box's title; a **full explanation** (every column and number);
  explained with your own career's numbers on that page; a switch in Settings to hide them (notes on to start).
- **Everything smaller:** shown as pictures of different sizes when stage 6 starts, and you pick.
- **Speed:** as fast as reasonably possible (no fixed target; the seconds before and after reported); full speed
  always, also while Cricket Captain is running; no limit on the disk space the saved work uses; one slower first
  open after each update is fine.
- **Order:** speed first, then the sizes (your pick from the pictures), then the notes.
- **More answers (3 December):** the three lines under every chart (What it is / Who's best / What it's for) stay,
  and the ⓘ adds the full explanation; speed step 1 (saved work kept after an update) is built anyway; a new version
  of the program is published only after stage 6, with everything.
- **Faster stage 6 (3 December, the owner's picks):** the size pictures are shown first, so the owner picks while the
  speed work goes on; the notes are built once per kind of box and filled with each page's own numbers, then checked
  page by page. Not picked: sizes as one shared setting, speed "biggest wins first" (so every page on the slow list
  is made fast, and sizes are applied with care page by page).
- **Also (3 December):** all seven speed steps are built whatever the times show; no helper agents (one worker, so the
  owner's limits last).
- **Size (3 December, from the pictures):** B, 90% (everything evenly 10% smaller), as the start; a choice in Settings
  to change it any time (100, 90, 80 or 70%).
- **Logo sizes (3 December, from the pictures; the site at 90%, each logo's room growing with it, the text lined up
  beside it with a clear gap):** My team 175%, match summary 125%, team page 175%, league table 175%, opponent preview
  175%; matches list, fixtures, team vs team, team leaders and trophy cabinets bigger still (pictures at 175 to 250%
  shown for the owner's pick).
- **Speed target (9 December, the owner: "try to get it as instant as you can"):** aim for every page to feel instant:
  the program open and its first page on screen within a few seconds (not 3 minutes); any page you open showing at
  once (well under a second once worked out, a "working…" only where a chart is still being worked out); a new
  match never making the page you're on wait. Every number stays exactly the same; times before and after reported.

## 26. Stage 6: what was built

Every promise of stage 6 (section 8's row 6, sections 24 and 25), each built, where it is, and how it was checked. The
full list with every detail is `design/STAGE6_CHECKLIST.md`; version 2026.12.10.117 (published 10 December) carries
all of it.

**Speed (every number exactly the same)**
- Saved work kept after an update: each saved sum stamped with only the code it uses, the read-in scorecards kept
  unless the code that reads them changes (`ccstats/keep.py`). Checked: tests/test_speed.py (kept across an update to
  other code, worked out afresh when their own code changes, never shared between scorecards, nor between counting
  fielding or not).
- The page you open goes first, and at a start your teams and all their players before anyone else (`server/app.py`,
  the warm-up waits while a page is asked). Checked on the new save: all 161 of your players ready first.
- The slowest sums made quicker: excitement ratings on all cores, partnerships, series marks in yearly blocks, the
  stand-breakers table once per career, text lookups each item once (`ccstats/fastisin.py`), the rankings history in
  one pass. Checked: each equal to the old answers on the owner's saves before it went in.
- Pages shown at once, each heavy part saying "Working it out…" until final (`server/progress.py`, `Working`).
  Checked: tests/test_progress.py.
- Scorecards read on all cores (`ccstats/readcards.py`). Checked: the same as reading one at a time (test_speed).
- Smaller answers: every answer squeezed; the biggest page 69 kB as sent on the owner's save.
- New matches taken in at once, only what they change worked out again, then checked against a full redo on a spare
  core (`server/quickcheck.py`; a difference throws the saved work away, is noted in Settings → Problems, and says
  where it differs). Checked: tests/test_speed.py; the old and the new save together, five batches, 0 differences.
- Pages never grow slower the longer you play: deep8d on the new save, 20 matches one at a time, no steady growth.
- Times, before and after: My team on a fresh start 187 s -> 42 s (first tiles 0.9 s); after a restart every page
  about 0.1-0.2 s; after 25 new matches My team 25 -> 18 s, Records 17 -> 5 s, Rankings 14 -> 8 s, and My team 0.3 s
  once the getting-ready has finished.
- No limit on the saved work's disk space.

**Sizes**
- 90% everywhere to start, with Settings → Colours → Size (100, 90, 80, 70%); logos at the sizes picked for each
  place; a 12-pixel floor for the smallest words. Checked: the browser tests' fit and alignment rules at every width,
  dark and light, and the size and logo tests (tests/test_web.py).

**Notes**
- Every box has an ⓘ beside its title with a full explanation and the owner's own numbers (`web/src/notes/`; a box
  holding a table or chart gets its note from it, `kit/base.tsx`); Settings → Colours → Notes hides them. Checked: every
  ⓘ opened on every page of the owner's save; every rule a note states read from the server and engine code first.

**Final checks (9-10 December)**
- Full tests: 1,824 passed here; the Windows tests and the program build passing on GitHub.
- The new save: every page address with junk 21,206 answers, every page and choice for 400 players 21,659 answers,
  inbox figures 130 messages, odd careers, the match-link crawl of 603 pages and tabs.
- The old and the new save as one career (11,237 matches, the owner's idea): batches against a full redo, every
  player's splits (27,443 records), junk addresses (21,206), odd careers, inbox figures, the match-link crawl (606).
- Found and fixed, each with a test failing on the old code: kept sums named by whether fielding counts; read cards
  always reaching the disk; Rankings after a season played again (the history now walks the dates); Team v team when
  every meeting at a ground was washed out; a rating's series named from its own start; match links on chart lines;
  the tests reading files as UTF-8 on Windows; the real update test waiting for GitHub's list.
- Both saves as one career, every page and choice: 22,075 answers, 0 problems; every page at 1440 and 1600 in light
  and dark (one Team v team label fixed).
- Published: version 2026.12.10.114, then 2026.12.10.117 with the label fix, the real update test passing on Windows (the version before found it, backed
  the career up, installed it, reopened with the career intact).

## 27. 12 December: the owner's requests and fixes

Asked and answered before building (the owner's answers in brackets); each line: built, where, how it was checked.

- **Add matches calendar** (open on the month and year picked, may go one month on; later matches open after the
  one before; also in Change a series, not the match-by-match table or tournaments): built, Fixtures → Add matches and
  ✏️ Change (`web/src/kit/datepick.tsx`); checked by `test_the_add_matches_calendar_opens_on_the_month_picked` and a
  screenshot on the owner's save.
- **Honours: whose titles** (buttons All · International · Franchise · Domestic, then one competition; opens on
  International; both Trophy cabinets and the Honours board): built, Seasons → Honours (`server/reviewpage.py`
  honours); checked by `test_honours_pick_whose_titles` (each group's titles add up to every title, agreed order, one
  competition's board), the browser pages, and screenshots.
- **Opening again redid the getting ready** (the owner's bug): the check for kept pages ran before they were read
  back, so the helpers worked every player out again. Fixed in `server/cache.py` ready and `server/app.py` warm;
  checked by `test_opening_again_never_works_out_again_what_was_kept` (failing before) and on a 2,000-game slice of
  the owner's save: reopening ready in 14 seconds against 9½ minutes for the first start.
- **My team first, then its players, then everyone** (the owner): the helpers start once My team is ready.
- **The bar** counts only its own round's steps, never past its total; closing waits up to 3 minutes for saving
  (was 40 seconds); the answers file is written in one go; saved every 2 minutes while getting ready.
- **Extras** (the owner: do it all tonight): Data check changes about three times faster (the backup checks its
  parts instead of rebuilding the career; the open career is reused), `test_a_change_starts_from_the_open_career_and_keeps_it_open`;
  each competition's match ratings got ready right after your team; an old link to a player not in the career is
  said on the page as a normal answer (browser page `/players/Nobody Here`, no console error).
- **Settings → All features** (asked first: a Settings tab; a click opens it; the top search finds features too; the
  search built in, no internet): built (`web/src/features.ts`, `web/src/kit/smart.ts`, `web/src/pages/Features.tsx`,
  the top search in `web/src/shell/Finder.tsx`), 113 features; checked by
  `test_all_features_lists_every_page_and_tab_and_each_opens_there` (every tab of every page listed, every entry
  opens its page and tab) and `test_the_feature_search_understands_other_words_and_mistakes` (misspellings, other
  words, phrases, odd input, each search under a tenth of a second); every feature opened on the owner's save in
  light and the night look (224 openings, 0 problems).

## 28. 15 December: the owner's bugs and features (the full checklist: design/ROUND7_CHECKLIST.md)

Asked and answered before building; the owner then gave the go ("do everything now", one version at the end, no
helpers). Each line: built, where, how it was checked.

- **The endless player page** (boxes repeating, jumping while scrolling): three boxes shared one name, copied at every
  change of format behind the page; fixed (`web/src/pages/Players.tsx`). The whole kind checked on every version:
  React's own check on every page and tab, going from player to player, every kind of page back and forth, idle pages
  stop asking and never jump (weekly). Pages still filling in ask less often (`askAgainIn`, `web/src/main.tsx`).
- **Smooth, 60 frames a second**: measured on the owner's save slice at a quarter speed, no frame over 16.7 ms once
  ready; while getting ready every page redrew in full every 2 s (the shared settings made afresh at each progress
  step), fixed in `web/src/shell/Shell.tsx`; tables explained again only where they change. Checks:
  `test_a_page_left_open_never_redraws_itself_in_full` (fails on the old site) and the weekly frame timing.
- **Opponent preview → Match plan** (the first tab; the other tabs stay), in the owner's order, with one Home / Away
  / Neutral pick: form and predicted result, toss, score to make and total to keep them to (Tests: first-innings
  totals that won, 1st and 2nd innings averages), their key and weakest top 6 as picked now, their usual totals, the
  venue average, their best and weakest bowlers and lower order, your players who must prove themselves, head to
  head, ideas (collapses and tail, fast scorers and anchors, their openers both ways, who gets whom out, who to bowl
  at whom, your weak spots, your best opening and new-ball pairs, the game plan), the series, a suggested XI,
  records within reach (`ccstats/matchplan.py`, `server/matchplanpage.py`, `web/src/pages/MatchPlan.tsx`);
  `tests/test_matchplan.py`. A weak spot is only one of the 1st to 6th wickets everywhere (the owner, during the round).
- **How the plan went** (match page and Inbox) and **selection alerts** before a series (Inbox); **season
  projections** (My team).
- **Player figures**: where to bat / when to bowl at the top of the Batting and Bowling tabs; the new-ball view's
  verdict; Stat by stat's innings pick; the Squad tab innings by innings with the usual and best batting spot.
- **Series marks**: fairer (8.5 / 9.3 caps, wicket quality, stands, rescues, wins), one decimal; Seasons → Series
  marks with team of the series and most improved; player tags on the card.
- **On the owner's save** (5,365 matches): every new part for each of the owner's teams in every competition; two
  bugs found and fixed at the root with tests (an opponent with no batting yet; a player without a best innings).

## 29. 18 December: round 8, the owner's picks (the full checklist: design/ROUND8_CHECKLIST.md)

Picked by the owner from the audit (fix 1; ideas 4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 17, 20, 22, 24), the owner's
two requests, and the match rating rework ("ranked based on the whole match, not just the finish"; the owner picked
twists and turns, the last pair's job, a shock result, super overs on top and league stakes). Built in one go, the
checks run alongside (the owner, 18 December: "over lap never wait for tests"). Each line: built, where, how checked.
Tests for every piece: `tests/test_round8.py` (and `tests/test_excitement.py`).

- **Fix 1 · Honest chances**: every chance from the team ratings is weighed by how well they have predicted results in
  that competition in the career (fitted on the games before, each competition from 100 decided games, else its kind;
  `ccstats/rankings.py` `chance_scale`), with a line saying so; used by the predicted result, title and playoff odds,
  series chances, upsets and goals. Checked: tested on both saves (franchise leagues near a coin toss, internationals
  as they are); a check that no page turns a rating gap into a chance on its own.
- **The match rating from the whole match** (`ccstats/excitement.py`): the finish up to 5 (a super over 6½, the top
  finish; a win by wickets counts by what was still needed when the last wicket fell), twists and turns up to 2, a
  comeback 1½, the stakes 1 (a late league or group game in the race to go through 0.7), big moments ½, a shock result
  ½; shown on the match page (six parts), best games and the leaders' best games. Checked on 1,042 T20Is of the owner's
  save with the same five matches as shown to the owner; super overs rank 2nd to 13th.
- **World Cup hosts** (the owner's request): "Hosted in" (up to 3) on the tournament's page and in Fixtures → Add
  matches, kept with the career (`ccstats/hosts.py`): hosts' games home for them everywhere, every game counted as
  played there (country by country, conditions, who travels well), "Hosted in" on the honours board, the hosts'
  record at their own tournaments, the Opponent preview's next match in one. Checked on the owner's save (South Africa
  2027: 10 home games, semi-finals; Australia 2028: runners-up). Found on the way and fixed at the root: a copy of a
  career kept the old copy's saved-answers stamp (`keep.copy_with`, with a check that every copy goes through it).
- **Last time v them** (the owner's request): Opponent preview → Match plan: the last series (or tournament meetings)
  against them, every one of your players by their mark out of 10, those not in your last 5 games marked, their best
  three (`ccstats/preview.py` `last_time`). Checked on the owner's save in Tests, ODIs, T20Is and the IPL.
- **13 · Finishers** and **4 · Strike rotation** (`ccstats/stats.py`): in every batting table, Stat by stat, Compare,
  the player page (When chasing; a Strike rotation box against the usual at their position), Record books (Most chases
  finished), the team record (who sees the chases home), tags Finisher / Busy runner / Stuck between boundaries. Each
  chase judged by its own match's format (found and fixed: T20s and one-day games ticked together shared one bar).
- **22 · Dry spells** (`ccstats/dryspells.py`): under the Form charts (top-seven batters and regular bowlers), an Inbox
  note when one of yours becomes their longest ever.
- **20 · Milestone races** (`ccstats/races.py`): rare landmarks only (fewer than 5 there), on the record books, My team
  and the Inbox (close, won).
- **24 · Recalls** (`ccstats/selection.py`): My team → Selection review, with the career's line (on the owner's save
  27.0 in the first 3 games back against 29.5 usually).
- **15 · Inbox tidy-up**: this season's news first, the rest under Earlier, the count this season's only.
- **12, 6, 11, 5 · Insights** (`ccstats/bigpicture.py`): First-innings lead (with a line on multi-day match pages and
  in the match plan), Series momentum (with a line on the series tracker, the Opponent preview and Fixtures → Series),
  Rain games, Prediction record (with your match plans' calls; each plan review kept once for the Inbox and here).
- **17 · Batting position over the years**, **7 · Debut classes** (Player stories), **14 · Your winning recipe** (team
  record, My team), **8 · Your career, wrapped** (Season review).
- **A whole kind of wording bug** found by the rating's checks ("a eliminator", "a 8-wicket haul"): "a" or "an" is
  worked out before every changing word (`stats.a_an`, `aAn` on the pages), with a check over every sentence.
- **How your plans have gone** (the owner, 18 December: "make it like I can click and find which plans worked and which
  failed and how can I improve it"): Opponent preview → Match plan, a tile with your last 5 games there (each plan
  against what happened), the record of each kind of call (worked, failed) and what to change (one tip per kind that
  failed, the kinds failing most first) (`ccstats/matchplan.py` `plans_record`). Each game opens its match page at
  the review, which is sorted into "Didn't work · and how to do better", "Worked" and "Nothing to judge", with a 💡
  tip under every call that failed (who of your bowlers has got that batter out most; how the innings went when you
  were short; the next time call of the toss); the Inbox's "How the plan went" links straight there ("every call →").
  Found on the owner's save and fixed at the root: a two-innings batter was judged failed for one big innings and
  never got unless out cheaply both times (now the whole match against the bar for each innings), and a low score not
  out counted as failing to prove oneself. Checked: `tests/test_matchplan.py` (every failed call has a tip, every
  batter judged by the rule, the record equals the sum of its games' reviews) and the feature sweep on both saves.
- **Speed of the whole site** (the owner, 19 December: "fix the speeds of the whole site … tell me how much faster"):
  every page of the owner's save (308 pages) timed with the old code and the new, opened as the program does
  (`scratchpad speedsweep2.py`: the getting-ready in the background, then closed and opened again). After an update:
  ready in 4 min 38 s instead of 22 min 4 s, My team in 1 min 20 s instead of 1 min 42 s; a normal start: ready in 30 s
  instead of 63 s, My team in 5 s instead of 10 s. Pages once ready: as before (most under 2 seconds; the slowest, the
  Opponent preview, 4 to 6 seconds the first time after an update). Found and fixed at the root: the getting-ready
  made each competition's and season's shared parts one at a time (27 minutes: now on the helpers), the chance
  weighing was redone for every match (543 times on one page), the order played re-sorted on every ask, and four
  sums went player by player (fastest to milestones, team wins when a player fires, batting in chases, the innings
  after a hundred: each now for every player at once, 5 to 8 times faster, the same answers checked on the owner's
  save). The owner's pick ("Ready at 5 min"): the bar is full once your team, your players, every page and every
  competition and season are; everyone else's player pages are made after, in the background. How long each kind
  of step takes is at /api/warmup?detail=1. Checked: tests/test_speed.py (a new test of the pick), the comparisons
  of old and new answers on the owner's save.

## 30. 22 December: the new chart ideas, the owner's picks and the to-do list

The owner: "Okay let's do 15 … the order should be original followed by their ideas", "make the charts informative and
something I can understand". Fifteen charts, each sent as pictures: the chart as it is now first, then its ideas, labelled.
**Pictures only: nothing on the site changes until the owner picks.** They are drawn with the owner's save, so they stay
out of the repository.

| Chart | Ideas sent |
|---|---|
| 1 Win chance through the match | 1A Tug of war, 1B The swings, numbered, 1C The match in chapters, 1D Press play: the replay |
| 2 Partnerships | 2A How each total was built, 2B Face to face, 2C Who was in, when, 2D Against the usual stand |
| 3 Wicket by wicket | 3A The race, 3B Against the usual innings, 3C Collapses and fightbacks, 3D The ladder |
| 4 Bowling (a table today) | 4A The bowlers' duel, 4B The bowling card, drawn, 4C Who got whom, 4D Today against their usual |
| 5 Excitement rating | 5A The excitement meter, 5B Where it ranks, 5C The match's heartbeat, 5D What kind of thriller |
| 6 How they got out | 6A The two-ring donut, 6B The wicket wall, 6C Face to face, 6D Against how wickets usually fall |
| 7 Season record (My team) | 7A The season wheel, 7B The road of the season, 7C Season rings, 7D Month by month |
| 8 Form (My team) | 8A How hot is the form, 8B The form race, 8C The form wall, 8D Is it getting better?; new ones asked for: 8E The form battery, 8F The form market, 8G Who's hot in the world, 8H Bat or ball: what's behind it? |
| 9 Our score v theirs (My team) | 9A Above water or under it, 9B The winning line, 9C The scoreboards, 9D What do we usually make? |
| 10 Series score (My team) | 10A Tug of war, 10B The series as a journey, 10C Every series this season, 10D How close was each match?; new ones asked for: 10E The series on TV, 10F Who was going to win it?, 10G Who was better at what?, 10H Where the trophy has been |
| 11 Every innings (player page) | 11A The innings skyline, 11B Season by season, 11C The best and worst patches, 11D Out of every 10 innings; plain ones asked for: 11J Every innings, plain and simple, 11G The scorebook |
| 12 Danger zones (player page) | 12A The danger meter, 12B How far do they get?, 12C Every dismissal, as a ball, 12D What gets them out, and when |
| 13 The best 10 (Leaders) | 13A The podium, 13B The race to the top, 13C How they got there, 13D Next landmark |
| 14 Tale of the tape (Team v team) | 14A The scoreboard, 14B Who's better, and by how much, 14C The shape of each side, 14D The meetings |
| 15 Team ratings over time (Rankings) | 15A The rank race, 15B England's story, 15C The table, and who's moving, 15D Who would England beat? |

**The owner's picks, 22 December (evening), all 15:** "Do these add these and do deep deep checks of this and instead of
37 checks I wanna do more 60 ish very deep check super stress checks, screenshots everything to ensure I get everything
perfect and fix everything and check every 5 mins during any background runs and fix it deeply correctly."

| Chart | Pick (the owner's words) | So |
|---|---|---|
| 1 Win chance through the match | "merge a and c and show me" | 1A Tug of war and 1C The match in chapters made into one chart; its picture goes to the owner |
| 2 Partnerships | "b" | 2B Face to face |
| 3 Wicket by wicket | "a" | 3A The race |
| 4 Bowling | "as it is" | stays a table, nothing changes |
| 5 Excitement rating | "a" | 5A The excitement meter |
| 6 How they got out | "a" | 6A The two-ring donut |
| 7 Season record (My team) | "keep as it is but add 7 d in analysis" | the wheel on My team stays; 7D Month by month is added in Insights |
| 8 Form (My team) | "e" | 8E The form battery |
| 9 Our score v theirs (My team) | "c" | 9C The scoreboards |
| 10 Series score (My team) | "e" | 10E The series on TV |
| 11 Every innings (player page) | "a the original one not this new one I choose" | 11A The innings skyline, the first drawing |
| 12 Danger zones (player page) | "a" | 12A The danger meter |
| 13 The best 10 (Leaders) | "a (use 13 d in analysis and stuff)" | 13A The podium; 13D Next landmark is added in Insights |
| 14 Tale of the tape (Team v team) | "b" | 14B Who's better, and by how much |
| 15 Team ratings over time (Rankings) | "a" | 15A The rank race |

Also asked: "ensure you resume when it resets and check it every 1 hour if you can resume" (the hourly scheduled task stays
on until everything here is finished), and, for the analyst's feature ideas: "keep it all, explain it well what it does and
how it helps, and keep it all saved, I'll choose the ones I want" (saved in `design/FEATURE_IDEAS.md`; nothing in it is
built until the owner picks).

**What was built, 22–23 December (a line for every pick):**

| Pick | Where it is | What it does, and what stayed | How it was checked |
|---|---|---|---|
| 1 (1A + 1C) | Match → Summary, "Win chance through the match" | The tug of war (your side gold above the middle), cut into numbered chapters shaded in the colour of the side that won each, a card under it for each chapter. Over several days a draw counts half, with its own strip when a draw was likely. `ccstats/chapters.py`, `ChapterChart` | 1,085 matches of all three formats: at most 7 chapters (8 over several days), never across innings, no title twice; `tests/test_chapters.py` |
| 2B | Match → Scorecard, "Partnerships, face to face" | Every wicket's stand of both sides side by side, ★ on the bigger one, ≈ on a most likely pair | the fall of wickets counted again; `tests/test_whobatted.py` |
| 3A | Match → Wicket by wicket, "The race" | Both sides' score at each wicket on one chart, with the usual score there | the same tests |
| 4 | stays as it is | | |
| 5A | Match → Summary, "Excitement rating" | The dial, what earned it, and a notch for a usual match. The number stands under the needle, so no needle ever crosses it | `tests/test_excitement.py` |
| 6A | Match → Scorecard, "How they got out, and who" | Inside how, outside who, as far out as their runs; no fielder named | pictures at two widths, light and dark |
| 7 | My team stays; 7D is a new tab in Insights, "Month by month" | Any team, any season, any formats ticked: wins above the line, defeats below | every match of the season there once; `tests/test_picked_charts.py` |
| 8E | My team, "Form · the battery" | One full-width tile for all formats (Tests, ODIs, T20Is first): five cells, wins first, a draw half full; the share won, charging, draining or holding, and the season's best (the form line's "best" is kept as that number) | counted again from the results; short careers, ties and no results pictured |
| 9C | My team, "Our score v theirs" | The last six matches as scoreboards; the averages, wins and defeats stay above; every match, one line each, is a click away on Matches | long Test scores, super over, rain and long names pictured |
| 10E | My team, "Series score" | The end-of-series graphic: score, hosts and visitors, every match with the player of the match and the series score after it, most runs, most wickets, player of the series; under way: who leads and what's to come | the player of the match's figures counted again from the cards; 1, 3 and 5 matches pictured |
| 11A | Player → Batting, "Form · every innings" | The skyline as first drawn: fifties lit, the three tallest named, the seasons underneath; a hundred gets a ★. The average over the last 10 shows when pointing, and in the sentence under it; the dry spells stay | every innings in its season; 1 to 700 innings and a triple hundred pictured |
| 12A | Player → Batting, "Danger zones" | A box for each part of an innings against every batter. Only a gap bigger than chance would give is called out, and only under 50 can be the danger zone (before, a great player's 50+ could be "most dangerous") | `tests/test_picked_charts.py`, on made-up and real cards |
| 13A | Leaders → Stat by stat (Best) | The podium, "still chasing" with how far behind, level players on one step; works for lower-is-better figures; "Worst" keeps its bars | places and gaps from the printed figures; counted again |
| 13D | Insights, new tab "Next landmark" | Every 500 runs or 50 wickets, any competition, runs or wickets, any team, most first or closest first; about how many innings away | each number worked out again |
| 14B | Teams → Team v team, "Tale of the tape" | One bar a measure towards the better side, saying by how much | the gap is the one between the printed figures |
| 15A | Leaders → Rankings → Team ratings, "The rank race" | Every season's places, yours in gold with its place, three rivals coloured (pick them), point at a team to follow it. The rating lines after every match stay under it | places counted again after every season's last game |

**The two fixes:** (1) *who batted together*: `ccstats/whobatted.py` works out the most likely pair where the card doesn't settle
it, marked ≈ and never contradicting the card; every list of stands uses it (match page, Records, team pages, Hall of
fame, the Inbox's records). About two in three stands are certain, one in five now has a most likely pair, one in ten says
who it could be. The statistics (pairs, averages) still count certain stands only. (2) *seasons in the leader lists*: tick
any seasons (none ticked: all of them) in the Record books, Teams by runs and wickets, the Hall of fame lists, Team leaders
and Rivalries; Stat by stat already had it.

**Found on the way and fixed:** the Records page stopped on some careers for an hour of this work (the best stands had lost
their innings number; never published); the TV graphic's style shared a short name with the site's tables and pushed
their columns out of line (renamed, and `tests/test_styles.py` catches the whole kind); badges and tags under 12 pixels.

Older ones the last checks turned up on 23 December, each with a check for its whole kind:
- **"Save picture"** broke titles and names over two lines at the site's 90% ("by 87 / runs") and left out what the style
  sheet draws. The copy is now laid out at the page's own size. `test_a_saved_picture_is_the_tile_as_it_looks` lays each
  saved tile over the page itself (every chart tile of four pages on every run, of twelve pages and tabs at two sizes in the weekly run).
- **"1 matches", "1 wickets", "1 stands"** in 44 places on a career's first matches: one shared rule (`counted` on the server,
  `plural` on the pages). `tests/test_small_careers.py` reads every answer of tiny careers; weekly, every test scorecard as
  a career of its own (all 56 clean).
- **"T20Is games"** in six sentences, now "T20I games" (`as_word`).
- A team page's **extras tile** couldn't be worked out while nobody had given an extra away yet.
- **A side that never got to bat** (29 abandoned games on the owner's save list the second innings as 0/0 in 0 overs): it had a
  partnership of 0* that "can't tell who" and lost the partnerships 1–0, the race drew it a line, and the report said it
  "replied with 0/0". Such an innings has no stand any more, in any sum either (`tests/test_never_began.py`).
- The meter said "+6.5 of 5" for a tie settled by a super over (now "of 6½") and "0.2 of the 0.3" under its own +0.25;
  "How to read it" still described the old bars; the bowling card had no team name when only one innings was on the card.
- At the 80% and 70% sizes: "First-class" broke at its hyphen, and the dates under the runs of results touched.
- The scoreboards' sum left out draws; the battery's "75% of the last 5 won" says "3 won, 1 lost, 1 drawn in the last 5
  (75%)", as the share is wins against defeats.

**The new charts' code read through once more (23 December, before the morning message)** found what no test had:
- **A super-over win was still missing from the series score** in sixteen more places than the six put right on 19 December:
  the last series against a side, My team's list of series and the line after a match, the form line, the goals, the season page's series
  chances, the Hall of fame's first series win, the best series in the career's wrap, the badges, the Inbox, the review of a
  series, series history, Series momentum, how series went after winning the first match, which side a series is told from,
  and what a match was worth in its series. On the owner's save 10 of 878 series
  scores were wrong there, 5 of them the result itself. One rule now (`stats.series_score`), and two checks for the whole
  kind in `tests/test_series_super_over.py`: the same tours twice, once with games won in a super over and once with the
  same games won outright, where everything that says a series score must say the same; and the code itself read, where no
  function may count a series by itself (it finds them all in the old code).
- **A series still being played was called "won"** after its first match (the Inbox, My team's list, the form line). It's led
  until it can't be caught ("1–0 up, 2 to play"; "won 2–0, 1 to play").
- **A washed-out one-day match was called drawn** in the series graphic, the series' story and the series history. Each match
  nobody won is now said as what it was. With a scorecard missing, the graphic numbered the cards wrongly and said "still to
  come" for a series that was over; every match has its own place now, a missing one "no scorecard" (`tests/test_web_series.py`).
- **The rank race ignored a rival picked from below the top ten** (West Indies, 13th, on the owner's save). It gets a line of its
  own underneath, with its real place.
- **Who batted together:** where more than three partners fit (2 stands in 100) the words end in "or another". On two lines, the
  names in the partnership chart couldn't be clicked; now they can.
- **The tale of the tape** gave a lead for two figures that read the same ("7.71 v 7.71"); they're level now.

**Still to do:**
1. The deep checks: the owner chooses from `design/CHECK_LIST.md` (61 kinds).
2. The features: the owner chooses from `design/FEATURE_IDEAS.md`.
3. The update to the PC, on the owner's word.
4. Then the owner's own new ideas ("I have more more more better ideas, let's fix this and then move there").

## 31. 23 December: round 9, the 19 picked features, and three rules for the whole site (checklist: design/ROUND9_CHECKLIST.md)

The owner's picks: "N1 N3 N4 / N7 N9 N10 N11 N14 N15 N16 / B1 B2 B3 B4 B5 B7 B9 B10 B11" (each explained in
`design/FEATURE_IDEAS.md`), "Build these and check this deep check", "Lmk how it looks with ss once done"; then, the same day:
"All these ideas come together overall and can be changed for just one format too right or combine 2 together? I want that
logic everywhere in the site"; "the bowlers get bowlers stats only get that done too"; "Knocking on the door seems confusing
which one is in the team and which one should replace him make that easier"; "All the projection and stuff uses data of the
matches I have in store for the year aswell"; "the logos and the country name aren't aligned"; "too much space too big and fix
it"; "If logos seem too small make them big, if they are too big make them small every page".

**The 19 features (a line for each):**

| Pick | Where it is | What it does | How it was checked |
|---|---|---|---|
| N1 Real or luck? | Player page (countries, places, first or second, every opponent, who gets whom out), Teams → Opponents and stages, Player stories, Opponent preview | A mark beside every "best at" and "weakest at": ✔ Real (more than 19 chances in 20, and big enough to matter), could be luck, real but tiny, too early; point at it for the sum. The whole competition is looked at first: when its players don't really differ in something, nobody's is real (`ccstats/realluck.py`, `luckgroups.py`) | `tests/test_round9_luck.py`: innings dealt out at random hardly ever get a real mark, real differences are found, every group counted again |
| N3 The XI lab | Teams → Planner → XI lab; the suggested eleven in Opponent preview opens in it | Any eleven, your squad first, then anybody in the career; the chance moves with every change; what each is worth, the best swap for every place, the chance without them; no keeper or too few bowlers said; how right it has been on seasons it hadn't seen (`ccstats/worth.py`, `server/xilab.py`) | `tests/test_round9_planning.py`: the usual player, an eleven's strength, everybody in every place at once, its edges; the chance beside the ratings' on the owner's save: 64% v 62% in Tests, 62% v 64% in ODIs, 63% v 64% in T20Is |
| N4 Team X-ray | My team; Teams → Squad | Eight jobs ranked against every other side, any formats and seasons ticked; the weakest said, with a way to who could fill it (`ccstats/xray.py`) | every job counted again in three competitions; England's openers in T20Is by hand (26.0, strike rate 157.8, 4th of 11) |
| N7 Bat or ball | My team, Teams → How they win, every match page | Which was behind each win and defeat, over a season and the career (`ccstats/batorball.py`) | counted again; England's three last series and the career by hand |
| N9 The captain's handbook | Insights | 10 to 13 rules in plain words, each with how sure it is and how many matches it rests on; those not proved yet say what's missing (`ccstats/handbook.py`) | every rule counted again in four competitions |
| N10 Best stretches ever | Leaders → Records; a line on the player's page | The best 20, 30 or 40 innings in a row, everyone or one team | counted again innings by innings |
| N11 New faces since you last met | Opponent preview → Match plan | Who has come in and gone since, and how good the new ones are | counted again; Ireland on the owner's save by hand (11 new, 7 gone) |
| N14 Since the last World Cup | My team | The record since, against each side, and which jobs are settled; league sides since the last final | counted again; England's 26–25 by hand |
| N15 The world map | Teams → Opponents and stages | Each country (or town, for leagues) in the colour of how often they win there; click for the matches | counted again, home nations and the West Indies too |
| N16 The great race | Leaders → Rankings | The most runs or wickets as a race: play, pause, slide; everyone or one team | counted again season by season |
| B1 The predicted result knows your XI | Opponent preview | A step for the two elevens, and who moves the chance most | each step adds up; past days' chances know nothing later |
| B2 What usually happens next | Insights → Is the form real?, the Inbox's selection alerts | After every slump and purple patch like this one, the next ten innings | counted again by the definition, innings by innings |
| B3 Who gets whom out | Opponent preview (head to head, match plan), Fixtures' key battles, Batter v bowler, player pages | How often beside how often would be usual, and the mark | every pair counted again; every line of the match plan too |
| B4 Best pairs to bat together | Teams → Planner → Partnerships | The stand to expect from every two of the side, also those who never batted together | counted again |
| B5 The chase knows the time left | Insights → Chase calculator | The overs left as a third number in a multi-day match: win, draw, defeat | what it says is what happened, on matches it hadn't seen; more runs, less time or fewer wickets never help |
| B7 Scouting that checks itself | My team → Scouting | What a domestic average turns into, how past call-ups did against what was expected, how new players start | every call-up counted again |
| B9 A real bowling plan | Teams → Planner → Bowling plan | New ball, first change, every over, and what it should cost | the plan can be bowled: nobody over the limit or twice running |
| B10 Knocking on the door | Teams → Planner, and wherever a change is suggested | Changes as cards, OUT (in the team now) → IN (should replace them); only players still playing, domestic ones too; records settled towards the usual | every change makes the side stronger, and the XI lab says the same |
| B11 Under pressure | Player stories | Who scores when the side is in trouble, the best rescue innings, big games, who carries the team, who bounces back, in one place; the old addresses still open | counted again |

**The three rules for the whole site** (now in CLAUDE.md):
- *Overall, one format, or any together, everywhere* (`ccstats/together.py`, `togetherwhole.py`): each competition against its own usual, then added
  up. One at a time only where mixing would be wrong, and the page says why. `tests/test_together.py` opens every page and tab every way; the list of
  every page is `design/FORMATS_LIST.md`.
- *Bowlers get bowling stats only* (`ccstats/whatfor.py`): one rule says what a player is in a side for; `tests/test_in_their_own_terms.py` reads every
  table of every page for a bowler judged by runs or a batter by wickets.
- *Every projection counts the matches still to come* (`ccstats/ahead.py`): how many, against whom, where, in which format; with nothing in the
  schedule, last season's number, and it says so. `tests/test_ahead.py`.

**The layout of every page** (`web/src/bricks.ts`, `kit/even.tsx`, `kit/sizes.ts`, `Halves` and `useCut`): boxes fit together like bricks, long lists start
short, a table whose words fill less than half of its box stands in two halves side by side, the record books two by two, one logo size for each kind of
place, logos and names in straight lines. `tests/layout_rules.js`, `align_rules.js` and `fit_rules.js` look at every page, folded parts opened too.

**Found and put right in the last checks (23 December evening and 24 December):** the preview and the Planner answered for another format than their address said; a
bowler stood among batters (and the other way round) in five lists of the preview and the match plan; the kept answers had not been noted again since 1 December, so
no new page was among them, and nineteen tabs were opened by no browser test (now a test for both); a saved picture's words turned at another place than the page's on
Windows; a count of one said as several ("the 1 games with a winner": every count goes through one helper, and `tests/test_words.py` reads the code for it); a
bowling plan that took eleven wickets. Every page's opening time is saved in `design/SPEED_TIMES.md`.

## 32. 24 December: the owner's 70 picked charts, and the site's own ratings put right

The owner: "Team xray needs a new chart / Like this if u want to redesign more charts we can do it rn", "We can redesign all left charts too idm", "Finish the features.
Push that and then so these charts"; and, of the numbers: "Logic test of numbers such as match rating z excitement ratings etc etc ... try to fix their logic to be
more realistic towards real cricket", "Okay if u feel this logic is good move on to the features and finish it".

**The charts.** 40 old charts drawn again as pictures, 141 ideas, 70 picked (`design/chart-ideas/README.md`: the ideas, the picks word for word, and for each pick where it
is on the site and the test that holds its numbers). The rules every one of them keeps:

| Promise | How it is kept | Checked by |
|---|---|---|
| Overall, one format, or any together | each competition against its own usual first, then added up by what the figure is out of there (`teamlook.against`, `deep.fair_index`, `batterlook.usual`, `storylook.worth`) | `tests/test_team_charts.py`, `test_player_charts.py`, `test_insight_charts.py`: a side or a player who is exactly average in every format reads level in any mix of them |
| Bowlers by bowling, batters by batting | `whatfor.jobs` decides who is on a chart and what is said of them | the same tests, and `tests/test_in_their_own_terms.py` |
| What a good or a bad position is goes by the format (28E: "varies with format fix that") | every score at the fall of each wicket in that competition, in four equal quarters (`ccstats/walkin.py`) | `test_what_is_a_good_position_is_each_formats_own` |
| Three lines under every chart, and none blank | `styleguide.lines`; a sentence of its own over them (`tell`) | `tests/test_small_careers.py` (a career of one match), `tests/test_frozen.py` |
| Real, or could be luck | a difference is only called one beyond what luck alone gives (`beyond_chance`, two standard errors, or the exact sum) | `test_a_word_for_more_than_usual_needs_more_than_luck`, `test_a_trend_is_only_called_one_when_the_seasons_really_go_somewhere` |
| Your team gold, the other side blue, good green, bad red, never colour alone | `useInks`, `Gap` (`web/src/kit/boards.tsx`) | `tests/test_colours.py`, and the pictures |
| Nothing lost | the old numbers stay in a fold under the new picture where it doesn't show them all | `tools/nothing_lost.py` |
| The analysis ones have their place | Insights → A side up close (17B, 17D, 19C, 20D, 21H, 22E) and A player up close (23D, 28G, 29D); 51C beside 51A | `tests/test_web.py` opens both |

**The ratings** (`design/ratings/README.md`: what each number was, what it is, and the trials behind it): the match rating, the win chance, a player's points in a match, the
marks out of 20, the arrows for form, the team ratings, and eight smaller ones. Tried on 29 famous matches and on the owner's 5,365.

**Found and put right while building them:** with formats ticked together a side was set against the average side unfairly; a draw counted against the home side in what home
is worth; the chance before each of a side's matches took ten seconds (now 1.5, to the last decimal the same); "balls for every six" left out whoever had none; ten charts had a blank
second line on a small career; a number sent to a page could be drawn a hundredth out; "5 First-classs in a row", "a 8% chance", "the best of the 1 Tests here" (each with a check for its
whole kind).

## 33. 24 December: the speed work, and the site that checks its own numbers

The owner: "Finish speed test nicely get it as fast as losst" [possible], "Bring it as low as low as u can", "Don't aim , see how long it goes , be time less but make it as fast as u can the
pages", "ensure that asap i open the site all the site all the numbers load so after 4-5 mind waiting ... evrything loads instant", "My team evrything related to the team I'm playing must be loaded
first all my players all domestic of the country I'm playing"; and "Does this have a number check which checks the numbers and if incase they don't match it finds the error and fixes it ?", "Not
weekly when the site doesn't have any work like no scorecards and no calculation let it check the site nicely", "And make it write what's the error so u can fix it when I paste the ss".

**What was built** (the times: `design/SPEED_TIMES.md`):

| Promise | Where | How it is held |
|---|---|---|
| Your team, your players, every page about your team, your country's cricket, then the rest | `server/readyplan.py` | `tests/test_ready_order.py`: the order, and that no step is left out |
| Every core of the PC works on it, each staying with the competition whose sums it has just made | `readyplan.Queue`, `server/warmers.py` | the same tests; `test_speed.py` with real helpers |
| Every sum is worked out once, for each competition by itself, and kept until that competition has a new match | `ccstats/keep.py` (`by_matches`, `by_groups`, `lessons`) | each quick sum set beside the plain one on made-up careers (`test_quick_sums.py`, `test_bygroup.py`, `test_extras.py`) and on the owner's career |
| After a new match only what it changed is worked out again; the other pages are carried over as they are | `playerpage.rests_on` (players), `server/pagerests.py` (the site's pages) | only pages shown to rest on nothing else are carried (`CARRIED`; the rest say why not in `ALWAYS_AFRESH`): `tests/test_carried.py`, and `tools/deepcheck/carried_pages.py` on the owner's career: hundreds of matches coming in at once, 1,767 pages carried over and worked out afresh, not one letter different |
| A batch of cards at once, as they really arrive (28 of them in the owner's career, up to 976 cards, 170 in the middle one) is quick too: My team is made beside the news of the matches, not after it; the news goes through each player's own innings once (22 s for 233 matches, now 3); and a page goes by what was *learnt* from the whole career, not by how those matches are written (more cards of a season give the earlier ones its new name, "2036/37" for "2036", and every page of the site was worked out again for it) | `ccstats/alerts.py`, `races.won_in`, `players.milestones_reached`, `keep.learnt`, `app.watch_loop` | `test_stage4_alerts.py` (each beside the plain way), `test_carried.py`; the alerts of 12 real batches for 3 and for 6 sides, 2,190 of them, word for word the same; `tools/deepcheck/batches.py`: the career grown batch by batch, every answer the program holds beside the same answer from a program that starts from nothing |
| Matches that arrive while the site is still busy with the last ones, as they do when you play (a batch is saved in ten to twenty bursts over several minutes): each burst is seen at once and read on its own, your open pages are told straight away, My team comes first, the news of it ("New record!", the alerts) is put together by a helper beside it, what was going on for the career as it was stops, and nothing piles up in memory or on the disk | `app._round`, `app._hold`, `app._stop`, `keep.wanted`, `keep.let_go`, `keep.tidy`, `site.untold` / `news` / `told`, `Watcher._untouched`, `app._short_turns`, `Career.read_ahead` | `tests/test_midway.py` (19 tests, five of the old faults shown to fail them), and `tools/deepcheck/hurried.py` on the owner's career: a real batch with its real pauses, a robot opening pages meanwhile, the program killed on the way, and every answer at the end the same as from nothing |
| What you'd pick next opens at once as well: My team with each of its formats, Opponent preview against the sides in your schedule and the ones met last (every format, every tab), your last ten matches, every competition's earlier seasons | `readyplan.stages` (the last three in the background, after the site says ready) | `test_ready_order.py` |
| And it is looked at again on the PC | `server/quickcheck.py`: after each match, My team, some players and six carried-over pages worked out from nothing on a spare core | a difference throws the saved work away and is noted in Settings → Problems |
| The site checks its own numbers whenever it has nothing to do | `server/numbercheck.py`, with a counter of its own that shares no code with the site's (`ccstats/secondcount.py`) | `tests/test_number_check.py`; on the owner's career every figure of 5,365 scorecards, every side's record, every record book and the players' pages |
| It steps aside at once for any work, carries on where it was, starts over when a match comes in | `app._nothing_to_do`, `numbers.json` in the career's folder | the same tests |
| What's wrong is put right if it was only saved wrong, and otherwise said in one line: the page, who, the format and season, which number, what the site says, what the scorecards say, which scorecard | Settings → Problems | the same tests, with a mistake put in on purpose |

**Found and put right on the way:** the Hall's Firsts went through the matches in the order of their own codes, not the order they were played (the first ODI total of 300 was shown as one of
November 2027; it was in July 2026; the first 200 in a T20, 500 in a Test, chase of 300 and side out for under 100 could be wrong the same way); the team's logo beside each player's name was
remembered by the career's place in the computer's memory, which the next career (after two names were joined on Data check) could be given again; after the saved work was thrown away a wrong
page came straight back from memory; eight tabs that look at other competitions too would have kept an old number after a match elsewhere (found before it went out, by comparing). Two more, found by writing the tests: on a PC that lets no helper program be started, getting ready after a new
match would have stopped at 515 of 585 pages and waited for ever (never in an update); and a slow page whose parts were all there was sent as finished while the last touches were still being put to
it.

**And from testing it the way matches really arrive** (24 December, evening; the owner: "take as long as u want"). One real batch of 233 matches, with the pauses it had: before, the last one was
in after 32 to 79 seconds and My team new after 60 to 107, with 7.6 GB of memory; now 6 and 26 seconds with nobody looking (18 and 39 with My team open in a window), and 6.5 GB, the program and its three helpers together. What was wrong: every file in the Scorecards folder was looked at
one by one every two seconds, and beside a page being worked out each had to wait its turn (25 seconds instead of a fiftieth of one); the round before stopped the new round's helpers; pages for the
career as it was went on being worked out; every state of the career since the last save stayed in memory; the kept sums had no limit on the disk; a schedule changed midway, an upload or a restored
backup left the pages not got ready. Two that could lose something, both there for a long time: a match that came in during the few seconds a Data check change takes was undone by it and never read
again (careers are now changed one at a time: `site.changing`), and a host you picked, or an alert already said, while new matches were being read could be put back as it was (`CareerStore.YOURS` now
has everything you can change).

**One wrong number, found by comparing every answer after such a batch with the same worked out from nothing** (15,516 the same, 40 not, all of one kind): a past season's match impact on a player's
page was kept under that season's matches only, though it goes by the competition's usual pace, which every new match moves a little: 144 where it should have said 145. (In the version of the
morning too.) Read by eye it had been passed as right, so now every sum that is kept and used again is worked out afresh and set beside it: on that batch 5,658 of them, of 37 kinds, all right but
that one (`tools/deepcheck/kept_sums.py`), and with two made-up years in the tests (`tests/test_kept_sums.py`).

**And with a window open, as it is when you play** (24 December, late evening, found while the last times were taken): My team was new 8 seconds after a match was in when nobody was looking, but
28 when its page was open: the list of every step to do was put together beside it, and the open page's own questions, twice a second, went through every match again to see which team played last.
Now the page you have open is worked out on its own and the rest is laid out once it's there (`yours_first` in `server/app.py`); the helpers begin meanwhile on what every match changes, whatever it
is (`readyplan.always`: the news, the list of players, the Inbox, My team's formats, Scouting); and those questions are answered once for each state of the career. The bar says it's busy before any
page hears of the matches (each asks at once how far it is, and when that said "ready", not again for half a minute). Tests: `tests/test_midway.py`, `test_ready_order.py`, `test_bygroup.py`; the
hard run (`tools/deepcheck/hurried.py`) keeps a window open the way a browser does. `tools/open_times.py` times every page in the browser, from the click until it's whole.
