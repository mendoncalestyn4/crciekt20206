"""The numbers behind the player page's picked charts (the owner's picks of 23 December, design/chart-ideas/README.md): where the
runs come from (22A), how they get out (23A) and the bowler's plan (23D), season by season (24B), conversion (25E, 25H), where
they batted (27B), the position they walk into (28E, 28G) and each opponent (29A, 29D).

Everybody is set against **the usual batter in the same place in the order in the same competition**: a number eleven is never
marked down for not batting like a number three. With several competitions ticked together each innings is compared with its
own competition's usual first and only then added up, so any of them can be counted together fairly."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .keep import ids_key, on_career
from .luckgroups import rows as every_innings
from .walkin import kind, quarter

# the four questions of an innings (25E): get in, go on, finish it, go big; in a T20 the fifty is the big score
MARKS = {"multi": (20, 50, 100, 150), "one": (20, 50, 100, 150), "t20": (10, 30, 50, 100)}
# the three stages of an innings the bowler's plan goes by (23D): new at the crease, getting set, well set
STAGES = {"multi": (0, 10, 50), "one": (0, 10, 50), "t20": (0, 10, 30)}
FINISH = {"multi": (50, 100), "one": (50, 100), "t20": (30, 50)}       # who finishes the job (25H)
BIG = {"multi": 100, "one": 100, "t20": 50}                            # a season's star (24B)
WAYS = ("caught", "bowled", "lbw", "run out", "stumped")
ORDER_TOP = 7                  # where nobody has batted often enough in a place, the usual of the first seven stands in
FEW = 10                       # fewer innings than this: shown, but pale
PLACE = [["section", "position"], ["section"]]                          # the usual batter in the same place in the order, else anywhere in it
SEASON_PLACE = [["section", "season", "position"], *PLACE]              # that season, else ever


def _outs(d: pd.DataFrame) -> dict:
    return dict(runs=d.runs, o=d.out.astype(int))


def _ways(d: pd.DataFrame) -> dict:
    """How many were out, and how many each way."""
    out = d.out.astype(bool)
    return dict(one=out.astype(int), **{w: (out & (d.how_out == w)).astype(int) for w in dict.fromkeys([*WAYS, *d.how_out[out].unique()])})


def everybody(career, secs, ids=None) -> pd.DataFrame:
    """Every innings of these competitions (or of those of their matches in `ids`), with how each came in and got out."""
    d = on_career(career, ("every_innings", tuple(secs)), lambda: pd.concat([every_innings(career, s)["bat"] for s in secs], ignore_index=True))
    return d if ids is None else on_career(career, ("every_innings", tuple(secs), ids_key(ids)), lambda: d[d.match_id.isin(set(ids))])


def everybodys(career, secs, ids, what: str, keys: list[list[str]], counted) -> list[tuple]:
    """What everybody's innings come to: `counted(innings)` gives the figures of each ({name: one for every innings}), added up here for the same values of each of
    `keys`; once for these competitions and matches, as every player's page is set beside them. `what`: a name for `counted`, different for every one."""
    def make():
        d = everybody(career, secs, ids)
        got = counted(d)
        d = pd.DataFrame({**{k: d[k] for k in ("section", "season", "position")}, **got})
        return [(k, d.groupby(k, observed=True)[[c for c in got if c not in k]].sum()) for k in keys]
    return on_career(career, ("everybodys", tuple(secs), None if ids is None else ids_key(ids), what, repr(keys)), make)


def usual(all_: list[tuple], mine: pd.DataFrame, num: str, den: str, least: int = 10) -> np.ndarray:
    """For each row of `mine`, what everybody's innings (`all_`: everybodys's sums) come to (num ÷ den) with the same values of the first columns they were added
    up by; where there are fewer than `least` (of den) of those, of the next, and so on."""
    out = np.full(len(mine), np.nan)
    for k, g in all_:
        r = (g[num] / g[den].where(g[den] > 0)).where(g[den] >= least).astype(float)
        at = pd.MultiIndex.from_frame(mine[k]) if len(k) > 1 else pd.Index(mine[k[0]])
        got = r.reindex(at).to_numpy(dtype=float)
        out = np.where(np.isnan(out), got, out)
    return out


def _mean(v: np.ndarray, w=None) -> float | None:
    """The weighted mean of the values that are known; None when there are none."""
    w = np.ones(len(v)) if w is None else np.asarray(w, dtype=float)
    ok = ~np.isnan(v) & (w > 0)
    return float((v[ok] * w[ok]).sum() / w[ok].sum()) if ok.any() else None


def beyond_chance(k: int, n: int, usual_: float | None, least: float = 0.03, sure: float = 0.025) -> str:
    """Whether k of n is more, or fewer, than the usual share of n would give. "more" and "less" only when luck alone would
    give a gap like it one time in forty or less (the exact sum, so one stumping in twenty is never a finding); "bit_more"
    and "bit_less" when it's 3 points and one standard error away but could well be luck; else "same"."""
    if usual_ is None or not n:
        return "same"
    u, gap = min(max(float(usual_), 0.0), 1.0), k / n - usual_
    if abs(gap) < least:
        return "same"
    if u in (0.0, 1.0):
        return "same" if n < 10 else "bit_more" if gap > 0 else "bit_less"
    # the chance of k or more (or k or fewer) of n by luck alone, added up term by term in logs so big n never overflows
    ks = range(k, n + 1) if gap > 0 else range(k + 1)
    lg, lu, lv = math.lgamma, math.log(u), math.log1p(-u)
    p = sum(math.exp(lg(n + 1) - lg(i + 1) - lg(n - i + 1) + i * lu + (n - i) * lv) for i in ks)
    word = "more" if gap > 0 else "less"
    if p <= sure:
        return word
    return f"bit_{word}" if abs(gap) >= (max(u * (1 - u), 0.01) / n) ** 0.5 and (gap < 0 or k >= 3) else "same"


# --------------------------------------------------------------------------- 22A · where the runs come from
def runs_from(career, secs, mine: pd.DataFrame, ids=None) -> dict | None:
    """The share of their runs in fours, sixes and run, beside the usual batter's in the same places."""
    tot = int(mine.runs.sum())
    if not tot:
        return None
    four, six = int(mine.fours.sum()) * 4, int(mine.sixes.sum()) * 6
    al = everybodys(career, secs, ids, "boundaries", PLACE, lambda d: dict(r4=d.fours * 4, r6=d.sixes * 6, runs=d.runs))
    u4, u6 = (_mean(usual(al, mine, c, "runs", 200), mine.runs) for c in ("r4", "r6"))
    share = lambda v: 100 * v / tot   # noqa: E731
    return dict(four=share(four), six=share(six), run=share(tot - four - six),
                usual=None if u4 is None or u6 is None else dict(four=100 * u4, six=100 * u6, run=100 * (1 - u4 - u6)))


# --------------------------------------------------------------------------- 23A · how they get out
def ways_out(career, secs, mine: pd.DataFrame, ids=None) -> list[dict]:
    """How often they've been out each way, beside how often the usual batter in the same places goes that way. The five
    ways always, any other only when it has happened."""
    out = mine[mine.out.astype(bool)]
    if out.empty:
        return []
    al = everybodys(career, secs, ids, "ways out", PLACE, _ways)
    n, rows = len(out), []
    for w in [*WAYS, *[x for x in out.how_out.value_counts().index if x not in WAYS]]:
        k = int((out.how_out == w).sum())
        u = _mean(usual(al, out, w, "one", 40)) if all(w in g for _, g in al) else 0.0
        rows.append(dict(way=w, n=k, share=k / n, usual=u, state=beyond_chance(k, n, u)))
    return rows


# --------------------------------------------------------------------------- 23D · the bowler's plan
def stages(career, secs, mine: pd.DataFrame, ids=None) -> list[dict]:
    """The three stages of an innings, each competition by its own marks: how often they got there, how often they were out
    in it, and the way that works on them more than on others there (`surprise`: how many standard errors beyond the usual). `best`: the most surprising
    way, one that gets at least a tenth of their wickets there unless it's beyond luck (a plan isn't built on six stumpings in 243)."""
    kinds = {s: kind(career, s) for s in secs}

    def stage(d: pd.DataFrame) -> np.ndarray:
        lo = d.section.map({s: STAGES[k][1] for s, k in kinds.items()}).to_numpy()
        hi = d.section.map({s: STAGES[k][2] for s, k in kinds.items()}).to_numpy()
        return np.where(d.runs < lo, 0, np.where(d.runs < hi, 1, 2))
    def gone_at(d: pd.DataFrame) -> dict:
        st, top = stage(d), (d.position <= ORDER_TOP) & d.out.astype(bool)
        return {str(i): (top & (st == i)).astype(int) for i in range(3)} | {f"{i} {w}": (top & (st == i) & (d.how_out == w)).astype(int) for i in range(3) for w in WAYS}

    def reached(d: pd.DataFrame) -> dict:
        st = pd.Series(stage(d), index=d.index)
        return {f"left{i}": (st > i).astype(int) for i in range(3)} | {f"there{i}": (st >= i).astype(int) for i in range(3)}
    past = everybodys(career, secs, ids, "past each stage", PLACE, reached)
    ways = everybodys(career, secs, ids, "ways out at each stage", [["section"]], gone_at)
    me = mine.assign(st=stage(mine))
    out = []
    for i in range(3):
        got, gone = me[me.st >= i], me[(me.st == i) & me.out.astype(bool)]
        reach = _mean(usual(past, got, f"left{i}", f"there{i}", 40)) if len(got) else None
        rows = []
        for w in WAYS:
            k = int((gone.how_out == w).sum())
            u = _mean(usual(ways, gone, f"{i} {w}", f"{i}", 20)) if len(gone) else None
            if u is None:
                continue
            n = len(gone)
            se = (max(u * (1 - u), 0.01) / n) ** 0.5
            rows.append(dict(way=w, n=k, share=k / n, usual=u, surprise=(k / n - u) / se))
        rows.sort(key=lambda r: (-r["surprise"], WAYS.index(r["way"])))
        out.append(dict(reached=len(got), out=len(gone), past=None if not len(got) else float((got.st > i).mean()), past_usual=reach,
                        ways=rows, best=next((r for r in rows if r["n"] >= 3 and r["surprise"] >= 2), None) or next((r for r in rows if r["n"] and r["share"] >= 0.1), None) or (rows[0] if rows and rows[0]["n"] else None)))
    return out


# --------------------------------------------------------------------------- 24B · season by season
def seasons(career, secs, mine: pd.DataFrame, label) -> list[dict]:
    """Each season's runs, average and big scores (a hundred, a fifty in T20s), beside what the usual batter in the same
    places averaged that season. `label`: the season's name on the page for each of their innings."""
    big = mine.section.map({s: BIG[kind(career, s)] for s in secs})
    d = mine.assign(label=list(label), o=mine.out.astype(int), u=usual(everybodys(career, secs, None, "outs", SEASON_PLACE, _outs), mine, "runs", "o", 10),
                    star=(mine.runs >= big).astype(int))
    rows = []
    for s, g in d.groupby("label", sort=True):
        outs = int(g.o.sum())
        rows.append(dict(season=str(s), innings=len(g), runs=int(g.runs.sum()), outs=outs, average=g.runs.sum() / outs if outs else None,
                         usual=_mean(g.u.to_numpy(dtype=float)), stars=int(g.star.sum()), hundreds=int((g.runs >= 100).sum()),
                         fifties=int(((g.runs >= 50) & (g.runs < 100)).sum())))
    return rows


# --------------------------------------------------------------------------- 25E and 25H · conversion
def questions(career, secs, mine: pd.DataFrame, ids=None) -> list[dict]:
    """The four questions about every innings: how often each step was taken, out of the times it could be, each competition
    by its own marks, beside the usual batter in the same places."""
    marks = {s: MARKS[kind(career, s)] for s in secs}

    def cut(d, j):
        return np.zeros(len(d)) if j < 0 else d.section.map({s: m[j] for s, m in marks.items()}).to_numpy(dtype=float)
    al = everybodys(career, secs, ids, "steps", PLACE, lambda d: {f"did{j}": (d.runs >= cut(d, j)).astype(int) for j in range(-1, 4)})
    out = []
    for i in range(4):
        me = mine[mine.runs.to_numpy() >= cut(mine, i - 1)]
        did = int((me.runs.to_numpy() >= cut(me, i)).sum())
        u = _mean(usual(al, me, f"did{i}", f"did{i - 1}", 40)) if len(me) else None
        out.append(dict(could=len(me), did=did, share=did / len(me) if len(me) else None, usual=u))
    return out


def finishers(career, secs, ids=None) -> pd.DataFrame:
    """Everybody by how often they turn a start into the big score (a fifty into a hundred; in T20s a thirty into a fifty):
    chances, finished, share, what the usual batter of the first seven would have finished from the same chances, and the
    gap, best first. With one competition the order is the share itself."""
    al = everybody(career, secs, ids)
    ks = {s: FINISH[kind(career, s)] for s in secs}
    lo, hi = al.section.map({s: k[0] for s, k in ks.items()}), al.section.map({s: k[1] for s, k in ks.items()})
    d = al[al.runs >= lo].assign(did=(al.runs >= hi).astype(int), one=1)
    top = d[d.position <= ORDER_TOP]
    rate = top.groupby("section").did.mean()
    d = d.assign(u=d.section.map(rate).astype(float))
    g = d.groupby("player").agg(team=("team", "last"), chances=("one", "sum"), done=("did", "sum"), expect=("u", "sum")).reset_index()
    g["share"], g["usual"] = g.done / g.chances, g.expect / g.chances
    g["gap"] = g.share - g.usual
    return g.sort_values(["gap", "chances", "player"], ascending=[False, False, True], kind="stable").reset_index(drop=True)


def finish_least(g: pd.DataFrame, most: int = 25) -> int:
    """How many chances put a player on the list: 25, fewer in a competition where hardly anybody has had as many (the twelfth
    most, never under 5)."""
    n = g.chances.sort_values(ascending=False).to_numpy()
    return int(max(5, min(most, n[11] if len(n) > 11 else n[-1] if len(n) else 5)))


# --------------------------------------------------------------------------- 27B · where they batted, and how it went
def places(career, secs, mine: pd.DataFrame, label) -> list[dict]:
    """Each season at each place in the order: innings, average, and the usual batter's there that season."""
    d = mine.assign(label=list(label), o=mine.out.astype(int), u=usual(everybodys(career, secs, None, "outs", SEASON_PLACE, _outs), mine, "runs", "o", 10))
    rows = []
    for (s, p), g in d.groupby(["label", "position"], sort=True):
        outs = int(g.o.sum())
        rows.append(dict(season=str(s), position=int(p), innings=len(g), runs=int(g.runs.sum()), outs=outs,
                         average=g.runs.sum() / outs if outs else None, usual=_mean(g.u.to_numpy(dtype=float))))
    return rows


# --------------------------------------------------------------------------- 28E and 28G · the position they walk into
def walked_into(career, secs, mine: pd.DataFrame, ids=None) -> dict:
    """The four boards: what they average coming in with the side in trouble, behind, ahead and on top (each competition's own
    quarters), beside everybody in the same place in the order from the same position; and how they do opening."""
    me = mine.assign(q=quarter(career, mine), o=mine.out.astype(int))
    stars = me.section.map({s: BIG[kind(career, s)] for s in secs})
    al = everybodys(career, secs, ids, "quarters", [["section", "q", "position"], ["section", "q"], ["section"]], lambda d: _outs(d) | dict(q=quarter(career, d)))
    out = []
    for i in range(4):
        g = me[me.q == i]
        if g.empty:
            out.append(None)
            continue
        u = _mean(usual(al, g, "runs", "o", 15))
        top = g.loc[(g.runs * 2 + (g.o == 0)).idxmax()]
        dn = int(g.came_in_wickets.mode().iloc[0])
        outs = int(g.o.sum())
        out.append(dict(n=len(g), runs=int(g.runs.sum()), outs=outs, average=g.runs.sum() / outs if outs else None, usual=u,
                        at=float(g.came_in_score[g.came_in_wickets == dn].median()), down=dn, stars=int((g.runs >= stars[g.index]).sum()),
                        won=int((g.outcome == "won").sum()) if "outcome" in g else None,
                        best=dict(runs=int(top.runs), out=bool(top.o), at=int(top.came_in_score), down=int(top.came_in_wickets), opp=str(top.opposition), id=str(top.match_id))))
    op = me[me.position <= 2]
    opening = None
    if len(op):
        outs = int(op.o.sum())
        opening = dict(n=len(op), runs=int(op.runs.sum()), outs=outs, average=op.runs.sum() / outs if outs else None,
                       usual=_mean(usual(everybodys(career, secs, ids, "outs", PLACE, _outs), op, "runs", "o", 15)))
    return dict(boards=out, opening=opening, unknown=int(((me.q == -1) & (me.position > 2)).sum()))


# --------------------------------------------------------------------------- 29A and 29D · each opponent
def opponents(mine: pd.DataFrame) -> list[dict]:
    """Every side they've batted against: innings, runs, average, hundreds, and how that compares with their own average in the
    same competitions (1 is as usual), most innings first."""
    by = mine.groupby("section")
    own = (by.runs.sum() / by.out.sum().where(by.out.sum() > 0)).astype(float)
    whole = mine.runs.sum() / max(int(mine.out.sum()), 1)
    d = mine.assign(o=mine.out.astype(int), own=mine.section.map(own).astype(float).fillna(whole))
    rows = []
    for t, g in d.groupby("opposition", sort=False):
        outs = int(g.o.sum())
        usual_ = float((g.o * g.own).sum() / outs) if outs else float(g.own.mean())
        avg = g.runs.sum() / outs if outs else None
        rows.append(dict(team=str(t), innings=len(g), runs=int(g.runs.sum()), outs=outs, average=avg, own=usual_,
                         ratio=avg / usual_ if avg is not None and usual_ else None, hundreds=int((g.runs >= 100).sum()),
                         fifties=int(((g.runs >= 50) & (g.runs < 100)).sum()), high=int(g.runs.max())))
    return sorted(rows, key=lambda r: (-r["innings"], r["team"]))


SHELVES = ((1.25, "Favourites"), (1.0, "Enjoys them"), (0.87, "As usual"), (0.0, "Nightmares"))


def shelf(ratio: float | None) -> int | None:
    """Which shelf a side sits on by their average against it over their usual one: 0 favourites (a quarter better or more), 1 enjoys
    them, 2 as usual, 3 nightmares (13% worse or more). None: never out against them."""
    if ratio is None:
        return None
    return next(i for i, (lo, _) in enumerate(SHELVES) if ratio >= lo)
