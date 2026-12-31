"""The jobs in a cricket side (round 9, shared by the Team X-ray and "Since the last World Cup"): the openers, no. 3, nos.
4–5, nos. 6–7 and the tail with the bat; the new ball, first change and the rest with the ball.

A batter's job is where they stood in the order; a bowler's is when they came on, which is the order the scorecard
prints the bowlers in (checked on the owner's save: the first two bowl most and earliest): the first two take the new
ball, the third and fourth are first change."""

from __future__ import annotations

import pandas as pd

from .stats import named_eleven

BATTING = [("Openers", (1, 2)), ("No. 3", (3,)), ("Nos. 4–5", (4, 5)), ("Nos. 6–7", (6, 7)), ("The tail", (8, 9, 10, 11))]
BOWLING = [("New ball", (1, 2)), ("First change", (3, 4)), ("The rest", (5, 6, 7, 8, 9, 10, 11))]
JOBS = [n for n, _ in BATTING] + [n for n, _ in BOWLING]
SIDE = {**{n: "bat" for n, _ in BATTING}, **{n: "bowl" for n, _ in BOWLING}}
PLACES = {"Openers": 2, "No. 3": 1, "Nos. 4–5": 2, "Nos. 6–7": 2, "New ball": 2, "First change": 2}   # the ones that can be settled
_BAT = {p: n for n, ps in BATTING for p in ps}
_BOWL = {p: n for n, ps in BOWLING for p in ps}


def batting(career, ids) -> pd.DataFrame:
    """Every innings batted in these matches with its job."""
    b = career.batting
    b = b[b.match_id.isin(set(ids)) & b.did_bat]
    return b.assign(job=b.position.map(_BAT))


def bowling(career, ids) -> pd.DataFrame:
    """Every spell in these matches with its job; `came_on`: 1 for the first bowler used in that innings, 2 for the
    second..."""
    w = career.bowling
    w = w[w.match_id.isin(set(ids))]
    w = w.assign(came_on=w.groupby(["match_id", "innings_no"], sort=False).cumcount() + 1)
    w = w[w.balls > 0]
    return w.assign(job=w.came_on.map(_BOWL).fillna("The rest"))


def holders(career, ids, team: str) -> pd.DataFrame:
    """Who did each job for `team` in each of these matches, in its first innings with bat and ball: match_id, job,
    player (the order as named, those who didn't get to bat too)."""
    ids = set(ids)
    b = named_eleven(career, career.batting[career.batting.match_id.isin(ids) & (career.batting.team == team)])
    b = b[b.innings_no == b.groupby("match_id").innings_no.transform("min")]
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.team == team)]
    w = w[w.innings_no == w.groupby("match_id").innings_no.transform("min")]
    w = w.assign(came_on=w.groupby("match_id", sort=False).cumcount() + 1)
    return pd.concat([b.assign(job=b.position.map(_BAT))[["match_id", "job", "player"]],
                      w.assign(job=w.came_on.map(_BOWL))[["match_id", "job", "player"]]], ignore_index=True).dropna()
