"""Step 7c follow-up: after a change and its undo, show exactly what differs on the two Data check pages."""
import sys, json, shutil, time, pickle, urllib.request
sys.path[:0] = ["/home/user/crciekt20206", "/home/user/crciekt20206/tests", "/home/user/crciekt20206/tools"]
from pathlib import Path
from ccstats.local import CareerStore
from server.app import create_app
from serverkit import Live
import freeze
root = Path(sys.argv[1]); home = root / "home_dc2"
shutil.rmtree(home, ignore_errors=True); shutil.copytree(root / "home_mine", home)
c = pickle.load(open(root / "career.pickle", "rb"))
urls = ["/api/datacheck", "/api/datacheck?tab=Shared%20names"]
live = Live(create_app(CareerStore(home), web=Path("/home/user/crciekt20206/web/dist"), watch_every=0))
def get(u):
    with urllib.request.urlopen(f"http://127.0.0.1:{live.port}{u}", timeout=900) as r:
        return json.loads(r.read())
def post(body):
    req = urllib.request.Request(f"http://127.0.0.1:{live.port}/api/datacheck", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.loads(r.read())
def settle():
    while get("/api/datacheck")["state"].get("busy"):
        time.sleep(1)
def diff(a, b, path=""):
    if type(a) != type(b):
        return [f"{path}: {str(a)[:120]} → {str(b)[:120]}"]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b), key=str):
            out += diff(a.get(k, "<none>"), b.get(k, "<none>"), f"{path}.{k}")
        return out
    if isinstance(a, list):
        out = [f"{path}: {len(a)} items → {len(b)}"] if len(a) != len(b) else []
        for i, (x, y) in enumerate(zip(a, b)):
            out += diff(x, y, f"{path}[{i}]")
        return out
    return [] if a == b else [f"{path}: {str(a)[:120]} → {str(b)[:120]}"]
before = {u: freeze.clean(get(u)) for u in urls}
post(dict(action="leave_out", match_id=c.matches.match_id.iloc[1000])); settle()
for x in get("/api/datacheck?tab=Your%20changes")["body"].get("changes", []):
    if x["kind"] != "auto_join":
        post({"action": "undo", "kind": x["kind"], "key": x["key"]}); settle()
after = {u: freeze.clean(get(u)) for u in urls}
for u in urls:
    d = diff(before[u], after[u])
    print(u, len(d)); print("\n".join("   " + x for x in d[:30]))
live.stop()
print("EXIT")
