"""Who is in form: one rule for every arrow on the site (the owner, 23 December: "try to find all rating and numbers and fix their logic to very realistic
result"; the trial: design/ratings/README.md).

A player is hot (▲) or cold (▼) only when their last five innings are in the best or the worst tenth of what their own innings give: each set beside the
player's own earlier ones in the same competition, allowing for how much scores bounce around there and for how few the earlier ones are. Before, an average
25% above or below their own was an arrow: 57% of batters had one, as many as with their innings shuffled, and their next five innings were their usual.

A bowler's form is their wickets, a batter's their runs. `players.form_is_real` asks the harder question (more than luck, over the last eight) with the
same sums."""

from __future__ import annotations

import numpy as np
import pandas as pd

LAST = 5
EARLIER = 4           # earlier innings in a competition before the recent ones there can be set beside them
SPREAD = 20           # innings of the usual spread added to a player's own (a short record's own is mostly luck)
EDGE = 1.2816         # the best tenth (and the worst) begins here
UP, DOWN, SAME = "▲", "▼", "▬"


def usual_spread(d: pd.DataFrame, power: float) -> dict[str, float]:
    """{competition: how much `y` bounces around there}: the regulars' own variance as so many times their usual to the `power` (2: runs, which bounce
    in proportion to the usual; 1: wickets, which are counted). `d`: one row an innings: section, player, y."""
    per = d.groupby(["section", "player"]).y.agg(["size", "mean", "var"]).reset_index()
    reg = per[(per["size"] >= 10) & (per["mean"] > 0)]
    reg = reg if len(reg) else per[(per["size"] >= 2) & (per["mean"] > 0)]
    return {sec: float((g["var"] * (g["size"] - 1)).sum() / ((g["mean"] ** power) * (g["size"] - 1)).sum()) for sec, g in reg.groupby("section")}


def against_own(g: pd.DataFrame, last: int, least: int, spread: dict[str, float], power: float) -> dict | None:
    """One player's last `last` innings against their own earlier ones: {z (how far from their usual, in the size of luck), recent, due, innings}, or None
    with under `least` innings. `g`: their innings, oldest first: section, y. A competition with too few earlier ones is left out."""
    while len(g) >= max(least, last + 1):
        recent, before = g.tail(last), g.iloc[:-last]
        own = before.groupby("section").y.agg(["size", "mean", "var"])
        left = set(recent.section) - set(own.index[own["size"] >= EARLIER])
        if not left:
            break
        g = g[~g.section.isin(left)]
    else:
        return None
    due = about = 0.0
    for sec, r in recent.groupby("section"):
        n, mean, var = own.loc[sec]
        v = ((n - 1) * var + SPREAD * spread.get(sec, 1.0) * g.y[g.section == sec].mean() ** power) / (n - 1 + SPREAD)
        due, about = due + len(r) * mean, about + len(r) * v + len(r) ** 2 * v / n
    if not about > 0:
        return None
    return dict(z=float((recent.y.sum() - due) / np.sqrt(about)), recent=float(recent.y.mean()), due=due / last, innings=len(g))


def arrow(z: float | None) -> str:
    return SAME if z is None or not np.isfinite(z) else UP if z >= EDGE else DOWN if z <= -EDGE else SAME


def table(career, ids, side: str, players=None, last: dict | int = LAST) -> dict[str, float]:
    """{player: z} of their last five innings batted (`side` "bat": runs) or bowled ("bowl": wickets) in these matches, against their own usual in the same
    competitions. `last`: how many of the last to judge, for all or by player (their own this season, say)."""
    from .players import innings, spells
    d, power = (innings(career, ids), 2.0) if side == "bat" else (spells(career, ids), 1.0)
    if d.empty:
        return {}
    if "section" not in d:
        d = d.assign(section=d.match_id.map(career.matches.set_index("match_id").section))
    d = d.assign(y=d["runs" if side == "bat" else "wickets"].astype(float))
    spread = usual_spread(d, power)
    if players is not None:
        d = d[d.player.isin(set(players))]
    out = {}
    for p, g in d.groupby("player"):
        n = last.get(p, LAST) if isinstance(last, dict) else last
        got = against_own(g, min(n, LAST), min(n, LAST) + EARLIER, spread, power) if n >= 2 else None
        if got is not None:
            out[p] = got["z"]
    return out
