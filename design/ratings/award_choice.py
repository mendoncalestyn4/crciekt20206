"""Who is Player of the Match, as a choice among the 22: the weights that fit it best (numpy only)."""
import numpy as np
def fit(X, grp, y, ridge=1e-3, steps=60):
    """X rows (one per player), grp: the match of each row (0..n-1, sorted), y: 1 for the one named."""
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    n = grp.max() + 1
    starts = np.r_[0, np.flatnonzero(np.diff(grp)) + 1]
    w = np.zeros(Z.shape[1])
    for _ in range(steps):
        s = Z @ w
        mx = np.maximum.reduceat(s, starts)[grp]
        e = np.exp(s - mx); tot = np.add.reduceat(e, starts)[grp]; p = e / tot
        g = Z.T @ (y - p) - ridge * w
        zb = np.add.reduceat(Z * p[:, None], starts, axis=0)
        H = (Z * p[:, None]).T @ Z - zb.T @ zb + ridge * np.eye(len(w))
        d = np.linalg.solve(H, g)
        step = 1.0
        w = w + step * d
        if np.abs(d).max() < 1e-7: break
    return w / sd, p
def ll(X, w, grp, y):
    starts = np.r_[0, np.flatnonzero(np.diff(grp)) + 1]
    s = X @ w; mx = np.maximum.reduceat(s, starts)[grp]
    e = np.exp(s - mx); tot = np.add.reduceat(e, starts)[grp]
    return float(np.log((e / tot)[y == 1]).mean())
def hits(score, grp, y):
    """share where the one named has the top score (ties split), top 3, and the mean rank"""
    starts = np.r_[0, np.flatnonzero(np.diff(grp)) + 1]; ends = np.r_[starts[1:], len(grp)]
    top = t3 = rk = 0; n = 0
    for a, b in zip(starts, ends):
        s, yy = score[a:b], y[a:b]
        if not yy.any(): continue
        v = s[yy == 1][0]; higher = (s > v).sum(); same = (s == v).sum()
        top += (higher == 0) / same; t3 += higher < 3; rk += higher + (same - 1) / 2 + 1; n += 1
    return top / n * 100, t3 / n * 100, rk / n, n
