"""How much time is left in a multi-day match (round 9, B5 and N9; the owner's picks of 23 December).

The scorecards don't print the time, but they do print how many balls every innings lasted, and a competition's long
matches show how many overs a match has: the overs left are that length less the overs already bowled. (Checked on the
owner's save: 439 overs for a Test, 372 to 409 for the first-class competitions, and drawn games end within a few overs
of it.)

`chase` answers the last innings: needing so many, with so many wickets and overs left, how likely is getting there, the
draw or being bowled out? Two things can stop a side: running out of wickets and running out of time. How likely each
is depends on what it needs, set against what the wickets in hand usually add and what the overs left usually bring; how
sharply it does is learnt from every finished last innings of the career, as it stood each time a wicket had just fallen,
the competition's own ones counting most. More wickets or more time never make winning less likely, and more runs to get
never make it more likely. The cards don't print when each run came, so an innings is taken to have gone at a steady rate
between its wickets.

Tested on the owner's save on innings it hadn't seen: what it says is what happens (Tests: said 20%, won 20%; said 50%, won
54%; said 80%, won 77%), it misses by less than counting the 40 most alike does (0.314 against 0.332; 0.355 without the
time left), and has none of that count's jumps. The size of the target and how the innings has gone so far were tried
too: they tell nothing more.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .competitions import FIRST_CLASS, TEST
from .stats import begun_in

NOMINAL = {TEST: 450, FIRST_CLASS: 390}      # overs in a match while a career has too few long ones to go by
LENGTH_FROM = 30          # four-innings matches before a competition's own length is used
OTHER = 1.0               # how much further a last innings of another competition counts as being
STEP = 5                  # overs between the looks at each last innings
ALIKE = 40                # how many of the matches most like it `alike` counts
FEWEST = 20               # finished last innings before a career's own say anything beside the usual
STAND = [36.0, 38, 39, 36, 35, 31, 23, 17, 13, 10]       # what each wicket usually adds in a last innings ...
STANDS = 20               # ... counted as this many of them beside the career's own
RATE = 3.3                # runs an over in a last innings, likewise
SHAPE = np.array([0.0, 1.15, 0.6, 0.0, 2.05, 0.0, 1.0, 0.55, 0.65, 0.0])      # how sharply wickets and time decide it (`odds`) ...
PULL_ALL, PULL_OWN = 300.0, 30.0         # ... and how firmly the career's last innings, and a competition's own, are held to it (tried with 5 to 640 of the
#                                          owner's last innings, judged on others: held loosely, a career's first forty said worse than the usual)


def length(career, section: str, only=None) -> dict:
    """{overs, matches, own}: how many overs a match there has: the 99th in a hundred of its four-innings matches; the
    format's (all of its competitions, of the matches the career learns from) with fewer than LENGTH_FROM; NOMINAL with fewer still. `only`: judged from
    these matches."""
    from .keep import lessons
    m = career.matches
    fmt = m[m.section == section].format
    fmt = fmt.iloc[0] if len(fmt) else TEST
    total = _totals(career)
    if only is not None:
        total = total[total.match_id.isin(only)]
    mine = total.section == section
    for own, here in ((True, mine), (False, mine | (total.section.isin(set(m[m.format == fmt].section)) & total.match_id.isin(lessons(career))))):
        t = total[here]
        if len(t) >= LENGTH_FROM:
            return dict(overs=int(round(np.percentile(t.balls, 99) / 6)), matches=len(t), own=own)
    return dict(overs=NOMINAL.get(fmt, 390), matches=0, own=False)


def _totals(career) -> pd.DataFrame:
    """Balls bowled in every four-innings multi-day match that wasn't cut by rain: match_id, section, balls."""
    from .keep import on_career

    def make():
        m = career.matches[career.matches.format.isin([TEST, FIRST_CLASS]) & ~career.matches.rain.fillna(False).astype(bool)
                           & career.matches.result_type.ne("no result")]
        i = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id))]
        g = i.groupby("match_id").agg(balls=("balls", "sum"), n=("innings_no", "size"))
        g = g[g.n == 4].reset_index()
        return g.assign(section=g.match_id.map(m.set_index("match_id").section))
    return on_career(career, ("four_innings_balls",), make)


def last_innings(career, sections=None, only=None) -> pd.DataFrame:
    """Every finished last innings of a multi-day match (none cut by rain), one row each: match_id, section, date,
    team, setter, target, left (overs when it began), overs, runs, wickets, all_out, result ("chased", "held", "bowled
    out"), declared (the third innings), falls [(balls, runs)...] at a steady rate between the wickets. `only`: of these matches, as if the career had no
    others."""
    m = career.matches[career.matches.format.isin([TEST, FIRST_CLASS]) & ~career.matches.rain.fillna(False).astype(bool)
                       & career.matches.result_type.isin(["win", "draw"])]
    if only is not None:
        m = m[m.match_id.isin(only)]
    if sections is not None:
        m = m[m.section.isin(set(sections))]
    i = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id))].sort_values(["match_id", "innings_no"], kind="stable")
    i = i[i.groupby("match_id").innings_no.transform("size") == 4]
    f = career.fow[career.fow.match_id.isin(set(i.match_id)) & (career.fow.innings_no == 4)].sort_values(["match_id", "wicket"], kind="stable")
    falls = f.assign(score=f.score.astype(int)).groupby("match_id").score.agg(list).to_dict()
    info = m.set_index("match_id")
    long_ = {s: length(career, s, only)["overs"] for s in m.section.unique()}
    sec, day, won = info.section.to_dict(), info.date.to_dict(), info.winner.to_dict()
    cols = [i[c].to_numpy().reshape(-1, 4) for c in ("match_id", "team", "runs", "balls", "wickets", "all_out", "declared")]
    rows = []
    for mids, t, r, b, w_, out_, dec in zip(*cols):
        mid, chaser = mids[0], t[3]
        setter = next((x for x in t if x != chaser), "")
        target = sum(x for x, y in zip(r[:3], t[:3]) if y == setter) - sum(x for x, y in zip(r[:3], t[:3]) if y == chaser) + 1
        if target < 1 or b[3] <= 0:
            continue
        w = won[mid]
        res = "chased" if w == chaser else "bowled out" if w == setter else "held"
        rows.append(dict(match_id=mid, section=sec[mid], date=day[mid], team=chaser, setter=setter,
                         target=int(target), left=max(long_[sec[mid]] - sum(b[:3]) / 6, b[3] / 6),
                         overs=b[3] / 6, runs=int(r[3]), wickets=int(w_[3]), all_out=bool(out_[3]),
                         result=res, declared=bool(dec[2]), falls=falls.get(mid, [])))
    return pd.DataFrame(rows, columns=["match_id", "section", "date", "team", "setter", "target", "left", "overs", "runs",
                                       "wickets", "all_out", "result", "declared", "falls"]).astype(dict(all_out=bool, declared=bool))
    # (yes or no even with no rows at all: until 25 December the captain's handbook was an error for a competition whose only games had no last innings)


def looks(d: pd.DataFrame) -> pd.DataFrame:
    """Each last innings as it stood every STEP overs: match (its row in `d`), need, down, left (overs)."""
    out = []
    for k, r in enumerate(d.itertuples()):
        at = np.arange(0, r.overs, STEP)
        got = r.runs * at / r.overs                          # (at a steady rate)
        # wickets fell at these runs; at a steady rate, a wicket is down once the runs have passed it
        down = np.searchsorted(np.array(sorted(r.falls), dtype=float), got, side="right") if r.falls else np.zeros(len(at))
        down[at == 0] = 0
        out.append(pd.DataFrame(dict(match=k, need=r.target - got, down=np.minimum(down, 9), left=r.left - at)))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["match", "need", "down", "left"])


def odds(shape: np.ndarray, x: tuple) -> np.ndarray:
    """The chances (win, draw, lose) in each row. `x`: how far (in logs) what the wickets in hand usually add is above the
    need, what the overs left usually bring above the need, the overs left above how long those wickets usually last, and
    how many wickets are in hand. Winning takes the runs before the wickets AND before the time run out; being bowled
    out, the wickets going first with time left; the draw is the rest. How far the runs are off is learnt too (shape[8]):
    counted as a share of what the wickets usually add, or in logs, or somewhere between."""
    runs, time, last, hand = x
    up = lambda z: 1 / (1 + np.exp(-np.clip(z, -40, 40)))   # noqa: E731
    k = shape[8] if abs(shape[8]) > 1e-4 else 1e-4
    ahead = -np.expm1(-k * np.clip(runs, -4, 6)) / k         # (1 - (need / what they usually add) ** k) / k
    enough = up((ahead + shape[0] + shape[9] * hand) * np.exp(shape[1] + shape[2] * hand))
    in_time = up((time + shape[3]) * np.exp(shape[4]))
    all_out = up((last + shape[5]) * np.exp(shape[6] + shape[7] * hand))
    win, lose = enough * in_time, (1 - enough) * all_out
    return np.stack([win, np.maximum(1 - win - lose, 1e-9), lose], 1)


def _learn(x: tuple, y: np.ndarray, w: np.ndarray, start: np.ndarray, pull: float) -> np.ndarray:
    """The shape that makes what happened likeliest, held to `start` as firmly as `pull` matches would."""
    p, damp, row = start.copy(), 1e-2, np.arange(len(y))

    def miss(p):
        return -(w * np.log(odds(p, x)[row, y])).sum() + pull / 2 * ((p - start) ** 2).sum()
    now = miss(p)
    for _ in range(200):
        q = np.maximum(odds(p, x), 1e-6)
        by = np.stack([(odds(p + e, x) - odds(p - e, x)) / 2e-4 for e in np.eye(len(p)) * 1e-4], 2)
        up = (w / q[row, y]) @ by[row, y] - pull * (p - start)
        turn = np.einsum("nc,nck,ncl->kl", w[:, None] / q, by, by, optimize=True) + pull * np.eye(len(p))
        if up @ np.linalg.solve(turn, up) < 1e-8 * abs(now):                    # (the top: a whole step would gain nothing. A small gain alone is no sign of it: ccstats/winmodel.py)
            break
        while damp < 1e8:
            new = p + np.linalg.solve(turn + damp * np.diag(np.diag(turn)), up)
            then = miss(new)
            if then < now:
                break
            damp *= 5
        else:
            return p
        p, now, damp = new, then, max(damp / 5, 1e-6)
    return p


def _against(md: dict, need, down, left) -> tuple:
    """What `odds` weighs up, for these needs, wickets down and overs left (single numbers or columns)."""
    need, left = np.maximum(np.asarray(need, float), 1), np.maximum(np.asarray(left, float), 0.5)
    down = np.clip(np.asarray(down, int), 0, 9)
    have = md["hand"][down]
    return np.log(have / need), np.log(md["rate"] * left / need), np.log(md["rate"] * left / have), np.log((10 - down) / 5)


def _seen(md: dict, d: pd.DataFrame, x: pd.DataFrame) -> tuple:
    """What the shape is learnt from: each innings once at each wicket, as it stood when that wicket had just fallen: (what `odds` weighs up, how it ended,
    how much it counts). (Never weighed by how long the stand or the innings went on to last: that looks ahead, and made winning look less likely than it
    was.)"""
    codes, of = d.result.map(ENDS).to_numpy(int), x.match.to_numpy(int)
    at = np.unique(of * 10 + x.down.to_numpy(float).astype(int), return_index=True)[1]
    return _against(md, x.need.to_numpy(float)[at], x.down.to_numpy(float)[at], x.left.to_numpy(float)[at]), codes[of[at]], np.full(len(at), len(d) / len(at))


ENDS = {"chased": 0, "held": 1, "bowled out": 2}


def _taught(career) -> dict:
    """What the last innings of the whole career teach (of the matches it learns from, keep.lessons): hand (what the wickets in hand usually add, by wickets
    down), rate (runs an over), shape (`odds`), taught (from how many)."""
    from . import keep as K

    def make():
        d = last_innings(career, only=K.lessons(career)).reset_index(drop=True)
        added, broken = np.array(STAND) * STANDS, np.full(10, float(STANDS))
        for falls, runs in zip(d.falls, d.runs):
            at = [0] + sorted(falls)
            for k in range(1, len(at)):
                added[k - 1] += at[k] - at[k - 1]
                broken[k - 1] += 1
            if len(at) <= 10:                 # (the stand still going at the end: its runs count, nobody broke it)
                added[len(at) - 1] += max(runs - at[-1], 0)
        stand, overs = added / broken, 100.0 * STANDS / 10
        out = dict(hand=np.array([stand[k:].sum() for k in range(10)]), rate=float((d.runs.sum() + RATE * overs) / (d.overs.sum() + overs)), shape=SHAPE, taught=len(d))
        if len(d) >= FEWEST:
            out["shape"] = _learn(*_seen(out, d, looks(d)), SHAPE, PULL_ALL)
        return out
    return K.by_matches(career, "last_innings_taught", K.lessons(career), make, ("ccstats.timeleft",))


def shape_of(career, section: str) -> dict:
    """{hand, rate, shape, taught}: what the chances in a last innings of this competition come from: what the whole career teaches, and how its own went."""
    from . import keep as K

    def make():
        md, d = dict(_taught(career)), last_innings(career, [section]).reset_index(drop=True)
        if len(d) and max(len(d), md["taught"]) >= FEWEST:
            md["shape"] = _learn(*_seen(md, d, looks(d)), md["shape"], PULL_OWN)
        return md
    ids = career.matches[career.matches.section == section].match_id
    return K.by_matches(career, "last_innings_own", ids, make, ("ccstats.timeleft",), extra=(section, K.learnt(career), K.learnt_there(career, section)))


def model(career, section: str) -> dict:
    """What `chase` and `alike` work from. {n, own (how many are this competition's own), hand, rate, shape (`shape_of`), match, need, down, left, result
    (every multi-day last innings of the career as it stood every five overs), away, length, over_when (the overs left when its last innings usually
    begin)}"""
    from .keep import on_career

    def every():
        d = last_innings(career).reset_index(drop=True)
        x = looks(d)
        return dict(innings=d, match=x.match.to_numpy(int), need=x.need.to_numpy(float), down=x.down.to_numpy(float), left=x.left.to_numpy(float),
                    result=d.result.map(ENDS).to_numpy(int) if len(d) else np.array([], int))
    e = on_career(career, ("last_innings_every",), every)
    d = e["innings"]
    mine = (d.section == section).to_numpy() if len(d) else np.array([], bool)
    return dict(n=len(d), own=int(mine.sum()), away=~mine, length=length(career, section),
                over_when=float(d[mine if mine.any() else slice(None)].left.median()) if len(d) else 0.0,
                **{k: e[k] for k in ("match", "need", "down", "left", "result")}, **shape_of(career, section))


def chase(md: dict, need: float, down: int, left: float) -> dict:
    """{win, draw, lose (%)}: a side needing `need` more with `down` wickets down and `left` overs to go."""
    if need <= 0:
        return dict(win=100.0, draw=0.0, lose=0.0)
    if left <= 0:
        return dict(win=0.0, draw=100.0, lose=0.0)
    p = odds(md["shape"], tuple(np.atleast_1d(v) for v in _against(md, need, down, left)))[0]
    p = p / p.sum() * 100
    return dict(win=float(p[0]), draw=float(p[1]), lose=float(p[2]))


def alike(md: dict, need: float, down: int, left: float) -> dict:
    """What really happened in the last innings most like this one: {n, won, drawn, lost}. Each match counts once, as it
    stood when most like it; another competition's counts as further away."""
    if not md["n"] or need <= 0 or left <= 0:
        return dict(n=0, won=0, drawn=0, lost=0)
    # how far apart: runs and overs on the scale they matter on (30 runs is a lot when 60 are needed, little when 400)
    q = (((md["need"] - need) / (12 + 0.12 * need)) ** 2 + (md["down"] - down) ** 2 + ((md["left"] - left) / (5 + 0.12 * left)) ** 2)
    best = np.full(md["n"], np.inf)
    np.minimum.at(best, md["match"], q)
    best = best + md["away"] * OTHER
    near = np.argsort(best, kind="stable")[:ALIKE]
    near = near[best[near] <= 4]                         # (nothing that isn't really like it)
    c = np.bincount(md["result"][near], minlength=3)
    return dict(n=int(len(near)), won=int(c[0]), drawn=int(c[1]), lost=int(c[2]))


def usual_left(md: dict, need: float, down: int) -> int:
    """The overs that usually are left at such a point of a last innings here (every multi-day one with none like it
    here), to the nearest five: what the calculator opens on."""
    like = (np.abs(md["need"] - need) <= 40) & (np.abs(md["down"] - down) <= 1)
    own = like & ~md["away"][md["match"]] if md["n"] else like
    x = md["left"][own if own.sum() >= 20 else like]
    left = float(np.median(x)) if len(x) else md["over_when"] or md["length"]["overs"] / 3
    return int(max(5, 5 * round(left / 5)))
