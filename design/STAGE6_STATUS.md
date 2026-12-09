# Stage 6 status (kept up to date while building, so a machine reset loses nothing)

## Done (9 December)

**Sizes (B):** the site at 90% with a choice in Settings (100/90/80/70), the logo sizes the owner picked per place,
logo rooms growing with them and a gap beside each, chart hover right at every size, and no words smaller than about
12 pixels on screen (a check on every page in the browser tests). Pushed (c22cb97).

**Speed (A), so far** (times on a copy of the owner's career, 5,796 matches, this 4-core machine):

| What | Before | Now |
|---|---|---|
| Opening a career with nothing kept (a first start) | 27.5 s | 13.5 s (cards read on all cores) |
| Opening it after an update that doesn't change how cards are read | 27.5 s | under 2 s (the ready copy kept) |
| My team after one new match | 7.8 s to take it in + 52.8 s | 7.1 s + 25.9 s whole; its first tiles at once (below) |
| A player page after one new match | 32.7 s | 21.5 s whole; its tabs at once |
| My team on a fresh start, in the browser | blank for the whole time (102 s found while checking) | first tiles 1.5 s, whole 36 s |
| Series marks / honours / series games / net run rate | 12.7 / 11.4 / 7.2 / 6.4 s | 3.3 / 1.5 / 1.1 / 0.3 s |
| League tables (12 competitions) / patterns / headlines | 11.9 / 7.3 / 2.7 s | 3.3 / 1.5 / 1.5 s |
| Partnerships, first start | 13.6 s | 3.3 s (all cores) |
| Player-of-the-match headlines (500) | 3.0 s | 0.5 s |
| The list of player names (asked by every page) | 102 s under load | instant |

Every one of these checked old code against new on the owner's career: exactly the same answers.

Built:
1. Saved work kept across updates: each saved sum stamped with only the code it uses (`ccstats/keep.py`
   `version_of`, the program carries each module's stamp in build.json); the read-in cards, the ready copy and the
   heavy sums (honours, marks, rankings, Hall, excitement) kept on disk per career.
2. The page you open goes first: the getting-ready already waits while a page is asked for; now also while a page
   sent in parts is still filling in, and the inbox and the Data check line are worked out beside the page instead
   of holding it up. Two pages asking for the same sum wait for one answer instead of working it out twice.
3. The slowest sums quicker (the table above).
4. Pages shown at once (`server/progress.py`): My team and the player page come with their first parts in about a
   second, each tile still being worked out saying "Working it out…" until its numbers are final; the browser asks
   again every half second. The inbox shows whole once every team's news is in.
5. Cards (and new innings' partnerships) on all cores (`ccstats/cores.py`, `ccstats/readcards.py`).

Found and fixed on the way: a competition's groups that started on the same day came in a different order at each
start (`tests/test_group_order.py`).

## Next
- Full tests on all of the above (running), then commit.
- Step 6 (smaller answers: `$S/probe/sizes_api.py` measures each page's answer), step 7 and the long-run slowdown
  (`tools/deeptest/deep8d.py`, now timing pages whole and when first on screen).
- More of step 3 on what's still slow (the player page's shared sums, the inbox, taking a new match in: 7 s).
- Then the notes (C) and the final checks (D).
