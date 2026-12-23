"""The match rating made again, tried on famous real matches and on every match of the career."""
import load, numpy as np, pandas as pd, warnings, pickle
warnings.filterwarnings("ignore")
c = load.career()
import wc2, real as R, importlib
from ccstats import excitement as E
from ccstats.stats import KIND
P = wc2.P
import os
f = P + "model.pkl"
M = wc2.Model(c)
FULL = {"t20": 12, "one": 20, "multi": 30}; BALLS = {"t20": 120, "one": 300}
def finish(kind, how, last, need_at_last, balls_left, over_left, fourth):
    """0 to 1: how tight it was at the end"""
    if how in ("tie", "super over"): return 1.15 if how == "super over" else 1.05
    if how == "innings" or how is None: return 0.0
    if how == "draw":
        down, short, ahead, overs = last
        f = {9: 1.0, 8: .8, 7: .55, 6: .35, 5: .2}.get(down, 0.0)
        if not fourth and not (ahead < 80): f = 0.0           # (batting third and well clear: nobody was hanging on)
        if fourth and down >= 4 and overs >= 90: f = 1 - (1 - f) * (1 - min(.45, (overs - 60) / 160))      # a day and more batted out
        if fourth and 0 < short <= 60: f = max(f, 1 / (1 + ((short - 1) / 25) ** 2))
        return f
    k, n = how
    if k == "runs": return 1 / (1 + ((max(n, 1) - 1) / {"t20": 12, "one": 22, "multi": 45}[kind]) ** 2)
    fw = {1: 1.0, 2: .85, 3: .6, 4: .4, 5: .22, 6: .1}.get(n, 0.0) if kind == "multi" else {1: 1.0, 2: .8, 3: .5, 4: .28, 5: .12}.get(n, 0.0)
    if fw and need_at_last is not None: fw *= .5 + .5 * min(1.0, need_at_last / FULL[kind])
    fb = 0.0
    if kind != "multi" and balls_left is not None:
        fb = 1 / (1 + (balls_left / {"t20": 7, "one": 15}[kind]) ** 1.7) * {1: 1, 2: 1, 3: .97, 4: .92, 5: .8, 6: .65, 7: .5, 8: .38, 9: .28, 10: .2}[n]
    if kind == "multi" and over_left is not None: fb = .8 / (1 + (over_left / 6) ** 2)     # won with the clock nearly out
    return 1 - (1 - fw) * (1 - fb)
def parts(line, won_first, kind, follow_on_win=False):
    """twists and the comeback, from the win chance (a draw counts half)"""
    p = line.share.to_numpy(); end = 1.0 if won_first is True else 0.0 if won_first is False else .5
    q = np.r_[p, end]; swing = np.abs(np.diff(q)).sum() * 100
    low = None if won_first is None else float((p if won_first else 1 - p).min())
    side = np.where(p > .55, 1, np.where(p < .45, -1, 0)); s = side[side != 0]; flips = int((np.diff(s) != 0).sum())
    T = min(1.0, .7 * swing / {"t20": 330, "one": 330, "multi": 330}[kind] + .3 * min(1, flips / 5))
    C = 0.0 if low is None else float(np.interp(low, [.03, .1, .2, .3, .4], [1, .78, .42, .15, 0]))
    if follow_on_win: C = 1.0
    return T, C, swing, flips, low
def drama(F, T, C): return 1 - (1 - .74 * F) * (1 - .5 * T) * (1 - .62 * C)
def total(F, T, C, stakes, show, shock):
    x = 1 + 9.2 * drama(F, T, C) + stakes + .5 * show + .5 * shock
    return min(10.0, x if x <= 9 else 9 + (x - 9) * .6)          # (the last point is the hardest to get)
if __name__ == "__main__" or True:
    rows = []
    for r in R.REAL:
        name, kind, sec, fmt, inns, winner, how, stake, target = r
        ii = R.innings(r); line = M.line(kind, sec, fmt, ii); first = ii[0][0]
        wf = None if not winner else winner == first
        t, runs, wk, ov, falls = inns[-1]; before = sum(x[1] for x in inns[:-1] if x[0] != t) - sum(x[1] for x in inns[:-1] if x[0] == t); tgt = before + 1
        need = None; bl = None; ol = None
        if isinstance(how, tuple) and how[0] == "wickets":
            at = falls[-1] if falls else 0; need = tgt - at if len(falls) == 10 - how[1] else None
            if kind != "multi": bl = {"t20": 120, "one": 300}[kind] - R.o(ov)
            else: ol = max(M.len[sec] - sum(R.o(x[3]) for x in inns) / 6, 0)
        F = finish(kind, how, (wk, tgt - runs, runs - before, R.o(ov) / 6), need, bl, ol, len(inns) == 4)
        fo = len(inns) == 4 and inns[1][0] == inns[2][0] and winner == inns[1][0]
        T, C, sw, fl, low = parts(line, wf, kind, fo)
        st = {"final": 1.0, "decider": 1.0, "semi": .7, "level": .5, "": 0.0}[stake]
        new = total(F, T, C, st, .75, 0)
        rows.append((name, target, round(new, 1), round(F, 2), round(T, 2), round(C, 2), st, round(sw), fl, None if low is None else round(low * 100)))
    d = pd.DataFrame(rows, columns=["match", "people say", "new", "finish", "twists", "comeback", "stakes", "swing", "flips", "low"])
    print(d.to_string()); print("miss on average", (d.new - d["people say"]).abs().mean().round(2))
