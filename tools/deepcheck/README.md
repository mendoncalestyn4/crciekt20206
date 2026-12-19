# The deep check's tools (design/DEEP_CHECK_PLAN.md)

Each reads a career or a folder of scorecards given on the command line; none holds any of the owner's data.

- `pages.py`: the page addresses to open for a career (every page of Settings → All features, each big competition's
  main pages, and a wide spread of players, teams, previews and matches). `fpaths.json` comes from
  `web/src/features.ts` (`make_fpaths.sh` makes it again).
- `soak.py`: the week-long run (check 13): matches arriving every few minutes while a robot browses; picks up where it
  was after a restart; `summary.json` and `problems.jsonl` in its work folder.
- `shots.py`: a picture of every page (`take`), and two sets compared pixel by pixel (`compare`) (checks 21 and 26).
