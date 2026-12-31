"""New faces since you last met (round 9, N11; the owner's pick of 23 December): who has come into a side since your last
meeting, who has gone, and how good the new ones are, so an old plan against them isn't trusted too far.

The old side is everyone they used in the last series between you (in a league, the last meeting); the side now is
everyone in their latest games since, five at most. A new face is in the side now and wasn't in the old one; one who has
gone was, and isn't in the side now."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .stats import KIND, named_eleven

NOW_GAMES = 5        # their latest games since you last met that say who's in the side now
FEW = 5              # innings (or spells) under which a new face's figures are "early days"


def _played(career, ids, team: str) -> pd.DataFrame:
    """Every player of `team` in each of these matches (the eleven on the card)."""
    b = career.batting
    return b[b.match_id.isin(set(ids)) & (b.team == team)][["match_id", "player", "position"]].drop_duplicates(["match_id", "player"])


def since(career, ids, me: str, opp: str) -> dict | None:
    """{last, games_since, now_games, new: [...], gone: [...], stayed}: None when you haven't met here. `new` and
    `gone` are players with their figures here (`_figures`); `now_games` 0 when they haven't played since."""
    from .records import by_played
    m = career.matches[career.matches.match_id.isin(set(ids))]
    theirs = by_played(career, m[(m.home == opp) | (m.away == opp)].sort_values(["date", "match_id"]))
    met = theirs[(theirs.home == me) | (theirs.away == me)]
    if met.empty:
        return None
    last = met.iloc[-1]
    before = met[met.series_id == last.series_id] if last.series_id else met.tail(1)
    at = list(theirs.match_id).index(last.match_id)
    later = theirs.iloc[at + 1:]
    now = later.tail(NOW_GAMES)
    out = dict(last=last.date, last_id=str(last.match_id), games_since=len(later), now_games=len(now), new=[], gone=[], stayed=0)
    if now.empty:
        return out
    old_side, side = _played(career, before.match_id, opp), _played(career, now.match_id, opp)
    old_, new_ = set(old_side.player), set(side.player)
    out["stayed"] = len(old_ & new_)
    used = side.groupby("player").match_id.nunique()
    pos = named_eleven(career, side.assign(team=opp)).groupby("player").position.median().reindex(used.index)
    was = old_side.groupby("player").match_id.nunique()
    was_pos = named_eleven(career, old_side.assign(team=opp)).groupby("player").position.median().reindex(was.index)
    here = set(m.match_id)
    figures = _figures(career, here, opp, (new_ - old_) | (old_ - new_))
    for p in sorted(new_ - old_, key=lambda p: (-used[p], pos[p], p)):
        out["new"].append(dict(player=p, games=int(used[p]), of=len(now), position=float(pos[p]), **figures[p]))
    for p in sorted(old_ - new_, key=lambda p: (-was[p], was_pos[p], p)):
        out["gone"].append(dict(player=p, games=int(was[p]), of=len(before), position=float(was_pos[p]), **figures[p]))
    return out


def _figures(career, here: set, team: str, players: set) -> dict:
    """{player: {innings, runs, average, strike_rate, spells, wickets, bowl_average, economy, bats, bowls, usual_...,
    verdict, first}}: what each has done here for this side, against the usual at the places they've batted and the
    usual bowler, and one word on how good that is ("" while it's early days)."""
    b, w = career.batting, career.bowling
    b = b[b.match_id.isin(here) & b.did_bat]
    w = w[w.match_id.isin(here) & (w.balls > 0)]
    kind = KIND.get(career.matches[career.matches.match_id.isin(here)].format.mode().iloc[0], "one") if here else "one"
    place = b.groupby("position").agg(r=("runs", "sum"), o=("out", "sum"), n=("balls", "sum"))
    usual = (place.r / place.o.replace(0, np.nan)).to_dict()
    pace = (place.r / place.n.replace(0, np.nan) * 100).to_dict()
    wk, bl, rn = w.wickets.sum(), w.balls.sum(), w.runs.sum()
    all_bowl = dict(average=rn / wk if wk else np.nan, economy=rn / bl * 6 if bl else np.nan)
    first = career.batting[career.batting.match_id.isin(here) & career.batting.player.isin(players) & (career.batting.team == team)]
    first = first.assign(d=first.match_id.map(career.matches.set_index("match_id").date)).groupby("player").d.min()
    out = {}
    for p in players:
        g, q = b[(b.player == p) & (b.team == team)], w[(w.player == p) & (w.team == team)]
        outs, balls = int(g.out.sum()), int(g.balls.sum())
        wkts, bb, br = int(q.wickets.sum()), int(q.balls.sum()), int(q.runs.sum())
        f = dict(innings=len(g), runs=int(g.runs.sum()), outs=outs, balls=balls, average=g.runs.sum() / outs if outs else np.nan,
                 strike_rate=g.runs.sum() / balls * 100 if balls else np.nan, spells=len(q), wickets=wkts, bowl_runs=br,
                 bowl_balls=bb, bowl_average=br / wkts if wkts else np.nan, economy=br / bb * 6 if bb else np.nan,
                 first=first.get(p))
        exp = [usual.get(x) for x in g.position if usual.get(x) == usual.get(x) and usual.get(x)]
        f["usual_average"] = float(np.mean(exp)) if exp else np.nan
        quick = [pace.get(x) for x in g.position if pace.get(x) == pace.get(x) and pace.get(x)]
        f["usual_strike_rate"] = float(np.mean(quick)) if quick else np.nan
        f["usual_bowl_average"], f["usual_economy"] = all_bowl["average"], all_bowl["economy"]
        # what they're in the side for: a bowler bowls in most of their games, a batter usually bats in the top seven
        f["bowls"] = len(q) >= max(1, 0.5 * career.batting[career.batting.match_id.isin(here) & (career.batting.player == p)
                                                            & (career.batting.team == team)].match_id.nunique())
        f["bats"] = bool(len(g) and g.position.median() <= 7) or not f["bowls"]
        f["verdict"] = _verdict(f, kind)
        out[p] = f
    return out


def _verdict(f: dict, kind: str) -> str:
    """"dangerous", "useful", "about the usual" or "below the usual" by their better job here; "early days" under FEW
    innings or spells."""
    marks = []
    if f["bats"] and f["innings"] >= FEW and np.isfinite(f["average"]) and np.isfinite(f["usual_average"]):
        a = f["average"] / f["usual_average"]
        marks.append(a if kind == "multi" else (a + f["strike_rate"] / f["usual_strike_rate"]) / 2)
    if f["bowls"] and f["spells"] >= FEW and np.isfinite(f["bowl_average"]) and f["bowl_average"] > 0:
        a = f["usual_bowl_average"] / f["bowl_average"]
        marks.append(a if kind == "multi" else (a + f["usual_economy"] / f["economy"]) / 2 if f["economy"] else a)
    if not marks:
        return "early days"
    x = max(marks)
    return "dangerous" if x >= 1.2 else "useful" if x >= 1.05 else "about the usual" if x >= 0.9 else "below the usual"
