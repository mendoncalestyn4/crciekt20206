"""Deep test step 7d: messy files in the watched folder break nothing and count nothing twice: an empty file, a
half-written new card (then finished), the same card saved again under another name, a card renamed, a text file that
isn't a scorecard, a card deleted. Run on copies of the save's folder and career, through the folder watcher.
python -I deep7d.py <save folder>"""
import sys, os, shutil, time
sys.path[:0] = ["/home/user/crciekt20206"]
from pathlib import Path
from ccstats.local import CareerStore, Watcher
root = Path(sys.argv[1]); cards, home = root / "Scorecards_messy", root / "home_messy"
for d in (cards, home):
    shutil.rmtree(d, ignore_errors=True)
shutil.copytree(root / "Scorecards", cards); shutil.copytree(root / "home_mine", home)
for f in [home / "folders.json", *home.glob("careers/*/settings.json")]:
    f.write_text(f.read_text().replace(str(root / "Scorecards"), str(cards)))
store = CareerStore(home); w = Watcher(store)
name = store.last_used()
base, _ = store.load(name)
N = len(base.matches)
probs = []

def step(what, expect_n):
    time.sleep(1.1)                      # a new file time, as the game writes them
    res = w.sync(str(cards))
    c, _ = store.load(name)
    n = len(c.matches)
    if n != expect_n or not c.matches.match_id.is_unique:
        probs.append(f"{what}: {n} matches (expected {expect_n})")
    status = sorted({r.status for r in (getattr(res.career, "report", []) if res else [])})
    print(f"{what}: {n} matches, report {status}", flush=True)
    return c

src = max(cards.glob("*.txt"), key=os.path.getmtime)
lines = src.read_text().split("\n")
head, _, _ = lines[2].rpartition(" - ")
lines[2] = f"{head} - 31 Dec 2040"
new_text = "\n".join(lines)
(cards / "empty.txt").write_text("")
step("an empty file", N)
(cards / "notes.txt").write_text("My notes for next season: pick the spinner.\n")
step("a text file that isn't a scorecard", N)
newf = cards / "31 dec 2040-messy (new match).txt"
newf.write_text(new_text[: len(new_text) * 2 // 5])
step("a new card half written", N)
newf.write_text(new_text)
step("the same card finished", N + 1)
shutil.copy2(newf, cards / "31 dec 2040-messy (new match) (2).txt")
step("the same card saved again under another name", N + 1)
old = min(cards.glob("*.txt"), key=os.path.getmtime)
old.rename(cards / ("renamed - " + old.name))
step("a card renamed", N + 1)
c = step("nothing new", N + 1)
(cards / ("renamed - " + old.name)).unlink()
c2 = step("a card deleted from the folder", N + 1)
print(f"DONE: {len(probs)} problems"); print("\n".join(probs))
