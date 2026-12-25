"""A career told by what each match was worth (the owner's picks of 23 December: 30E the career in three acts, 30F impact and rank in one,
30G the five greatest matches). What a match was worth is the site's one points rule (points.py). "The usual" is the usual match of
somebody in a side for the same job there (a batter's by the batters', a bowler's by the bowlers', an all-rounder's by the all-rounders'),
so any competitions can be put together: each match against its own usual first, then added up."""

from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

from . import points as PT
from . import whatfor as WF
from .bygroup import at_matches, of_matches, rows_of

TOPS = (3, 10, 25)        # the best company a career was ever in: its years at the top are from the first to the last season in it
ACTS_FROM = 3             # seasons before a career is cut into acts


def worth(career, secs: list[str]) -> pd.DataFrame:
    """Every player's every match in these competitions: match_id, player, team, section, points, runs, wickets, `usual` (the usual
    points of a match by somebody in a side for the same job there) and `of` (the points as a share of that)."""
    from .keep import on_career

    def one(sec: str) -> pd.DataFrame:
        m = career.matches
        d = PT.by_match(career, m[m.section == sec].match_id).assign(section=sec)
        jobs = WF.jobs(career, sec)
        job = d.player.map(jobs).fillna("bat")
        usual = d.points.groupby(job).mean()
        d["usual"] = job.map(usual).to_numpy()
        d["of"] = d.points / d.usual.where(d.usual > 0)
        return d
    parts = [on_career(career, ("story_worth", s), lambda s=s: one(s)) for s in secs]
    return pd.concat(parts, ignore_index=True) if len(parts) > 1 else parts[0]


def by_job(job: str) -> str:
    """What the places are by: a batter among the run-scorers, a bowler among the wicket-takers, an all-rounder by both together."""
    return {"bat": "runs", "bowl": "wickets"}.get(job, "points")


def seasons(career, secs: list[str], player: str, ids, label: pd.Series, job: str) -> list[dict]:
    """Season by season (`label`: match -> its season's name on the page), the oldest first: season, matches, won, value (the average
    points of a match; several competitions: % of the usual), usual, place and of (among everyone here that season, by_job)."""
    from .keep import ids_key, on_career
    several, key = len(secs) > 1, by_job(job)

    def everybody():       # (once for these competitions and matches: every player's page here is set beside it)
        d = worth(career, secs)
        d = d[d.match_id.isin(set(ids))]
        d = d.assign(season=d.match_id.map(label))
        tot = d.groupby(["season", "player"])[["runs", "wickets", "points"]].sum().round(5)      # (two level with each other share the place, in whatever order their matches were added up)
        whose = tot.index.tolist()
        return d, {k: dict(zip(whose, tot[k].tolist())) for k in tot}, {
            k: {s: np.sort(g.to_numpy()) for s, g in tot[k].groupby(level=0)} for k in tot}
    d, each, tot = on_career(career, ("story_seasons", tuple(secs), ids_key(ids), hashlib.sha1("|".join(map(str, label.tolist())).encode()).hexdigest()), everybody)
    winner = of_matches(career, "winner")
    out = []
    for s, g in rows_of(career, d, "player", player).groupby("season"):
        here, own = tot[key][s], each[key][(s, player)]
        out.append(dict(season=str(s), matches=len(g), won=sum(winner[i] == t for i, t in zip(g.match_id.tolist(), g.team.tolist())),
                        value=float(g.of.mean() * 100 if several else g.points.mean()), usual=100.0 if several else float(g.usual.mean()),
                        place=len(here) - int(np.searchsorted(here, own, side="right")) + 1 if own > 0 else None, of=len(here) - int(np.searchsorted(here, 0, side="right"))))
    return out


def acts(rows: list[dict]) -> dict | None:
    """The career cut where it changes: {top: 3, 10 or 25, acts: [{act, seasons (their indexes), at_top (how many in that company)}]}: before
    the first season among the top three (or ten, or twenty-five) here, from it to the last of them, and since. None while there are too few
    seasons, or they were never in the top 25."""
    placed = [r["place"] for r in rows if r["place"]]
    if len(rows) < ACTS_FROM or not placed or min(placed) > TOPS[-1]:
        return None
    top = next(t for t in TOPS if min(placed) <= t)
    at = [i for i, r in enumerate(rows) if r["place"] and r["place"] <= top]
    cut = [("arrival", list(range(at[0]))), ("top", list(range(at[0], at[-1] + 1))), ("since", list(range(at[-1] + 1, len(rows))))]
    return dict(top=top, acts=[dict(act=a, seasons=s, at_top=sum(i in at for i in s)) for a, s in cut if s])


def greatest(career, secs: list[str], player: str, ids, n: int = 5) -> pd.DataFrame:
    """The player's `n` best matches here, by the points (several competitions: against the usual match of each), the best first."""
    d = rows_of(career, worth(career, secs), "player", player, ids)
    d = d[d.points > 0]
    m = career.matches.iloc[at_matches(career, d.match_id)]
    d = d.assign(**{c: m[c].to_numpy() for c in ("date", "home", "away", "winner", "result", "result_type")})
    return d.sort_values(["of" if len(secs) > 1 else "points", "date", "match_id"], ascending=[False, True, True], kind="stable").head(n)
