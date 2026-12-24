# The deep check's tools (design/DEEP_CHECK_PLAN.md)

Each reads a career or a folder of scorecards given on the command line; none holds any of the owner's data.

- `pages.py`: the page addresses to open for a career (every page of Settings → All features, each big competition's
  main pages, and a wide spread of players, teams, previews and matches). `fpaths.json` comes from
  `web/src/features.ts` (`make_fpaths.sh` makes it again).
- `soak.py`: the week-long run (check 13): matches arriving every few minutes while a robot browses; picks up where it
  was after a restart; `summary.json` and `problems.jsonl` in its work folder.
- `shots.py`: a picture of every page (`take`), and two sets compared pixel by pixel (`compare`) (checks 21 and 26).
- `batches.py`: the career grown the way it really arrived, one batch of cards after the other; after each, every answer
  beside the same answer of a program that starts from nothing (checks 62 and 66).
- `hurried.py`: one of those batches with the pauses its cards really had (ten to twenty bursts over several minutes), so
  most of them arrive while the site is still busy with the ones before; a robot opening pages meanwhile, the program
  killed on the way when asked; how long everything took, the memory, and the same comparison at the end.
- `kept_sums.py`: whether every sum kept from before new matches is what it is when it's worked out again with them in, for
  every page of a career (`tests/test_kept_sums.py` does the same with two made-up years).
