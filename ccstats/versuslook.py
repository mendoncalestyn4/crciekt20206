"""Team against team, the picked charts (the owner's picks of 23 December, design/chart-ideas/README.md): the sums under them. Bat or bowl,
format by format (38C); bat against bat and ball against ball (39D, 39E); what every player added, with bat and ball (40D, 40E). The words are
server/versuslook.py's."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import teamplay as TP
from .stats import KIND, UsualBatter, runs_saved

FEW = 5                # games each way before one way is called better
CLEAR = 5.0            # points of win % between the two before it is a difference at all


# --------------------------------------------------------------------------- 38C · bat or bowl? format by format
def both_ways(career, groups: list, team: str) -> list[dict]:
    """For each competition (name, its matches here): the side's games won and decided batting first and batting second, how often every side
    there wins each way, and which way is better: "first", "second", "" (no real difference) or "few" (too few games to say). A draw is a
    game not won; ties and no-results are left out, as everywhere else on the site."""
    out = []
    for section, ids, every in groups:
        g = TP.games(career, ids)
        t = g[g.team == team]
        a, b = TP.record(t[t.batted_first]), TP.record(t[~t.batted_first])
        if not a["decided"] and not b["decided"]:
            continue
        e = TP.games(career, every)
        pa, pb = a["win_pct"], b["win_pct"]
        call = "few"
        if a["decided"] >= FEW and b["decided"] >= FEW:
            p = (a["won"] + b["won"]) / (a["decided"] + b["decided"])
            wobble = 100 * np.sqrt(max(p * (1 - p), 1e-9) * (1 / a["decided"] + 1 / b["decided"]))      # (how far the two are apart by luck alone, usually)
            call = "" if abs(pa - pb) < max(CLEAR, wobble) else "first" if pa > pb else "second"
        way = lambda r, f: dict(won=r["won"], decided=r["decided"], lost=r["lost"], drawn=r["drawn"], pct=r["win_pct"], every=TP.record(e[e.batted_first == f])["win_pct"])   # noqa: E731
        out.append(dict(section=section, first=way(a, True), second=way(b, False), call=call, multi=TP.is_multi(t)))
    return out


# --------------------------------------------------------------------------- 39 · bat against bat, ball against ball
def batters(tables: list) -> pd.DataFrame:
    """A side's batters over several competitions: runs, innings, outs, balls, big scores (a hundred; a fifty in a T20), the average and
    strike rate, and both against the usual batter of each competition, added up (%, by the times out and the balls there).
    `tables`: (the competition's batting table for the side, its Baseline)."""
    rows = []
    for d, bs in tables:
        if d.empty:
            continue
        rows.append(pd.DataFrame(dict(player=d.player.to_numpy(), runs=d.runs.to_numpy(), innings=d.innings.to_numpy(), outs=d.outs.to_numpy(), balls=d.balls.to_numpy(),
                                      big=(d.hundreds + (d.fifties if bs.kind == "t20" else 0)).to_numpy(), usual_in=(d.innings * bs.average).to_numpy(), due_avg=(d.outs * bs.average).to_numpy(), due_rate=(d.balls * bs.strike_rate / 100).to_numpy())))
    if not rows:
        return pd.DataFrame(columns=["player", "runs", "innings", "outs", "balls", "big", "average", "rate", "avg_fair", "rate_fair", "least", "least_fair"])
    g = pd.concat(rows).groupby("player").sum().reset_index()
    nil = lambda x: x.where(x > 0)   # noqa: E731
    g["average"], g["rate"] = g.runs / nil(g.outs), g.runs / nil(g.balls) * 100
    g["avg_fair"], g["rate_fair"] = (g.runs / nil(g.due_avg) - 1) * 100, (g.runs / nil(g.due_rate) - 1) * 100
    # never out: no average yet, but it can't be under their runs (out next ball, that's what it would be)
    g["least"], g["least_fair"] = g.runs.where(g.outs == 0), ((g.runs / nil(g.usual_in / nil(g.innings)) - 1) * 100).where(g.outs == 0)
    return g.sort_values(["runs", "average", "player"], ascending=[False, False, True], kind="stable").reset_index(drop=True)


def bowlers(tables: list) -> pd.DataFrame:
    """The same for a side's bowlers: wickets, runs, balls; the average, the balls a wicket and the economy, and each against the usual bowler of
    each competition (turned round: a plus is better)."""
    rows = []
    for d, bs in tables:
        if d.empty:
            continue
        rows.append(pd.DataFrame(dict(player=d.player.to_numpy(), wickets=d.wickets.to_numpy(), innings=d.innings.to_numpy(), runs=d.runs.to_numpy(), balls=d.balls.to_numpy(),
                                      due_avg=(d.wickets * bs.bowl_average).to_numpy(), due_econ=(d.balls * bs.economy / 6).to_numpy(), due_wkts=(d.balls / bs.bowl_strike_rate).to_numpy())))
    if not rows:
        return pd.DataFrame(columns=["player", "wickets", "innings", "runs", "balls", "average", "every", "economy", "avg_fair", "every_fair", "econ_fair"])
    g = pd.concat(rows).groupby("player").sum().reset_index()
    nil = lambda x: x.where(x > 0)   # noqa: E731
    g["average"], g["every"], g["economy"] = g.runs / nil(g.wickets), g.balls / nil(g.wickets), g.runs / nil(g.balls) * 6
    g["avg_fair"], g["every_fair"], g["econ_fair"] = (g.due_avg / nil(g.runs) - 1) * 100, (g.wickets / nil(g.due_wkts) - 1) * 100, (g.due_econ / nil(g.runs) - 1) * 100
    return g.sort_values(["wickets", "average", "player"], ascending=[False, True, True], kind="stable").reset_index(drop=True)


# --------------------------------------------------------------------------- 40 · what every player added
def added(career, groups: list, team: str) -> pd.DataFrame:
    """Every player of the side: runs added with the bat against the usual batter in the same place in the order (so a number eleven isn't marked down for
    being one), runs saved with the ball against the usual bowler, and the two together: the site's one rule for both (stats.UsualBatter, stats.runs_saved).
    `groups`: (every match the usual comes from, the side's own to count) for each competition: each player against each competition's own usual, added up."""
    bat, ball = [], []
    for every, own in groups:
        ids, mine = set(every), set(own)
        if not mine:
            continue
        kind = KIND.get(career.matches.format[career.matches.match_id.isin(ids)].mode().iloc[0], "t20")
        b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat.astype(bool)]
        w = career.bowling[career.bowling.match_id.isin(ids)]
        if len(b):
            innings = lambda x: (x.position, x.runs, x.balls, x.out.astype(bool))   # noqa: E731
            x = b[(b.team == team) & b.match_id.isin(mine)]
            who, names = pd.factorize(x.player, sort=True)
            bat.append(pd.Series(np.nan_to_num(UsualBatter(kind, *innings(b)).added(who, len(names), *innings(x))), index=names))
        if len(w) and w.wickets.sum():
            x = w[(w.team == team) & w.match_id.isin(mine)].groupby("player")[["balls", "runs", "wickets"]].sum()
            ball.append(runs_saved(kind, x.balls, x.runs, x.wickets, (w.balls.sum(), w.runs.sum(), w.wickets.sum())))
    one = lambda parts: pd.concat(parts).groupby(level=0).sum() if parts else pd.Series(dtype=float)   # noqa: E731
    d = pd.DataFrame(dict(bat=one(bat), ball=one(ball)))
    d["batted"], d["bowled"] = d.bat.notna(), d.ball.notna()
    d = d.fillna(dict(bat=0.0, ball=0.0))
    d["both"] = d.bat + d.ball
    return d.rename_axis("player").reset_index().sort_values(["both", "player"], ascending=[False, True], kind="stable").reset_index(drop=True)
