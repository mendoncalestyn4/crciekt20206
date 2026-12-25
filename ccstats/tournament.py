"""One tournament (a competition in one season, or a series) at a glance (your request of 1 December): the best player,
batter, bowler and all-rounder; every team ranked with its batting and bowling; who's batting and bowling best; the
best openers, batting pairs and bowling pairs.

The best player is picked as Player of the Series is: the most points by the site's one rule (points.py). The best batter has the most of those
points with the bat, the best bowler the most with the ball, the best all-rounder the most in all among players with at least a quarter of
their points from each. No fielding anywhere."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import analysis as A
from . import partnerships as PS
from . import players as PL

MIN_STANDS = 3        # stands together, for a pair to be listed (your answer of 1 December)
MIN_TOGETHER = 3      # matches both bowled in, for a bowling pair to be listed
ALL_ROUND = 0.25      # the share of points each way an all-rounder needs


def points(career, ids) -> pd.DataFrame:
    """One row per player (and team) over these matches: matches, runs, wickets, batting, bowling and total points."""
    ids = pd.Index(ids)
    imp = PL.impact(career, ids)
    xi = career.batting[career.batting.match_id.isin(ids)]
    played = xi.groupby(["player", "team"]).match_id.nunique().rename("matches")
    g = imp.groupby(["player", "team"]).agg(runs=("runs", "sum"), wickets=("wickets", "sum"), batting=("bat", "sum"), bowling=("bowl", "sum"), points=("points", "sum"))
    d = pd.concat([played, g], axis=1).fillna(0).reset_index()
    for col in ("matches", "runs", "wickets"):
        d[col] = d[col].astype(int)
    return d.sort_values(["points", "runs", "player"], ascending=[False, False, True]).reset_index(drop=True)


def awards(career, ids) -> dict:
    """{"player", "batter", "bowler", "all_rounder"}: each a row of `points`, or None when no one qualifies."""
    d = points(career, ids)
    out: dict = dict(player=None, batter=None, bowler=None, all_rounder=None)
    if d.empty or d.points.max() <= 0:
        return out
    pick = lambda df, col: df.sort_values([col, "points", "player"], ascending=[False, False, True]).iloc[0].to_dict()  # noqa: E731
    out["player"] = pick(d, "points")
    if d.batting.max() > 0:
        out["batter"] = pick(d, "batting")
    if d.bowling.max() > 0:
        out["bowler"] = pick(d, "bowling")
    ar = d[(d.batting > 0) & (d.bowling > 0) & (d.batting >= ALL_ROUND * d.points) & (d.bowling >= ALL_ROUND * d.points)]
    if len(ar):
        out["all_rounder"] = pick(ar, "points")
    return out


def batting(career, ids) -> pd.DataFrame:
    """Every batter: innings, not outs, runs, high score, average, strike rate, 50s and 100s; most runs first."""
    b = career.batting[career.batting.match_id.isin(pd.Index(ids)) & career.batting.did_bat]
    cols = ["player", "team", "innings", "not_outs", "runs", "balls", "high", "high_not_out", "average", "strike_rate",
            "fifties", "hundreds", "fours", "sixes"]
    if b.empty:
        return pd.DataFrame(columns=cols)
    rows = []
    for (p, t), g in b.groupby(["player", "team"]):
        outs = int(g.out.sum())
        hi = g.sort_values(["runs", "out"], ascending=[False, True]).iloc[0]
        balls = int(g.balls.sum())
        rows.append(dict(player=p, team=t, innings=len(g), not_outs=len(g) - outs, runs=int(g.runs.sum()), balls=balls,
                         high=int(hi.runs), high_not_out=not bool(hi.out),
                         average=g.runs.sum() / outs if outs else np.nan,
                         strike_rate=g.runs.sum() / balls * 100 if balls else np.nan,
                         fifties=int(((g.runs >= 50) & (g.runs < 100)).sum()), hundreds=int((g.runs >= 100).sum()),
                         fours=int(g.fours.sum()), sixes=int(g.sixes.sum())))
    d = pd.DataFrame(rows, columns=cols)
    return d.sort_values(["runs", "average", "player"], ascending=[False, False, True], na_position="last").reset_index(drop=True)


def bowling(career, ids) -> pd.DataFrame:
    """Every bowler: innings, balls, runs, wickets, best, average, economy, strike rate, 4- and 5-wicket hauls; most
    wickets first (then the lower average)."""
    w = career.bowling[career.bowling.match_id.isin(pd.Index(ids))]
    cols = ["player", "team", "innings", "balls", "runs", "wickets", "best_wickets", "best_runs", "average", "economy",
            "strike_rate", "fours", "fives"]
    if w.empty:
        return pd.DataFrame(columns=cols)
    rows = []
    for (p, t), g in w.groupby(["player", "team"]):
        wk, balls, runs = int(g.wickets.sum()), int(g.balls.sum()), int(g.runs.sum())
        best = g.sort_values(["wickets", "runs"], ascending=[False, True]).iloc[0]
        rows.append(dict(player=p, team=t, innings=len(g), balls=balls, runs=runs, wickets=wk,
                         best_wickets=int(best.wickets), best_runs=int(best.runs),
                         average=runs / wk if wk else np.nan, economy=runs / balls * 6 if balls else np.nan,
                         strike_rate=balls / wk if wk else np.nan,
                         fours=int((g.wickets == 4).sum()), fives=int((g.wickets >= 5).sum())))
    d = pd.DataFrame(rows, columns=cols)
    return d.sort_values(["wickets", "average", "player"], ascending=[False, True, True], na_position="last").reset_index(drop=True)


def team_ranks(career, ids) -> pd.DataFrame:
    """Every team: its results (as the league table counts them: a one-day or T20 tie settled by a super over is a win for the side that won it),
    its batting (runs per wicket, run rate) and its bowling (runs per wicket conceded, economy), each ranked; ranked overall by the average of
    those four ranks (then wins)."""
    from .tables import LIMITED
    t = A.team_table(career, pd.Index(ids))
    cols = ["team", "played", "won", "lost", "drawn", "tied", "no_result", "bat_avg", "run_rate", "bowl_avg", "economy",
            "bat_avg_rank", "run_rate_rank", "bowl_avg_rank", "economy_rank", "rank"]
    if t.empty:
        return pd.DataFrame(columns=cols)
    m = career.matches[career.matches.match_id.isin(set(ids))]
    t["no_result"] = t.played - t.won - t.lost - t.drawn - t.tied
    over = m[(m.result_type == "tie") & (m.tiebreak_winner != "") & m.format.isin(LIMITED)]
    for h, a, w in zip(over.home, over.away, over.tiebreak_winner):
        for side in (h, a):
            t.loc[t.team == side, ["tied", "won" if side == w else "lost"]] += [-1, 1]
    d = t.rename(columns={"rpw_for": "bat_avg", "rr_for": "run_rate", "rpw_against": "bowl_avg", "rr_against": "economy"})
    rank = lambda s, asc: s.round(9).rank(ascending=asc, method="min", na_option="bottom").astype(int)  # noqa: E731
    d["bat_avg_rank"] = rank(d.bat_avg, False)
    d["run_rate_rank"] = rank(d.run_rate, False)
    d["bowl_avg_rank"] = rank(d.bowl_avg, True)
    d["economy_rank"] = rank(d.economy, True)
    d["score"] = d[["bat_avg_rank", "run_rate_rank", "bowl_avg_rank", "economy_rank"]].mean(axis=1)
    d = d.sort_values(["score", "won", "team"], ascending=[True, False, True]).reset_index(drop=True)
    d["rank"] = d.score.round(9).rank(method="min").astype(int)
    return d[cols]


def pairs(career, ids, openers: bool = False) -> pd.DataFrame:
    """Batting pairs (openers: the first-wicket stand only): stands together, total runs, average stand, best stand
    and how many were unbroken; pairs with MIN_STANDS stands or more, most runs first (your answer of 1 December). The
    average stand is over the stands that were broken, as everywhere on the site (players.batting_pairs), as a batting
    average is over the times out; none when every stand was unbroken."""
    s = PS.stands(career, pd.Index(ids))
    s = s[s.known & (s.batter1 != "") & (s.batter2 != "")]
    if openers:
        s = s[s.wicket == 1]
    cols = ["pair", "batter1", "batter2", "team", "stands", "runs", "average", "best", "best_unbroken", "unbroken"]
    if s.empty:
        return pd.DataFrame(columns=cols)
    s = s.assign(a=[min(x, y) for x, y in zip(s.batter1, s.batter2)], b=[max(x, y) for x, y in zip(s.batter1, s.batter2)])
    rows = []
    for (t, a, b), g in s.groupby(["team", "a", "b"]):
        if len(g) < MIN_STANDS:
            continue
        best = g.sort_values(["runs", "unbroken"], ascending=[False, False]).iloc[0]
        rows.append(dict(pair=f"{a} & {b}", batter1=a, batter2=b, team=t, stands=len(g), runs=int(g.runs.sum()),
                         average=g.runs.sum() / broken if (broken := int((~g.unbroken.astype(bool)).sum())) else np.nan,
                         best=int(best.runs), best_unbroken=bool(best.unbroken),
                         unbroken=int(g.unbroken.sum())))
    d = pd.DataFrame(rows, columns=cols)
    return d.sort_values(["runs", "average", "pair"], ascending=[False, False, True], na_position="last").reset_index(drop=True)


def bowling_pairs(career, ids) -> pd.DataFrame:
    """Two bowlers of one team, over the matches both bowled in (your answer of 1 December: the scorecards don't show
    who bowled in tandem): matches together, their wickets, runs and balls together, average and economy; pairs with
    MIN_TOGETHER matches or more, most wickets first (then the lower average)."""
    w = career.bowling[career.bowling.match_id.isin(pd.Index(ids)) & (career.bowling.balls > 0)]
    cols = ["pair", "bowler1", "bowler2", "team", "matches", "wickets", "runs", "balls", "average", "economy"]
    if w.empty:
        return pd.DataFrame(columns=cols)
    per = w.groupby(["team", "player", "match_id"])[["wickets", "runs", "balls"]].sum().reset_index()
    rows = []
    for team, g in per.groupby("team"):
        by = {p: x.set_index("match_id") for p, x in g.groupby("player")}
        names = sorted(by)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                both = by[a].index.intersection(by[b].index)
                if len(both) < MIN_TOGETHER:
                    continue
                x = by[a].loc[both, ["wickets", "runs", "balls"]].sum() + by[b].loc[both, ["wickets", "runs", "balls"]].sum()
                wk, runs, balls = int(x.wickets), int(x.runs), int(x.balls)
                rows.append(dict(pair=f"{a} & {b}", bowler1=a, bowler2=b, team=team, matches=len(both), wickets=wk,
                                 runs=runs, balls=balls, average=runs / wk if wk else np.nan,
                                 economy=runs / balls * 6 if balls else np.nan))
    d = pd.DataFrame(rows, columns=cols)
    return d.sort_values(["wickets", "average", "pair"], ascending=[False, True, True], na_position="last").reset_index(drop=True)
