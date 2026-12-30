"""Partnerships, with the two batters in each where the scorecard lets us tell.

A scorecard gives the batting order, each batter's runs and the fall of wickets
("1-49 2-57 ..."), but not who was out at each wicket.  Usually only one order of
dismissals fits the numbers: a batter can't be out at 2-57 having made 60, and
across the innings every batter's runs have to fit into the stands they were part
of.  We try every order of dismissals that fits; when all of them agree on who
batted together in a stand, the stand gets its two names, otherwise it is left
as "3rd wicket" without names.
"""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd

from . import keep as KEEP
from .stats import begun_in

STAND_COLUMNS = ["match_id", "innings_no", "team", "opposition", "wicket", "runs", "start", "end", "unbroken",
                 "batter1", "batter2", "known"]
TYPES = {**dict.fromkeys(("innings_no", "wicket", "runs", "start", "end"), "int64"), "unbroken": bool, "known": bool}     # (with no stands at all too: until 25 December Stories → Pairs was
# an error for a competition whose only game hadn't had one)
MAX_SOLUTIONS = 1024  # every order there can be (at each of ten wickets, one of two): a stand is named only when all of them agree


def every_order(runs: list[int], outs: list[bool], fall: list[int], total: int, most: int, tell, rest: bool = False) -> None:
    """Every order of dismissals that fits a scorecard, at most `most` of them: `tell(gone, pairs, last)` is called with each: who was out at each
    wicket (0 = the first opener), the two in for each stand that was broken, and the two together at the end (None when one was left, or nobody). The
    lists it is given are used again for the next one.
    An order fits when every batter's runs can be shared out over the stands they were in for, which they can when no run of stands holds fewer runs than those who
    came and went within it made; so one is given up as soon as the runs of those already out don't fit (24 December: four times as fast as looking once every
    wicket was placed). `rest`: these are only the innings' first wickets, so whoever is in after them can make more and be out later."""
    n, wkts = len(runs), len(fall)
    if n < 2:
        return
    # upto[k]: the runs of the first k stands; stands s to e hold upto[e + 1] - upto[s] between them
    upto, last = [0], 0
    for score in [*fall, total]:
        upto.append(upto[-1] + max(0, score - last))
        last = score
    # still[i]: whether anybody from the i-th batter on was out (one who's out has to have come in)
    still = [False] * (n + 1)
    for i in range(n - 1, -1, -1):
        still[i] = still[i + 1] or outs[i]
    enter = [0] * n
    # need[s]: the runs of those who came in at stand s or later and have gone: they were all made in the stands from s on
    need = [0] * (wkts + 2)
    gone, pairs = [0] * wkts, [(0, 0)] * wkts
    found = 0

    def leaves(i: int, k: int) -> bool:
        """The i-th batter gone at the end of stand k: their runs added to `need`; whether everybody's still fit."""
        r, end, ok = runs[i], upto[k + 1], True
        for s in range(enter[i] + 1):
            need[s] += r
            if need[s] > end - upto[s]:
                ok = False
        return ok

    def back(i: int) -> None:
        r = runs[i]
        for s in range(enter[i] + 1):
            need[s] -= r

    def go(k: int, a: int, b: int, nxt: int) -> None:
        """Stand k with batters a and b in (b is -1 when nobody was left to come in); nxt is the next one in."""
        nonlocal found
        if k == wkts and rest:
            found += 1
            tell(gone, pairs, None)
            return
        if k == wkts:           # every wicket placed: whoever is in must be not out, and nobody who never came in can be out
            if outs[a] or (b >= 0 and outs[b]) or still[nxt]:
                return
            ok = leaves(a, k)
            if b >= 0:
                ok = leaves(b, k) and ok
                back(b)
            back(a)
            if ok:
                found += 1
                tell(gone, pairs, None if b < 0 else (a, b) if a < b else (b, a))
            return
        if b < 0:
            return
        pairs[k] = (a, b) if a < b else (b, a)
        for x, other in ((a, b), (b, a)):
            if outs[x]:
                if leaves(x, k):
                    gone[k] = x
                    if nxt < n:
                        enter[nxt] = k + 1
                        go(k + 1, other, nxt, nxt + 1)
                    else:
                        go(k + 1, other, -1, nxt)
                back(x)
                if found >= most:
                    return

    go(0, 0, 1, 2)


def _solve(order: list[tuple[str, int, bool]], fall: list[int], total: int, rest: bool = False) -> list[tuple[str, str] | None]:
    """For each stand (one per wicket that fell, plus the unbroken one at the end if
    two batters were still in), the two batters if every fitting order agrees. `rest`: the first wickets of an innings that went on."""
    wkts, names = len(fall), [o[0] for o in order]
    seen: list[set] = [set() for _ in range(wkts + 1)]

    def tell(_gone, pairs, last) -> None:
        for k in range(wkts):
            seen[k].add(pairs[k])
        if last:
            seen[wkts].add(last)
    every_order([o[1] for o in order], [o[2] for o in order], fall, total, MAX_SOLUTIONS, tell, rest)
    out: list = []
    for both in seen:
        said = {tuple(sorted((names[a], names[b]))) for a, b in both}
        out.append(next(iter(said)) if len(said) == 1 else None)
    return out


def _solve_batch(jobs: list) -> list:
    """Innings shapes solved one after another (on a helper: cores.py)."""
    out = []
    for order, fall, *more in jobs:
        try:
            out.append(_solve(list(order), list(fall), *more))
        except RecursionError:
            out.append([None] * (len(fall) + 1))
    return out


SOLVE_FEW = 400     # fewer innings shapes than this to solve are done here (starting helpers costs a second or two)


def stands(career, ids) -> pd.DataFrame:
    """One row per partnership in these matches: wicket (1 = opening stand), runs,
    score at the start and end, unbroken, and the two batters (`known` False when
    the scorecard can't tell who they were)."""
    ids = set(ids)
    # every stand worked out once per career (two pages asking at once wait for one answer: keep.on_career)
    cache = KEEP.on_career(career, ("all_stands",), lambda: _all_stands(career))
    return cache[cache.match_id.isin(ids)].reset_index(drop=True)


def _all_stands(career) -> pd.DataFrame:
    """Every stand in the career, in the order of its innings: each competition's kept under the exact contents of its own matches (24 December: after every
    new match, every innings ever played was gone through again, on each of the cores)."""
    m = career.matches
    ids = {sec: x for sec, x in m.groupby("section").match_id}

    def make(secs):
        st = _stands_in(career, None if len(secs) == len(ids) else set(pd.concat([ids[x] for x in secs])))
        if len(secs) == 1:
            return {secs[0]: st}
        of = st.match_id.map(dict(zip(m.match_id, m.section)))
        return {x: st[(of == x).to_numpy()].reset_index(drop=True) for x in secs}
    parts = [x for x in KEEP.by_groups(career, "stands", ids, make, ("ccstats.partnerships",)).values() if len(x)]
    if not parts:
        return pd.DataFrame(columns=STAND_COLUMNS).astype(TYPES)
    st = pd.concat(parts, ignore_index=True)
    first: dict = {}
    for i, k in enumerate(zip(begun_in(career).match_id.tolist(), begun_in(career).innings_no.tolist())):
        first.setdefault(k, i)
    at = np.fromiter((first[k] for k in zip(st.match_id.tolist(), st.innings_no.tolist())), dtype="int64", count=len(st))
    return st.take(np.argsort(at, kind="stable")).reset_index(drop=True)


def _stands_in(career, ids=None) -> pd.DataFrame:
    """Every stand in these matches (all of them when left out), worked out afresh (plain lists, one pass over each table)."""
    cut = (lambda t: t) if ids is None else (lambda t: t[t.match_id.isin(ids)])
    inn = cut(begun_in(career))
    bat = cut(career.batting).sort_values(["match_id", "innings_no", "position"])
    fow = cut(career.fow).sort_values(["match_id", "innings_no", "wicket"])
    falls: dict = {}
    for mid, no, sc in zip(fow.match_id.tolist(), fow.innings_no.tolist(), fow.score.tolist()):
        falls.setdefault((mid, no), []).append(int(sc))
    did = bat[bat.did_bat]
    end = did[did.how_out == "not out"]
    left_in = dict.fromkeys(zip(did.match_id.tolist(), did.innings_no.tolist()), 0) | Counter(zip(end.match_id.tolist(), end.innings_no.tolist()))
    orders: dict = {}
    hurt: dict = {}         # (where somebody left hurt: which of those who batted was the first to)
    for mid, no, p, x, o, how in zip(did.match_id.tolist(), did.innings_no.tolist(), did.player.tolist(),
                                     did.runs.tolist(), did.out.tolist(), did.how_out.astype(str).tolist()):
        them = orders.setdefault((mid, no), [])
        if "retired" in how.lower():
            hurt.setdefault((mid, no), len(them))
        them.append((p, int(x), bool(o)))
    batted = set(zip(bat.match_id.tolist(), bat.innings_no.tolist()))
    # (an innings the scorecard lists that never began, an abandoned game's "0/0, 0 overs", has no stand: 23 December)
    inn = inn[(inn.balls > 0) | (inn.runs > 0) | (inn.wickets > 0)]
    cols = [inn[c].tolist() for c in ("match_id", "innings_no", "team", "opposition", "runs", "all_out")]
    # each innings' shape (the order, the falls and the total) when the stands can be worked out from it
    shapes: dict = {}
    for mid, no, runs_ in zip(cols[0], cols[1], cols[4]):
        key = (mid, no)
        if key in batted:
            fall = falls.get(key, [])
            order = orders.get(key, [])
            if sum(o[2] for o in order) == len(fall) and fall == sorted(fall):
                at = hurt.get(key)
                if at is None:
                    shapes[key] = (tuple(order), tuple(fall), int(runs_))
                elif 2 <= at <= len(fall) + 1:      # (somebody left hurt, so a later stand can have had three batters in it: the stands before they came in are as any innings', 25 December)
                    shapes[key] = (tuple(order[:at]), tuple(fall[:at - 1]), fall[at - 2], True)
    # the same innings shape is only solved once, ever: answers are kept on disk under their own inputs (keep.py)
    solved = KEEP.memo("stands")
    known = len(solved)
    # many new shapes (a first start, or an update to how partnerships are worked out): solved on all cores first
    todo = [sk for sk in dict.fromkeys(shapes.values()) if sk not in solved]
    if todo:
        from .cores import helpers_for, share_out
        got = share_out(_solve_batch, todo, helpers_for(len(todo), SOLVE_FEW))
        if got is not None:
            solved.update(zip(todo, got))
    rows = []
    for mid, no, team, opp, runs_, all_out in zip(*cols):
        key = (mid, no)
        fall = falls.get(key, [])
        total = int(runs_)
        pairs: list = [None] * (len(fall) + 1)
        sk = shapes.get(key)
        if sk is not None:
            if sk not in solved:
                try:
                    solved[sk] = _solve(list(sk[0]), list(sk[1]), *sk[2:])
                except RecursionError:
                    solved[sk] = pairs
            pairs = [*solved[sk], *pairs[len(solved[sk]):]]
        bounds = [0] + fall
        for k, score in enumerate(fall):
            p = pairs[k]
            rows.append((mid, no, team, opp, k + 1, score - bounds[k], bounds[k], score,
                         False, p[0] if p else "", p[1] if p else "", p is not None))
        start = bounds[-1]
        # (no stand after a wicket that fell with the last ball: nobody else came in; 24 December: a tenth-wicket stand of 0 by nobody, in 427 innings of the owner's career)
        if not all_out and len(fall) < 10 and (total > start or left_in.get(key, 2) >= 2):
            p = pairs[len(fall)] if len(pairs) > len(fall) else None
            rows.append((mid, no, team, opp, len(fall) + 1, total - start, start, total,
                         True, p[0] if p else "", p[1] if p else "", p is not None))
    if len(solved) != known:
        KEEP.changed("stands")
    return pd.DataFrame(rows, columns=STAND_COLUMNS).astype(TYPES)


def big_stands(career, ids, team: str, n: int = 10) -> pd.DataFrame:
    """The team's biggest partnerships in these matches, biggest first (an unbroken one first among equals, then the
    earlier), with the date, the opponents and the two batters (blank when the scorecard can't tell)."""
    s = stands(career, ids)
    s = s[s.team == team]
    if s.empty:
        return s.assign(date=pd.Series(dtype="datetime64[ns]"))
    m = career.matches.set_index("match_id")
    s = s.assign(date=s.match_id.map(m.date))
    return s.sort_values(["runs", "unbroken", "date"], ascending=[False, False, True]).head(n).reset_index(drop=True)


def by_wicket(s: pd.DataFrame) -> pd.DataFrame:
    """Stands (from `stands`) summed up for each wicket, the way cricket counts them: an unbroken stand's runs count
    and it can be the best (best_unbroken: shown with a *), and the average is the runs over the stands that were
    broken, as a batting average is runs over dismissals (none broken yet: no average)."""
    cols = ["wicket", "stands", "broken", "runs", "average", "best", "best_unbroken"]
    if s.empty:
        return pd.DataFrame(columns=cols)
    s = s.sort_values(["runs", "unbroken"], ascending=[False, False])  # an unbroken stand first among equals
    g = s.groupby("wicket")
    d = pd.DataFrame({"stands": g.size(), "broken": g.unbroken.apply(lambda u: int((~u).sum())), "runs": g.runs.sum(),
                      "best": g.runs.first(), "best_unbroken": g.unbroken.first()}).reset_index()
    d["average"] = d.runs / d.broken.where(d.broken > 0)
    return d[cols]


def suffix(n: int) -> str:
    return "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def pair_name(r) -> str:
    return f"{r.batter1} & {r.batter2}" if r.known else ""
