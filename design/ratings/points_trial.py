# one plain points rule for every format, tried on every award of the career; top-order wickets worth more?
import numpy as np, pandas as pd, warnings, itertools
warnings.filterwarnings("ignore")
import load
c = load.career()
P = "/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/rate/"
d = pd.read_pickle(P + "pom.pkl"); d = d[d.groupby("match_id").y.transform("sum") == 1]
w = c.batting[c.batting.out & c.batting.bowler.fillna("").ne("")]
w = w.assign(tw=w.position <= 7, lw=w.position >= 8).groupby(["match_id", "opposition", "bowler"]).agg(tw=("tw", "sum"), lw=("lw", "sum")).reset_index().rename(columns={"opposition": "team", "bowler": "player"})
d = d.merge(w, how="left", on=["match_id", "team", "player"]).fillna({"tw": 0, "lw": 0})
season = c.matches.set_index("match_id").date.dt.year; d["yr"] = d.match_id.map(season)
data = {}
for kind in ("multi", "one", "t20"):
    g = d[(d.kind == kind) & ((d.won == 1) | (d.winner == ""))]; g = g[g.groupby("match_id").y.transform("sum") == 1].sort_values("match_id").reset_index(drop=True)
    grp = pd.factorize(g.match_id)[0]; data[kind] = (g, np.r_[0, np.flatnonzero(np.diff(grp)) + 1], np.flatnonzero(g.y.to_numpy() == 1))
def pts(g, kind, V, tail, four, five, fifty, hund, sp, sv, svm):
    par = g.s_rpb; miss = (g.wk - g.tw - g.lw).clip(lower=0)
    return (g.runs + (sp * (g.runs - g.balls * par) if kind != "multi" else 0) + fifty * (g.f + g.h) + hund * g.h + V * (g.tw + miss) + tail * g.lw
            + four * g.four + five * g.five + (sv if kind != "multi" else svm) * (g.bb * par - g.con)).to_numpy(float)
def agree(kind, **k):
    g, st, yi = data[kind]; s = pts(g, kind, **k); return np.mean(s[yi] >= np.maximum.reduceat(s, st) - 1e-9) * 100
rows = []
for V, tl, (fo, fi), (ff, hu), sv, svm in itertools.product((15, 16, 18, 20), (0, -2, -4, -6), ((0, 0), (10, 0), (15, 0), (20, 0), (10, 10), (15, 10)), ((10, 10), (10, 15), (15, 10)), (.5, .75, 1.0), (0, .25)):
    k = dict(V=V, tail=V + tl, four=fo, five=fi, fifty=ff, hund=hu, sp=.5, sv=sv, svm=svm)
    a = [agree(x, **k) for x in ("multi", "one", "t20")]; rows.append((np.mean(a), *a, V, V + tl, fo, fi, ff, hu, sv, svm))
r = pd.DataFrame(rows, columns=["mean", "multi", "one", "t20", "wicket", "tail", "four", "five", "fifty", "hundred", "saved", "saved_multi"]).sort_values("mean", ascending=False)
print(r.head(25).round(1).to_string()); print(r[r.saved_multi == .25].head(8).round(1).to_string()); print(r[(r.wicket >= 18)].head(8).round(1).to_string()); print(r[(r.wicket == 20)].head(5).round(1).to_string())
