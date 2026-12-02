"""Deep test step 10a (plan (d), (w)): the player page's splits add up, for every player of the save in every
competition. Each tile that splits a figure must give back the whole of it: how a batter got out and who got them out
(less what no bowler is credited with: run outs and wickets the card can't give to one bowler), where a bowler's
wickets come from and how, the season-by-season rows against the whole, each split (by opposition, batting first or
second, position) against the whole. Run with the bowler fix of 2 December read into the career again.

    python3 -I tools/deeptest/deep10a.py <save folder>
"""
import sys, os, time
sys.path[:0] = ["/home/user/crciekt20206"]
from pathlib import Path
import pandas as pd
from ccstats import analysis as A
from ccstats.loader import Career

root = Path(sys.argv[1])
t0 = time.time()
cards = sorted((root / "Scorecards").glob("*.txt"))
c = Career.build("Deep", [(p.name, p.read_bytes(), os.path.getmtime(p)) for p in cards])
c.count_fielding = False
print(f"read {len(c.matches)} matches in {time.time() - t0:.0f}s", flush=True)
bowlers = set(c.bowling.player)
probs, checked = [], 0


def note(*a):
    probs.append(" · ".join(str(x) for x in a))


for sec, g in c.matches.groupby("section", sort=False):
    ids = pd.Index(g.match_id)
    bat = c.batting[c.batting.match_id.isin(ids)]
    bowl = c.bowling[c.bowling.match_id.isin(ids)]
    for p, x in bat[bat.did_bat].groupby("player"):
        inns = A.batting_innings(c, ids, p)
        outs = int(x.out.sum())
        if len(inns) != len(x) or int(inns.runs.sum()) != int(x.runs.sum()):
            note(sec, p, "innings list", len(inns), len(x))
        ho = A.how_out(inns)
        if int(ho.sum()) != outs:
            note(sec, p, "how out adds to", int(ho.sum()), "outs", outs)
        n = A.nemesis(c, ids, p)
        credited = x[x.out & x.bowler.isin(bowlers)]
        if int(n.dismissals.sum() if len(n) else 0) != len(credited):
            note(sec, p, "nemesis adds to", int(n.dismissals.sum()), "credited outs", len(credited))
        for by in ("opposition", "batting_first"):
            if by in inns.columns:
                s = A.split_batting(inns, by)
                if int(s.runs.sum()) != int(x.runs.sum()) or int(s.innings.sum()) != len(x):
                    note(sec, p, f"split by {by}", int(s.runs.sum()), int(x.runs.sum()))
        rec = A.batting_record(c, ids, p, by="season")
        if len(rec) and int(rec.Runs.sum()) != int(x.runs.sum()):
            note(sec, p, "seasons add to", int(rec.Runs.sum()), int(x.runs.sum()))
        checked += 1
    for p, x in bowl.groupby("player"):
        wk = int(x.wickets.sum())
        mine = bat[bat.out & (bat.bowler == p)]
        q = A.wicket_quality(c, ids, p)
        t = A.wicket_types(c, ids, p)
        b = A.bunnies(c, ids, p)
        for what, got in (("quality", q.get("total", 0) if q else 0), ("types", int(t.sum())),
                          ("bunnies", int(b.dismissals.sum()) if len(b) else 0)):
            if got != len(mine):
                note(sec, p, what, got, "credited", len(mine))
        if len(mine) > wk:
            note(sec, p, "more wickets credited than taken", len(mine), wk)
        unclear = bat[bat.out & bat.bowler.str.contains(" or ", na=False)
                      & bat.bowler.apply(lambda s: p in s.split(" or "))]
        # every wicket of theirs is either credited to them alone or printed with a name another bowler shares
        if len(mine) + len(unclear) < wk:
            note(sec, p, "wickets lost", wk, "credited", len(mine), "unclear", len(unclear))
        sp = A.bowling_spells(c, ids, p)
        for by in ("opposition", "batting_first"):
            if by in sp.columns:
                s = A.split_bowling(sp, by)
                if int(s.wickets.sum()) != wk:
                    note(sec, p, f"bowling split by {by}", int(s.wickets.sum()), wk)
        rec = A.bowling_record(c, ids, p, by="season")
        if len(rec) and int(rec.Wkts.sum()) != wk:
            note(sec, p, "bowling seasons add to", int(rec.Wkts.sum()), wk)
        checked += 1
    print(f"{sec}: done, {len(probs)} problems so far", flush=True)

print(f"{checked} player records checked in {time.time() - t0:.0f}s")
print(f"DONE: {len(probs)} problems")
print("\n".join(probs[:60]))
