"""How players do in four situations (your requests of 1 December, plan section 24), each against the rest of their
cricket in the same matches, all counted exactly from the scorecards:

* Bouncing back: the innings straight after one out for under 10 (a not-out never counts as a failure), and the match
  straight after one where they bowled and took no wicket, against all their innings or matches.
* Series starters: their first match in each series (a bilateral series, or a tournament or league season), against
  the later matches of those series (series where they played only once aren't counted: there's nothing to compare).
* Settling in: their first season in a competition against the seasons after. A season is only a first season when the
  career saw the competition before it (a player in its first season in the career may have played it before the
  career began, so that season is left out).
* Early and late in the season: their team's league games in each season split in two halves by date (the first half
  has the odd game, as on the Teams page), knockouts left out.

Batting: innings, runs, times out, balls, average, strike rate. Bowling: matches, wickets, runs, balls, average,
economy. No fielding."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import players as PL
from . import teamplay as TP
from .playerfilter import series_key

FAIL_UNDER = 10          # out for fewer than this is a failure (your answer of 1 December)
SITUATIONS = ("bounce", "starters", "settling", "halves")


def bat(g: pd.DataFrame) -> dict:
    """Batting figures of these innings."""
    runs, outs, balls = int(g.runs.sum()), int(g.out.sum()), int(g.balls.sum())
    return dict(innings=len(g), runs=runs, outs=outs, balls=balls, average=runs / outs if outs else np.nan,
                strike_rate=runs / balls * 100 if balls else np.nan)


def bowl(g: pd.DataFrame) -> dict:
    """Bowling figures of these matches (one row a match: wickets, runs, balls)."""
    wk, runs, balls = int(g.wickets.sum()), int(g.runs.sum()), int(g.balls.sum())
    return dict(matches=len(g), wickets=wk, runs=runs, balls=balls, average=runs / wk if wk else np.nan,
                economy=runs / balls * 6 if balls else np.nan)


def _bat_innings(career, ids) -> pd.DataFrame:
    return PL.innings(career, ids)


def _bowl_matches(career, ids) -> pd.DataFrame:
    """One row per bowler per match they bowled in, in the order played."""
    s = PL.spells(career, ids)
    if s.empty:
        return pd.DataFrame(columns=["player", "team", "match_id", "date", "season", "wickets", "runs", "balls"])
    g = s.groupby(["player", "team", "match_id"], sort=False).agg(date=("date", "first"), season=("season", "first"),
                                                                  wickets=("wickets", "sum"), runs=("runs", "sum"),
                                                                  balls=("balls", "sum")).reset_index()
    return g.sort_values(["date", "match_id"], kind="stable").reset_index(drop=True)


# --------------------------------------------------------------------------- the four situations, as yes/no per row
def _after_failure_bat(inn: pd.DataFrame) -> pd.Series:
    """Each innings: is it the player's next innings after one out for under 10 (in these matches, in order)?"""
    fail = inn.out.astype(bool) & (inn.runs < FAIL_UNDER)
    prev = fail.groupby(inn.player).shift(1)
    return prev.fillna(False).astype(bool)


def _after_failure_bowl(bm: pd.DataFrame) -> pd.Series:
    fail = bm.wickets == 0
    return fail.groupby(bm.player).shift(1).fillna(False).astype(bool)


def _series_of(career) -> pd.Series:
    m = career.matches
    return pd.Series([series_key(r) for r in m.itertuples()], index=m.match_id)


def _starter(rows: pd.DataFrame, key: pd.Series) -> tuple[pd.Series, pd.Series]:
    """(first, counted): whether each row is in the player's first match of its series, and whether its series counts
    (the player played at least two matches of it)."""
    k = rows.match_id.map(key)
    first_match = rows.assign(_k=k).groupby(["player", "_k"]).match_id.transform("first")
    n = rows.assign(_k=k).groupby(["player", "_k"]).match_id.transform("nunique")
    return (rows.match_id == first_match), n >= 2


def _first_season(career, rows: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """(first, counted): whether each row is in the player's first season in that competition, and whether the player
    counts there: that first season isn't the career's first season of the competition (they may have played it
    before the career began), and a later season follows."""
    m = career.matches.assign(season=career.matches.season.astype(str))
    starts = m.groupby(["section", "season"]).date.min().sort_values(kind="stable")
    rank = {k: i for i, k in enumerate(starts.index)}             # the competition's seasons in the order played
    opening: dict = {}                                            # each competition's first season in the career
    for (sec_, _), i in rank.items():
        opening[sec_] = min(opening.get(sec_, i), i)
    mi = m.set_index("match_id")
    sec = rows.match_id.map(mi.section)
    pos = pd.Series([rank[(a, b)] for a, b in zip(sec, rows.match_id.map(mi.season))], index=rows.index)
    d = rows.assign(_s=sec, _p=pos)
    lo = d.groupby(["player", "_s"])._p.transform("min")
    hi = d.groupby(["player", "_s"])._p.transform("max")
    counted = (lo != sec.map(opening)) & (hi > lo)
    return d._p == lo, counted


def _halves(career) -> dict:
    """For each (match, team) league game: "early" or "late" in that team's season (the first half has the odd game).
    (One sort and one pass: each team's season in date order, the same as sorting each season on its own.)"""
    g = TP.games(career, career.matches.match_id)
    g = g[~g.knockout].sort_values(["date", "match_id"], kind="stable")
    seasons: dict = {}
    for sec, sea, team, mid in zip(g.section, g.season, g.team, g.match_id):
        if not (pd.isna(sec) or pd.isna(sea) or pd.isna(team)):     # (as a grouping leaves blanks out)
            seasons.setdefault((sec, sea, team), []).append(mid)
    out = {}
    for (_, _, team), mids in seasons.items():
        h = len(mids) // 2
        for i, mid in enumerate(mids):
            out[(mid, team)] = "early" if i < len(mids) - h else "late"
    return out


def tag(career, ids):
    """(innings, bowling matches) in these matches, each row tagged with every situation. Worked out once for the same matches (every player's page asks for
    their competition's)."""
    from .keep import ids_key, on_career
    return on_career(career, ("situations", ids_key(ids)), lambda: _tag(career, ids))


def _tag(career, ids):
    inn = _bat_innings(career, ids).copy()
    bm = _bowl_matches(career, ids).copy()
    # (worked out once for the whole career, kept until its matches change)
    key = PL._whole(career, "series_keys", lambda: _series_of(career))
    halves = PL._whole(career, "season_halves", lambda: _halves(career))
    for d, after in ((inn, _after_failure_bat), (bm, _after_failure_bowl)):
        if d.empty:
            for c in ("after_fail", "first_match", "series_counts", "first_season", "season_counts", "half"):
                d[c] = pd.Series(dtype=object)
            continue
        d["after_fail"] = after(d)
        d["first_match"], d["series_counts"] = _starter(d, key)
        d["first_season"], d["season_counts"] = _first_season(career, d)
        d["half"] = [halves.get((mid, t)) for mid, t in zip(d.match_id, d.team)]
    return inn, bm


def player(career, ids, name: str) -> dict:
    """One player's four situations: each a pair of figures {"this": .., "rest": ..} for batting and bowling, or None
    where there's nothing to compare."""
    inn, bm = tag(career, ids)
    inn, bm = inn[inn.player == name], bm[bm.player == name]
    out: dict = {}

    def pair(d, this, rest, fn):
        a, b = d[this], d[rest]
        return dict(this=fn(a), rest=fn(b)) if len(a) and len(b) else None
    for side, d, fn in (("bat", inn, bat), ("bowl", bm, bowl)):
        if d.empty:
            out[side] = None
            continue
        out[side] = dict(
            bounce=pair(d, d.after_fail, pd.Series(True, index=d.index), fn),
            starters=pair(d, d.series_counts & d.first_match, d.series_counts & ~d.first_match, fn),
            settling=pair(d, d.season_counts & d.first_season, d.season_counts & ~d.first_season, fn),
            halves=pair(d, d.half == "early", d.half == "late", fn))
    return out


def table(career, ids, situation: str, side: str = "bat", minimum: int = 3) -> pd.DataFrame:
    """Every player for one situation: how many times it happened, their figures in it and the rest, and the
    difference (average in it minus the rest's; for bowling the rest's minus it, so higher is better either way);
    players with `minimum` innings (bowling: matches) in it and in the rest."""
    inn, bm = tag(career, ids)
    d = inn if side == "bat" else bm
    fn = bat if side == "bat" else bowl
    count = "innings" if side == "bat" else "matches"
    rows = []
    if d.empty:
        return pd.DataFrame(columns=["player", "team", "times", "this", "rest", "difference"])
    for p, g in d.groupby("player"):
        if situation == "bounce":
            this, rest = g[g.after_fail], g
        elif situation == "starters":
            this, rest = g[g.series_counts & g.first_match], g[g.series_counts & ~g.first_match]
        elif situation == "settling":
            this, rest = g[g.season_counts & g.first_season], g[g.season_counts & ~g.first_season]
        else:
            this, rest = g[g.half == "early"], g[g.half == "late"]
        a, b = fn(this), fn(rest)
        if a[count] < minimum or b[count] < minimum:
            continue
        diff = (a["average"] - b["average"]) if side == "bat" else (b["average"] - a["average"])
        rows.append(dict(player=p, team=g.team.iloc[-1], times=a[count], this=a, rest=b, difference=diff))
    out = pd.DataFrame(rows, columns=["player", "team", "times", "this", "rest", "difference"])
    return out.sort_values(["difference", "times", "player"], ascending=[False, False, True], na_position="last",
                           kind="stable").reset_index(drop=True)
