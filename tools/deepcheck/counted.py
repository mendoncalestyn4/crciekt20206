"""counted.py --seeds 1-5 --work DIR [--out DIR] [--procs 3] [--years 3] [--scale 0.6] [--what pages,players,matches,close] [--home FOLDER]: random careers (makecareer.py), every page of theirs asked and every figure of the
picked charts, tables and sentences counted again from the scorecards (charts.py). What a career of the owner's never had (a super over in a final, a follow-on won, a side all out at nine down, a
league of one season) turns up here, hundreds of careers a night on GitHub's machines (farm.sh), and a small one on every run of the tests (tests/test_recounted.py).

--home: a careers' folder that's there already, instead of made-up ones. Writes seed-N.json into --out (the careers themselves go when they've been looked at, unless something was found);
a line a seed. Pass: nothing different, nothing that couldn't be looked at."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("FIXED_REPO") or HERE.parents[1])
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(HERE)]
FAILED = re.compile(r"[Cc]ouldn[’']t be worked out|Something went wrong|isn[’']t available right now")


def career_of(cards: Path, home: Path, mine: list[str]):
    """The site's own folder for these scorecards, read as the program reads a save."""
    from ccstats.local import CareerStore, Watcher
    store = CareerStore(home)
    Watcher(store).create("Random", cards)
    _, s = store.load_settings("Random")
    m = store.load("Random")[0].matches
    played = set(m.home) | set(m.away)              # (only sides with a match on the cards can be picked: ones without were refused when a change was undone)
    s.my_teams, s.teams_asked = [t for t in dict.fromkeys(mine) if t in played], True
    store.save_settings(s)
    return store


def ask(port: int, u: str, most: float = 600):
    t0 = time.time()
    while True:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{u}", timeout=most) as r:
                got = json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 503 and time.time() - t0 < most:
                time.sleep(0.2)
                continue
            return e.code, e.read().decode("utf-8", "replace")[:2000]
        if isinstance(got, dict) and got.get("working") and time.time() - t0 < most:
            time.sleep(0.05)
            continue
        return 200, got


def everything(store, what: list[str], each: int = 1):
    """(kind, address, status, answer) of every page there is for this career, asked one after another."""
    os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
    os.environ["STATS_PACK_LOUD"] = "1"          # (an error the site would step over stops the check: ccstats/hidden.py)
    from harvest import addresses
    from server.app import create_app
    from serverkit import Live
    app = create_app(store, web=ROOT / "web" / "dist", watch_every=0)
    live = Live(app)
    try:
        career = app.state.site.career()
        for kind, urls in addresses(career, app.state.site.my_teams(career), what).items():
            for u in urls[:: each]:
                yield kind, u, *ask(live.port, u)
    finally:
        live.stop()


def count(store, answers) -> dict:
    """Every check of charts.py on these answers: {"figures", "pages", "wrong": [...], "stumbled": [...], "refused": [...], "by": {check: figures}}."""
    import charts
    from truth import read as read_truth
    charts.every_check()
    t = read_truth(store.root)
    tally, wrong, stumbled, refused, pages = Counter(), [], [], [], 0
    for kind, u, status, got in answers:
        pages += 1
        if status != 200:
            refused.append((u, status, str(got)[:300]))
            continue
        for m in FAILED.finditer(json.dumps(got, ensure_ascii=False)):          # (a part that couldn't be worked out is a find too: its figures simply weren't there to count, 30 December)
            wrong.append(("a part that couldn't be worked out", u, "it says", m.string[max(m.start() - 60, 0): m.end() + 160], "nothing of the kind"))
        if isinstance(got, dict):
            for name, (kinds, _, fn) in charts.CHECKS.items():
                if kind in kinds.split():
                    try:
                        fn(charts.looking(t, u, got, tally, wrong, name), got)
                    except Exception as e:      # noqa: BLE001
                        import traceback
                        stumbled.append((name, u, f"{type(e).__name__}: {e}", " / ".join(x.strip() for x in traceback.format_exc().splitlines()[-5:-1])))
    if len(t.career.matches):                    # (check 63: the win chance at every point of every match, learnt and worked out again)
        import winchance
        try:
            n, bad = winchance.compare(t.career)
            tally["win chances, every state"] += n
            wrong += [("win chances, every state", str(x[0]), "the chance", str(x[1])[:160], str(x[2:])[:160]) for x in bad]
        except Exception as e:      # noqa: BLE001
            import traceback
            stumbled.append(("win chances, every state", "", f"{type(e).__name__}: {e}", " / ".join(x.strip() for x in traceback.format_exc().splitlines()[-5:-1])))
    return dict(figures=sum(tally.values()), pages=pages, wrong=wrong, stumbled=stumbled, refused=refused, by=dict(tally))


def only_a_few(cards: Path, seed: int, most: int) -> None:
    """One to `most` of these scorecards, picked at random (in half the careers all of one side's), the rest thrown away."""
    import random
    rnd, every = random.Random(seed * 7 + most), sorted(cards.glob("*.txt"))
    n = rnd.randint(1, most)
    if rnd.random() < 0.5:
        side = rnd.choice(every).name.split("-", 1)[1].split(" (")[0].split(" v ")[0]
        every = [f for f in every if side in f.name.split("-", 1)[1].split(" (")[0].split(" v ")] or every
    keep = set(rnd.sample(every, min(n, len(every))))
    for f in cards.glob("*.txt"):
        if f not in keep:
            f.unlink()


def made(work: Path, seed: int, years: int, scale: float, few: int = 0) -> Path:
    """The home folder of a made-up career, its site's folder ready to open."""
    import makecareer as MC
    here = work / f"seed-{seed}"
    here.mkdir(parents=True, exist_ok=True)
    facts = MC.make(seed, here / "cards", years=years, scale=scale)
    if few:
        only_a_few(here / "cards", seed, few)
    planned(career_of(here / "cards", here / "home", facts["my_teams"]), seed)
    return here / "home"


def planned(store, seed: int):
    """The made-up career with a schedule and goals for the sides you play as (madeplan.py)."""
    from madeplan import add
    career, s = store.load("Random")
    print(f"seed {seed}: planned", add(career, s, seed, list(s.my_teams)), flush=True)
    store.save_settings(s)
    return store


def one(seed: int, work: Path, out: Path, years: int, scale: float, what: list[str], home: str = "", few: int = 0) -> dict:
    import makecareer as MC
    from ccstats.local import CareerStore
    t0 = time.time()
    work.mkdir(parents=True, exist_ok=True)
    if home:
        store = CareerStore(Path(home))
    else:
        facts = MC.make(seed, work / "cards", years=years, scale=scale)
        if few:
            only_a_few(work / "cards", seed, few)
        store = planned(career_of(work / "cards", work / "home", facts["my_teams"]), seed)
    got = count(store, everything(store, what))
    out.mkdir(parents=True, exist_ok=True)
    (out / f"seed-{seed}.json").write_text(json.dumps({k: got[k] for k in ("figures", "pages", "wrong", "stumbled", "refused", "by")}, ensure_ascii=False, indent=0, default=str), encoding="utf-8")
    if not (got["wrong"] or got["stumbled"] or got["refused"]):
        shutil.rmtree(work, ignore_errors=True)
    print(f"seed {seed}: {got['figures']:,} figures on {got['pages']:,} pages, {len(got['wrong'])} different, {len(got['stumbled'])} it couldn't look at, {len(got['refused'])} not answered, "
          f"{time.time() - t0:.0f} s", flush=True)
    return got


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="1")
    ap.add_argument("--work", required=True)
    ap.add_argument("--years", type=int, default=3)
    ap.add_argument("--scale", type=float, default=0.6)
    ap.add_argument("--what", default="pages,players,matches,close")
    ap.add_argument("--home", default="")
    ap.add_argument("--part", default="1/1", help="K/N: only this share of the seeds")
    ap.add_argument("--out", default="")
    ap.add_argument("--procs", type=int, default=1, help="so many careers at once, each in a program of its own")
    ap.add_argument("--few", type=int, default=0, help="N: only one to N matches of each made-up career, picked at random (a career's first evening, whatever its first matches were)")
    a = ap.parse_args()
    lo, _, hi = a.seeds.partition("-")
    k, n = map(int, a.part.split("/"))
    if k > int(hi or lo) - int(lo) + 1 and not a.home:          # (more shares than careers)
        print(f"share {a.part}: no career left for it, nothing counted", flush=True)
    if a.procs > 1:
        rest = [x for i, x in enumerate(sys.argv) if i and x not in ("--part", "--procs") and not x.startswith(("--part=", "--procs=")) and sys.argv[i - 1] not in ("--part", "--procs")]
        ps = [subprocess.Popen([sys.executable, "-u", __file__, *rest, "--part", f"{(k - 1) * a.procs + i + 1}/{n * a.procs}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                               encoding="utf-8") for i in range(a.procs)]
        [print(p.communicate()[0], flush=True) for p in ps]
        sys.exit(1 if any(p.returncode for p in ps) else 0)          # (red when anything was found: until 29 December seventeen careers with a difference ended green)
    kinds, bad = Counter(), 0
    for seed in list(range(int(lo), int(hi or lo) + 1))[k - 1:: n]:
        try:
            got = one(seed, Path(a.work) / f"seed-{seed}", Path(a.out or a.work), a.years, a.scale, a.what.split(","), a.home, a.few)
        except Exception as e:      # noqa: BLE001
            import traceback
            print(f"seed {seed}: {type(e).__name__}: {e}", traceback.format_exc()[-1500:], flush=True)
            bad += 1
            continue
        import re
        for w in got["wrong"]:
            key = (w[0], re.sub(r"[\d.]+", "#", re.sub(r"^.* (?=\w+$)", "… ", str(w[2]))))
            kinds[key] += 1
            if kinds[key] <= 3:
                print("  ", seed, *map(lambda q: str(q)[:240], w), sep=" | ", flush=True)
        for w in got["stumbled"] + got["refused"]:
            kinds[(w[0] if len(w) == 4 else "refused", str(w[2])[:60])] += 1
            if kinds[(w[0] if len(w) == 4 else "refused", str(w[2])[:60])] <= 2:
                print("   !", seed, *map(lambda q: str(q)[:400], w), sep=" | ", flush=True)
        bad += bool(got["wrong"] or got["stumbled"] or got["refused"])
    print(f"{bad} careers with something")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
