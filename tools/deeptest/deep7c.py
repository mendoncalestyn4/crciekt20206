"""Deep test step 7c: every kind of Data check change, made through the page as the owner would and then undone under
Your changes, leaves every answer identical to before: a name kept apart by hand, a name at teams of two countries kept
apart, the same called one player, an automatic split undone, two names joined, a match left out, a left-out game
counted. About 300 pages compared after each, the pages of the players changed among them.
python -I deep7c.py <save folder>"""
import sys, os, json, random, shutil, time, pickle, urllib.request, urllib.parse as U
sys.path[:0] = ["/home/user/crciekt20206", "/home/user/crciekt20206/tests", "/home/user/crciekt20206/tools"]
os.environ.setdefault("STATS_PACK_HELPERS", "0")
from pathlib import Path
from ccstats.local import CareerStore
from ccstats import checks
from server.app import create_app
from serverkit import Live
import freeze
root = Path(sys.argv[1]); home = root / "home_dc"
shutil.rmtree(home, ignore_errors=True); shutil.copytree(root / "home_mine", home)
c = pickle.load(open(root / "career.pickle", "rb")); m = c.matches
rnd = random.Random(5)
two = checks.two_countries(c)
auto = c.auto_splits
merge = checks.merge_suggestions(c)
left = c.leftovers
someone = c.batting.player.value_counts().index[50]
someone_team = c.batting[c.batting.player == someone].team.value_counts().index[-1]
changes = [
    ("a name kept apart by hand", dict(action="split", player=someone, team=someone_team, new_name=f"{someone} (test)"), [someone]),
    ("teams of two countries kept apart", dict(action="split_country", player=two.player.iloc[0]), [two.player.iloc[0]]),
    ("teams of two countries called one player", dict(action="one_player", player=two.player.iloc[1]), [two.player.iloc[1]]),
    ("an automatic split undone", dict(action="undo_auto_split", player=auto.player.iloc[0]), [auto.player.iloc[0]]),
    ("two names joined", dict(action="join", name=merge.other.iloc[0], keep=merge.keep.iloc[0]), [merge.keep.iloc[0]]),
    ("a match left out", dict(action="leave_out", match_id=m.match_id.iloc[1000]), []),
    ("a left-out game counted", dict(action="count_it", match_id=left.match_id.iloc[0]), []),
]
urls = set()
for t in rnd.sample(sorted(set(m.home) | set(m.away)), 25):
    urls.add(f"/api/team?{U.urlencode({'team': t})}")
for (ev, s), _ in list(m.groupby(["event", "season"]))[::8]:
    urls.add(f"/api/competition?{U.urlencode({'event': ev, 'season': s})}")
for sec in sorted(set(m.section))[:8]:
    urls |= {f"/api/records?{U.urlencode({'section': sec})}", f"/api/statbystat?{U.urlencode({'section': sec})}"}
names = set(rnd.sample(sorted(set(c.batting.player)), 80)) | {p for _, _, ps in changes for p in ps}
urls |= {f"/api/player?{U.urlencode({'name': p})}" for p in names}
urls |= {f"/api/match/{x}" for x in rnd.sample(list(m.match_id), 80)} | {f"/api/match/{m.match_id.iloc[1000]}"}
urls |= {"/api/inbox", "/api/fixtures", "/api/season", "/api/datacheck", "/api/datacheck?tab=Shared%20names"}
urls = sorted(urls)
live = Live(create_app(CareerStore(home), web=Path("/home/user/crciekt20206/web/dist"), watch_every=0))

def get(u):
    with urllib.request.urlopen(f"http://127.0.0.1:{live.port}{u}", timeout=900) as r:
        return json.loads(r.read())

def post(body):
    req = urllib.request.Request(f"http://127.0.0.1:{live.port}/api/datacheck", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"error": e.read().decode()[:300]}

def settle():
    for _ in range(900):
        st = get("/api/datacheck")["state"]
        if not st.get("busy"):
            return st
        time.sleep(1)
    return {"error": "still busy after 15 minutes"}

def ask_all():
    """(Data check's "last change" note, state, says what was just done and is meant to change: left out.)"""
    out = {u: freeze.clean(get(u)) for u in urls}
    for u in out:
        if u.startswith("/api/datacheck") and isinstance(out[u], dict):
            out[u].pop("state", None)
    return out

before = ask_all()
print(f"{len(urls)} pages asked", flush=True)
bad = 0
for what, body, _ in changes:
    r = post(body); st = settle()
    if r.get("error") or st.get("error"):
        print(f"{what}: refused or failed: {r.get('error') or st.get('error')}", flush=True); bad += 1; continue
    made = get("/api/datacheck?tab=Your%20changes")["body"].get("changes", [])
    mine = [x for x in made if x["kind"] not in ("auto_join",)]
    if not mine:
        print(f"{what}: not listed under Your changes", flush=True); bad += 1; continue
    for x in mine:                     # undo everything this change made
        post({"action": "undo", "kind": x["kind"], "key": x["key"]}); settle()
    after = ask_all()
    diff = [u for u in urls if after[u] != before[u]]
    bad += len(diff)
    print(f"{what}: made ({st.get('done', '')[:90]}), undone; {len(diff)} pages differ {diff[:4]}", flush=True)
live.stop()
print(f"DONE: {bad} problems")
