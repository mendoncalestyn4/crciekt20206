# Where it stands: 31 December, about 10:00 IST. Read this first when resuming

The code hasn't changed since **24b8650** (what came after it is notes and one unfinished tool). On the owner's PC: 2026.12.24.258. Nothing below is mended yet.
All by Claude alone, no helpers. One update at the end unless the owner picks two (asked on 31 December, no answer yet).

## The order
1. **Two players of one side printed the same way** (below): wrong numbers, first.
2. **The faults seen by eye**: `look31.md` (1-112; `!!` = wrong or misleading figures, do those first). Together, each at its root with a test; whole kinds get a rule in `tests/layout_rules.js` / `tests/align_rules.js` or a counter. Then the web built, the changed pages looked at again, every test, `finds.md` from 502.
3. **GitHub's runs** (below): read, mend.
4. Checks still open: 39, 55, 60, 61, 75, 76 (`README.md` here has the table).
5. The last round: every test (also the weekly ones), a 20-season career, Windows, every counter, What's new, one update, one summary. Everything run before the mends runs again.

## 1. Two players of one side printed the same way
- `ccstats/loader.py`: `_batting_raw`, `_bowling_raw`, `_namesakes`. When both play, the lower in the order gets " (2)". When only ONE of them plays, the card always counts for the first: so the two get mixed.
- Counted on the real career: 28 names of a side, 277 matches with both, 1,613 with only one of them. India's most-used bowler is one of them.
- The plan: a label for each match of such a name (who it is), made from all of that side's matches: where they bat, how much they bowl, the format, and when. The plain name goes to the one with more games when both first played together. The labels go into `_batting_raw` / `_bowling_raw`, into the key of `_ROWS`, `_JOIN_ROWS`, `_SPLIT_NAMES`, and to fielders; `_award` follows. Same answer whatever order the matches come in (check 66). Listed on Data check, with undo. The counters (`tools/deepcheck/truth.py`, `ccstats/secondcount.py`, `ccstats/readback.py`) must follow.
- First tries: `namesakes_try.txt`. Tested by taking two differently named players of one side and pretending they share a name (300 pairs): **82% of their lone matches put right, against 57% the way it is now; worse than now in 14% of the pairs. Not good enough yet.**
- Still wrong in the tries: a player who bats lower in one format than another is cut in two; Tests between two one-day games go to the wrong one. Ideas: a chain for each format on its own; no split in a format where the two were never seen together unless one is clearly a bowler and the other clearly a batter; a cost for a player "seen" years away from any sure match; leave alone what isn't clear, and say so on Data check.

## 3. GitHub's runs (made-up careers; `gh api repos/{owner}/{repo}/actions/runs/ID`; `bash tools/deepcheck/farm.sh get ID FOLDER`)
Of this morning, on 24b8650: again31, wild31, edge31, hard31 found something (not read yet); hclick31, half31 clean; mut31 running. Tests on Windows and the program build: passed.
Queued at 09:55 IST: the other sixteen.

- again31 52894986935
- wild31 52894997046
- edge31 52895006982
- hclick31 52895017157
- half31 52895027108
- hard31 52895037358
- mut31 52895047623
- count31 52899089785
- clicks31 52899099697
- halfnew31 52899109042
- eye31 52899118765
- long31 52899128248
- heye31 52899137796
- win31 52899147572
- lin31 52899157018
- weekly31 52899166659
- press31 52899175901
- sense31 52899186920
- odds31 52899198473
- onein31 52899209873
- read31 52899221049
- reopen31 52899231827
- stay31 52899242255

## Also open
- `tools/deepcheck/oldversions.py` (55): `stop()` must bear a program that's already gone (ProcessLookupError); "a note not shown" five times: is it the tool asking the wrong place (`server/app.py`, the match's `note`) or a real loss? Then a set of it on Windows.
- Check 66 (matches batch by batch) runs on the machine here: batches 13 to 15 done; 13 had 16 answers and 15 had 1 "only in the grown one", 13 had 1 not ready: look at those.
- A road-to-the-trophy box too wide at 1280x633 at 1.5, size 90 (13 in `look31.md`).
- The evening note for 31 December isn't sent yet.
- The real career lives only on this machine, never here: if the machine is lost, the owner's zip is needed again for the checks on it.
