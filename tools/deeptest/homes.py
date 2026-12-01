"""Set up the career folders the deep test's servers use, from the read-in save (load2040.py first): "home" (no teams of
yours), "home_mine" (England, Gujarat Titans and Titans as yours) and "home1".."home<N>" copies for crawls run side by
side, one a processor. Run with python -I from an empty folder: python -I homes.py <save folder> [copies]"""
import sys, pickle, shutil
sys.path.insert(0, "/home/user/crciekt20206")
from pathlib import Path
from ccstats.local import CareerStore, CareerSettings
root = Path(sys.argv[1]); copies = int(sys.argv[2]) if len(sys.argv) > 2 else 4
c = pickle.load(open(root / "career.pickle", "rb"))
for name, mine in (("home", []), ("home_mine", ["England", "Gujarat Titans", "Titans"])):
    shutil.rmtree(root / name, ignore_errors=True)
    s = CareerStore(root / name)
    s.save(c, CareerSettings(name=c.name, folder=str(root / "Scorecards"), my_teams=mine, teams_asked=True))
    s.save_preference("tour_done", True)
for i in range(1, copies + 1):
    shutil.rmtree(root / f"home{i}", ignore_errors=True)
    shutil.copytree(root / "home", root / f"home{i}")
print("ready:", sorted(p.name for p in root.iterdir() if p.name.startswith("home")))
