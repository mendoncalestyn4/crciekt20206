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

import pandas as pd

from . import keep as KEEP

STAND_COLUMNS = ["match_id", "innings_no", "team", "opposition", "wicket", "runs", "start", "end", "unbroken",
                 "batter1", "batter2", "known"]
MAX_SOLUTIONS = 400  # stop looking after this many orders that fit (the stand then stays unnamed if they disagree)


def _fits(runs: list[int], spans: list[tuple[int, int]], stand_runs: list[int]) -> bool:
    """Can every batter's runs be shared out over the stands they batted in?
    Each stand holds at most its own runs.  Batters are at the crease for a run of
    consecutive stands, so filling each stand from the batter who leaves soonest is
    enough to decide it.  (Only the batters at the crease for a stand are looked at: those whose span has begun and
    not yet ended, kept as the stands go by.)"""
    left = list(runs)
    starts: dict = {}
    for i, (a, _) in enumerate(spans):
        starts.setdefault(a, []).append(i)
    active: list = []
    for k, cap in enumerate(stand_runs):
        active = [i for i in active if spans[i][1] >= k] + [i for i in starts.get(k, ()) if spans[i][1] >= k]
        here = sorted((spans[i][1], i) for i in active if left[i] > 0)
        for _, i in here:
            take = min(cap, left[i])
            left[i] -= take
            cap -= take
            if cap == 0:
                break
        for i in active:
            if spans[i][1] == k and left[i] > 0:
                return False
    return all(v == 0 for v in left)


def _solve(order: list[tuple[str, int, bool]], fall: list[int], total: int) -> list[tuple[str, str] | None]:
    """For each stand (one per wicket that fell, plus the unbroken one at the end if
    two batters were still in), the two batters if every fitting order agrees."""
    n = len(order)
    wkts = len(fall)
    bounds = [0] + fall + [total]
    stand_runs = [max(0, bounds[k + 1] - bounds[k]) for k in range(wkts + 1)]
    names = [o[0] for o in order]
    runs = [o[1] for o in order]
    outs = [o[2] for o in order]
    pairs_seen: list[set] = [set() for _ in range(wkts + 1)]
    found = 0

    def go(k: int, crease: list[int], nxt: int, enter: list[int], leave: list[int], pairs: list):
        nonlocal found
        if found >= MAX_SOLUTIONS:
            return
        if k == wkts:  # all wickets placed: whoever is left must be not out
            if any(outs[i] for i in crease):
                return
            if any(outs[i] for i in range(nxt, n)):  # someone out who never came in
                return
            spans = [(enter[i], leave[i] if leave[i] >= 0 else wkts) for i in range(nxt)]
            if not _fits(runs[:nxt], spans, stand_runs):
                return
            found += 1
            for j, p in enumerate(pairs):
                pairs_seen[j].add(p)
            if len(crease) == 2:
                pairs_seen[wkts].add(tuple(sorted(names[i] for i in crease)))
            return
        if len(crease) < 2:
            return
        here = tuple(sorted(names[i] for i in crease))
        for x in crease:
            if not outs[x] or runs[x] > fall[k] - bounds[enter[x]]:
                continue
            rest = [i for i in crease if i != x]
            leave2 = list(leave)
            leave2[x] = k
            enter2 = list(enter)
            nxt2 = nxt
            if nxt < n:
                rest.append(nxt)
                enter2[nxt] = k + 1
                nxt2 = nxt + 1
            go(k + 1, rest, nxt2, enter2, leave2, pairs + [here])

    if n < 2:
        return [None] * (wkts + 1)
    enter = [0] * n
    leave = [-1] * n
    go(0, [0, 1], 2, enter, leave, [])
    return [next(iter(s)) if len(s) == 1 else None for s in pairs_seen]


def _solve_batch(jobs: list) -> list:
    """Innings shapes solved one after another (on a helper: cores.py)."""
    out = []
    for order, fall, total in jobs:
        try:
            out.append(_solve(list(order), list(fall), total))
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
    """Every stand in the career, worked out once (plain lists, one pass over each table)."""
    inn = career.innings
    bat = career.batting.sort_values(["match_id", "innings_no", "position"])
    fow = career.fow.sort_values(["match_id", "innings_no", "wicket"])
    falls: dict = {}
    for mid, no, sc in zip(fow.match_id.tolist(), fow.innings_no.tolist(), fow.score.tolist()):
        falls.setdefault((mid, no), []).append(int(sc))
    did = bat[bat.did_bat]
    gone = did.how_out.astype(str).str.contains("retired", case=False)
    retired = set(zip(did.match_id[gone].tolist(), did.innings_no[gone].tolist()))
    orders: dict = {}
    for mid, no, p, x, o in zip(did.match_id.tolist(), did.innings_no.tolist(), did.player.tolist(),
                                did.runs.tolist(), did.out.tolist()):
        orders.setdefault((mid, no), []).append((p, int(x), bool(o)))
    batted = set(zip(bat.match_id.tolist(), bat.innings_no.tolist()))
    # (an innings the scorecard lists that never began, an abandoned game's "0/0, 0 overs", has no stand: 23 December)
    inn = inn[(inn.balls > 0) | (inn.runs > 0) | (inn.wickets > 0)]
    cols = [inn[c].tolist() for c in ("match_id", "innings_no", "team", "opposition", "runs", "all_out")]
    # each innings' shape (the order, the falls and the total) when the stands can be worked out from it
    shapes: dict = {}
    for mid, no, runs_ in zip(cols[0], cols[1], cols[4]):
        key = (mid, no)
        if key in batted and key not in retired:
            fall = falls.get(key, [])
            order = orders.get(key, [])
            if sum(o[2] for o in order) == len(fall) and fall == sorted(fall):
                shapes[key] = (tuple(order), tuple(fall), int(runs_))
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
                    solved[sk] = _solve(list(sk[0]), list(sk[1]), sk[2])
                except RecursionError:
                    solved[sk] = pairs
            pairs = solved[sk]
        bounds = [0] + fall
        for k, score in enumerate(fall):
            p = pairs[k]
            rows.append((mid, no, team, opp, k + 1, score - bounds[k], bounds[k], score,
                         False, p[0] if p else "", p[1] if p else "", p is not None))
        if not all_out and len(fall) < 10:
            p = pairs[len(fall)] if len(pairs) > len(fall) else None
            start = bounds[-1]
            rows.append((mid, no, team, opp, len(fall) + 1, total - start, start, total,
                         True, p[0] if p else "", p[1] if p else "", p is not None))
    if len(solved) != known:
        KEEP.changed("stands")
    return pd.DataFrame(rows, columns=STAND_COLUMNS)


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
