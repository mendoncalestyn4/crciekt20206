"""Stage 6 check (kept 2 December): which page slows down as new matches arrive, and whether the getting-ready is
still running. Each new card: wait until it is in the career, then time every page once.

    python3 -I tools/deeptest/deep8d.py <save folder> <cards> <seconds to wait after each card>
"""
import sys, os, json, time, shutil, urllib.request
sys.path[:0] = ["/home/user/crciekt20206", "/home/user/crciekt20206/tests"]
from pathlib import Path
from ccstats.local import CareerStore, snapshot
from ccstats.loader import Career
from server.app import create_app
from serverkit import Live
root = Path(sys.argv[1]); n = int(sys.argv[2]); settle = float(sys.argv[3])
cards, home = root / "Scorecards_growth", root / "home_growth"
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
st = CareerStore(home); name = st.last_used()
c0 = Career.build(name, [(p.name, p.read_bytes(), os.path.getmtime(p)) for p in sorted(cards.glob("*.txt"))])
_, settings = st.load_settings(name); st.save(c0, settings)
data = json.loads((home / "folders.json").read_text()); data[str(cards)]["snapshot"] = snapshot(cards)
(home / "folders.json").write_text(json.dumps(data)); del c0
PAGES = ["/api/myteam", "/api/inbox", "/api/players?section=ODIs", "/api/player?name=S%20Gill", "/api/statbystat?section=T20Is",
         "/api/rankings", "/api/team?team=England", "/api/fixtures", "/api/season", "/api/records?section=Tests",
         "/api/competition?event=Indian%20Premier%20League", "/api/stories?section=ODIs", "/api/insights",
         "/api/matches", "/api/datacheck"]
live = Live(create_app(st, web=Path("/home/user/crciekt20206/web/dist"), watch_every=2))
def get(u):
    """(seconds until the page is whole, its answer); a page sent in parts (stage 6) is asked again, as the browser
    does, until no part is still working."""
    t = time.time()
    while True:
        with urllib.request.urlopen(f"http://127.0.0.1:{live.port}{u}", timeout=1800) as r:
            b = r.read()
        if b'"working"' not in b or not json.loads(b).get("working"):
            return time.time() - t, b
        first.setdefault(u, time.time() - t)
        time.sleep(0.5)
first: dict = {}
def warm():
    return json.loads(get("/api/warmup")[1])
# the start: wait for the getting-ready to finish, so each card starts from a settled site
t0 = time.time()
while warm()["busy"] and time.time() - t0 < 3600:
    time.sleep(5)
print(f"ready after {time.time() - t0:.0f}s; {warm()}", flush=True)
for i, p in enumerate(held):
    before = json.loads(get("/api/career")[1])["matches"]
    shutil.copy2(p, cards / p.name)
    t = time.time()
    while json.loads(get("/api/career")[1])["matches"] == before and time.time() - t < 300:
        time.sleep(0.5)
    took_in = time.time() - t
    time.sleep(settle)
    w = warm()
    first.clear()
    times = {u: round(get(u)[0], 2) for u in PAGES}
    w2 = warm()
    shown = {u: round(first.get(u, times[u]), 2) for u in PAGES}   # when the page was first on screen (parts or whole)
    print(json.dumps(dict(card=i + 1, taken_in=round(took_in, 1), warm_before=f"{w['done']}/{w['total']} {w['busy']}",
                          warm_after=f"{w2['done']}/{w2['total']} {w2['busy']}", total=round(sum(times.values()), 1),
                          pages=times, first_on_screen=shown)), flush=True)
live.stop()
print("DONE", flush=True)
