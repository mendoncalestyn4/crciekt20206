"""Deep test step 7f: a season's end replayed live through the watched folder, one card at a time as the game saves
them while you play: every match arrives once, nothing is lost or counted twice, and each alert is said once (never
again for a later match). Run on copies of the save's folder and career (England, Gujarat Titans, Titans as yours).
python -I deep7f.py <save folder> [cards]"""
import sys, os, shutil, time, json
sys.path[:0] = ["/home/user/crciekt20206"]
from pathlib import Path
from ccstats.local import CareerStore
from server.site import Site
root = Path(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
cards, home = root / "Scorecards_live", root / "home_live"
for d in (cards, home):
    shutil.rmtree(d, ignore_errors=True)
every = sorted((root / "Scorecards").glob("*.txt"), key=lambda p: (os.path.getmtime(p), p.name))
held = every[-n:]
cards.mkdir()
for p in every[:-n]:
    shutil.copy2(p, cards / p.name)
shutil.copytree(root / "home_mine", home)
for f in [home / "folders.json", *home.glob("careers/*/settings.json")]:
    f.write_text(f.read_text().replace(str(root / "Scorecards"), str(cards)))
# the career as it stood before these cards: built again from the folder as it is now (the held cards out)
site = Site(CareerStore(home))
name = site.store.last_used()
from ccstats.loader import Career
st = site.store
c0 = Career.build(name, [(p.name, p.read_bytes(), os.path.getmtime(p)) for p in sorted(cards.glob("*.txt"))])
_, settings = st.load_settings(name)
settings.alerts_seen, settings.alert_log = {}, []
st.save(c0, settings)
json_f = home / "folders.json"
data = json.loads(json_f.read_text())
from ccstats.local import snapshot
data[str(cards)]["snapshot"] = snapshot(cards)
json_f.write_text(json.dumps(data))
base = len(c0.matches)
said, probs, arrived = [], [], 0
for i, p in enumerate(held):
    shutil.copy2(p, cards / p.name)
    ev = site.sync()
    got = [e for e in ev if e["type"] == "matches"]
    added = sum(e["added"] for e in got)
    arrived += added
    for e in got:
        for a in e["alerts"]:
            key = json.dumps(a, sort_keys=True, default=str)
            if key in said:
                probs.append(f"card {i + 1} ({p.name}): an alert said again: {key[:160]}")
            said.append(key)
    if added != 1 and not any(e["type"] == "failed" for e in ev):
        c, _ = st.load(name)
        if len(c.matches) != base + arrived:
            probs.append(f"card {i + 1} ({p.name}): {added} matches arrived")
c, _ = st.load(name)
want = len(Career.build(name, [(p.name, p.read_bytes(), os.path.getmtime(p)) for p in every]).matches)
print(f"{n} cards played in one at a time: {arrived} matches arrived, {len(said)} alerts said; career {len(c.matches)} matches, "
      f"reading every card at once gives {want}")
if len(c.matches) != want:
    probs.append(f"the career ends with {len(c.matches)} matches, reading every card gives {want}")
print(f"DONE: {len(probs)} problems"); print("\n".join(probs[:30]))
