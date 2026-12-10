# Cricket Captain 2026 Stats Pack

Your own stats site for Cricket Captain 2026. It reads the scorecards the game saves and turns them into
leaderboards, player and team pages, head-to-heads, records, rankings and more. New matches appear by themselves
while you play.

International matches are grouped by format, like real career records: every Test (series and the World Test
Championship Final) is in **Tests**, every ODI (series, World Cup, Champions Trophy, Asia Cup) in **ODIs**, and
every T20I in **T20Is**. Everything else stays separate: IPL, T20 Blast, The Hundred, Ranji Trophy, each County
Championship division and so on never mix. Wherever formats can be shown, tick boxes let you count any of them
together (Tests + ODIs, say); each is compared with its own format's average.

Everything runs on your own PC. Nothing is uploaded anywhere.

---

## Install (once, about 2 minutes)

### 1 · Turn on scorecards in the game
In Cricket Captain 2026: **Options → Autosave scorecards → On**. The game then saves every match you play to
`C:\Users\<you>\AppData\Roaming\Childish Things\Cricket Captain 2026\Scorecards`.

### 2 · Get the Stats Pack
1. Download the newest **Cricket-Captain-Stats-Pack-….zip** from the **Releases** page of this project on GitHub.
2. Right-click it → **Extract All…** → pick a folder, e.g. `Documents\Stats Pack program`.

Nothing else to install: no Python, no browser set-up.

### 3 · Start it
Open the **Cricket Captain Stats Pack** folder you extracted and double-click **`Cricket Captain Stats Pack.exe`** (keep the whole folder together). It opens in its own window in a couple of seconds.

- If Windows says **"Windows protected your PC"**, click **More info → Run anyway** (the program isn't signed, so
  Windows asks once).
- Only one copy runs: opening it again brings the open window forward.
- Closing the window closes the program (after a minute, once everything is saved).

Tip: right-click `Cricket Captain Stats Pack.exe` → **Send to → Desktop (create shortcut)**.

### 4 · Connect your career
The first time, the site asks for your career: your Scorecards folder is usually found for you (if not, pick it),
give the career a name (e.g. "India save") and start. Every match already in the folder is read, and from then on
each new match appears by itself while you play. More careers, uploads and career files are under
**Settings → Careers**.

It then asks **which teams you play as** (a country, a franchise, a county, or several). Every page opens on your
team; change them any time under **Settings → Your teams**.

---

## Using it

The **menu on the left** has every section; **search** (top right, or **Ctrl K**) jumps straight to any player,
team, competition or match. Click any player's name, in a table, a sentence or a chart, for a menu of their pages.
Click any match to open it.

| Section | What it's for |
|---|---|
| **My team** | Your season at a glance: record in each format, the latest result and what changed after it, your next match, squad depth (who starts, who's next, who's waiting to come in), milestones and records in sight, headlines, rivals. Tabs for **Scouting** (players struggling, and who could come in) and **Selection** |
| **Inbox** | Messages as you play: results, milestones reached and close, records, players knocking on the door, series scores |
| **Players** | One player in full, in four tabs (Overview, Batting, Bowling, Story): every competition side by side, batting and bowling tables (boundary runs %, boundary balls %, balls per dismissal …), form, danger zones, the conversion funnel, how they respond (after a failure, starting a series, a first season, early and late in a season), match impact, rank over time. Filter any record by **series** and **opponent**. Also: **Compare players**, **Player stories** (milestones, heroes in defeat, pairs, upsets, fastest to, badges, batter v bowler, clutch, bouncing back, series starters, settling in …) |
| **Matches** | Find any match: the summary with both teams' logos, the full scorecard, wicket by wicket, a written report, the win chance after every wicket, the best games you've played |
| **Teams** | One team's record (overall, home or away): how they win (and how comfortably they chase), the season, the squad, eras, then and now; **Team vs team**, the **Opponent preview** (with your best XI against them), the **planner**, **rivalries** and **team leaders** |
| **Seasons** | Each competition's tables, brackets and series, the **Tournament** tab (best player, batter, bowler and all-rounder, every team ranked, the best pairs), the title race, the season calendar (April to March), the season review and the honours board with trophy cabinets |
| **Fixtures** | Your schedule: add series and tournaments with pickers or by typing, change or delete them, and see your chance in every game to come, series previews, the World Test Championship race, milestones within reach and season goals. A match you play that isn't in the schedule is added by itself |
| **Leaders** | **Stat by stat** (any stat, any competitions, seasons, teams, positions and results, with the average shown), the **record books** with record timelines, the **Hall of fame**, the **rankings** (marks out of 10, team ratings, rankings history) |
| **Insights** | The score to aim for, a chase calculator, home advantage, season by season, breakout players, innings by innings, career arcs; and **Analytics**: runs above expected, fair averages, what wins games, luck, match-winners, style maps, boom or bust, is the form real, bat or bowl first |
| **Settings** | Careers, your teams, backups, logos, colours and problems; **Data check** (below) |

Under every chart, **What it is**, the best of it and **What it's for** read it for you. Hover any number made from
others (an average, a strike rate, an economy) to see the sum it comes from.

**Format rules:** every figure uses the bar that fits the format. A big score is 50 in T20 and ODIs and 100 in Tests;
a haul is 3 wickets in T20, 4 in ODIs and 5 in Tests; close games, thrashings and good starts are measured the same
way. T20 batting is judged on fifties.

**No fielding:** catches, stumpings and run-outs aren't shown or counted anywhere (the scorecards often can't say
who took them).

**Latest** always means the match you played last (from when the game saved the scorecard), not the date printed on
it: the game saves some scorecards dated months ahead.

**What the scorecards can't tell us:** there's no ball-by-ball detail, toss, captains or ages, so there's nothing on
dot balls, who scored off which bowler or the toss. Partnerships name both batters only where the scorecard leaves no
doubt. A wicket printed with a name two bowlers in the match share (*b Smith* with two Smiths bowling) counts for
neither: each one's own figures are right, and the match page says so.

**Your team's colours:** play as a national side and every page takes its colours (India: a light-brown menu on dark
blue; England: navy on light blue; Australia: dark green on yellow …). All 31 national sides have colours; with no
national side, the site has its dark night look.

---

## Data check

**Settings → Data check** starts with a short list of what needs you, and explains each one:

- **Shared names:** two players the scorecards print the same way are kept apart by themselves when it's certain
  (two teams in one competition and season); names that played for teams of two countries are listed for your click
  (*Keep apart* or *One player*).
- **Player with two names:** names that may be one player (a near spelling, a missing initial, a move between
  teams), each with why. Only pairs beyond doubt are joined by themselves; the rest wait for your click.
- **Games left out:** games from an earlier playthrough of a season, and any scorecard the game printed impossibly.

Nothing changes unless you click (or it's beyond doubt), you see what a change does to the numbers first, and every
change can be undone under **Your changes**.

## Competition and team names

The Stats Pack knows every competition and team in Cricket Captain 2026 by the game's own names ("20 Over Trophy",
"FC League") and by the real names ("T20 Blast", "Ranji Trophy"). A competition is one competition whichever name
its scorecards print. Where two countries' competitions share a name, each country's is kept separate.

**Internationals** include every national side in the game, associates too. **World XI** games and **tour games**
(a country against a side that isn't one) have their own competitions and never count in anyone's Test, ODI, T20I or
domestic record.

**Renamed something yourself?** Keep your copies of the game's name files (`editcompnames.txt` and
`editteamnames.txt`) in the *Cricket Captain 2026* folder that holds your Scorecards folder. The Stats Pack reads them
when it opens your career, and again whenever they change.

## Team and competition logos

Your logos are built into the Stats Pack, so they always show. Each team's emblem and each competition's logo
appears in headings, tables, scoreboards, fixtures and match pages; the IPL, Hundred, Big Bash and international
logos are drawn in the look picked for each so they read on the dark pages. A team with no picture shows no logo,
never someone else's.

Change a picture in the game and the site uses yours at once: it looks first in the folder you choose under
**Settings → Logos**, then in your game's folder (`editor\emblems` and `editor\complogos` with their two lists), then
the Steam install folder, and last the built-in ones.

## Rain, ties and declarations

The scorecards never say "rain", but a shortened game gives itself away: an innings stopped short of its overs
without being bowled out, a margin the scores don't give (the rain rule, shown as "(DLS)"), a chase won below the
other side's total, or an abandoned game. Such games are marked on the match page and left out of par scores, the
score to aim for and win chances. Net run rate follows the ICC's rules. A game abandoned before a ball was bowled is
nobody's match (it stays a game in the results and the table).

A tie settled by a super over counts as a win for the side that won the super over in the tables, as the
competitions count it, though the match itself was a tie. An innings that ended with two batters not out, before the
last innings, was declared.

## Replayed a season?

If you reload a save and play part of a season again, the game saves each replayed match over its old file, but a
match with different teams gets a new file, so the old one stays in your Scorecards folder. The Stats Pack spots these
from when each file was saved and leaves them out of every stat. They're listed on **Data check → Games left out**,
where you can count any of them again.

## Your data is safe

- Careers are saved in **`Documents\Cricket Captain Stats Pack`** (your own Documents folder: OneDrive's, if it keeps
  your Documents), not in the program folder, so updating the
  program never touches them.
- A **backup** of every career is made automatically once a week (the newest 8 are kept), and before every update.
  **Settings → Backups** restores one; restoring backs up your current state first, so you can always undo it.
- Deleting old scorecards from the game's folder never removes matches from your career.
- **Settings → Careers** downloads a career file (every match and your choices in one file), e.g. to move to
  another PC.

## Updating

When a new version is out, the program says so when it opens (**Update ready: what's new**). One click backs up your
careers, updates and reopens on the same page. Every scorecard is read again with the new version, so fixes to how
scorecards are read apply to matches you already have.

## If something goes wrong

| Problem | Fix |
|---|---|
| Windows says "Windows protected your PC" | Click **More info → Run anyway**. |
| New matches don't appear | Check **Autosave scorecards** is on in the game, and that **Settings → Careers** shows the right Scorecards folder. |
| A logo is missing | The game has no picture for that team (Namibia and Herat, for example): add one in the game. |
| A box says something couldn't be shown | The rest of the site still works. **Settings → Problems** lists what went wrong, to send so it can be fixed. |
| The window doesn't open | Wait a few seconds and double-click `Cricket Captain Stats Pack.exe` again (it brings the open one forward). |

---

For developers: `pip install -r requirements.txt` (and `npm install` in `web/`), then `python -m server`; the
website is built with `npm run build` in `web/` into `web/dist`, which is committed. Tests: `python -m pytest`.
The program is built on GitHub's Windows machines (`.github/workflows/program.yml`, `tools/build_program.py`).
