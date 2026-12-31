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

from .bygroup import each

LAST = 5
EARLIER = 4           # earlier innings in a competition before the recent ones there can be set beside them
SEEN = 3              # of the last five, how many have to have such a competition for an arrow: with fewer it's too early to say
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


def against_own(sections, y, last: int, least: int, spread, power: float, these: bool = False) -> dict | None:
    """One player's last `last` innings against their own earlier ones: {z (how far from their usual, in the size of luck), recent, due, innings}, or None
    with under `least` innings. `sections` and `y`: the competition and the figure of each innings, oldest first; `spread`: usual_spread's, by the same
    competitions. A competition with too few earlier ones is left out, and the innings before them are looked at instead; `these`: never others than the
    last `last` (the arrow beside five T20Is was about the five Tests before them, 31 December), as many of them as can be judged, SEEN or more."""
    if these:
        if len(y) < max(least, last + 1):
            return None
        now, was = sections[-last:], sections[:-last]
        on = np.array([np.count_nonzero(was == s) >= EARLIER for s in now], dtype=bool)
        if on.sum() < min(SEEN, last):
            return None
        sections, y, last = np.concatenate([was, now[on]]), np.concatenate([y[:-last], y[-last:][on]]), int(on.sum())
        now = sections[-last:]
        here = np.unique(now)
    else:
        while len(y) >= max(least, last + 1):
            now, was = sections[-last:], sections[:-last]
            here = np.unique(now)
            few = [s for s in here if np.count_nonzero(was == s) < EARLIER]
            if not few:
                break
            on = ~np.isin(sections, few)
            sections, y = sections[on], y[on]
        else:
            return None
    due = about = 0.0
    before = y[:-last]
    for s in here:
        own, k = before[was == s], int(np.count_nonzero(now == s))
        n = len(own)
        v = ((n - 1) * own.var(ddof=1) + SPREAD * spread.get(s, 1.0) * y[sections == s].mean() ** power) / (n - 1 + SPREAD)
        due, about = due + k * own.mean(), about + k * v + k ** 2 * v / n
    if not about > 0:
        return None
    recent = y[-last:]
    return dict(z=float((recent.sum() - due) / np.sqrt(about)), recent=float(recent.mean()), due=due / last, innings=len(y))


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
    for p, sections, y in each(d, "player", "section", "y"):
        n = last.get(p, LAST) if isinstance(last, dict) else last
        got = against_own(sections, y, min(n, LAST), min(n, LAST) + EARLIER, spread, power, these=True) if n >= 2 else None
        if got is not None:
            out[p] = round(got["z"], 9)      # (two players level with each other stay level, whatever the last digit of the sum: then their names decide)
    return out
