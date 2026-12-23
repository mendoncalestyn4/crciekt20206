"""The win chance built from cricket, as a thing to ask: Model(career).line(kind, section, innings) -> the chance after every wicket."""
import numpy as np, pandas as pd
from ccstats import timeleft as TL
QUOTA = {"T20": 120, "T20I": 120, "The Hundred": 100, "ODI": 300, "List A": 300}
up = lambda z: 1 / (1 + np.exp(-np.clip(z, -40, 40)))
P = "/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/rate/"
def newton(f, p0, prior, pull, X, Y, w, it=80):
    p = p0.copy(); damp = 1e-2; row = np.arange(len(Y))
    miss = lambda p: -(w * np.log(np.maximum(f(p, X)[row, Y], 1e-9))).sum() + (pull / 2 * (p - prior) ** 2).sum()
    now = miss(p)
    for _ in range(it):
        q = np.maximum(f(p, X), 1e-9); by = np.stack([(f(p + e, X) - f(p - e, X)) / 2e-4 for e in np.eye(len(p)) * 1e-4], 2)
        g = (w / q[row, Y]) @ by[row, Y] - pull * (p - prior); H = np.einsum("nc,nck,ncl->kl", w[:, None] / q, by, by, optimize=True) + np.diag(pull * np.ones(len(p)))
        for _ in range(12):
            t = p + np.linalg.solve(H + damp * np.diag(np.diag(H) + 1e-6), g); m = miss(t)
            if m < now: damp = max(damp / 5, 1e-7); break
            damp *= 5
        else: break
        done = now - m < 1e-6 * abs(now); p, now = t, m
        if done: break
    return p
class Model:
    def __init__(self, c):
        self.c = c
        st = pd.read_pickle(P + "states.pkl"); st = st[~st.rain & (st.wickets <= 9)].copy()
        inn = c.innings.set_index(["match_id", "innings_no"]); key = pd.MultiIndex.from_arrays([st.match_id, st.innings_no])
        st["final"] = inn.runs.reindex(key).to_numpy(float); st["ballsf"] = inn.balls.reindex(key).to_numpy(float); st["fmt"] = st.match_id.map(c.matches.set_index("match_id").format)
        st["ld"] = st.lead * np.where(st.t1_batting, 1, -1); flip = {"W": "L", "L": "W", "D": "D", "T": "T"}
        st["o"] = np.where(st.t1_batting, st.outcome, st.outcome.map(flip)); st = st[st.o != "T"]
        cb = c.innings.sort_values("innings_no"); cb = cb.assign(cb=cb.groupby("match_id").balls.cumsum() - cb.balls).set_index(["match_id", "innings_no"]).cb
        st["before"] = cb.reindex(pd.MultiIndex.from_arrays([st.match_id, st.innings_no])).to_numpy(float)
        st["gone"] = st.before / 6 + st.score / np.maximum(st.final, 1) * st.ballsf / 6
        self.st, self.U, self.shape = st, {}, {}
        self.len = {s: TL.length(c, s)["overs"] for s in st[st.kind == "multi"].section.unique()}
        for kind, k in [("t20", 1), ("t20", 2), ("one", 1), ("one", 2), ("multi", 1), ("multi", 2), ("multi", 3), ("multi", 4)]:
            g = st[(st.kind == kind) & (st.innings_no == k)]; a = g.assign(add=g.final - g.score); al = a.groupby("wickets").add.mean().reindex(range(10)).ffill()
            r = a.groupby(["section", "wickets"]).add.agg(["sum", "size"]); self.U[(kind, k)] = {s: ((lambda x: (x["sum"] + 25 * al) / (x["size"] + 25))(r.loc[s].reindex(range(10)).fillna(0))).to_numpy() for s in g.section.unique()}
            self.U[(kind, k)][""] = al.to_numpy()
        for kind, k in list(self.U):
            g = st[(st.kind == kind) & (st.innings_no == k)]; X = self.feat(kind, k, g.section, g.fmt, g.wickets, g.score, g.ld, g.gone)
            f, p0 = self.form(kind, k); oc = ["W", "D", "L"] if kind == "multi" else ["W", "L"]
            self.shape[(kind, k)] = newton(f, p0, p0, .5, X, g.o.map({o: i for i, o in enumerate(oc)}).to_numpy(), np.full(len(g), .4))
    def feat(self, kind, k, sec, fmt, wk, score, ld, gone):
        wk, score, ld, gone = (np.asarray(x, float) for x in (wk, score, ld, gone)); U = self.U[(kind, k)]; wi = wk.astype(int)
        left = np.array([U.get(s, U[""])[w] for s, w in zip(sec, wi)]); par = np.array([U.get(s, U[""])[0] for s in sec]); hand = (9 - wk) / 9
        if kind != "multi" and k == 1: return np.column_stack([(score + left) / par - 1, hand, score / par])
        need = np.maximum(-ld + 1, 1)
        if kind != "multi":
            return np.column_stack([np.log(np.maximum(left, .5) / need), hand, np.log((need + score) / par)])
        T = np.maximum(np.array([self.len.get(s, 440) for s in sec]) - gone, 1.0)
        if k == 4: return np.column_stack([np.log(np.maximum(left, .5) / need), np.log(T * 3.3 / need), np.log(T / np.maximum(left / 3.0, .5)), hand])
        S1 = self.U[("multi", 1)]; par = np.array([S1.get(s, S1[""])[0] for s in sec]); x = (ld + left) / par; t = T / 100
        return np.column_stack([np.ones(len(x)), x, t, x * t, x ** 2, t ** 2, hand, x * hand, ld / par])
    def form(self, kind, k):
        if kind != "multi" and k == 1: return (lambda p, X: (lambda w: np.stack([w, 1 - w], 1))(up(p[0] + p[3] * X[:, 1] + X[:, 0] * np.exp(p[1] + p[2] * X[:, 1])))), np.array([0., 1.5, 0., 0.])
        if kind != "multi":
            def f(p, X):
                a = -np.expm1(-p[4] * np.clip(X[:, 0], -5, 6)) / (p[4] if abs(p[4]) > 1e-4 else 1e-4)
                w = up((a + p[0] + p[3] * X[:, 1]) * np.exp(p[1] + p[2] * X[:, 1])) * up((p[6] - X[:, 2]) * np.exp(p[5])); w = np.clip(w, 1e-6, 1 - 1e-6); return np.stack([w, 1 - w], 1)
            return f, np.array([0.2, .8, .9, .15, .5, 1.5, .5])
        if k == 4: return (lambda p, X: TL.odds(p, (X[:, 0], X[:, 1], X[:, 2], X[:, 3]))), TL.SHAPE.copy()
        def f(p, X):
            n = X.shape[1]; S_ = np.column_stack([X @ p[:n], np.zeros(len(X)), X @ p[n:]]); S_ -= S_.max(1, keepdims=True); e = np.exp(S_); return e / e.sum(1, keepdims=True)
        return f, np.zeros(18)
    def line(self, kind, section, fmt, inns):
        """inns: [(team, runs, balls, [score at each fall])...] -> rows (innings, wickets, score, share of the side batting first: a draw counts half; its win, draw, loss)"""
        done = {}; first = inns[0][0]; gone = 0.0; out = []; order = []
        for t, *_ in inns:
            if t not in order: order.append(t)
        other = order[1] if len(order) > 1 else ""
        for no, (t, runs, balls, falls) in enumerate(inns, 1):
            falls = list(falls)[:9]; sc = [0] + falls; o = other if t == first else first; ld = [done.get(t, 0) + s - done.get(o, 0) for s in sc]
            k = no if kind == "multi" else min(no, 2)
            g = [gone + (s / max(runs, 1)) * balls / 6 for s in sc]
            f, _ = self.form(kind, k); X = self.feat(kind, k, [section] * len(sc), [fmt] * len(sc), range(len(sc)), sc, ld, g); q = f(self.shape[(kind, k)], X)
            for i, s in enumerate(sc):
                w, d, l = (q[i][0], q[i][1], q[i][2]) if kind == "multi" else (q[i][0], 0.0, q[i][1])
                if t != first: w, l = l, w
                out.append((no, i, s, w + d / 2, w, d, l))
            done[t] = done.get(t, 0) + runs; gone += balls / 6
        return pd.DataFrame(out, columns=["inn", "wk", "score", "share", "W", "D", "L"])
