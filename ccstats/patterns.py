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
from .bygroup import rows_of
from .playerfilter import series_key

FAIL_UNDER = 10          # out for fewer than this is a failure (your answer of 1 December)
SITUATIONS = ("bounce", "starters", "settling", "halves")


def _bat(innings: int, runs: int, outs: int, balls: int) -> dict:
    return dict(innings=innings, runs=runs, outs=outs, balls=balls, average=runs / outs if outs else np.nan,
                strike_rate=runs / balls * 100 if balls else np.nan)


def _bowl(matches: int, wk: int, runs: int, balls: int) -> dict:
    return dict(matches=matches, wickets=wk, runs=runs, balls=balls, average=runs / wk if wk else np.nan,
                economy=runs / balls * 6 if balls else np.nan)


def bat(g: pd.DataFrame) -> dict:
    """Batting figures of these innings."""
    return _bat(len(g), int(g.runs.sum()), int(g.out.sum()), int(g.balls.sum()))


def bowl(g: pd.DataFrame) -> dict:
    """Bowling figures of these matches (one row a match: wickets, runs, balls)."""
    return _bowl(len(g), int(g.wickets.sum()), int(g.runs.sum()), int(g.balls.sum()))


def _bat_innings(career, ids, who: str | None = None) -> pd.DataFrame:
    return PL.innings(career, ids, who)


def _bowl_matches(career, ids, who: str | None = None) -> pd.DataFrame:
    """One row per bowler per match they bowled in, in the order played."""
    s = PL.spells(career, ids, who)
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
    p, _ = pd.factorize(rows.player)
    k, series = pd.factorize(rows.match_id.map(key))
    mid, ids = pd.factorize(rows.match_id)
    _, first, at = np.unique(p * max(len(series), 1) + k, return_index=True, return_inverse=True)       # (a player's series: its first row, in the order played)
    n = np.bincount(np.unique(at * max(len(ids), 1) + mid) // max(len(ids), 1), minlength=len(first))
    known = k >= 0
    return pd.Series((mid == mid[first][at]) & known, index=rows.index), pd.Series((n[at] >= 2) & known, index=rows.index)


def _season_places(career) -> tuple[dict, dict]:
    """({match: its competition's how manieth season it's in, counted in the order they began}, {match: (its competition, the first of those seasons)})."""
    from .keep import on_career

    def make():
        m = career.matches.assign(season=career.matches.season.astype(str))
        starts = m.groupby(["section", "season"]).date.min().sort_values(kind="stable")
        rank = {k: i for i, k in enumerate(starts.index)}             # the competition's seasons in the order played
        opening: dict = {}                                            # each competition's first season in the career
        for (sec_, _), i in rank.items():
            opening[sec_] = min(opening.get(sec_, i), i)
        ids, secs, years = m.match_id.tolist(), m.section.tolist(), m.season.tolist()
        return {i: rank[(a, b)] for i, a, b in zip(ids, secs, years)}, {i: (a, opening[a]) for i, a in zip(ids, secs)}
    return on_career(career, ("season_places",), make)


def _first_there(career) -> dict:
    """{(player, competition): the first of its seasons they were in a side}, batting or not."""
    from .keep import on_career

    def make():
        place, comp = _season_places(career)
        x = pd.concat([career.batting[["player", "match_id"]], career.bowling[["player", "match_id"]]])
        d = pd.DataFrame(dict(player=x.player.to_numpy(), sec=x.match_id.map({i: c[0] for i, c in comp.items()}).to_numpy(), at=x.match_id.map(place).to_numpy()))
        return d.groupby(["player", "sec"])["at"].min().to_dict()
    return on_career(career, ("first_there",), make)


def _first_season(career, rows: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """(first, counted): whether each row is in the player's first season in that competition, and whether the player
    counts there: that first season isn't the career's first season of the competition (they may have played it
    before the career began), and a later season follows. The first season is the first one they were in the side, though they never got to bat or bowl in it (25 December: somebody who
    sat out the career's first season without an innings was given a "first season" a year later)."""
    place, comp = _season_places(career)
    ids = rows.match_id.tolist()
    pos = np.array([place[i] for i in ids], dtype="int64")
    start = np.array([comp[i][1] for i in ids], dtype="int64")
    s, secs = pd.factorize(np.array([comp[i][0] for i in ids], dtype=object))
    p, _ = pd.factorize(rows.player)
    who, at = np.unique(p * max(len(secs), 1) + s, return_inverse=True)
    there, of = _first_there(career), np.empty(len(who), dtype="int64")
    of[at] = np.arange(len(rows))                             # (one row of each player and competition)
    names = rows.player.to_numpy(dtype=object)
    lo, hi = np.array([there[names[k], comp[ids[k]][0]] for k in of], dtype="int64"), np.full(len(who), -1, dtype="int64")
    np.maximum.at(hi, at, pos)
    return pd.Series(lo[at] == pos, index=rows.index), pd.Series((lo[at] != start) & (hi[at] > lo[at]), index=rows.index)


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


def _tag(career, ids, who: str | None = None):
    """(what each row is goes by the player's own innings and matches only, so one player's can be tagged alone)"""
    inn = _bat_innings(career, ids, who).copy()
    bm = _bowl_matches(career, ids, who).copy()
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


def player(career, ids, name: str, alone: bool = False) -> dict:
    """One player's four situations: each a pair of figures {"this": .., "rest": ..} for batting and bowling, or None
    where there's nothing to compare. `alone`: only their own rows are gone through (a page about many competitions: nobody else's page will ask for all of
    them together); the same either way."""
    if alone:
        inn, bm = _tag(career, ids, name)
    else:
        inn, bm = tag(career, ids)
        inn, bm = rows_of(career, inn, "player", name), rows_of(career, bm, "player", name)
    out: dict = {}

    for side, d, fn, cols in (("bat", inn, bat, ("runs", "out", "balls")), ("bowl", bm, bowl, ("wickets", "runs", "balls"))):
        if d.empty:
            out[side] = None
            continue
        yes = lambda c, d=d: d[c].to_numpy(dtype=bool)   # noqa: E731
        d_, half = d[list(cols)].reset_index(drop=True), d.half.to_numpy(dtype=object)

        def pair(this, rest, d_=d_, fn=fn):
            return dict(this=fn(d_[this]), rest=fn(d_[rest])) if this.any() and rest.any() else None
        series, first, seasons, new = yes("series_counts"), yes("first_match"), yes("season_counts"), yes("first_season")
        out[side] = dict(bounce=pair(yes("after_fail"), np.ones(len(d), dtype=bool)), starters=pair(series & first, series & ~first),
                         settling=pair(seasons & new, seasons & ~new), halves=pair(half == "early", half == "late"))
    return out


def table(career, ids, situation: str, side: str = "bat", minimum: int = 3) -> pd.DataFrame:
    """Every player for one situation: how many times it happened (and how many others there were), their figures in it and the rest, and the
    difference (average in it minus the rest's; for bowling the rest's minus it, so higher is better either way);
    players with `minimum` innings (bowling: matches) in it and in the rest."""
    inn, bm = tag(career, ids)
    d = inn if side == "bat" else bm
    if d.empty:
        return pd.DataFrame(columns=["player", "team", "times", "others", "this", "rest", "difference"])
    # (every player's sums in one go: player by player it was a second and a half of each of these tabs, in every format)
    who, names = pd.factorize(d.player, sort=True)
    yes = lambda c: d[c].to_numpy(dtype=bool)   # noqa: E731
    if situation == "bounce":
        this, rest = yes("after_fail"), np.ones(len(d), dtype=bool)
    elif situation == "starters":
        this, rest = yes("series_counts") & yes("first_match"), yes("series_counts") & ~yes("first_match")
    elif situation == "settling":
        this, rest = yes("season_counts") & yes("first_season"), yes("season_counts") & ~yes("first_season")
    else:
        half = d.half.to_numpy(dtype=object)
        this, rest = half == "early", half == "late"
    fn, cols = (_bat, ("runs", "out", "balls")) if side == "bat" else (_bowl, ("wickets", "runs", "balls"))
    v = [d[c].to_numpy(dtype="float64") for c in cols]
    sums = lambda on: zip(*(np.bincount(who[on], None if x is None else x[on], len(names)).astype("int64").tolist() for x in (None, *v)))   # noqa: E731
    team = dict(zip(who.tolist(), d.team.tolist()))       # (the side they were last in)
    rows = []
    for k, (a, b) in enumerate(zip(sums(this), sums(rest))):
        if a[0] < minimum or b[0] < minimum:
            continue
        x, y = fn(*a), fn(*b)
        rows.append(dict(player=names[k], team=team[k], times=a[0], others=b[0], this=x, rest=y,
                         difference=(x["average"] - y["average"]) if side == "bat" else (y["average"] - x["average"])))
    out = pd.DataFrame(rows, columns=["player", "team", "times", "others", "this", "rest", "difference"])
    return out.sort_values(["difference", "times", "player"], ascending=[False, False, True], na_position="last",
                           kind="stable").reset_index(drop=True)
