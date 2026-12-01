"""Deep test step 7a: the career built up one scorecard at a time (the last N cards of the save, in the order the game
saved them, each added on its own as the program does while you play) ends exactly equal to reading every card at
once: every table, the games left out, the automatic splits and joins, the problems.
python -I deep7a.py <save folder> [N]"""
import sys, os, time
sys.path[:0] = ["/home/user/crciekt20206"]
from pathlib import Path
import pandas as pd
from ccstats.loader import Career
root = Path(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 300
cards = sorted((root / "Scorecards").glob("*.txt"), key=lambda p: (os.path.getmtime(p), p.name))
whole = Career.build("Save", [(p.name, p.read_bytes(), os.path.getmtime(p)) for p in cards])
c = Career.build("Save", [(p.name, p.read_bytes(), os.path.getmtime(p)) for p in cards[:-n]])
t = time.time()
for i, p in enumerate(cards[-n:]):
    c = c.add_files([(p.name, p.read_bytes())], times={p.name: os.path.getmtime(p)})
    if (i + 1) % 50 == 0:
        print(f"{i + 1} of {n} added, {time.time() - t:.0f}s", flush=True)
probs = []
for name in ("matches", "batting", "bowling", "innings", "fow", "fielding", "leftovers", "auto_splits", "auto_joins",
             "problems", "guesses", "corrections"):
    a, b = getattr(whole, name, None), getattr(c, name, None)
    if a is None and b is None:
        continue
    try:
        a = a.sort_values(list(a.columns[:3])).reset_index(drop=True) if isinstance(a, pd.DataFrame) and len(a) else a
        b = b.sort_values(list(b.columns[:3])).reset_index(drop=True) if isinstance(b, pd.DataFrame) and len(b) else b
        if isinstance(a, pd.DataFrame):
            pd.testing.assert_frame_equal(a, b, check_like=True)
        elif a != b:
            probs.append(f"{name}: differ")
    except AssertionError as e:
        probs.append(f"{name}: {str(e)[:300]}")
print(f"one at a time ({n} cards) v all at once: {len(probs)} tables differ"); print("\n".join(probs))
