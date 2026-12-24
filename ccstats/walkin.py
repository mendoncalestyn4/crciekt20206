"""Whether a side is in trouble, behind, ahead or on top when a batter walks in, for each kind of cricket on its own (the
owner, 23 December, on chart 28E: "what is a good or bad position varies with format fix that"). Every score a side has had at
the fall of each wicket in that competition is put in order and cut into four equal quarters: 40 for 2 is ahead in a T20I and
behind in a Test. The scorecards don't say how many overs had gone, so that can't be part of it."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .stats import KIND

QUARTERS = ("In trouble", "Behind", "Ahead", "On top")
LEAST = 8           # a wicket with fewer scores than this in a competition: too few to say what's good or bad there


def kind(career, section: str) -> str:
    """How long this competition's matches are: "t20", "one" or "multi"."""
    from .keep import on_career

    def make():
        f = career.matches.format[career.matches.section == section]
        return KIND.get(f.iloc[0], "one") if len(f) else "one"
    return on_career(career, ("kind_of_section", section), make)


def cuts(career, section: str) -> dict[int, tuple[float, float, float]]:
    """The three scores that cut this competition's scores at the fall of each wicket into four equal quarters."""
    from .keep import on_career

    def make():
        m = career.matches.set_index("match_id")
        f = career.fow[career.fow.match_id.map(m.section) == section].drop_duplicates(["match_id", "innings_no", "wicket"])
        if f.empty:
            return {}
        g = f.groupby("wicket").score
        n, q = g.size(), g.quantile([.25, .5, .75]).unstack()
        return {int(w): tuple(float(x) for x in q.loc[w]) for w in q.index if n[w] >= LEAST}
    return on_career(career, ("walk_cuts", section), make)


def quarter(career, d: pd.DataFrame) -> np.ndarray:
    """0 to 3 for each innings (its `section`, `came_in_wickets` and `came_in_score`): which quarter of its own competition's
    scores at that wicket the side was in when the batter walked in; −1 for an opener, where the score isn't known, or where
    this competition has had too few scores at that wicket to say (LEAST)."""
    out = np.full(len(d), -1)
    sec, wk, sc = d.section.to_numpy(), d.came_in_wickets.to_numpy(dtype=float), d.came_in_score.to_numpy(dtype=float)
    for s in pd.unique(sec):
        c = cuts(career, s)
        for w in range(1, 10):
            at = (sec == s) & (wk == w) & ~np.isnan(sc)
            if at.any() and w in c:
                out[at] = np.searchsorted(c[w], sc[at], side="right")
    return out


def named(career, d: pd.DataFrame) -> pd.Series:
    """The quarters in words (None for an opener, or where the score isn't known)."""
    q = quarter(career, d)
    return pd.Series([QUARTERS[i] if i >= 0 else None for i in q], index=d.index, dtype=object)


def words(career, section: str, wicket: int) -> list[str]:
    """What each quarter means here at the fall of one wicket: "under 38/2", "38/2 to 67/2", "68/2 to 110/2", "111/2 or more"."""
    c = cuts(career, section).get(wicket)
    if c is None:
        return ["", "", "", ""]
    a, b, d = (int(np.ceil(x)) for x in c)      # (a score equal to a cut sits above it)
    span = lambda lo, hi: f"{lo}/{wicket}" if hi - 1 <= lo else f"{lo}/{wicket} to {hi - 1}/{wicket}"   # noqa: E731
    return [f"under {a}/{wicket}", span(a, b), span(b, d), f"{d}/{wicket} or more"]
