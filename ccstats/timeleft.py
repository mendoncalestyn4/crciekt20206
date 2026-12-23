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

NOMINAL = {TEST: 450, FIRST_CLASS: 390}      # overs in a match while a career has too few long ones to go by
LENGTH_FROM = 30          # four-innings matches before a competition's own length is used
OTHER = 1.0               # how much further a last innings of another competition counts as being
STEP = 5                  # overs between the looks at each last innings
ALIKE = 40                # how many of the matches most like it `alike` counts
FEWEST = 20               # finished last innings before anything is said
STAND = [36.0, 38, 39, 36, 35, 31, 23, 17, 13, 10]       # what each wicket usually adds in a last innings ...
STANDS = 20               # ... counted as this many of them beside the career's own
RATE = 3.3                # runs an over in a last innings, likewise
SHAPE = np.array([0.0, 1.15, 0.6, 0.0, 2.05, 0.0, 1.0, 0.55, 0.65, 0.0])      # how sharply wickets and time decide it (`odds`) ...
PULL_ALL, PULL_OWN = 3.0, 20.0           # ... and how firmly the career's last innings, and a competition's own, are held to it


def length(career, section: str) -> dict:
    """{overs, matches, own}: how many overs a match there has: the 99th in a hundred of its four-innings matches; the
    format's (all of its competitions) with fewer than LENGTH_FROM; NOMINAL with fewer still."""
    m = career.matches
    fmt = m[m.section == section].format
    fmt = fmt.iloc[0] if len(fmt) else TEST
    total = _totals(career)
    for own, secs in ((True, {section}), (False, set(m[m.format == fmt].section))):
        t = total[total.section.isin(secs)]
        if len(t) >= LENGTH_FROM:
            return dict(overs=int(round(np.percentile(t.balls, 99) / 6)), matches=len(t), own=own)
    return dict(overs=NOMINAL.get(fmt, 390), matches=0, own=False)


def _totals(career) -> pd.DataFrame:
    """Balls bowled in every four-innings multi-day match that wasn't cut by rain: match_id, section, balls."""
    m = career.matches[career.matches.format.isin([TEST, FIRST_CLASS]) & ~career.matches.rain.fillna(False).astype(bool)
                       & career.matches.result_type.ne("no result")]
    i = career.innings[career.innings.match_id.isin(set(m.match_id))]
    g = i.groupby("match_id").agg(balls=("balls", "sum"), n=("innings_no", "size"))
    g = g[g.n == 4].reset_index()
    return g.assign(section=g.match_id.map(m.set_index("match_id").section))


def last_innings(career, sections=None) -> pd.DataFrame:
    """Every finished last innings of a multi-day match (none cut by rain), one row each: match_id, section, date,
    team, setter, target, left (overs when it began), overs, runs, wickets, all_out, result ("chased", "held", "bowled
    out"), declared (the third innings), falls [(balls, runs)...] at a steady rate between the wickets."""
    m = career.matches[career.matches.format.isin([TEST, FIRST_CLASS]) & ~career.matches.rain.fillna(False).astype(bool)
                       & career.matches.result_type.isin(["win", "draw"])]
    if sections is not None:
        m = m[m.section.isin(set(sections))]
    i = career.innings[career.innings.match_id.isin(set(m.match_id))].sort_values(["match_id", "innings_no"])
    f = career.fow[career.fow.match_id.isin(set(m.match_id)) & (career.fow.innings_no == 4)].sort_values(["match_id", "wicket"])
    falls = {k: g.score.astype(int).tolist() for k, g in f.groupby("match_id")}
    info = m.set_index("match_id")
    long_ = {s: length(career, s)["overs"] for s in m.section.unique()}
    rows = []
    for mid, g in i.groupby("match_id", sort=False):
        if len(g) != 4:
            continue
        t, r, b = g.team.tolist(), g.runs.tolist(), g.balls.tolist()
        chaser = t[3]
        setter = next((x for x in t if x != chaser), "")
        target = sum(x for x, y in zip(r[:3], t[:3]) if y == setter) - sum(x for x, y in zip(r[:3], t[:3]) if y == chaser) + 1
        if target < 1 or b[3] <= 0:
            continue
        w = info.winner[mid]
        res = "chased" if w == chaser else "bowled out" if w == setter else "held"
        rows.append(dict(match_id=mid, section=info.section[mid], date=info.date[mid], team=chaser, setter=setter,
                         target=int(target), left=max(long_[info.section[mid]] - sum(b[:3]) / 6, b[3] / 6),
                         overs=b[3] / 6, runs=int(r[3]), wickets=int(g.wickets.iloc[3]), all_out=bool(g.all_out.iloc[3]),
                         result=res, declared=bool(g.declared.iloc[2]), falls=falls.get(mid, [])))
    return pd.DataFrame(rows, columns=["match_id", "section", "date", "team", "setter", "target", "left", "overs", "runs",
                                       "wickets", "all_out", "result", "declared", "falls"])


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
    for _ in range(40):
        q = np.maximum(odds(p, x), 1e-6)
        by = np.stack([(odds(p + e, x) - odds(p - e, x)) / 2e-4 for e in np.eye(len(p)) * 1e-4], 2)
        up = (w / q[row, y]) @ by[row, y] - pull * (p - start)
        turn = np.einsum("nc,nck,ncl->kl", w[:, None] / q, by, by, optimize=True) + pull * np.eye(len(p))
        while damp < 1e8:
            new = p + np.linalg.solve(turn + damp * np.diag(np.diag(turn)), up)
            then = miss(new)
            if then < now:
                break
            damp *= 5
        else:
            return p
        p, gain, now, damp = new, now - then, then, max(damp / 5, 1e-6)
        if gain < 1e-6 * abs(now):
            break
    return p


def _against(md: dict, need, down, left) -> tuple:
    """What `odds` weighs up, for these needs, wickets down and overs left (single numbers or columns)."""
    need, left = np.maximum(np.asarray(need, float), 1), np.maximum(np.asarray(left, float), 0.5)
    down = np.clip(np.asarray(down, int), 0, 9)
    have = md["hand"][down]
    return np.log(have / need), np.log(md["rate"] * left / need), np.log(md["rate"] * left / have), np.log((10 - down) / 5)


def model(career, section: str) -> dict:
    """What `chase` works from: every multi-day last innings of the career as it stood every five overs. {n, own (how
    many are this competition's own), hand (what the wickets in hand usually add, by wickets down), rate (runs an over),
    shape (`odds`), match, need, down, left, result, away, length, over_when (the overs left when its last innings
    usually begin)}"""
    d = last_innings(career).reset_index(drop=True)
    x = looks(d)
    codes = d.result.map({"chased": 0, "held": 1, "bowled out": 2}).to_numpy(int) if len(d) else np.array([], int)
    mine = (d.section == section).to_numpy() if len(d) else np.array([], bool)
    added, broken = np.array(STAND) * STANDS, np.full(10, float(STANDS))
    for r in d.itertuples():
        at = [0] + sorted(r.falls)
        for k in range(1, len(at)):
            added[k - 1] += at[k] - at[k - 1]
            broken[k - 1] += 1
        if len(at) <= 10:                 # (the stand still going at the end: its runs count, nobody broke it)
            added[len(at) - 1] += max(r.runs - at[-1], 0)
    stand = added / broken
    overs = 100.0 * STANDS / 10
    md = dict(n=len(d), own=int(mine.sum()), hand=np.array([stand[k:].sum() for k in range(10)]),
              rate=float((d.runs.sum() + RATE * overs) / (d.overs.sum() + overs)), shape=SHAPE,
              match=x.match.to_numpy(int), need=x.need.to_numpy(float), down=x.down.to_numpy(float), left=x.left.to_numpy(float),
              result=codes, away=~mine, length=length(career, section),
              over_when=float(d[mine if mine.any() else slice(None)].left.median()) if len(d) else 0.0)
    if len(d) >= FEWEST:
        # learnt from each innings once at each wicket, as it stood when that wicket had just fallen. (Never weighed by how
        # long the stand or the innings went on to last: that looks ahead, and made winning look less likely than it was.)
        at = np.unique(md["match"] * 10 + md["down"].astype(int), return_index=True)[1]
        of = md["match"][at]
        a, y, w = _against(md, md["need"][at], md["down"][at], md["left"][at]), codes[of], np.full(len(at), len(d) / len(at))
        md["shape"] = _learn(a, y, w, SHAPE, PULL_ALL)
        here = mine[of]
        if here.any():
            md["shape"] = _learn(tuple(c[here] for c in a), y[here], w[here], md["shape"], PULL_OWN)
    return md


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
