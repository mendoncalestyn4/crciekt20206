"""Team leaders (stage 3, under Teams): each team's top two by share of its runs and of its wickets, in every format together,
in one, or in any ticked, and any seasons (ccstats/teamleaders.py has the sums)."""

from __future__ import annotations

from ccstats import teamleaders as TL

from . import styleguide as SG
from .cache import kept
from .teampage import called, choices, ids_of, seasons_of, seasons_said, secs_of, ticked_seasons


def page(career, q: dict, mine: list[str]) -> dict:
    ch = choices(career)
    if not ch:
        return SG.clean(dict(choices=[], none=SG.NO_MATCHES))
    every = [c["section"] for c in ch]
    asked = set(secs_of(q.get("section", "")))
    secs = [s for s in every if s in asked] or [next((c["section"] for c in ch if set(mine) & set(c["teams"])), every[0])]
    several = len(secs) > 1
    seasons = seasons_of(career, "|".join(secs))
    ticked = ticked_seasons(q.get("season", ""), seasons)
    season = seasons_said(ticked)
    ids = {i for s in ticked for i in ids_of(career, secs, s)} if ticked else set(ids_of(career, secs))
    here = career.matches[career.matches.match_id.isin(ids)]
    teams = sorted(set(here.home) | set(here.away))
    # all teams: yours first, then A to Z (answer 13)
    teams = [t for t in mine if t in set(teams)] + [t for t in teams if t not in set(mine)]
    raw = q.get("teams")
    if raw == "all":
        picked = []
    else:
        picked = [t for t in str(raw or "").split("|") if t in set(teams)]
        if not picked:   # opens on your team here, or the first team
            picked = [next((t for t in mine if t in set(teams)), teams[0])] if teams else []
    show = picked or teams
    blocks = [dict(team=t, yours=t in set(mine), **kept(career, ("team_leaders", tuple(secs), season, t), lambda t=t: TL.leaders(career, secs, None, t, ids=here.match_id)))
              for t in show]
    for b in blocks:
        b["runs"] = [dict(r, share=f"{r['share']:.1f}%") for r in b["runs"]]
        b["wickets"] = [dict(r, share=f"{r['share']:.1f}%") for r in b["wickets"]]
        if not b["team_wickets"]:
            b["no_wickets"] = f"{b['team']} have no wickets yet here."
    return SG.clean(dict(choices=[dict(section=c["section"], matches=c["matches"]) for c in ch], section="|".join(secs), ticked=secs, where=called(career, secs), seasons=seasons,
                         season=season, picked_seasons=ticked, teams=teams, picked=picked, all=not picked, blocks=blocks,
                         note=("Share of the team's runs off the bat (extras are nobody's, so the batters' shares add up to "
                               f"100%) and of the wickets its bowlers took, in {'these competitions added up' if several else 'this competition'} and the seasons picked; matches played "
                               f"for the team, batted or not. Crossed out: no game for the team here in its last two seasons{' (April to March)' if several else ''}. "
                               "Equal shares go to more matches, then A to Z.")))
