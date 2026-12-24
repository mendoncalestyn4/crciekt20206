"""Best stretches ever (round 9, N10; the owner's pick of 23 December): the best run of 20, 30 or 40 innings in a row
anybody has had, batting and bowling, so players are compared at their very best and not only over whole careers.

Batting: innings in the top seven, in the order they were played; the best stretch is the one with the highest average
(in T20s average and strike rate together, average × strike rate ÷ 100, so a quick 40 counts for more than a slow one).
Bowling: innings of two overs or more, the lowest average. Each player is listed once, with their own best stretch.
Checked on the owner's save: S Verma averaged 80.5 over 40 Test innings, January 2033 to December 2034."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .competitions import HUNDRED
from .stats import KIND

LENGTHS = (20, 30, 40)
USUAL = {"multi": 40, "one": 30, "t20": 30}      # how long a stretch the page opens on, when anybody has one that long
COLS = ["player", "team", "n", "runs", "outs", "balls", "wickets", "average", "strike_rate", "economy", "value", "start",
        "end", "first_id", "last_id", "rank"]


def _kinds(career, ids) -> set:
    m = career.matches
    return set(m[m.match_id.isin(set(ids))].format.map(KIND))


def rows(career, ids, side: str, team: str = "") -> pd.DataFrame:
    """The innings that count, in the order they were played: batting in the top seven, or bowling two overs or more
    (ten balls in The Hundred)."""
    from .records import by_played
    ids = set(ids)
    if side == "bat":
        d = career.batting
        d = d[d.match_id.isin(ids) & d.did_bat & d.position.between(1, 7)]
    else:
        d = career.bowling
        d = d[d.match_id.isin(ids) & (d.balls >= 10)]
        hundred = d.match_id.map(career.matches.set_index("match_id").format).eq(HUNDRED)
        d = d[(d.balls >= 12) | hundred]
    if team:
        d = d[d.team == team]
    return by_played(career, d.sort_values("innings_no", kind="stable"))


def longest(career, ids, side: str, team: str = "") -> int:
    """The most innings anybody has there: how long a stretch can be asked for."""
    d = rows(career, ids, side, team)
    return int(d.groupby("player").size().max()) if len(d) else 0


def best(career, ids, n: int, side: str, team: str = "") -> pd.DataFrame:
    """Every player's best stretch of `n` innings in a row, the best first (COLS); empty when nobody has that many. Kept under those matches: every player's page asks
    where their own best stands among everybody's."""
    from .keep import by_matches
    return by_matches(career, "best_stretches", ids, lambda: _best(career, ids, n, side, team), ("ccstats.stretches",), extra=(n, side, team))


def _best(career, ids, n: int, side: str, team: str = "") -> pd.DataFrame:
    d = rows(career, ids, side, team)
    if d.empty:
        return pd.DataFrame(columns=COLS)
    d = d.assign(_o=range(len(d)))
    d = d.sort_values(["player", "_o"], kind="stable").reset_index(drop=True)
    g = d.groupby("player", sort=False)
    at = g.cumcount().to_numpy()

    def over(col) -> np.ndarray:
        """The sum of the last n innings, at each innings (only where there are n)."""
        c = np.concatenate([[0.0], np.cumsum(col.to_numpy(float))])
        i = np.arange(len(d))
        return c[i + 1] - c[np.maximum(i + 1 - n, 0)]
    whole = at >= n - 1                                 # (n innings of the same player end here)
    w = pd.DataFrame(dict(player=d.player, end_row=np.arange(len(d))))
    balls = over(d.balls)
    runs = over(d.runs)
    if side == "bat":
        outs = over(d.out.astype(int))
        avg = runs / np.maximum(outs, 1)
        rate = np.where(balls > 0, runs / np.maximum(balls, 1) * 100, 0)
        value = avg * rate / 100 if _kinds(career, ids) == {"t20"} else avg
        w = w.assign(runs=runs, outs=outs, balls=balls, average=avg, strike_rate=rate, value=value)[whole]
        better = False
    else:
        wk = over(d.wickets)
        avg = np.where(wk > 0, runs / np.maximum(wk, 1), np.inf)
        w = w.assign(runs=runs, wickets=wk, balls=balls, average=avg, economy=runs / np.maximum(balls, 1) * 6, value=avg)[whole]
        w = w[w.wickets > 0]
        better = True
    if w.empty:
        return pd.DataFrame(columns=COLS)
    # each player's best one (the earlier of two as good), then everybody's in order
    w = w.sort_values(["value", "end_row"], ascending=[better, True], kind="stable").groupby("player", sort=False).head(1)
    date = d.match_id.map(career.matches.set_index("match_id").date)
    e = w.end_row.to_numpy()
    w = w.assign(team=d.team.to_numpy()[e], n=n, start=date.to_numpy()[e - n + 1], end=date.to_numpy()[e],
                 first_id=d.match_id.to_numpy()[e - n + 1], last_id=d.match_id.to_numpy()[e])
    w = w.sort_values(["value", "start", "player"], ascending=[better, True, True], kind="stable").reset_index(drop=True)
    w["rank"] = w.value.round(6).rank(method="min", ascending=better).astype(int)
    for c in ("runs", "outs", "balls", "wickets"):
        if c in w:
            w[c] = w[c].astype(int)
    return w.reindex(columns=COLS)
