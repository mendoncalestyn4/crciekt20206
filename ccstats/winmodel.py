"""The win chance at any point of a match, built from cricket (the owner, 23 December: "try to find all ratings and numbers and fix their logic to
very realistic result"; the trials and what each part is worth: design/ratings/README.md).

Before, a chance was a count: the games most like this one, however few, so needing 2 runs was counted together with needing 20 and 307 for 9
chasing 309 was given 38%. Now each innings of each kind of cricket has one shape, learnt from every state of every finished match (the start of each
innings and every wicket):

* batting first in white-ball cricket: where the total is heading (the runs so far and what the wickets in hand usually add) against the usual total,
  the surer the later it is;
* chasing: what the wickets in hand usually add against the runs still needed, and how big the target was to start with;
* the first three innings over several days: how far ahead the side is heading, the overs left and the wickets in hand, for a win, a draw and a defeat;
* the last innings over several days: the same sums as the chase calculator with the time left (timeleft.py), so the two pages say the same.

What the wickets in hand usually add is each competition's own (with 25 matches of the same kind of cricket beside it), and over several days each
competition leans its own way (more draws in one, fewer in another). Every state counts the same: weighing one by what came after it would look
ahead. A match is never judged by its own result: what it taught is taken out of its own line.

On the owner's 5,365 matches it misses by less than the count did in every competition (.62 against .68), and what it says is what happens."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from . import timeleft as TL
from .stats import begun_in, KIND

BESIDE = 25          # matches of the same kind of cricket beside a competition's own usual
FIRST = 12           # and innings of the usual below beside those of a career's first matches
EACH = 0.4           # how much one state counts: a match has about fifteen, and they say much the same
HOLD = 300.0         # how firmly the shapes are held to the usual below: a new career's first matches say little (tried with 5 to 320 matches of the owner's
#                      save, judged on others: held loosely, the first ten made the chance worse than a coin; on all of it this misses by no more)
LEAN = 60.0          # and a competition's own leaning over several days to every competition's (tried the same way, with 5 to 400 of its matches)
LEAST = 0.01         # a side's chance of winning while the match is on is never said to be less
LOOKS = [("t20", 1), ("t20", 2), ("one", 1), ("one", 2), ("multi", 1), ("multi", 2), ("multi", 3)]
# what an innings usually adds from each wicket, while a career has too few to go by
USUAL = {("t20", 1): [167, 141, 117, 91, 68, 48, 34, 22, 12, 5], ("t20", 2): [148, 127, 107, 84, 67, 52, 38, 26, 14, 6],
         ("one", 1): [280, 232, 189, 143, 105, 73, 50, 31, 17, 7], ("one", 2): [246, 207, 165, 127, 98, 73, 55, 38, 20, 9],
         ("multi", 1): [342, 299, 254, 206, 159, 118, 78, 50, 28, 12], ("multi", 2): [326, 284, 242, 195, 152, 113, 74, 47, 27, 12],
         ("multi", 3): [314, 271, 230, 188, 149, 112, 74, 48, 27, 11]}


# --------------------------------------------------------------------------- the states
def points(career) -> pd.DataFrame:
    """Every state of every finished match: match_id, innings_no, wickets, score, first (the side batting first is batting), before (its lead when
    the innings began), lead (the lead of the side batting, now), gone (overs bowled in the match so far, the innings taken at a steady rate),
    final and balls (the innings' own, never used but to learn what innings add), result (W, D, L, T for the side batting), section, kind, rain."""
    m = career.matches[career.matches.result_type != "no result"]
    i = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id))].sort_values(["match_id", "innings_no"], kind="stable")
    i = i[["match_id", "innings_no", "team", "runs", "balls"]].reset_index(drop=True)
    info = m.set_index("match_id")
    one = i.groupby("match_id").team.transform("first")
    i["first"] = i.team == one
    signed = np.where(i["first"], i.runs, -i.runs)
    at = i.assign(s=signed).groupby("match_id").s.cumsum() - signed                  # the first side's lead when the innings began
    i["before"] = np.where(i["first"], at, -at)
    i["bowled"] = i.groupby("match_id").balls.cumsum() - i.balls
    win, kind_ = i.match_id.map(info.winner), i.match_id.map(info.result_type)
    then = i.match_id.map(info.tiebreak_winner)
    won = win.where(win != "", then.where(kind_ == "tie", ""))
    i["result"] = np.select([won == i.team, won != "", kind_ == "draw", kind_ == "tie"], ["W", "L", "D", "T"], "")
    i["section"], i["rain"] = i.match_id.map(info.section), i.match_id.map(info.rain).fillna(False).astype(bool)
    i["kind"] = i.match_id.map(info.format).map(KIND).fillna("one")
    # a chase cut by rain had a target of its own, which the card only tells by the margin: reached when they won, so many runs short when they lost
    # (such a game never teaches the others anything, but its own line should know what they were after)
    cut = (i.rain & (i.kind != "multi") & (i.innings_no == 2)).to_numpy()
    short = i.match_id.map(info.margin_runs).to_numpy(float)
    goal = np.where(i.result == "W", np.minimum(i.runs, 1 - i.before), np.where((i.result == "L") & np.isfinite(short), i.runs + np.nan_to_num(short) + 1, 1 - i.before))
    i.loc[cut, "before"] = 1 - goal[cut]
    i["no"] = np.arange(len(i))
    f = career.fow[["match_id", "innings_no", "wicket", "score"]].rename(columns=dict(wicket="wickets"))
    start = i[["match_id", "innings_no"]].assign(wickets=0, score=0)
    d = pd.concat([start, f], ignore_index=True).merge(i, on=["match_id", "innings_no"], how="inner")
    d = d[d.result != ""].sort_values(["no", "wickets"], kind="stable").reset_index(drop=True)
    d["lead"] = d.before + d.score
    d["gone"] = (d.bowled + d.score / d.runs.clip(lower=1) * d.balls) / 6
    return d.rename(columns=dict(runs="final"))


# --------------------------------------------------------------------------- the shapes: a chance from what is weighed up, and its slope
def _up(z):
    return 1 / (1 + np.exp(-np.clip(z, -40, 40)))


def _batting(p, x):
    """Batting first in white-ball cricket. `x`: how far above the usual total it's heading, the wickets in hand (1 to 0)."""
    p = np.asarray(p)
    z = p[..., 0] + p[..., 3] * x[:, 1] + x[:, 0] * np.exp(p[..., 1] + p[..., 2] * x[:, 1])
    w = np.clip(_up(z), 1e-6, 1 - 1e-6)
    return np.stack([w, 1 - w], 1)


def _chasing(p, x):
    """Chasing in white-ball cricket. `x`: what the wickets in hand usually add against the need (in logs), the wickets in hand, the target against
    the usual total (in logs)."""
    p = np.asarray(p)
    k = np.where(np.abs(p[..., 4]) > 1e-4, p[..., 4], 1e-4)
    ahead = -np.expm1(-k * np.clip(x[:, 0], -5, 6)) / k
    w = _up((ahead + p[..., 0] + p[..., 3] * x[:, 1]) * np.exp(p[..., 1] + p[..., 2] * x[:, 1])) * _up((p[..., 6] - x[:, 2]) * np.exp(p[..., 5]))
    w = np.clip(w, 1e-6, 1 - 1e-6)
    return np.stack([w, 1 - w], 1)


def _days(p, x):
    """The first three innings over several days: a win, a draw, a defeat (the draw the one the others are set against)."""
    p, n = np.asarray(p), x.shape[1]
    s = np.stack([(x * p[..., :n]).sum(1), np.zeros(len(x)), (x * p[..., n:]).sum(1)], 1)
    s = np.exp(s - s.max(1, keepdims=True))
    return s / s.sum(1, keepdims=True)


FORM = {("t20", 1): _batting, ("one", 1): _batting, ("t20", 2): _chasing, ("one", 2): _chasing, ("multi", 1): _days, ("multi", 2): _days, ("multi", 3): _days}


def _slope(f, p, x):
    """How each chance moves with each number of the shape: (rows, results, numbers)."""
    if f is _days:
        q, n = f(p, x), x.shape[1]
        out = np.empty((len(x), 3, 2 * n))
        for c in range(3):
            out[:, c, :n] = q[:, [c]] * ((c == 0) - q[:, [0]]) * x
            out[:, c, n:] = q[:, [c]] * ((c == 2) - q[:, [2]]) * x
        return out
    p = np.asarray(p, float)
    e = np.eye(p.shape[-1]) * 1e-4
    return np.stack([(f(p + k, x) - f(p - k, x)) / 2e-4 for k in e], 2)


def learn(f, x, y, start, pull: float, weight: float = EACH) -> tuple[np.ndarray, np.ndarray]:
    """(the shape that makes what happened likeliest, held to `start` as firmly as `pull`; how sharply it is settled: the second slopes)."""
    p, damp, row = np.array(start, float), 1e-2, np.arange(len(y))

    def miss(p):
        return -weight * np.log(np.maximum(f(p, x)[row, y], 1e-9)).sum() + pull / 2 * ((p - start) ** 2).sum()
    now, hold = miss(p), pull * np.eye(len(p))
    turn = hold
    for _ in range(200):
        q, by = np.maximum(f(p, x), 1e-9), _slope(f, p, x)
        up = (weight / q[row, y]) @ by[row, y] - pull * (p - start)
        turn = sum((by[:, c] / q[:, [c]]).T @ by[:, c] for c in range(q.shape[1])) * weight + hold
        # (the top is where a whole step would gain nothing more. A small gain is no sign of it: a step held short after a freak result gains little wherever it is, and the search stopped there, up to
        # 0.6% beside the best shape's chance: 30 December)
        if up @ np.linalg.solve(turn, up) < 1e-9 * abs(now):
            break
        while damp < 1e8:
            new = p + np.linalg.solve(turn + damp * np.diag(np.diag(turn)), up)
            then = miss(new)
            if then < now:
                break
            damp *= 5
        else:
            break
        p, now, damp = new, then, max(damp / 5, 1e-7)
    return p, turn


# the shapes learnt from thousands of matches: where a career starts from
SHAPE = {("t20", 1): np.array([-0.2, 1.9, -0.9, 0.2]), ("one", 1): np.array([-0.1, 1.9, -1.1, 0.0]),
         ("t20", 2): np.array([-0.3, 0.3, 1.1, 0.6, 0.4, 2.7, 0.3]), ("one", 2): np.array([-0.2, 0.4, 1.1, 0.4, 0.4, 2.9, 0.4]),
         ("multi", 1): np.array([-2.94, 0.45, 3.2, 0.57, -0.82, 1.46, -1.34, 0.84, 3.11, -0.24, -1.15, 2.87, 0.7, -1.22, 1.14, -2.05, 1.22, 2.28]),
         ("multi", 2): np.array([2.13, -0.16, 4.5, -0.48, -0.39, 0.92, -0.32, -0.43, 2.54, 2.38, -3.35, 4.84, 0.02, -0.08, 0.45, -0.99, 0.19, 1.94]),
         ("multi", 3): np.array([4.65, 1.45, 5.88, -0.67, -0.84, 0.03, -3.06, 0.44, 0.87, 9.66, -3.49, 5.48, -0.32, -0.95, 0.06, -5.46, 2.42, -0.04])}


# --------------------------------------------------------------------------- what an innings usually adds
def _adds(a, every: dict | None = None) -> dict:
    """{(kind, innings): (sums by competition and wickets down, how many, the same over every competition, the usual)} of the runs still to come. `every`: the
    sums over every competition as the career's lessons have them (else these matches' own)."""
    out = {}
    learnt = a.dry & ~a.over                                    # (ten down: that innings is over, nothing more to come)
    for (kind, k), usual in USUAL.items():
        g = learnt & (a.kind == kind) & (a.no == k)
        at = (a.code[g], a.down[g])
        s, n = np.zeros((max(len(a.names), 1), 10)), np.zeros((max(len(a.names), 1), 10))
        np.add.at(s, at, a.add[g])
        np.add.at(n, at, 1)
        out[kind, k] = (s, n, *(every[kind, k] if every else (s.sum(0), n.sum(0))), np.array(usual, float))
    return out


def _left(table: tuple, sec, down, own=None, taught=None) -> np.ndarray:
    """What the wickets in hand usually add there, by competition and wickets down; `own`: the runs each row's own match added from
    there, taken out first (out of every competition's sums only where it is among the lessons, `taught`)."""
    s, n, s_all, n_all, usual = table
    a, one = (0.0, 0.0) if own is None else (np.nan_to_num(own), np.isfinite(own).astype(float))
    of_all = 1.0 if taught is None else taught.astype(float)
    every = (s_all[down] - a * of_all + FIRST * usual[down]) / (n_all[down] - one * of_all + FIRST)
    return (s[sec, down] - a + BESIDE * every) / (n[sec, down] - one + BESIDE)


def _weigh(kind: str, k: int, left, par, down, score, lead, over_left) -> np.ndarray:
    """What a shape weighs up in each row (see each shape). `left`: what the wickets in hand usually add; `par`: the usual whole innings (over
    several days: the usual first innings); `lead`: the side batting's, now."""
    hand = (9 - np.minimum(down, 9)) / 9
    if kind != "multi" and k == 2:       # (in a chase the last wickets matter most: 0 for the last pair, .56 for the ninth, 1 for all ten; said against what last pairs really did)
        hand = (1 - 1 / (10 - np.minimum(down, 9))) / 0.9
    if kind != "multi" and k == 1:
        return np.column_stack([(score + left) / par - 1, hand])
    if kind != "multi":
        need = np.maximum(1 - lead, 1)
        return np.column_stack([np.log(np.maximum(left, 0.5) / need), hand, np.log((need + score) / par)])
    # (the time left from the middle of a match, about 1 at its start and -1.7 at its end: counted from nothing left, its square swamped the rest)
    ahead, t = (lead + left) / par, (over_left - 250) / 150
    return np.column_stack([np.ones(len(ahead)), ahead, t, ahead * t, ahead ** 2, t ** 2, hand, ahead * hand, lead / par])


# --------------------------------------------------------------------------- everything learnt from a career
def model(career) -> dict:
    """What every chance of this career comes from, made once: the states with their chances (`points` with win, draw, lose: for the side batting, %),
    what innings usually add, the shapes, each competition's leaning."""
    from .keep import on_career
    return on_career(career, ("win_model",), lambda: _model(career))


def _laid_out(d: pd.DataFrame, length: dict, taught) -> SimpleNamespace:
    """The states' columns as the sums below read them. `length`: overs in a match, by competition; `taught`: which rows are among the lessons."""
    names = {s: j for j, s in enumerate(sorted(d.section.unique()))}
    full = d.section.map(length).fillna(TL.NOMINAL.get("Test", 450)).to_numpy(float)
    firsts = d.match_id.map(d[(d.innings_no == 1) & (d.wickets == 0)].set_index("match_id").final).to_numpy(float)
    return SimpleNamespace(d=d, names=names, code=d.section.map(names).to_numpy(int) if len(d) else np.array([], int), match=pd.factorize(d.match_id)[0],
                           kind=d.kind.to_numpy(), no=d.innings_no.to_numpy(int), down=np.minimum(d.wickets.to_numpy(int), 9), over=(d.wickets >= 10).to_numpy(),
                           dry=~d.rain.to_numpy(bool), score=d.score.to_numpy(float), lead=d.lead.to_numpy(float), final=d.final.to_numpy(float), firsts=firsts,
                           add=(d.final - d.score).to_numpy(float), full=full, over_left=np.maximum(full - d.gone.to_numpy(float), 1.0), result=d.result.to_numpy(),
                           taught=np.asarray(taught, bool))


def _looked(a, adds: dict, kind: str, k: int) -> tuple:
    """One innings of one kind of cricket: (its rows, what the wickets in hand usually add, what its shape weighs up, how each ended, which can teach). What a
    match itself taught is left out of its own rows."""
    g = np.flatnonzero((a.kind == kind) & (a.no == k) & ~a.over)
    left = _left(adds[kind, k], a.code[g], a.down[g], np.where(a.dry[g], a.add[g], np.nan), a.taught[g])
    whole = np.where(a.dry[g], a.firsts[g] if kind == "multi" or k == 1 else a.final[g], np.nan)
    par = _left(adds[kind, 1 if kind == "multi" else k], a.code[g], np.zeros(len(g), int), whole, a.taught[g])
    x = _weigh(kind, k, left, par, a.down[g], a.score[g], a.lead[g], a.over_left[g])
    res = a.result[g]
    y = np.select([res == "W", res == "D" if kind == "multi" else res == "L", res == "L"], [0, 1, 2], -1)
    return g, left, x, y, a.dry[g] & (y >= 0)


def _taught(career) -> dict:
    """What the whole career teaches (of the matches it learns from, keep.lessons): {shapes: {(kind, innings): (shape, how sharply it is settled)}, adds: what
    innings usually add over every competition}. Kept under those matches: it stays until the career has grown by a tenth."""
    from . import keep as K

    def make():
        ids = K.lessons(career)
        d = points(career)
        d = d[d.match_id.isin(ids)].reset_index(drop=True)
        a = _laid_out(d, {s: TL.length(career, s, ids)["overs"] for s in d[d.kind == "multi"].section.unique()}, np.ones(len(d), bool))
        adds, shapes = _adds(a), {}
        for kind, k in LOOKS:
            _, _, x, y, fit = _looked(a, adds, kind, k)
            start = SHAPE[kind, k]
            shapes[kind, k] = learn(FORM[kind, k], x[fit], y[fit], start, HOLD) if fit.any() else (start, HOLD * np.eye(len(start)))
        return dict(shapes=shapes, adds={key: t[2:4] for key, t in adds.items()})
    return K.by_matches(career, "win_taught", K.lessons(career), make, ("ccstats.winmodel",))


def _model(career) -> dict:
    from . import keep as K
    d, base = points(career), _taught(career)
    length = {s: TL.length(career, s)["overs"] for s in d[d.kind == "multi"].section.unique()}
    a = _laid_out(d, length, d.match_id.isin(K.lessons(career)))
    adds = _adds(a, base["adds"])
    chance, more = np.full((len(d), 3), np.nan), np.full(len(d), np.nan)
    leans, over_left = {}, a.over_left.copy()
    for kind, k in LOOKS:
        g, left, x, y, fit = _looked(a, adds, kind, k)
        if not len(g):
            continue
        more[g] = left
        f, (p, turn) = FORM[kind, k], base["shapes"][kind, k]
        each = [(np.arange(len(g)), p, turn, a.taught[g])]
        if kind == "multi":
            each = []
            for s, j in a.names.items():         # (each competition leans its own way, learnt from its own matches: kept under them, as its ratings are)
                here = np.flatnonzero(a.code[g] == j)
                if not len(here):
                    continue
                ids = career.matches[career.matches.section == s].match_id
                t = here[fit[here]]
                own_p, own_turn = K.by_matches(career, "win_leaning", ids, lambda t=t: learn(f, x[t], y[t], p, LEAN) if len(t) else (p, turn),
                                               ("ccstats.winmodel",), extra=(s, k, K.learnt(career), K.learnt_there(career, s)))
                leans[s, k] = own_p
                each.append((here, own_p, own_turn, np.ones(len(here), bool)))
        for rows, p_, turn_, taught in each:
            q = f(p_, x[rows])
            # each match's own part in the shape, taken out of its own chances (one step back towards the shape without it)
            t = np.flatnonzero(fit[rows] & taught)
            part = np.zeros((len(rows), len(p_)))
            by = _slope(f, p_, x[rows[t]])
            part[t] = (EACH / np.maximum(q[t, y[rows[t]]], 1e-9))[:, None] * by[np.arange(len(t)), y[rows[t]]]
            m_, at = np.unique(a.match[g[rows]], return_inverse=True)
            mine = np.zeros((len(m_), len(p_)))
            np.add.at(mine, at, part)
            q = f(p_ - np.linalg.solve(turn_, mine.T).T[at], x[rows])
            chance[g[rows]] = q if kind == "multi" else np.column_stack([q[:, 0], np.zeros(len(rows)), q[:, 1]])
    # the last innings over several days: the chase calculator's own sums, each competition's
    last = np.flatnonzero((a.kind == "multi") & (a.no >= 4) & ~a.over)
    for s, j in a.names.items():
        g = last[a.code[last] == j]
        if len(g):
            chance[g], over_left[g] = _last(career, s, d.iloc[g], a.full[g])
    chance = _over(d, _least(chance), np.flatnonzero(a.over))
    d["win"], d["draw"], d["lose"] = (chance * 100).T if len(d) else (np.nan,) * 3
    d["more"], d["over_left"] = more, np.where(a.kind == "multi", over_left, np.nan)      # (what the wickets in hand usually add; the overs left in the match)
    groups = d.groupby("match_id", sort=False).indices
    return dict(points=d, at=groups, names=a.names, adds=adds, shapes={key: v[0] for key, v in base["shapes"].items()}, leans=leans, length=length)


def _least(chance: np.ndarray) -> np.ndarray:
    """Nobody is without any chance while the match is on: a win and a defeat are never under LEAST, taken off whatever is likeliest."""
    q = chance.copy()
    for c in (0, 2):
        q[:, c] = np.maximum(q[:, c], LEAST)
    row, top = np.arange(len(q)), np.nan_to_num(q).argmax(1) if len(q) else np.array([], int)
    q[row, top] -= q.sum(1) - 1
    return q


def _over(d: pd.DataFrame, chance: np.ndarray, at: np.ndarray) -> np.ndarray:
    """All out: that moment is the start of the next innings, so its chance is that one's; in the last innings it's the result."""
    mid, first, res = d.match_id.to_numpy(), d["first"].to_numpy(bool), d.result.to_numpy()
    for i in at:
        j = i + 1
        if j < len(d) and mid[j] == mid[i]:
            chance[i] = chance[j] if first[j] == first[i] else chance[j][::-1]
        else:
            chance[i] = {"W": (1, 0, 0), "D": (0, 1, 0), "L": (0, 0, 1), "T": (0.5, 0, 0.5)}[res[i]]
    return chance


def _last(career, section: str, d: pd.DataFrame, full) -> tuple[np.ndarray, np.ndarray]:
    """(win, draw, defeat; the overs left) at each state of these last innings, by the chase calculator's own sums."""
    md = TL.shape_of(career, section)
    began = np.maximum(full - d.bowled.to_numpy(float) / 6, d.balls.to_numpy(float) / 6)
    left = began - (d.gone.to_numpy(float) - d.bowled.to_numpy(float) / 6)
    q = TL.odds(md["shape"], TL._against(md, 1 - d.lead.to_numpy(float), np.minimum(d.wickets.to_numpy(int), 9), left))
    return q / q.sum(1, keepdims=True), left


# --------------------------------------------------------------------------- asked for
def of_match(career, match_id: str) -> pd.DataFrame:
    """One match's states, in order, with win, draw and lose (%) for the side batting; empty when it isn't there (no result, not in this career)."""
    md = model(career)
    at = md["at"].get(match_id)
    return md["points"].iloc[at if at is not None else []]


def chase(career, section: str, kind: str, target: int, score: int, down: int) -> float:
    """The chasing side's chance (%) in a white-ball match of this competition: `target` to win, `score` for `down` now."""
    if score >= target:
        return 100.0
    if down >= 10:
        return 0.0
    md = model(career)
    s = md["names"].get(section)
    table = md["adds"][kind, 2]
    if s is None:            # (a competition with no match yet: the usual of its kind)
        table, s = (np.zeros((1, 10)), np.zeros((1, 10))) + table[2:], 0
    one = np.array([s])
    left, par = _left(table, one, np.array([down])), _left(table, one, np.array([0]))
    x = _weigh(kind, 2, left, par, np.array([down]), np.array([float(score)]), np.array([float(score - target + 1)]), np.array([1.0]))
    return float(np.clip(FORM[kind, 2](md["shapes"][kind, 2], x)[0, 0], LEAST, 1 - LEAST) * 100)


def alike(career, section: str, kind: str, target: int, score: int, down: int) -> dict:
    """What really happened in the chases of this competition most like this one: {n, won, need: (from, to)}: as many wickets down and needing about
    as many (within a fifth, or 5 runs), each match once."""
    d = model(career)["points"]
    need = max(target - score, 1)
    lo, hi = min(need * 0.8, need - 5), max(need * 1.2, need + 5)
    g = d[(d.section == section) & (d.innings_no == 2) & (d.wickets == down) & ~d.rain & (d.result != "T") & (d.kind == kind)]
    want = 1 - g.lead
    g = g[(want >= lo) & (want <= hi)]
    return dict(n=len(g), won=int((g.result == "W").sum()), need=(int(np.ceil(max(lo, 1))), int(hi)))
