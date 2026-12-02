"""Deep test step 8c (plan item 15 (10)): a run of hours with matches arriving, as while playing. The site runs on a
copy of the owner's career (England, Gujarat Titans, Titans as yours) watching a folder the save's last cards are put
into one at a time; between cards a set of pages is asked, as someone browsing would. Each round notes how long the
pages took and the memory the site holds. At the end: every card arrived once, the career equals reading every card at
once, the pages are no slower in the last hour than the first, and memory doesn't keep creeping up.

    python3 -I tools/deeptest/deep8c.py <save folder> [cards] [seconds between cards]
"""
import sys, os, shutil, time, json, statistics, urllib.request, urllib.parse as U
sys.path[:0] = ["/home/user/crciekt20206", "/home/user/crciekt20206/tests"]
from pathlib import Path
from ccstats.local import CareerStore, snapshot
from ccstats.loader import Career
from server.app import create_app
from serverkit import Live

root = Path(sys.argv[1])
n = int(sys.argv[2]) if len(sys.argv) > 2 else 360
gap = float(sys.argv[3]) if len(sys.argv) > 3 else 30
budget = float(sys.argv[4]) * 60 if len(sys.argv) > 4 else 1e9   # minutes of matches arriving, then the final checks
cards, home = root / "Scorecards_long", root / "home_long"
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
st = CareerStore(home)
name = st.last_used()
c0 = Career.build(name, [(p.name, p.read_bytes(), os.path.getmtime(p)) for p in sorted(cards.glob("*.txt"))])
_, settings = st.load_settings(name)
st.save(c0, settings)
data = json.loads((home / "folders.json").read_text())
data[str(cards)]["snapshot"] = snapshot(cards)
(home / "folders.json").write_text(json.dumps(data))
base = len(c0.matches)
del c0

PAGES = ["/api/myteam", "/api/inbox", "/api/players?section=ODIs", "/api/player?name=S%20Gill", "/api/statbystat?section=T20Is",
         "/api/rankings", "/api/team?team=England", "/api/fixtures", "/api/season", "/api/records?section=Tests",
         "/api/competition?event=Indian%20Premier%20League", "/api/stories?section=ODIs", "/api/insights",
         "/api/matches", "/api/datacheck"]


def rss_mb() -> float:
    for line in open("/proc/self/status"):
        if line.startswith("VmRSS:"):
            return int(line.split()[1]) / 1024
    return 0.0


live = Live(create_app(st, web=Path("/home/user/crciekt20206/web/dist"), watch_every=2))


def ask(u):
    t = time.time()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{live.port}{u}", timeout=900) as r:
            json.loads(r.read())
            return time.time() - t, None
    except Exception as e:  # noqa: BLE001
        return time.time() - t, f"{u}: {str(e)[:200]}"


def matches_now():
    with urllib.request.urlopen(f"http://127.0.0.1:{live.port}/api/career", timeout=900) as r:
        return json.loads(r.read()).get("matches")


probs, rounds, t0 = [], [], time.time()
fed = 0
for i, p in enumerate(held):
    if time.time() - t0 > budget:
        break
    fed = i + 1
    shutil.copy2(p, cards / p.name)
    end = time.time() + gap
    times = []
    while time.time() < end:
        for u in PAGES:
            took, err = ask(u)
            times.append(took)
            if err:
                probs.append(f"card {i + 1}: {err}")
        time.sleep(1)
    rounds.append(dict(card=i + 1, at=time.time() - t0, median=statistics.median(times), worst=max(times), rss=rss_mb()))
    if (i + 1) % 5 == 0:
        r = rounds[-1]
        print(f"card {i + 1}/{n}, {r['at'] / 60:.0f} min: pages median {r['median']:.2f}s worst {r['worst']:.1f}s, "
              f"memory {r['rss']:.0f} MB, career {matches_now()} matches", flush=True)
time.sleep(30)
got = matches_now()
live.stop()
arrived = every[:len(every) - n + fed]          # the cards in the folder at the end (all of them if every one was fed)
want = len(Career.build(name, [(p.name, p.read_bytes(), os.path.getmtime(p)) for p in arrived]).matches)
if got != want:
    probs.append(f"the career ends with {got} matches, reading every card gives {want} (started at {base})")
third = max(1, len(rounds) // 3)        # the first third of the rounds against the last third
first, last = rounds[:third], rounds[-third:]
m1, m2 = statistics.median(r["median"] for r in first), statistics.median(r["median"] for r in last)
if m2 > m1 * 1.5 and m2 - m1 > 0.2:
    probs.append(f"pages slower at the end: median {m1:.2f}s then {m2:.2f}s")
r1, r2 = statistics.median(r["rss"] for r in first), statistics.median(r["rss"] for r in last)
print(f"{fed} cards over {(time.time() - t0) / 3600:.1f} h; {got} matches (reading those cards at once: {want}); pages "
      f"median {m1:.2f}s in the first third, {m2:.2f}s in the last; memory {r1:.0f} MB then {r2:.0f} MB")
if r2 > r1 * 1.3 and r2 - r1 > 300:
    probs.append(f"memory crept up: {r1:.0f} MB then {r2:.0f} MB")
(root / "deep8c_rounds.json").write_text(json.dumps(rounds))
print(f"DONE: {len(probs)} problems"); print("\n".join(probs[:30]))
