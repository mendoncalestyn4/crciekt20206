"""Debut classes (round 8, idea 7; the owner's pick of 18 December): each competition's players by the season of
their first match there: how many, who's still playing (played in its latest season), and the best of each class by
runs, wickets and their marks out of 10. The competition's first season in the career is "already playing when your
career began", not a class (tested on the owner's save: 2027's T20I class had 194 debuts, 39 still playing)."""

from __future__ import annotations

import pandas as pd

MARKS_FROM = 2       # series (or tournaments) before a player's average mark counts for "best by marks"


def classes(career, section: str) -> list[dict]:
    """[{season, first (the career's first season here), debuts, still, best_runs, best_wickets, best_marks,
    players}] newest class first."""
    from . import marks as MK
    from .records import by_played
    m = career.matches[career.matches.section == section]
    if m.empty:
        return []
    b = career.batting[career.batting.match_id.isin(set(m.match_id))]
    if b.empty:
        return []
    season = m.set_index("match_id").season.astype(str)
    order = by_played(career, m[["match_id"]].copy()).match_id.tolist()
    pos = {mid: i for i, mid in enumerate(order)}
    xi = b[["match_id", "player", "team"]].drop_duplicates(["match_id", "player"]).assign(o=lambda d: d.match_id.map(pos))
    xi = xi.sort_values("o")
    first = xi.groupby("player").first()
    first["season"] = first.match_id.map(season)
    seasons = sorted(season.unique())
    latest = seasons[-1]
    playing = set(xi[xi.match_id.map(season) == latest].player)
    runs = b.groupby("player").runs.sum()
    w = career.bowling[career.bowling.match_id.isin(set(m.match_id))]
    wkts = w.groupby("player").wickets.sum()
    keys = set(MK.series_key(m))
    sm = MK.series_marks(career)
    sm = sm[sm.series.isin(keys)]
    mk = sm.groupby("player").agg(mark=("mark", "mean"), n=("mark", "size"))
    mk = mk[mk.n >= MARKS_FROM].mark
    out = []
    for s, g in first.groupby("season"):
        names = list(g.index)

        def best(series: pd.Series, unit: str, dec: int = 0) -> str:
            x = series.reindex(names).dropna()
            x = x[x > 0]
            if x.empty:
                return ""
            p = x.idxmax()
            return f"{p} ({x[p]:,.{dec}f}{unit})"
        out.append(dict(season=s, first=s == seasons[0], debuts=len(names),
                        still=sorted(n for n in names if n in playing),
                        best_runs=best(runs, " runs"), best_wickets=best(wkts, " wickets"),
                        best_marks=best(mk, " a series", 1),
                        teams={n: str(g.team[n]) for n in names}))
    return sorted(out, key=lambda r: r["season"], reverse=True)
