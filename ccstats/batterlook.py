"""The numbers behind the player page's picked charts (the owner's picks of 23 December, design/chart-ideas/README.md): where the
runs come from (22A), how they get out (23A) and the bowler's plan (23D), season by season (24B), conversion (25E, 25H), where
they batted (27B), the position they walk into (28E, 28G) and each opponent (29A, 29D).

Everybody is set against **the usual batter in the same place in the order in the same competition**: a number eleven is never
marked down for not batting like a number three. With several competitions ticked together each innings is compared with its
own competition's usual first and only then added up, so any of them can be counted together fairly."""

from __future__ import annotations

import math
from collections import Counter

import numpy as np
import pandas as pd

from .keep import each_section, ids_key, lately, on_career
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
PLACE = [["section", "position"], ["section"]]                          # the usual batter in the same place in the order (with its nearest places where few have batted), else anywhere in it
SEASON_PLACE = [["section", "season", "position"], *PLACE]              # that season, else ever


def _outs(d: pd.DataFrame) -> dict:
    return dict(runs=d.runs, o=d.out.astype(int))


def _ways(d: pd.DataFrame) -> dict:
    """How many were out, and how many each way."""
    out = d.out.astype(bool)
    return dict(one=out.astype(int), **{w: (out & (d.how_out == w)).astype(int) for w in dict.fromkeys([*WAYS, *d.how_out[out].unique()])})


def everybody(career, secs, ids=None) -> pd.DataFrame:
    """Every innings of these competitions (or of those of their matches in `ids`), with how each came in and got out."""
    if len(secs) == 1:
        d = on_career(career, ("every_innings", secs[0]), lambda: every_innings(career, secs[0])["bat"].reset_index(drop=True))
    else:
        d = pd.concat([everybody(career, (s,)) for s in secs], ignore_index=True)
    return d if ids is None else on_career(career, ("some_innings", tuple(secs), ids_key(ids)), lambda: d[d.match_id.isin(set(ids))])


def how_many(career, secs, ids=None) -> int:
    """How many innings that is, all told."""
    def one(s, some) -> int:
        return on_career(career, ("how_many_innings", s, None if some is None else ids_key(some)), lambda: len(everybody(career, (s,), some)))
    return sum(one(s, some) for s, some in each_section(career, secs, ids))


def of_theirs(career, secs, player: str, ids) -> pd.DataFrame:
    """One player's own innings in these competitions (or in those of their matches in `ids`), oldest first."""
    from .bygroup import rows_of

    def make():
        some = None if ids is None else set(ids)
        d = pd.concat([rows_of(career, everybody(career, (s,)), "player", player, some) for s in secs], ignore_index=True)
        return d.sort_values(["date", "match_id", "innings_no"], kind="stable")
    return lately(career, ("innings_of", tuple(secs), player, None if ids is None else ids_key(ids)), make).copy(deep=False)


class Every:
    """What everybody's innings come to, in one competition or in several (`of`: each one's own, all added up by the same `keys`, the competition first), and the
    rates worked out from it so far."""

    def __init__(self, keys: list[list[str]], sums: list[pd.DataFrame] = (), of: list["Every"] = ()):
        self.keys, self.sums, self.of, self.rates = keys, list(sums), list(of), {}

    def knows(self, col: str) -> bool:
        """Whether this was counted at all (nobody in a competition may ever have been out hit wicket)."""
        return any(x.knows(col) for x in self.of) if self.of else col in self.sums[0]

    def rate(self, i: int, num: str, den: str, least: int) -> dict:
        got = self.rates.get((i, num, den, least))
        if got is None:
            if self.of:
                got = {k: v for x in self.of for k, v in x.rate(i, num, den, least).items()}
            else:
                g = self.sums[i]
                n = g[den]
                top = g[num] if num in g else n * 0
                got = dict(zip(g.index.tolist(), (top / n.where(n > 0)).where(n >= least).astype(float).tolist()))
                if self.keys[i][-1] == "position" and "position" not in sum(self.keys[i + 1: i + 2], []):       # (a place few have batted at: with the places nearest to it, as many as it takes)
                    all_ = {k: (float(a), float(b)) for k, a, b in zip(g.index.tolist(), top.tolist(), n.tolist())}
                    for *rest, at in [k for k, v in got.items() if v != v]:
                        for far in range(1, 12):
                            some = [all_[(*rest, x)] for x in range(int(at) - far, int(at) + far + 1) if (*rest, x) in all_]
                            if (b := sum(y for _, y in some)) >= least and b > 0:
                                got[(*rest, at)] = sum(x for x, _ in some) / b
                                break
            self.rates[(i, num, den, least)] = got
        return got

    def keys_of(self, mine: pd.DataFrame) -> list[list]:
        """For each of the ways they were added up, each of these innings' own values (its competition, its place in the order ...)."""
        cols = {c: mine[c].tolist() for c in dict.fromkeys(c for k in self.keys for c in k)}
        return [list(zip(*(cols[c] for c in k))) if len(k) > 1 else cols[k[0]] for k in self.keys]

    def usual(self, keys: list[list], num: str, den: str, least: int = 10, only=None) -> np.ndarray:
        """`usual` for innings whose `keys_of` are known (`only`: these of them, by number)."""
        none, out = float("nan"), []
        at = range(len(keys[0])) if only is None else only
        rates = [self.rate(i, num, den, least) for i in range(len(self.keys))]
        for j in at:
            v = none
            for k, r in zip(keys, rates):
                v = r.get(k[j], none)
                if v == v:
                    break
            out.append(v)
        return np.array(out, dtype=float)


def everybodys(career, secs, ids, what: str, keys: list[list[str]], counted) -> Every:
    """What everybody's innings come to: `counted(innings)` gives the figures of each ({name: one for every innings}), added up here for the same values of each of
    `keys` (the competition the first of each); once for each competition and its matches, as every player's page is set beside them. `what`: a name for `counted`,
    different for every one."""
    def one(sec: str, some) -> Every:
        def make():
            d = everybody(career, (sec,), some)
            got = counted(d)
            d = pd.DataFrame({**{k: d[k] for k in ("section", "season", "position")}, **got})
            return Every(keys, [d.groupby(k, observed=True)[[c for c in got if c not in k]].sum() for k in keys])
        return on_career(career, ("everybodys", sec, None if some is None else ids_key(some), what, repr(keys)), make)
    each = [one(s, some) for s, some in each_section(career, secs, ids)]
    return each[0] if len(each) == 1 else Every(keys, of=each)


def usual(all_: Every, mine: pd.DataFrame, num: str, den: str, least: int = 10) -> np.ndarray:
    """For each row of `mine`, what everybody's innings (`all_`: everybodys's sums) come to (num ÷ den) with the same values of the first columns they were added
    up by; where there are fewer than `least` (of den) of those, of the next, and so on."""
    return all_.usual(all_.keys_of(mine), num, den, least)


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
    # (a hair of slack on each line: 0 of 6 against 1 in 7 is one standard error to the digit, and the sixteenth decimal said "as usual" one time and "a bit less" the next)
    if abs(gap) < least - 1e-9:
        return "same"
    if u in (0.0, 1.0):
        return "same" if n < 10 else "bit_more" if gap > 0 else "bit_less"
    # the chance of k or more (or k or fewer) of n by luck alone, added up term by term in logs so big n never overflows
    ks = range(k, n + 1) if gap > 0 else range(k + 1)
    lg, lu, lv = math.lgamma, math.log(u), math.log1p(-u)
    p = sum(math.exp(lg(n + 1) - lg(i + 1) - lg(n - i + 1) + i * lu + (n - i) * lv) for i in ks)
    word = "more" if gap > 0 else "less"
    if p <= sure + 1e-12:
        return word
    return f"bit_{word}" if abs(gap) >= (max(u * (1 - u), 0.01) / n) ** 0.5 - 1e-9 and (gap < 0 or k >= 3) else "same"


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
    gone = np.flatnonzero(mine.out.to_numpy(dtype=bool))
    if not len(gone):
        return []
    hows = Counter(mine.how_out.to_numpy()[gone].tolist())
    al = everybodys(career, secs, ids, "ways out", PLACE, _ways)
    keys, n, rows = al.keys_of(mine), len(gone), []
    for w in [*WAYS, *[x for x, _ in hows.most_common() if x not in WAYS]]:
        k = hows.get(w, 0)
        u = _mean(al.usual(keys, w, "one", 40, gone)) if al.knows(w) else 0.0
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
    big = {s: BIG[kind(career, s)] for s in secs}
    al = everybodys(career, secs, None, "outs", SEASON_PLACE, _outs)
    u = al.usual(al.keys_of(mine), "runs", "o", 10)
    runs, out, sec = mine.runs.to_numpy(), mine.out.to_numpy(dtype=bool), mine.section.tolist()
    star = runs >= np.array([big[x] for x in sec])
    rows = []
    for s, at in _apart(label):
        r, outs = runs[at], int(out[at].sum())
        rows.append(dict(season=str(s), innings=len(at), runs=int(r.sum()), outs=outs, average=r.sum() / outs if outs else None,
                         usual=_mean(u[at]), stars=int(star[at].sum()), hundreds=int((r >= 100).sum()),
                         fifties=int(((r >= 50) & (r < 100)).sum())))
    return rows


def _apart(*by) -> list[tuple]:
    """(value, the numbers of its rows) for every value of these columns (several: a tuple of them), sorted, a missing one left out."""
    at: dict = {}
    for i, k in enumerate(zip(*(x.tolist() if hasattr(x, "tolist") else list(x) for x in by))):
        if all(v == v and v is not None for v in k):
            at.setdefault(k if len(k) > 1 else k[0], []).append(i)
    return [(k, np.array(at[k])) for k in sorted(at)]


# --------------------------------------------------------------------------- 25E and 25H · conversion
def questions(career, secs, mine: pd.DataFrame, ids=None) -> list[dict]:
    """The four questions about every innings: how often each step was taken, out of the times it could be, each competition
    by its own marks, beside the usual batter in the same places."""
    marks = {s: MARKS[kind(career, s)] for s in secs}

    def cut(d, j):
        return np.zeros(len(d)) if j < 0 else d.section.map({s: m[j] for s, m in marks.items()}).to_numpy(dtype=float)
    al = everybodys(career, secs, ids, "steps", PLACE, lambda d: {f"did{j}": (d.runs >= cut(d, j)).astype(int) for j in range(-1, 4)})
    runs, keys, sec, out = mine.runs.to_numpy(), al.keys_of(mine), mine.section.tolist(), []
    bars = [np.zeros(len(runs)), *(np.array([marks[x][j] for x in sec], dtype=float) for j in range(4))]
    for i in range(4):
        me = np.flatnonzero(runs >= bars[i])
        did = int((runs[me] >= bars[i + 1][me]).sum())
        u = _mean(al.usual(keys, f"did{i}", f"did{i - 1}", 40, me)) if len(me) else None
        out.append(dict(could=len(me), did=did, share=did / len(me) if len(me) else None, usual=u))
    return out


def finishers(career, secs, ids=None) -> pd.DataFrame:
    """Everybody by how often they turn a start into the big score (a fifty into a hundred; in T20s a thirty into a fifty):
    chances, finished, share, what the usual batter of the first seven would have finished from the same chances, and the
    gap, best first. With one competition the order is the share itself."""
    return on_career(career, ("finishers", tuple(secs), None if ids is None else ids_key(ids)), lambda: _finishers(career, secs, ids))


def _finishers(career, secs, ids) -> pd.DataFrame:
    def one(sec: str, some) -> pd.DataFrame:       # (one competition's: their side, chances, how many finished, and how many the usual batter would have)
        def make():
            al, (lo, hi) = everybody(career, (sec,), some), FINISH[kind(career, sec)]
            d = al[al.runs >= lo]
            did = (d.runs >= hi).astype(int)
            g = pd.DataFrame(dict(player=d.player, team=d.team, chances=1, done=did)).groupby("player").agg(team=("team", "last"), chances=("chances", "sum"), done=("done", "sum"))
            usual_ = did[d.position <= ORDER_TOP].mean()
            return g.assign(expect=g.chances * (0.0 if usual_ != usual_ else float(usual_))).reset_index()
        return on_career(career, ("finishers_of", sec, None if some is None else ids_key(some)), make)
    each = [one(s, some) for s, some in each_section(career, secs, ids)]
    g = each[0].copy() if len(each) == 1 else pd.concat(each, ignore_index=True).groupby("player").agg(
        team=("team", "last"), chances=("chances", "sum"), done=("done", "sum"), expect=("expect", "sum")).reset_index()
    g["share"], g["usual"] = g.done / g.chances, g.expect / g.chances
    g["gap"] = (g.share - g.usual).round(12)            # (level ones really level: three noughts from three and six from six, then by chances)
    return g.sort_values(["gap", "chances", "player"], ascending=[False, False, True], kind="stable").reset_index(drop=True)


def finish_least(g: pd.DataFrame, most: int = 25) -> int:
    """How many chances put a player on the list: 25, fewer in a competition where hardly anybody has had as many (the twelfth
    most, never under 5)."""
    n = g.chances.sort_values(ascending=False, kind="stable").to_numpy()
    return int(max(5, min(most, n[11] if len(n) > 11 else n[-1] if len(n) else 5)))


# --------------------------------------------------------------------------- 27B · where they batted, and how it went
def places(career, secs, mine: pd.DataFrame, label) -> list[dict]:
    """Each season at each place in the order: innings, average, and the usual batter's there that season."""
    al = everybodys(career, secs, None, "outs", SEASON_PLACE, _outs)
    u = al.usual(al.keys_of(mine), "runs", "o", 10)
    runs, out = mine.runs.to_numpy(), mine.out.to_numpy(dtype=bool)
    rows = []
    for (s, p), at in _apart(label, mine.position):
        r, outs = runs[at], int(out[at].sum())
        rows.append(dict(season=str(s), position=int(p), innings=len(at), runs=int(r.sum()), outs=outs,
                         average=r.sum() / outs if outs else None, usual=_mean(u[at])))
    return rows


# --------------------------------------------------------------------------- 28E and 28G · the position they walk into
def walked_into(career, secs, mine: pd.DataFrame, ids=None) -> dict:
    """The four boards: what they average coming in with the side in trouble, behind, ahead and on top (each competition's own
    quarters), beside everybody in the same place in the order from the same position; and how they do opening."""
    stars = {s: BIG[kind(career, s)] for s in secs}
    al = everybodys(career, secs, ids, "quarters", [["section", "q", "position"], ["section", "q"], ["section"]], lambda d: _outs(d) | dict(q=quarter(career, d)))
    q = np.asarray(quarter(career, mine))
    keys = al.keys_of(mine[["section", "position"]].assign(q=q))
    runs, gone, score, down, pos = (mine[c].to_numpy() for c in ("runs", "out", "came_in_score", "came_in_wickets", "position"))
    gone, sec = gone.astype(bool), mine.section.tolist()
    star = runs >= np.array([stars[x] for x in sec]) if len(sec) else np.zeros(0, dtype=bool)
    won, opp, mid = (mine[c].to_numpy() if c in mine else None for c in ("outcome", "opposition", "match_id"))
    out = []
    for i in range(4):
        g = np.flatnonzero(q == i)
        if not len(g):
            out.append(None)
            continue
        r, outs = runs[g], int(gone[g].sum())
        top = g[int(np.argmax(r * 2 + ~gone[g]))]
        times = Counter(down[g].tolist())
        dn = int(min(k for k, v in times.items() if v == max(times.values())))         # (the wicket they've come in at most; of several, the first)
        out.append(dict(n=len(g), runs=int(r.sum()), outs=outs, average=r.sum() / outs if outs else None, usual=_mean(al.usual(keys, "runs", "o", 15, g)),
                        at=float(np.median(score[g][down[g] == dn])), down=dn, stars=int(star[g].sum()),
                        won=int((won[g] == "won").sum()) if won is not None else None,
                        best=dict(runs=int(runs[top]), out=bool(gone[top]), at=int(score[top]), down=int(down[top]), opp=str(opp[top]), id=str(mid[top]))))
    op = np.flatnonzero(pos <= 2)
    opening = None
    if len(op):
        outs = int(gone[op].sum())
        al = everybodys(career, secs, ids, "outs", PLACE, _outs)
        opening = dict(n=len(op), runs=int(runs[op].sum()), outs=outs, average=runs[op].sum() / outs if outs else None,
                       usual=_mean(al.usual(al.keys_of(mine), "runs", "o", 15, op)))
    return dict(boards=out, opening=opening, unknown=int(((q == -1) & (pos > 2)).sum()))


# --------------------------------------------------------------------------- 29A and 29D · each opponent
def opponents(mine: pd.DataFrame) -> list[dict]:
    """Every side they've batted against: innings, runs, average, hundreds, and how that compares with their own average in the
    same competitions (1 is as usual), most innings first."""
    runs, gone = mine.runs.to_numpy(), mine.out.to_numpy(dtype=bool)
    whole = runs.sum() / max(int(gone.sum()), 1)
    own = np.full(len(runs), whole, dtype=float)
    for _, at in _apart(mine.section):
        if gone[at].any():
            own[at] = runs[at].sum() / gone[at].sum()
    rows = []
    for t, at in _apart(mine.opposition):
        r, o, w = runs[at], gone[at], own[at]
        outs = int(o.sum())
        usual_ = float((o * w).sum() / outs) if outs else float(w.mean())
        avg = r.sum() / outs if outs else None
        # (only noughts so far in that competition: nought against them is as usual, and anything more is set beside everything they've made. Until 30 December one such side,
        # with two competitions ticked, took the whole Batting tab away)
        usual_ = usual_ if usual_ or not avg else float(whole)
        rows.append(dict(team=str(t), innings=len(at), runs=int(r.sum()), outs=outs, average=avg, own=usual_,
                         ratio=None if avg is None else avg / usual_ if usual_ else 1.0, hundreds=int((r >= 100).sum()),
                         fifties=int(((r >= 50) & (r < 100)).sum()), high=int(r.max())))
    return sorted(rows, key=lambda r: (-r["innings"], r["team"]))


SHELVES = ((1.25, "Favourites"), (1.0, "Enjoys them"), (0.87, "As usual"), (0.0, "Nightmares"))


def level(career, secs, mine: pd.DataFrame) -> dict:
    """{competition: what the usual batter in the same places averaged there in the same seasons}, as in `seasons`."""
    if mine.empty:
        return {}
    al = everybodys(career, secs, None, "outs", SEASON_PLACE, _outs)
    u = al.usual(al.keys_of(mine), "runs", "o", 10)
    return {s: _mean(u[at]) for s, at in _apart(mine.section)}


def shelf(ratio: float | None, average: float | None = None, usual_: float | None = None) -> int | None:
    """Which shelf a side sits on by their average against it over their usual one: 0 favourites (a quarter better or more), 1 enjoys
    them, 2 as usual, 3 nightmares (13% worse or more). None: never out against them. (Exactly their usual is as usual: somebody who has only ever played one side.)
    A side they still average as many against as the usual batter in their place does (`usual_`) is no nightmare, however good they are elsewhere: it's as usual (56 against India was
    one for an opener who averaged 71.6, where others average 38: 30 December)."""
    if ratio is None:
        return None
    r = round(ratio, 9)
    at = 2 if r == 1 else next(i for i, (lo, _) in enumerate(SHELVES) if r >= lo)
    return 2 if at == 3 and average is not None and usual_ is not None and average >= usual_ - 1e-9 else at
