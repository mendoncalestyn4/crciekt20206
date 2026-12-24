"""Team leaders (stage 3; agreed 13 November, your answer 13): each team's two biggest contributors to its runs and to
its wickets in one competition, or in several counted together (23 December), and one season or all time, just to see, not to
compare.

- Runs: the top 2 by share of the team's runs off the bat (extras are nobody's, so the batters' shares add up to 100%),
  the same counting as "Who carries the team" (ccstats.aim.team_shares). Wickets, apart: the top 2 by share of the
  wickets the team's bowlers took. No threshold: the top two, whoever they are.
- Equal shares go to more matches, then A to Z. A player who played for two teams counts for each separately.
- No longer playing: crossed out when they played no game for that team in this competition in its last two seasons
  (the latest, which may still be going, and the one before), so a season that has only just started never crosses
  anyone out on its own, and a player who comes back is shown normally again."""

from __future__ import annotations

import pandas as pd

from .aim import team_shares
from .bygroup import rows_of


def gone(career, section, team: str) -> set[str]:
    """The team's players in this competition who played none of its last two seasons for it (in several: in none of the last two
    April-to-March years)."""
    secs = [section] if isinstance(section, str) else list(section)
    m = pd.concat([rows_of(career, career.matches, side, team) for side in ("home", "away")])
    m = m[m.section.isin(secs)]
    if len(secs) > 1:
        from .seasonal import april_seasons
        season = m.match_id.map(april_seasons(m))
    else:
        season = m.season
    seasons = sorted(season.unique())
    if len(seasons) < 2:
        return set()
    here, recent = set(m.match_id), set(m[season.isin(seasons[-2:])].match_id)
    b = rows_of(career, career.batting, "team", team)
    played = list(zip(b.match_id.tolist(), b.player.tolist()))
    return {p for i, p in played if i in here} - {p for i, p in played if i in recent}


def leaders(career, section, seasons, team: str, n: int = 2, ids=None) -> dict:
    """runs and wickets: the top `n` rows each (player, share, value, matches, gone); team_runs, team_wickets. `seasons`:
    the seasons counted (None: every one); `ids`: exactly these matches instead."""
    if ids is None:
        m = career.matches[career.matches.section == section]
        if seasons is not None:
            m = m[m.season.isin(seasons)]
        ids = m.match_id
    sh = team_shares(career, ids, team)
    out = gone(career, section, team)
    def top(share, value):
        if sh.empty:
            return []
        x = sh[sh[value] > 0].sort_values([share, "matches", "player"], ascending=[False, False, True]).head(n)
        return [dict(player=r.player, share=float(getattr(r, share)), value=int(getattr(r, value)), matches=int(r.matches),
                     gone=r.player in out) for r in x.itertuples()]
    return dict(runs=top("run_share", "runs"), wickets=top("wicket_share", "wickets"),
                team_runs=int(sh.attrs.get("team_runs", 0)), team_wickets=int(sh.attrs.get("team_wickets", 0)),
                matches=int(sh.attrs.get("team_matches", 0)))
