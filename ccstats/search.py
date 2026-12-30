"""Everything you can search for: players, teams, sections and matches, in the order the list shows them. Shared by
the old site's search box (ui/search.py) and the new site's (Ctrl K)."""

from __future__ import annotations
from .stats import on_day


def items(career) -> list[dict]:
    """[{kind, value, label, sub}]: every player (by name), every team (those that have played, then the rest of the
    game's teams, which haven't yet), every section, then every match, newest first ('12 Mar 2026 · Australia v
    India · Final')."""
    from . import catalogue as CAT
    from .competitions import ordered   # competitions in the agreed order (Tests, ODIs, T20Is, franchise, domestic)
    out = [dict(kind="player", value=p, label=p, sub="player")
           for p in sorted(set(career.batting.player) | set(career.bowling.player))]
    m = career.matches
    played = set(m.home) | set(m.away)
    out += [dict(kind="team", value=t, label=t, sub="team") for t in sorted(played)]
    out += [dict(kind="team", value=t, label=t, sub="team · no matches yet")
            for t in CAT.every_team() if not (CAT.aliases(t) & played)]
    out += [dict(kind="section", value=s, label=s, sub="competition") for s in ordered(m, m.section.unique())]
    for r in m.sort_values(["date", "match_id"], ascending=False).itertuples():
        stage = f" · {r.stage}" if r.stage else ""
        out.append(dict(kind="match", value=r.match_id, label=f"{on_day(r.date)} · {r.home} v {r.away}{stage}",
                        sub=r.section))
    return out
