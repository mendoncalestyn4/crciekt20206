"""Debut classes (round 8, idea 7; the owner's pick of 18 December): each competition's players by the season of
their first match there: how many, who's still playing (stillplaying.py: seen here in the last year), and the best of each class by
runs, wickets and their marks out of 10. The competition's first season in the career is "already playing when your
career began", not a class (tested on the owner's save: 2027's T20I class had 194 debuts, 39 still playing)."""

from __future__ import annotations

import pandas as pd

from .stats import counted, on_top

MARKS_FROM = 2       # series (or tournaments) before a player's average mark counts for "best by marks"


def classes(career, section) -> list[dict]:
    """[{season, first (already playing when the career began), debuts, still, best_runs, best_wickets, best_marks,
    players}] newest class first. `section`: a competition, or several: each player's class is then the April-to-March year of
    their first match in any of them, and somebody whose first match came in that competition's opening season was already
    playing."""
    from . import marks as MK
    from .records import by_played
    secs = [section] if isinstance(section, str) else list(dict.fromkeys(section))
    m = career.matches[career.matches.section.isin(secs)]
    if m.empty:
        return []
    b = career.batting[career.batting.match_id.isin(set(m.match_id))]
    if b.empty:
        return []
    if len(secs) == 1:
        season = m.set_index("match_id").season.astype(str)
    else:
        from .seasonal import april_of
        season = april_of(career).map(lambda y: f"{int(y)}–{str(int(y) + 1)[2:]}")
    of = m.set_index("match_id").section
    order = by_played(career, m[["match_id"]].copy()).match_id.tolist()
    pos = {mid: i for i, mid in enumerate(order)}
    xi = b[["match_id", "player", "team"]].drop_duplicates(["match_id", "player"]).assign(o=lambda d: d.match_id.map(pos))
    xi = xi.sort_values("o", kind="stable")
    first = xi.groupby("player").first()
    first["season"] = first.match_id.map(season)
    seasons = sorted(season.unique())
    # (the opening season of each competition: whoever is first seen in it may have been playing for years)
    opening = {sec: season[season.index.isin(set(g.match_id))].min() for sec, g in m.groupby("section")}
    already = first.season == first.match_id.map(of).map(opening)
    first["season"] = first.season.where(~already, seasons[0])
    # (as everywhere a player is "still playing", seen in these competitions in the last year: "played in the latest season" left a month-old season with 7 of last year's 55)
    from .stillplaying import playing as still_playing
    playing = set().union(*(still_playing(career, s, "", frozenset(g.match_id)) for s, g in m.groupby("section")))
    runs = b.groupby("player").runs.sum()
    w = career.bowling[career.bowling.match_id.isin(set(m.match_id))]
    wkts = w.groupby("player").wickets.sum()
    keys = set(MK.series_key(m))
    sm = MK.series_marks(career)
    sm = sm[sm.series.isin(keys)]
    mk = sm.groupby("player").agg(mark=("mark", "mean"), n=("mark", "size"))
    mk = mk[mk.n >= MARKS_FROM].mark
    out = []
    for (s, was), g in first.assign(was=already).groupby(["season", "was"]):
        names = list(g.index)

        def best(series: pd.Series, unit: str, dec: int = 0) -> str:
            x = series.reindex(names).dropna()
            x = x[x > 0]
            if x.empty:
                return ""
            top, who = x.max(), on_top(x.index[x == x.max()])                 # (everybody level: stats.on_top)
            return f"{who} ({counted(top, unit)})" if not dec else f"{who} ({top:,.{dec}f} {unit})"
        out.append(dict(season=s, first=bool(was), debuts=len(names),
                        still=sorted(n for n in names if n in playing),
                        best_runs=best(runs, "run"), best_wickets=best(wkts, "wicket"),
                        best_marks=best(mk, "a series", 1),
                        teams={n: str(g.team[n]) for n in names}))
    return sorted(out, key=lambda r: (r["season"], not r["first"]), reverse=True)
