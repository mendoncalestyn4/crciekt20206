"""Deep test step 10b (plan (w), trying to break it): every page asked for with nonsense in its address. Each choice
a page reads is given junk (an unknown competition, season, team, player, tab or number, an empty value, a very long
value, odd characters); each answer must be a page or a plain message, never a crash (a server error) or a Python
error in the answer. On a copy of the owner's career (England, Gujarat Titans, Titans as yours).

    python3 -I tools/deeptest/deep10b.py <save folder>
"""
import sys, json, shutil, time, urllib.request, urllib.error, urllib.parse as U, re
sys.path[:0] = ["/home/user/crciekt20206", "/home/user/crciekt20206/tests"]
from pathlib import Path
from ccstats.local import CareerStore
from server.app import create_app
from serverkit import Live

root = Path(sys.argv[1])
home = root / "home_junk"
shutil.rmtree(home, ignore_errors=True)
shutil.copytree(root / "home_mine", home)
src = Path("/home/user/crciekt20206/server/app.py").read_text()
routes = sorted(set(re.findall(r'Route\("(/api/[a-z_]+)"', src)) - {"/api/upload", "/api/careers", "/api/remember",
                                                                     "/api/notes", "/api/settings", "/api/datacheck",
                                                                     "/api/events"})   # (live updates: a stream that never ends)
routes = [r for r in routes if r > (sys.argv[2] if len(sys.argv) > 2 else "")]   # (to carry on after a stop)
# the choices pages read (every query_params.get / q.get name in the server)
names = set()
for f in Path("/home/user/crciekt20206/server").glob("*.py"):
    names |= set(re.findall(r'(?:query_params|\bq)\.get\("([a-z_]+)"', f.read_text()))
names = sorted(names)
JUNK = ["Nonsense FC", "", "abc", "-1", "99999999", "x" * 300, "Tests|Nowhere", "<b>&amp;</b>", "NaN", "Indian Premier League~1999"]
live = Live(create_app(CareerStore(home), web=Path("/home/user/crciekt20206/web/dist"), watch_every=0))


def ask(u):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{live.port}{u}", timeout=900) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:  # noqa: BLE001
        return -1, str(e).encode()


t0 = time.time()
probs, n = [], 0
print(f"{len(routes)} pages, {len(names)} choices, {len(JUNK)} kinds of junk", flush=True)
for r in routes:
    for name in names:
        for j in JUNK:
            u = f"{r}?{U.urlencode({name: j})}"
            code, body = ask(u)
            n += 1
            text = body[:4000].decode("utf-8", "replace")
            if code >= 500 or code == -1:
                probs.append(f"{code} {u[:160]} :: {text[:200]}")
            elif "Traceback" in text or "Error:" in text and "error" not in text[:40].lower():
                probs.append(f"python text {u[:160]} :: {text[:200]}")
    print(f"{r}: done, {n} asked, {len(probs)} problems, {time.time() - t0:.0f}s", flush=True)
# also every match and player page with junk in the address itself
for u in ["/api/match/nosuchmatch", "/api/match/" + "x" * 200, "/api/logo/team/Nobody.png", "/api/logo/comp/..%2F..%2Fx.png",
          "/api/logo/team/England.png?size=abc", "/api/careers/Nobody/file"]:
    code, body = ask(u)
    n += 1
    if code >= 500 or code == -1:
        probs.append(f"{code} {u} :: {body[:200]!r}")
live.stop()
print(f"{n} answers in {time.time() - t0:.0f}s")
print(f"DONE: {len(probs)} problems")
print("\n".join(probs[:80]))
