"""Where you win (round 9, N15; the owner's pick of 23 December): a side's record by where the matches were played, for a map.
National sides by country (a tournament's games in the hosts' country once they're picked, ccstats/hosts.py), franchise and
domestic sides by the home side's town, in their own country."""

from __future__ import annotations

import pandas as pd

from .places import COUNTRIES, town_of
from .stats import win_pct


def record(career, ids, team: str) -> dict:
    """{map ("world" or a country), places: [{place, town, lat, lon, played, won, lost, drawn, tied, no_result, pct, own
    (home), games: [{id, date, opp, outcome, result}]}], nowhere (the same for matches on neutral or unknown grounds, or
    None)}: most matches first."""
    from .moments import host_of
    from .records import by_played
    m = career.matches[career.matches.match_id.isin(set(ids))]
    m = m[(m.home == team) | (m.away == team)]
    out = dict(map="world", places=[], nowhere=None)
    if m.empty:
        return out
    m = by_played(career, m.sort_values(["date", "match_id"]))
    national = bool((m.level == "International").any())
    if national:
        where = m.match_id.map(host_of(career)).fillna("")
    else:
        where = m.home.where(~m.neutral.astype(bool), "")
        lands = m.country[m.country.astype(str) != ""]
        out["map"] = str(lands.mode().iloc[0]) if len(lands) else ""
    for place, g in m.groupby(where.to_numpy(), sort=False):
        o = ["W" if r.winner == team else "L" if isinstance(r.winner, str) and r.winner else "D" if r.result_type == "draw" else "T" if r.result_type == "tie" else "NR"
             for r in g.itertuples()]
        won, lost = o.count("W"), o.count("L")
        row = dict(place=str(place), town="", lat=None, lon=None, played=len(g), won=won, lost=lost, drawn=o.count("D"), tied=o.count("T"), no_result=o.count("NR"),
                   pct=None if (pc := win_pct(won, lost, o.count("D"))) != pc else pc, own=str(place) == team,
                   games=[dict(id=str(r.match_id), date=r.date, opp=r.away if r.home == team else r.home, outcome=x, result=str(r.result), section=r.section)
                          for r, x in zip(g.itertuples(), o)][::-1])
        if not place:
            out["nowhere"] = row
            continue
        if national:
            first = str(place).split(" & ")[0]
            if first in COUNTRIES:
                row["lat"], row["lon"] = COUNTRIES[first]
        else:
            t = town_of(str(place))
            if t:
                row["town"], row["lat"], row["lon"] = t
        out["places"].append(row)
    out["places"].sort(key=lambda r: (-r["played"], r["place"]))
    return out
