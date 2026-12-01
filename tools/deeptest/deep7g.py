"""Deep test step 7g: odd careers. Built from the owner's cards: a career of one match, one whose newest match is the
first of a new season, and all three of these with the full save in one program, switched between; every page's
first answer (and each of its tabs) checked by the deep test's checker (tools/deeptest/checker.py), the server's error
log empty. python -I deep7g.py <save folder>"""
import sys, os, json, shutil, urllib.request, urllib.parse as U
sys.path[:0] = ["/home/user/crciekt20206", "/home/user/crciekt20206/tests", "/home/user/crciekt20206/tools/deeptest"]
os.environ.setdefault("STATS_PACK_HELPERS", "0")
from pathlib import Path
from ccstats.loader import Career
from ccstats.local import CareerStore, CareerSettings
from server.app import create_app
from serverkit import Live
from checker import scan
root = Path(sys.argv[1]); home = root / "home_odd"
shutil.rmtree(home, ignore_errors=True)
store = CareerStore(home); store.save_preference("tour_done", True)
cards = sorted((root / "Scorecards").glob("*.txt"), key=lambda p: (os.path.getmtime(p), p.name))
full = Career.build("Save", [(p.name, p.read_bytes(), os.path.getmtime(p)) for p in cards])
latest = full.matches.sort_values("date").season.astype(str).iloc[-1]
sec = full.matches.sort_values("date").section.iloc[-1]
first_of_season = full.matches[(full.matches.section == sec) & (full.matches.season.astype(str) == latest)].sort_values("date").source.iloc[0]
cut = [p for p in cards if os.path.getmtime(p) <= os.path.getmtime(next(q for q in cards if q.name == first_of_season))]
for name, files in (("One match", cards[:1]), ("A new season's first match", cut), ("Save", cards)):
    c = Career.build(name, [(p.name, p.read_bytes(), os.path.getmtime(p)) for p in files])
    store.save(c, CareerSettings(name=name, my_teams=["England"], teams_asked=True))
live = Live(create_app(store, web=Path("/home/user/crciekt20206/web/dist"), watch_every=0))
EPS = ["/api/career", "/api/inbox", "/api/players", "/api/matches", "/api/team", "/api/myteam", "/api/fixtures", "/api/season",
       "/api/competition", "/api/records", "/api/statbystat", "/api/stories", "/api/insights", "/api/analytics", "/api/rankings",
       "/api/hall", "/api/teamleaders", "/api/rivalries", "/api/review", "/api/preview", "/api/planner", "/api/selection",
       "/api/teamvteam", "/api/datacheck", "/api/honours", "/api/settings", "/api/styleguide", "/api/daily", "/api/compare"]

def get(u):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{live.port}{u}", timeout=900) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200]

def choose(name):
    req = urllib.request.Request(f"http://127.0.0.1:{live.port}/api/careers/current", data=json.dumps({"name": name}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.loads(r.read())

probs, asked = [], 0
for name in ("One match", "A new season's first match", "Save", "One match"):      # switched between, and back
    choose(name)
    for ep in EPS:
        s, d = get(ep)
        asked += 1
        if s != 200:
            probs.append(f"{name} · {ep}: status {s} {d!r:.120}"); continue
        probs += [f"{name} · {ep}: {f}" for f in scan(d)]
        for tab in (d.get("tabs") or [])[1:] if isinstance(d, dict) else []:
            t = tab if isinstance(tab, str) else tab.get("key") or tab.get("label")
            s2, d2 = get(f"{ep}?{U.urlencode({'tab': t})}")
            asked += 1
            if s2 != 200:
                probs.append(f"{name} · {ep} {t}: status {s2}")
            else:
                probs += [f"{name} · {ep} {t}: {f}" for f in scan(d2)]
    if get("/api/career")[1].get("name") != name:
        probs.append(f"switching to {name}: the site shows another career")
s, pr = get("/api/problems")
if pr.get("count"):
    probs.append(f"the server's error log: {json.dumps(pr)[:300]}")
live.stop()
print(f"{asked} pages asked over 3 odd careers (switched between); {len(probs)} problems"); print("\n".join(probs[:40]))
