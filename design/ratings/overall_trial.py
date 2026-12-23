# the overall out of 20: weights a cricket person would give, batters ranked among batters; against today's plain mean, on the half they hadn't seen
import re
src = open("/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/rate/u3.py").read()
src = src.split('    for job, fr, names in (("batting"')[0]
src = src.replace("groups = {", "RES = {}\ngroups = {")
exec(src + "\n    RES[name] = (pd.concat(B), pd.concat(Wl), kind)\n")
WB = {"multi": (40, 5, 5, 15, 15, 20), "one": (30, 25, 5, 15, 10, 15), "t20": (25, 30, 10, 15, 5, 15)}
WW = {"multi": (35, 20, 5, 10, 10, 20), "one": (25, 35, 10, 5, 10, 15), "t20": (25, 30, 15, 5, 10, 15)}
for name, (B, Wl, kind) in RES.items():
    for job, fr, names, W_ in (("batting", B, A.BAT, WB), ("bowling", Wl, A.BOWL, WW)):
        X, y = fr[names].to_numpy(float), fr.v.to_numpy(float); cr = lambda s: np.corrcoef(s, y)[0, 1]; sp = lambda s: np.corrcoef(pd.Series(s).rank(), pd.Series(y).rank())[0, 1]
        print(f"{name:13s} {job:8s} today's mean {cr(X.mean(1)):.3f} ({sp(X.mean(1)):.3f})  weighed {cr(X @ np.array(W_[kind])):.3f} ({sp(X @ np.array(W_[kind])):.3f})")
# the lists now: Tests, ODIs, T20Is
for sec in ("Tests", "ODIs", "T20Is"):
    t = A.table(c, sec); j = jobs(c, sec); kind = t["kind"]
    for job, fr, names, W_, avoid, main in (("bat", t["bat"], A.BAT, WB, "bowl", "average"), ("bowl", t["bowl"], A.BOWL, WW, "bat", "bowl_average")):
        f = fr[[j.get(p) != avoid for p in fr.index]].copy()
        cols = {"bat": ["average", "strike_rate", "boundary_per_100", "decent_pct", "big_pct", "strong_average"], "bowl": ["balls_per_wicket", "economy", "pressure", "top3_pct", "haul_pct", "strong_average"]}[job]; low = {"bat": [0]*6, "bowl": [1, 1, 0, 0, 0, 1]}[job]
        new = pd.DataFrame({n: A._score(f[k_].fillna(f[k_].median()), bool(l)) for n, k_, l in zip(names, cols, low)}); f["new"] = (new * np.array(W_[kind])).sum(axis=1) / 100
        f["was"] = fr.overall.reindex(f.index); f["place"] = f.new.rank(ascending=False, method="min").astype(int); f["wasplace"] = f.was.rank(ascending=False, method="min").astype(int)
        q = f.new.quantile([.1, .25, .5, .65, .75, .9, .95]).round(1).to_dict()
        print(f"\n{sec} {job}: {len(f)} rated; new overall spread {q}")
        f["avg"] = f[main]; big = f[(f.innings if job == 'bat' else f.balls) >= (f.innings if job == 'bat' else f.balls).quantile(.6)]
        print(big.sort_values("place").head(12)[["innings", "avg", "was", "wasplace", "new", "place"]].round(1).to_string())
        mv = big.assign(mv=big.wasplace - big.place).sort_values("mv", ascending=False); print("  climb most:", "; ".join(f"{p} {r.wasplace}->{r.place} (avg {r.avg:.1f})" for p, r in mv.head(6).iterrows()), "| fall most:", "; ".join(f"{p} {r.wasplace}->{r.place} (avg {r.avg:.1f})" for p, r in mv.tail(5).iterrows()))
        team = c.batting[c.batting.match_id.isin(c.matches[c.matches.section == sec].match_id)].groupby("player").team.last(); e = f[[team.get(p) == "England" for p in f.index]]
        print("  England:", "; ".join(f"{p} was {r.was:.1f} ({r.wasplace}) now {r.new:.1f} ({r.place}) avg {r.avg:.1f} inns {int(r.innings)}" for p, r in e.sort_values("place").head(16).iterrows()))
