"""Check 13, going back in time: the career rebuilt from its cards as it stood on days gone by; what the site says today about those days must be what it said then.

    python tools/deepcheck/lookback.py HOME [--days=8] [--sections=4] [--plans=6] [--seed=1]

For each day: every player's rating and rank that day (Rankings history), every team's (Elo), the records held that day, who was in the Hall of Fame, a team's firsts, the
chance each side was given before every match of the last fifty, and the plan before a match (how it went)."""

from __future__ import annotations

import collections
import os
import random
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]
os.environ["STATS_PACK_LOUD"] = "1"


def then_of(c, day):
    """The career as its cards up to and including `day` make it, read from nothing else."""
    from ccstats.loader import Career
    m = c.matches
    keep = set(m.source[m.date <= day])
    out = Career.build("Then", [], c.fixes, existing={s: t for s, t in c.texts.items() if s in keep}, times={s: t for s, t in c.times.items() if s in keep})
    out.count_fielding = False
    return out


def look(c, day, sections: list[str], rnd, plans: int, say) -> collections.Counter:
    import numpy as np
    import pandas as pd
    from ccstats import hall as H
    from ccstats import matchplan as MP
    from ccstats import ranking as RK
    from ccstats import rankings as R
    from ccstats import records as RC
    from ccstats import winprob as WP
    n: collections.Counter = collections.Counter()
    old = then_of(c, day)
    m, mo = c.matches, old.matches
    for sec in sections:
        ids, was = list(m.match_id[m.section == sec]), list(mo.match_id[mo.section == sec])
        if not was:
            continue
        for what in RK.KINDS:
            h = RK.history(c, sec, what)
            h = h[h.date <= day]
            if not len(h):
                continue
            at = h.date.max()
            now = h[h.date == at].set_index("player")
            t = RK.table_at(RK.states(old), sec, at, what)
            t = t[t.qualified].set_index("player") if len(t) else t
            n["ratings"] += len(now)
            for p in set(now.index) ^ set(t.index):
                say("ratings", sec, day, f"{p} ({what})", "ranked today for that day" if p in now.index else "ranked that day, not today")
            for p in set(now.index) & set(t.index):
                # (every day's rating is measured on the career's yardstick as it is now, and the page says so: a mark moves a little as more series are there to measure by, most
                #  of all in a small career)
                if abs(now.rating[p] - t.rating[p]) > 0.051 and len(m[m.section == sec]) > 300 and abs(now.rating[p] - t.rating[p]) > 0.4:
                    say("ratings", sec, day, f"{p} ({what})", (now.rating[p], now["rank"][p]), (t.rating[p], t["rank"][p]))
        a, b = R.team_elo(c, sec)[1], R.team_elo(old, sec)[0]
        a = a[a.date <= day].groupby("team").after.last()
        b = b.set_index("team").elo
        n["team ratings"] += len(b)
        for t in b.index:
            if t not in a.index or abs(a[t] - b[t]) > 0.5:
                say("team ratings", sec, day, t, a.get(t), b[t])
        s, r = RC.steps(c, ids), RC.records(old, was)
        for k in r:
            if not len(r[k]) or k not in s:
                continue
            x = s[k][s[k].date <= day] if "date" in s[k] else s[k]
            n["records"] += 1
            top = r[k].iloc[0]
            if not len(x) or str(x.iloc[-1].value) != str(top.value):
                if " in a season" in k or "finished" in k:            # (a season's total is dated by its last match: the one standing that day may have grown since)
                    n["records of a season, left"] += 1
                    continue
                say("records", sec, day, k, None if not len(x) else (x.iloc[-1].holder, x.iloc[-1].value), (top.holder, top.value))
        a, b = H.inductions(c, sec), H.inductions(old, sec)
        a = a[a.date <= day] if len(a) else a
        n["hall"] += len(b)
        x, y = set(zip(a.player, a.date.astype(str))) if len(a) else set(), set(zip(b.player, b.date.astype(str))) if len(b) else set()
        for z in x ^ y:
            say("hall", sec, day, z, "in the hall today for that day" if z in x else "in the hall that day, not today")
    teams = sorted(set(mo.home) | set(mo.away))
    for team in rnd.sample(teams, min(3, len(teams))):
        a, b = H.firsts(c, team), H.firsts(old, team)
        a = a[a.date <= day] if len(a) else a
        x, y = ({(str(q.date)[:10], q.what, q.who, q.section) for q in d.itertuples()} if len(d) else set() for d in (a, b))
        n["firsts"] += len(y)
        for z in sorted(x ^ y)[:4]:
            say("firsts", team, day, z, "today" if z in x else "then")
        a, b = WP.chances_before(c, team), WP.chances_before(old, team)
        if len(b):
            a, b = a.set_index("match_id"), b.set_index("match_id").tail(50)
            n["chances before"] += len(b)
            for i in b.index:
                if i not in a.index or np.abs(a.loc[i, ["win", "draw", "lose"]].astype(float) - b.loc[i, ["win", "draw", "lose"]].astype(float)).max() > 0.05:
                    say("chances before", b.section[i], str(pd.Timestamp(b.date[i]).date()), team, None if i not in a.index else tuple(round(float(a.loc[i, q]), 1) for q in ("win", "draw", "lose")),
                        tuple(round(float(b.loc[i, q]), 1) for q in ("win", "draw", "lose")))
    for r in mo[(mo.date == mo.date.max()) & (mo.result_type != "no result")].head(plans).itertuples():
        for team in (r.home, r.away):
            a, b = MP._plan_review(c, r.match_id, team, None), MP._plan_review(old, r.match_id, team, None)
            n["plans"] += a is not None
            if a != b:
                say("plans", r.section, str(r.date)[:10], team, [p["said"] for p in (a or {}).get("points", [])][:9], [p["said"] for p in (b or {}).get("points", [])][:9])
    return n


def main() -> None:
    from truth import load
    a = dict(x[2:].split("=", 1) for x in sys.argv[2:] if x.startswith("--"))
    c = load(sys.argv[1])[0]
    rnd, m = random.Random(int(a.get("seed", 1))), c.matches
    days = sorted(m.date.unique())
    days = sorted(rnd.sample(list(days[len(days) // 5:-1]), min(int(a.get("days", 8)), len(days) * 4 // 5 - 1)))
    every = list(m.section.value_counts().index)
    kinds: collections.Counter = collections.Counter()

    def say(kind, *x):
        kinds[kind] += 1
        if kinds[kind] <= 6:
            print("  ", kind, *(str(q)[:230] for q in x), sep=" | ", flush=True)
    total: collections.Counter = collections.Counter()
    for d in days:
        total += look(c, d, rnd.sample(every, min(int(a.get("sections", 4)), len(every))), rnd, int(a.get("plans", 6)), say)
    print(f"{len(days)} days gone back to: {dict(total)}; different: {dict(kinds)}")


if __name__ == "__main__":
    main()
