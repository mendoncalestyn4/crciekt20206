"""The stand to expect from two batters (round 9, B4; the owner's pick of 23 December): the usual stand for that wicket, plus
what each of the two usually adds to a stand, whoever is at the other end (pulled towards nothing while they have few:
SETTLE), plus as much of the pair's own record as can be believed.

How much that is, each competition says for itself (`together`): do its pairs really differ beyond their two batters? On
the owner's save hardly: by about 4 runs a stand in Tests and T20Is and not at all in ODIs, while one stand moves by 40 or
more. So forty stands together count for a few runs, and four for nothing.

Only stands where the scorecard says who batted together are counted, as everywhere the pairs are."""

from __future__ import annotations

import numpy as np
import pandas as pd

SETTLE = 20          # stands of the usual size every batter starts with
WICKETS = range(1, 11)


def effects(career, ids) -> dict:
    """{'usual': {wicket: runs a stand}, 'adds': {player: runs they add to a stand}, 'n': {player: stands}} from the
    stands of these matches."""
    from .partnerships import stands
    s = stands(career, ids)
    s = s[s.known]
    if s.empty:
        return dict(usual={}, adds={}, n={})
    mean = s.groupby("wicket").runs.mean()
    over = s.runs - s.wicket.map(mean)
    long = pd.concat([pd.DataFrame({"p": s[c].to_numpy(), "d": over.to_numpy()}) for c in ("batter1", "batter2")])
    g = long.groupby("p").d.agg(["sum", "size"])
    return dict(usual={int(k): float(v) for k, v in mean.items()}, adds=(g["sum"] / (g["size"] + SETTLE)).to_dict(),
                n=g["size"].astype(int).to_dict())


def wicket_of(pos_a: float, pos_b: float) -> int:
    """The stand two batters usually share: the one that starts when the lower of the two comes in (the openers' is
    the first, nos. 1 and 3 the second, nos. 3 and 5 the fourth)."""
    low = max(int(round(pos_a)), int(round(pos_b)))
    return int(min(10, max(1, low - 1)))


def expect(fx: dict, a: str, b: str, wicket: int, own: float = 0.0) -> float:
    """Runs to expect from the two for that wicket; `own`: what can be believed of their record together (`believed`)."""
    usual = fx["usual"].get(wicket)
    if usual is None:
        usual = float(np.mean(list(fx["usual"].values()))) if fx["usual"] else np.nan
    return float(max(usual + fx["adds"].get(a, 0.0) + fx["adds"].get(b, 0.0) + own, 0.0))


def pairs(career, ids, team: str, players: dict[str, float] | None = None) -> pd.DataFrame:
    """Every two of the side's batters: pair, a, b, wicket, expect, usual, own (what their record together adds), stands, runs, broken, best (together so far
    for this side), known (both have batted here); the highest expected first. `players`: {name: usual position} (the
    side as it is now); left out, everyone who has batted in the top seven for them in these matches."""
    from .partnerships import stands
    fx, tg = effects(career, ids), together(career, ids)
    if players is None:
        b = career.batting
        b = b[b.match_id.isin(set(ids)) & (b.team == team) & b.did_bat]
        pos = b.groupby("player").position.median()
        players = {p: float(v) for p, v in pos.items() if v <= 7}
    s = stands(career, ids)
    s = s[s.known & (s.team == team)]
    got: dict = {}
    for r in s.itertuples():
        k = tuple(sorted((r.batter1, r.batter2)))
        g = got.setdefault(k, dict(stands=0, runs=0, broken=0, best=0))
        g["stands"] += 1
        g["runs"] += int(r.runs)
        g["broken"] += int(not r.unbroken)
        g["best"] = max(g["best"], int(r.runs))
    names = sorted(players, key=lambda p: (players[p], p))
    rows = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            w = wicket_of(players[a], players[b])
            g = got.get(tuple(sorted((a, b))), dict(stands=0, runs=0, broken=0, best=0))
            own = believed(tg, team, a, b)
            rows.append(dict(pair=f"{a} & {b}", a=a, b=b, wicket=w, own=own, expect=expect(fx, a, b, w, own), usual=fx["usual"].get(w, np.nan),
                             known=a in fx["adds"] and b in fx["adds"], **g))
    d = pd.DataFrame(rows, columns=["pair", "a", "b", "wicket", "expect", "usual", "own", "known", "stands", "runs", "broken", "best"]).astype({"known": bool})
    d["over"] = d.expect - d.usual
    d.attrs.update(differ=float(np.sqrt(tg["tau2"])), judged=tg["pairs"])
    # (level is level: a hair of the adding up says nothing about which pair is better)
    return d.assign(o=d.over.astype(float).round(9), e=d.expect.round(9)).sort_values(["o", "e", "pair"], ascending=[False, False, True]).drop(columns=["o", "e"]).reset_index(drop=True)


# --------------------------------------------------------------------------- does a pair really add anything? (N1)
LEAST = 8            # stands together before a pair is judged
OTHERS = 40          # stands each of the two needs with others before a pair helps say how much pairs differ
MIN_PAIRS = 30       # of those pairs, before a competition says anything about it


def together(career, ids) -> dict:
    """How much pairs really differ beyond their two batters: {rows: {(team, a, b) in name order: (stands, over, v)}, tau2,
    pairs}. `over`: the runs a stand more than the two add with anybody else (each batter's part from their stands with
    others, so a pair is never measured against itself); `v`: how uncertain that is, the two parts' own uncertainty
    counted; tau2: DerSimonian and Laird's, 0 when the gaps are no bigger than luck makes them."""
    from .keep import on_career
    return on_career(career, ("pairs_luck", tuple(sorted(map(str, ids)))), lambda: _together(career, ids))


def _together(career, ids) -> dict:
    from .partnerships import stands
    s = stands(career, ids)
    s = s[s.known]
    if s.empty:
        return dict(rows={}, tau2=0.0, pairs=0)
    # (each stand against the usual for that wicket in its own competition, so several can be counted together)
    by = s.groupby([s.match_id.map(career.matches.set_index("match_id").section), s.wicket]).runs
    s = s.assign(d=(s.runs - by.transform("mean")).astype(float), w=by.transform("var").fillna(s.runs.var()).fillna(0).astype(float),
                 a=[min(x, y) for x, y in zip(s.batter1, s.batter2)], b=[max(x, y) for x, y in zip(s.batter1, s.batter2)])
    long = pd.concat([s[["a", "d", "w"]].rename(columns={"a": "p"}), s[["b", "d", "w"]].rename(columns={"b": "p"})])
    tot = long.groupby("p").agg(S=("d", "sum"), n=("d", "size"), V=("w", "sum"))
    g = s.groupby(["team", "a", "b"]).agg(S=("d", "sum"), n=("d", "size"), V=("w", "sum")).reset_index()
    g["over"], g["v"] = g.S / g.n, g.V / g.n ** 2
    for c in ("a", "b"):           # what each adds with everybody else, and how sure that is
        n = g[c].map(tot.n) - g.n
        g[c + "n"] = n
        g["over"] -= ((g[c].map(tot.S) - g.S) / n.where(n > 0)).fillna(0)
        g["v"] += ((g[c].map(tot.V) - g.V) / n.where(n > 0) ** 2).fillna(float(s.w.max()))
    q = g[(g.n >= LEAST) & (g.an >= OTHERS) & (g.bn >= OTHERS) & (g.v > 0)]
    tau2 = 0.0
    if len(q) >= MIN_PAIRS:
        u = 1 / q.v
        m = (u * q.over).sum() / u.sum()
        tau2 = max(0.0, float(((u * (q.over - m) ** 2).sum() - (len(q) - 1)) / (u.sum() - (u ** 2).sum() / u.sum())))
    return dict(rows={(r.team, r.a, r.b): (int(r.n), float(r.over), float(r.v)) for r in g.itertuples()}, tau2=tau2, pairs=int(len(q)))


def believed(tg: dict, team: str, a: str, b: str) -> float:
    """What two batters' record together adds to a stand, as much of it as can be believed (0 when they've never batted
    together, or when pairs don't really differ here)."""
    n, over, v = tg["rows"].get((team, min(a, b), max(a, b)), (0, 0.0, 1.0))
    return float(over * tg["tau2"] / (tg["tau2"] + v)) if n and tg["tau2"] > 0 else 0.0
