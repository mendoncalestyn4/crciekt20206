"""Knocking on the door, trusted (round 9, B10; the owner's pick of 23 December): who outside the side would do better than
the weakest regular in the same job.

The old list compared a player's plain average with the regulars', so two good games were enough to be on it. Here everyone
is judged on what to expect of them (ccstats/worth.py): their record pulled towards the usual while it's short, and
someone new to this level on what their other cricket says. So a name on the list is one worth picking.

Two kinds of names: on the fringe (they've played for the side here lately, in under 40% of its games, and still play) and
from outside it (players the Scouting page says can be picked, with enough cricket behind them). Each is set against the
weakest regular doing the same job, in runs a match."""

from __future__ import annotations

import pandas as pd

from . import scouting as SC
from . import worth as W

SHARE = 0.40         # games in the side to be a regular
LEAST = 3            # games to be one, when the side has played only a few
STILL = 365          # days since their last match anywhere: still playing
LEVEL = {"multi": 2.0, "one": 0.7, "t20": 0.5}      # runs a match under which two players are as good as each other


def job_of(r) -> str:
    """"both", "bowl" or "bat": what a player (a row of worth.levels) is in a side for."""
    return ("both" if r.place <= 7 else "bowl") if r.bowls else "bat"


def _score(r, job: str) -> float:
    return r.bat_all if job == "bat" else r.bowl_all if job == "bowl" else r.bat_all + r.bowl_all


def said(r, job: str, kind: str) -> str:
    """What to expect of them here, in words: "average 43.1, strike rate 88", "bowling average 31.0, economy 5.12"."""
    bat = f"average {r.avg:.1f}" + ("" if kind == "multi" else f", strike rate {r.rpb * 100:.0f}")
    bowl = f"bowling average {r.bowl_avg:.1f}" + ("" if kind == "multi" else f", economy {r.bowl_rpb * 6:.2f}")
    return bat if job == "bat" else bowl if job == "bowl" else f"{bat}; {bowl}"


def look(career, ids, team: str, section: str, top: int = 12) -> dict:
    """{rows, regulars, kind, games}: `rows` best first: {player, where ("" for the side's own fringe, else the side
    they play for), job, games, of (the side's games), here (innings and spells here in the career), other (matches of
    this kind elsewhere), expect (in words), against (the weakest regular in that job), theirs (in words), runs (a
    match better)}; `regulars`: {job: {player, expect}} the weakest in each."""
    ids = set(ids)
    m = career.matches[career.matches.match_id.isin(ids)]
    mine = set(m[(m.home == team) | (m.away == team)].match_id)
    kind = W._kind(career, section)
    out = dict(rows=[], regulars={}, kind=kind, games=len(mine))
    if not mine:
        return out
    L = W.levels(career, section)
    b = career.batting[career.batting.match_id.isin(mine) & (career.batting.team == team)]
    games = b.groupby("player").match_id.nunique()
    share = games / len(mine)
    regular = [p for p in games.index if share[p] >= SHARE and games[p] >= min(LEAST, len(mine)) and p in L.index]
    weakest: dict = {}
    for p in regular:
        r = L.loc[p]
        j = job_of(r)
        if j not in weakest or _score(r, j) < _score(L.loc[weakest[j]], j):
            weakest[j] = p
    out["regulars"] = {j: dict(player=p, expect=said(L.loc[p], j, kind)) for j, p in weakest.items()}
    when = dict(zip(career.matches.match_id, career.matches.date))
    seen = career.batting.assign(_d=career.batting.match_id.map(when)).groupby("player")._d.max()
    still = career.matches.date.max() - pd.Timedelta(days=STILL)

    def add(p, where):
        r = L.loc[p]
        j = job_of(r)
        if j not in weakest or p in regular:
            return
        me = L.loc[weakest[j]]
        gain = float(_score(r, j) - _score(me, j))
        if gain >= LEVEL[kind]:
            out["rows"].append(dict(player=p, where=where, job=j, games=int(games.get(p, 0)), of=len(mine), inns=int(r.inns), spells=int(r.spells),
                                    other=int(r.other), new=bool(r.new), expect=said(r, j, kind), against=weakest[j], theirs=said(me, j, kind), runs=gain))
    for p in games.index:
        if p not in regular and p in L.index and seen.get(p, still) >= still:
            add(p, "")
    if section in SC.sections(career).index:
        pool = SC.candidates(career, team, section)
        for p, c in (pool.iterrows() if len(pool) else ()):
            if p not in games.index and p in L.index and SC._enough(c, {"both": "both", "bowl": "bowl", "bat": "bat"}[job_of(L.loc[p])]):
                add(p, c["side"] if isinstance(c["side"], str) else "elsewhere")
    out["rows"].sort(key=lambda r: (-r["runs"], r["player"]))
    out["rows"] = out["rows"][:top]
    return out
