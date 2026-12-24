"""carried_pages.py HOME WHICH [k/n] [PLAYERS]: is a page carried over new matches (server/pagerests.py) the very page it would be if it were worked out again?

The hard way: every match that can come in at once does (all but the ones the win chances are learnt from, keep.lessons: some 480 on a career of 5,300), in every competition but
half of them; every page about those is carried over, then worked out afresh with nothing kept, and must be the same to the letter. One new match changes so little that a page
which looks at other competitions too can go unseen for months. Who is a bowler, which names are two players and which ten matches were played last are held still: they are in
what a page rests on.

HOME: a careers' folder (a copy: nothing in it is changed, but the site reads and may tidy it). WHICH: 0 or 1, the one half of the competitions or the other; 2, the three
international formats; or their names, "|" between them. k/n: this share of the pages, to run several side by side. PLAYERS: how many players' pages to compare as well.

Before a page or tab goes into pagerests.CARRIED: `ALL=1` carries every page about competitions over, whether it's in there or not, and lists what differs."""

import asyncio
import json
import os
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
os.environ["STATS_PACK_HELPERS"] = os.environ["STATS_PACK_NUMBER_CHECK"] = "0"
sys.path[:0] = [str(ROOT)]


def main():
    home, which, share, players = (sys.argv[1:] + ["", "0/1", "40"][len(sys.argv) - 3:])[:4]
    k, n = map(int, share.split("/"))
    import anyio.to_thread
    from ccstats import cores
    from ccstats import keep as KEEP
    from ccstats import loader as LD
    from ccstats import rankings as RK
    from ccstats import records as RC
    from ccstats import whatfor as WF
    from ccstats.local import CareerStore
    from server import cache as CA
    from server import myteam
    from server import pagerests as PR
    from server import playerpage as PP
    from server import readyplan as RP
    from server.app import create_app
    from server.quickcheck import first_difference, same_text
    cores.MOST_HELPERS = 1

    async def here(fn, *a, **kw):
        return fn(*a)
    anyio.to_thread.run_sync = here
    app = create_app(CareerStore(Path(home)), web=ROOT / "web" / "dist", watch_every=0)
    site = app.state.site
    full = site.career()
    KEEP.DIR = None                       # (nothing kept is read, nothing is written)
    full.__dict__.pop("_kept", None)
    now = [full]
    site.career = lambda name=None: now[0]
    split, held = LD.auto_splits, []

    def one_split(parsed, where, fixes):  # (the names split by themselves: the whole career's, in both)
        if not held:
            held.append(split(parsed, where, fixes))
        return [dict(x) for x in held[0]]
    LD.auto_splits = one_split

    def build(m):
        there = set(m.source)
        return full._same_way(type(full).build(full.name, [], full.fixes, existing={s: t for s, t in full.texts.items() if s in there}, times={s: t for s, t in full.times.items() if s in there}))

    # the career one match before the lessons change: the most that can come in at once
    m, step, before_ = full.matches.sort_values(["date", "match_id"]), KEEP.LESSONS_FROM, 0
    while int(step * KEEP.LESSONS_STEP) <= len(m):
        before_, step = step, int(step * KEEP.LESSONS_STEP)
    inside, learnt = (m, step) if len(m) - step >= 200 else (m.iloc[:step - 1], before_)
    new = inside.iloc[learnt:]
    secs = sorted(new.section.unique(), key=lambda s: (RK.kind_of_section(full, s), s))
    still = {"Tests", "ODIs", "T20Is"} if which == "2" else set(secs[int(which)::2]) if which in ("0", "1") else set(which.split("|"))
    keep = still | (set(m.section) - set(secs))
    base, less = build(inside), build(inside[~inside.match_id.isin(set(new.match_id[~new.section.isin(still)]))])
    table, last = WF.table(base), RC.recent_sources(base)
    WF.table = lambda career: table
    RC.recent_sources = lambda career: last
    print(f"{len(base.matches) - len(less.matches)} matches come in, none of them in {sorted(still)}", flush=True)
    if os.environ.get("ALL") == "1":
        for p, t in PR.ALWAYS_AFRESH:
            PR.CARRIED[p].add(t)

    def text(career, a):
        path, _, query = a.partition("?")
        out: list = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(x):
            if x["type"] == "http.response.body":
                out.append(x.get("body", b""))
        now[0], names = career, set()
        token = CA.ASKED.set(names)
        try:
            asyncio.run(app({"type": "http", "method": "GET", "path": path, "raw_path": path.encode(), "query_string": query.encode(), "headers": [(b"host", b"127.0.0.1")],
                             "scheme": "http", "server": ("127.0.0.1", 80), "client": ("127.0.0.1", 0), "root_path": "", "http_version": "1.1"}, receive, send))
        finally:
            CA.ASKED.reset(token)
        body = b"".join(out)
        ticked = re.search(rb'"ticked":\s*(\[[^\]]*\])', body)
        return body, (json.loads(ticked[1]) if ticked else None), names

    laid = RP.stages(base, myteam.teams_by_latest(base, site.my_teams(base)), site.remembered(base))
    asks = [a for a in dict.fromkeys(x for st in laid for kind, x in st if kind == "ask") if (s := PR.about(base, a, ["?"])) and (s == ["?"] or set(s) <= keep)]
    t0, made = time.time(), []
    for a in asks[k::n]:
        _, shown, names = text(less, a)
        if set(PR.about(less, a, shown) or ["?"]) <= keep:
            CA.page_made(less, a, PR.of(less, a, shown, "own"), names, shown)
            made.append(a)
    t1 = time.time()
    got = [a for a in made if CA.page_carried(base, a, lambda shown, a=a: PR.of(base, a, shown, "own"), lambda x, shown, a=a: PR.own_answer(x, PR.about(base, a, shown) or []))]
    quick = {a: text(base, a)[0] for a in got}
    CA._LAST.clear()
    base.__dict__.pop("_kept", None)
    t2, wrong, first, tab = time.time(), Counter(), {}, lambda a: (PR._split(a)[0], PR._split(a)[1].get("tab", ""))
    for a in got:
        fresh = text(base, a)[0]
        if fresh != quick[a]:
            wrong[tab(a)] += 1
            first.setdefault(tab(a), (a, first_difference(quick[a].decode(), fresh.decode())))
    print(f"{len(made)} pages about competitions with nothing new, {len(got)} carried over, {sum(wrong.values())} not the same "
          f"({t1 - t0:.0f} s without the new matches, {t2 - t1:.0f} s with them, {time.time() - t2:.0f} s afresh)", flush=True)
    for x, c in wrong.most_common():
        print(f"  {c:3} {' · '.join(x)} :: {unquote(first[x][0])[:120]} :: {first[x][1][:260]}", flush=True)
    right, not_ = Counter(map(tab, got)), Counter(tab(a) for a in made if a not in set(got))
    print("the same:", ", ".join(f"{p[5:]} {t} {c}" for (p, t), c in sorted(right.items()) if (p, t) not in wrong), flush=True)
    print("not carried over:", ", ".join(f"{p[5:]} {t} {c}" for (p, t), c in sorted(not_.items())), flush=True)
    there, was = PP._where(base), PP._where(less)
    both = sorted(p for p in there if p in was and set(there[p][0]) <= keep)
    same = [p for p in both if PP.rests_on(less, ("player", p)) == PP.rests_on(base, ("player", p))]
    random.Random(7).shuffle(same)
    t3, bad, seen = time.time(), 0, same[k::n][:int(players)]
    for p in seen:
        x, y = (same_text(PP.page(c, p, *PP.picks(c, p, "", ""))) for c in (less, base))
        if x != y:
            bad += 1
            print("  player", p, "::", first_difference(x, y)[:300], flush=True)
    print(f"players: {len(both)} with nothing new, {len(same)} carried over; {len(seen)} looked at, {bad} not the same ({time.time() - t3:.0f} s)", flush=True)


if __name__ == "__main__":
    main()
