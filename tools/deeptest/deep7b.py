"""Deep test step 7b: a restart, and a restore from a backup, leave every answer identical: about 500 pages of every
kind asked once, the site stopped and started again on the same folders, asked again; then a backup made and put back
through the Settings page (as the owner would), asked again. python -I deep7b.py <save folder>"""
import sys, os, json, random, shutil, time, pickle, urllib.request, urllib.parse as U
sys.path[:0] = ["/home/user/crciekt20206", "/home/user/crciekt20206/tests", "/home/user/crciekt20206/tools"]
os.environ.setdefault("STATS_PACK_HELPERS", "0")
from pathlib import Path
from ccstats.local import CareerStore
from server.app import create_app
from serverkit import Live
import freeze
root = Path(sys.argv[1]); home = root / "home_rr"
shutil.rmtree(home, ignore_errors=True); shutil.copytree(root / "home_mine", home)
c = pickle.load(open(root / "career.pickle", "rb")); m = c.matches
rnd = random.Random(11)
urls = set()
for t in rnd.sample(sorted(set(m.home) | set(m.away)), 40):
    urls |= {f"/api/team?{U.urlencode({'team': t})}", f"/api/myteam?{U.urlencode({'team': t})}"}
for (ev, s), _ in list(m.groupby(["event", "season"]))[::4]:
    urls.add(f"/api/competition?{U.urlencode({'event': ev, 'season': s})}")
for sec in sorted(set(m.section))[:12]:
    urls |= {f"/api/records?{U.urlencode({'section': sec})}", f"/api/stories?{U.urlencode({'section': sec})}"}
urls |= {f"/api/player?{U.urlencode({'name': p})}" for p in rnd.sample(sorted(set(c.batting.player)), 150)}
urls |= {f"/api/match/{x}" for x in rnd.sample(list(m.match_id), 200)}
urls |= {"/api/inbox", "/api/datacheck", "/api/fixtures", "/api/season"}
urls = sorted(urls)

def ask_all(live):
    out = {}
    for u in urls:
        with urllib.request.urlopen(f"http://127.0.0.1:{live.port}{u}", timeout=900) as r:
            out[u] = freeze.clean(json.loads(r.read()))
    return out

def differ(a, b):
    return [u for u in urls if a[u] != b[u]]

store = CareerStore(home)
live = Live(create_app(store, web=Path("/home/user/crciekt20206/web/dist"), watch_every=0))
first = ask_all(live); live.stop()
print(f"{len(urls)} pages asked", flush=True)
live = Live(create_app(CareerStore(home), web=Path("/home/user/crciekt20206/web/dist"), watch_every=0))
again = ask_all(live)
d1 = differ(first, again)
print(f"after a restart: {len(d1)} differ {d1[:5]}", flush=True)
# a backup, then put back through the Settings page as the owner would
def post(path, body):
    req = urllib.request.Request(f"http://127.0.0.1:{live.port}{path}", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.loads(r.read())
print(post("/api/settings", {"action": "backup_now"}), flush=True)
name = CareerStore(home).last_used()
bk = CareerStore(home).backups(name)[0][0]
print(post("/api/settings", {"action": "restore", "file": bk.name}), flush=True)
time.sleep(3)
restored = ask_all(live)
d2 = differ(first, restored)
print(f"after a restore: {len(d2)} differ {d2[:5]}", flush=True)
live.stop()
print(f"DONE: {len(d1) + len(d2)} answers differ")
