"""The stand to expect from two batters (round 9, B4; the owner's pick of 23 December).

Tested on the owner's save first: a pair that did better together than its two batters would with anybody else did no
better in the other half of its stands, in all three formats. So a pair's own record says how it went, and the stand to
expect comes from the two batters: the usual stand for that wicket, plus what each of the two usually adds to a stand,
whoever is at the other end (pulled towards nothing while they have few: SETTLE).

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


def expect(fx: dict, a: str, b: str, wicket: int) -> float:
    """Runs to expect from the two for that wicket."""
    usual = fx["usual"].get(wicket)
    if usual is None:
        usual = float(np.mean(list(fx["usual"].values()))) if fx["usual"] else np.nan
    return float(max(usual + fx["adds"].get(a, 0.0) + fx["adds"].get(b, 0.0), 0.0))


def pairs(career, ids, team: str, players: dict[str, float] | None = None) -> pd.DataFrame:
    """Every two of the side's batters: pair, a, b, wicket, expect, usual, stands, runs, broken, best (together so far
    for this side), known (both have batted here); the highest expected first. `players`: {name: usual position} (the
    side as it is now); left out, everyone who has batted in the top seven for them in these matches."""
    from .partnerships import stands
    fx = effects(career, ids)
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
            rows.append(dict(pair=f"{a} & {b}", a=a, b=b, wicket=w, expect=expect(fx, a, b, w), usual=fx["usual"].get(w, np.nan),
                             known=a in fx["adds"] and b in fx["adds"], **g))
    d = pd.DataFrame(rows, columns=["pair", "a", "b", "wicket", "expect", "usual", "known", "stands", "runs", "broken", "best"])
    d["over"] = d.expect - d.usual
    return d.sort_values(["over", "expect", "pair"], ascending=[False, False, True]).reset_index(drop=True)
