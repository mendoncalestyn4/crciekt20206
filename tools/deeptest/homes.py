"""Set up the career folders the deep test's servers use, from the read-in save (load2040.py first): "home" (no teams of
yours), "home_mine" (England, Gujarat Titans and Titans as yours) and "home1".."home<N>" copies for crawls run side by
side, one a processor. Run with python -I from an empty folder: python -I homes.py <save folder> [copies]"""
import sys, pickle, shutil
sys.path.insert(0, "/home/user/crciekt20206")
from pathlib import Path
import json
from ccstats.local import CareerStore, CareerSettings, snapshot
root = Path(sys.argv[1]); copies = int(sys.argv[2]) if len(sys.argv) > 2 else 4
c = pickle.load(open(root / "career.pickle", "rb"))
for name, mine in (("home", []), ("home_mine", ["England", "Gujarat Titans", "Titans"])):
    shutil.rmtree(root / name, ignore_errors=True)
    s = CareerStore(root / name)
    s.save(c, CareerSettings(name=c.name, folder=str(root / "Scorecards"), my_teams=mine, teams_asked=True))
    s.save_preference("tour_done", True)
    # the career watches the save's Scorecards folder, every file in it already read (as the program sets it up)
    folder = str(root / "Scorecards")
    (root / name / "folders.json").write_text(json.dumps({folder: {"snapshot": snapshot(Path(folder)), "career": c.name,
                                                                    "times": True}}, indent=1))
for i in range(1, copies + 1):
    shutil.rmtree(root / f"home{i}", ignore_errors=True)
    shutil.copytree(root / "home", root / f"home{i}")
print("ready:", sorted(p.name for p in root.iterdir() if p.name.startswith("home")))
