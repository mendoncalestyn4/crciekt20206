"""Check 5: is an answer kept from before new matches ever out of date? stale.py OUT --made=A-B [--part=K/N] [--procs=3] [--steps=20] [--urls=60] [--years=1] [--scale=0.4]

A made-up career is taken in a few cards at a time, as they come. After each step the same addresses are asked for again (and a few new ones), of the site that has been running all along, with everything it keeps in memory
and on disk; and of one started from nothing on the same cards, in a process of its own. The two must say the same to the letter."""

from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(Path(__file__).resolve().parent)]


def asker(live, count):
    import hard
    s = hard.Site.__new__(hard.Site)
    s.live, s.count = live, count
    return lambda u: hard.Site.ask(s, u, most=120)


def settled(home, teams, holders=None):
    """The career's own settings: your teams (those that have played), asked already. `holders`: whose a name shared by several players is (told apart once, it's never passed on:
    a site that saw the cards one after another may have given it to another of them than one that sees them all at once)."""
    import dataclasses
    from ccstats.local import CareerStore
    st = CareerStore(Path(home))
    c, s = st.load("Random")
    if holders is not None and holders != c.fixes.holders:
        c = c.with_fixes(dataclasses.replace(c.fixes, holders=holders))
        st.save(c, s)
    s.my_teams, s.teams_asked = [t for t in teams if t in set(c.matches.home) | set(c.matches.away)], True
    st.save_settings(s)
    return c


def scratch(cards: str, home: str, ask: str, out: str) -> None:
    """The other side of it, started for one step: a site made from nothing answers the addresses of `ask`."""
    import clicks
    from ccstats.local import CareerStore, Watcher
    job = json.loads(Path(ask).read_text(encoding="utf-8"))
    Watcher(CareerStore(Path(home))).create("Random", Path(cards))
    settled(home, job["teams"], job["holders"])
    app, live = clicks.site_of(home)
    try:
        app.state.site.career()
        get = asker(live, Counter())
        Path(out).write_text(json.dumps([get(u) for u in job["urls"]], ensure_ascii=False), encoding="utf-8")
    finally:
        live.stop()


def grown(work: Path, note, seed: int, a: dict, count: Counter) -> None:
    import clicks
    import hard
    import makecareer as MC
    from ccstats.local import CareerStore, Watcher
    facts = MC.make(seed, work / "all", years=int(a.get("years", 1)), scale=float(a.get("scale", 0.4)))
    cards = sorted((work / "all").glob("*.txt"), key=lambda f: f.stat().st_mtime)
    rnd, here, home = random.Random(seed), work / "Scorecards", work / "home"
    here.mkdir()
    k = min(rnd.choice((3, 8, 15, 30)), len(cards) // 2)
    for f in cards[:k]:
        shutil.copy2(f, here)
    Watcher(CareerStore(home)).create("Random", here)
    c = settled(home, facts["my_teams"])
    teams = [x for x in facts["my_teams"] if x in set(c.matches.home) | set(c.matches.away)]             # (the same ones on both sites, from the first step)
    app, live = clicks.site_of(home)
    get, pool = asker(live, count), []
    try:
        for step in range(int(a.get("steps", 20))):
            if step:
                if k >= len(cards):
                    break
                n = min(rnd.choice((1, 1, 1, 2, 3, 5)), len(cards) - k)
                for f in cards[k: k + n]:
                    shutil.copy2(f, here)
                k += n
                app.state.site.watcher.sync(str(here))
            c = app.state.site.career()
            if step % 4 == 0:                    # (new addresses now and then: the competitions, sides and players that have come since)
                known, new = clicks.Known(c, seed * 100 + step), []
                clicks.click(lambda u: (new.append(u), get(u))[1], known, clicks.pages(known), int(a.get("urls", 60)), log=lambda *x, **y: None)
                pool = (rnd.sample(pool, min(len(pool), int(a.get("urls", 60)) // 2)) + [u for u in dict.fromkeys(new)])[: 2 * int(a.get("urls", 60))]
            before = [get(u) for u in pool]
            ask, out, other = work / f"ask-{step}.json", work / f"said-{step}.json", work / f"home-{step}"
            ask.write_text(json.dumps(dict(urls=pool, teams=teams, holders=c.fixes.holders)), encoding="utf-8")
            p = subprocess.run([sys.executable, __file__, "scratch", str(here), str(other), str(ask), str(out)], capture_output=True, text=True, timeout=1500)
            if not out.exists():
                note("the site from nothing never answered", p.stderr[-600:], f"seed {seed} step {step}")
                continue
            said = json.loads(out.read_text(encoding="utf-8"))
            for u, x, (st, y) in zip(pool, before, said):
                count["compared"] += 1
                if x[0] != st or (w := hard.differ(hard.steady(x[1]), hard.steady(y))):
                    note("out of date", f"{x[0]} v {st}" if x[0] != st else w[:400], f"{u} · after {k} cards (seed {seed}, step {step})")
            shutil.rmtree(other, ignore_errors=True)
            count["steps"] += 1
    finally:
        live.stop()


def one(job):
    seed, a, out = job
    os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
    count, t0 = Counter(), time.time()
    work = Path(a.get("work", "work")).resolve() / f"stale-{seed}"
    work.mkdir(parents=True)
    with open(Path(out) / f"stale-{seed}.jsonl", "w", encoding="utf-8") as fh:
        def note(kind, what, where):
            count["found"] += 1
            fh.write(json.dumps(dict(kind=kind, what=what, where=where), ensure_ascii=False) + "\n")
            fh.flush()
        try:
            grown(work, note, seed, a, count)
        except Exception as e:      # noqa: BLE001
            import traceback
            note("the check itself stopped", f"{type(e).__name__}: {str(e)[:200]}", " / ".join(x.strip() for x in traceback.format_exc().splitlines()[-7:-1])[:700])
    if not count["found"]:
        shutil.rmtree(work, ignore_errors=True)
    print(f"seed {seed}: {dict(count)}, {time.time() - t0:.0f} s", flush=True)
    return count


def main() -> None:
    if sys.argv[1] == "scratch":
        return scratch(*sys.argv[2:6])
    a = {k: v for k, v in (x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))}
    out = Path(next(x for x in sys.argv[1:] if not x.startswith("--")))
    out.mkdir(parents=True, exist_ok=True)
    lo, hi = map(int, a["made"].split("-"))
    k, n = map(int, a.get("part", "1/1").split("/"))
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(int(a.get("procs", 3)), maxtasksperchild=1) as pool:
        total = sum(pool.imap_unordered(one, [(s, a, str(out)) for s in range(lo, hi + 1)[k - 1::n]], chunksize=1), Counter())
    print("in all", dict(total))
    sys.exit(1 if total["found"] else 0)


if __name__ == "__main__":
    main()
