"""Check 6, the order never matters: the same cards read in another order, or in random bunches one after the other, make exactly the same career, table by table.

    python tools/deepcheck/order.py HOME [--times=2] [--bunches=6] [--seed=1]"""

from __future__ import annotations

import os
import random
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]
os.environ["STATS_PACK_LOUD"] = "1"
TABLES = ("matches", "innings", "batting", "bowling", "fielding", "fow", "problems", "corrections", "guesses", "auto_joins", "auto_splits", "leftovers")


def main() -> None:
    import pandas as pd
    from ccstats.loader import Career
    from truth import load
    a = dict(x[2:].split("=", 1) for x in sys.argv[2:] if x.startswith("--"))
    c, rnd = load(sys.argv[1])[0], random.Random(int(a.get("seed", 1)))
    files, bad = [(s, t.encode()) for s, t in c.texts.items()], 0

    def same(x, what: str) -> int:
        n = 0
        for t in TABLES:
            one, two = getattr(c, t).reset_index(drop=True), getattr(x, t).reset_index(drop=True)
            try:
                pd.testing.assert_frame_equal(one, two, check_like=False, obj=t)
            except AssertionError as e:
                n += 1
                print("  ", what, t, " ".join(str(e).split())[:300], flush=True)
        return n
    for k in range(int(a.get("times", 2))):
        rnd.shuffle(files)
        x = Career.build(c.name, files, c.fixes, times=dict(c.times))
        bad += same(x, f"another order {k + 1}")
        cut = sorted(rnd.sample(range(1, len(files)), min(int(a.get("bunches", 6)) - 1, len(files) - 1)))
        y = Career.build(c.name, [], c.fixes)
        for lo, hi in zip([0, *cut], [*cut, len(files)]):
            y = y.add_files(files[lo:hi], {s: c.times[s] for s, _ in files[lo:hi] if s in c.times})
        bad += same(y, f"in {len(cut) + 1} bunches {k + 1}")
    print(f"{len(files):,} cards, {2 * int(a.get('times', 2))} ways to read them, {len(TABLES)} tables each: {bad} different")


if __name__ == "__main__":
    main()
