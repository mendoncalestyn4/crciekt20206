"""The most valuable players of a season (Seasons, Season review): the MVP board (64A) and the best with the bat, with the ball and with both (64B), the owner's picks of 30 December
(design/chart-ideas/README.md). The points are mvp.season_mvp's own."""

from __future__ import annotations

import pandas as pd

from ccstats.stats import counted, plain

from . import styleguide as SG

ROWS, EACH = 15, 5            # players on the board, and on each of the three lists
THIRD = 1 / 3                 # with both: at least this share of the points from each


def kind(batting: float, bowling: float) -> str:
    """'bat', 'ball' or 'both': where a player's points came from (both: at least a third from each)."""
    return "both" if min(batting, bowling) >= THIRD * (batting + bowling) > 0 else "bat" if batting >= bowling else "ball"




def _made(r) -> str:
    """How their points came: "all with the bat", "mostly with the ball", "with bat and ball"."""
    k = kind(r.batting, r.bowling)
    return "with bat and ball" if k == "both" else ("all" if min(r.batting, r.bowling) < 0.5 else "mostly") + f" with the {k}"


def _n(v: float) -> int:
    """A whole number of points, as every sentence prints them (plain): the board's figures and the words can't differ by a rounding."""
    return int(plain(v, 0).replace(",", "").replace("−", "-"))


def _row(r) -> dict:
    return dict(player=r.player, team=r.team, matches=int(r.matches), batting=_n(r.batting), bowling=_n(r.bowling), points=_n(r.points), per=_n(r.per_match))


def board(mvp: pd.DataFrame, how: str) -> dict:
    """The board: the first fifteen, and the words under it."""
    a, b = mvp.iloc[0], mvp.iloc[1] if len(mvp) > 1 else None
    ahead = _n(a.points) - _n(b.points) if b is not None else 0
    tell = (f"{SG.with_team(a.player, a.team)} leads with {counted(_n(a.points), 'point')} from {counted(a.matches, 'match')}, {_made(a)}"
            + (f", {ahead:,} ahead of {b.player}" if ahead else f", level with {b.player}" if b is not None else "") + ".")
    least = max(3, int(mvp.matches.max() * 0.5))
    often = mvp[mvp.matches >= least].sort_values("per_match", ascending=False, kind="stable")
    if len(often) > 1:
        x = often.iloc[0]
        tell += (f" Match for match they were the best too, of those with {least} matches or more" if (x.player, x.team) == (a.player, a.team) else
                 f" Match for match the best was {x.player} (of those with {least} matches or more)") + f": {plain(x.per_match, 0)} a match."
    return dict(rows=[_row(r) for r in mvp.head(ROWS).itertuples()], tell=tell, **SG.lines(
        f"The {min(ROWS, len(mvp))} who mattered most, by {'IPL MVP points' if how == 'ipl' else 'impact points'}. Gold is what they did with the bat, blue with the ball.",
        SG.best_line(zip(mvp.player, mvp.points), fmt=lambda v: counted(_n(v), "point")), "One number for who mattered most this season, with bat and ball together."))


def three(mvp: pd.DataFrame) -> dict:
    """The five best with the bat, with the ball and with both."""
    d = mvp.assign(kind=[kind(a, b) for a, b in zip(mvp.batting, mvp.bowling)])
    top = lambda x, col: [_row(r) for r in x[x[col] > 0].sort_values([col, "per_match", "player"], ascending=[False, False, True], kind="stable").head(EACH).itertuples()]       # noqa: E731
    bat, ball, both = top(d, "batting"), top(d, "bowling"), top(d[d.kind == "both"], "points")
    who = [(x[0]["player"], w) for x, w in ((bat, "the bat"), (ball, "the ball")) if x]
    one = len({p for p, _ in who}) < len(who)
    say = f"{who[0][0]} was the best with the bat and with the ball. " if one else "" if not who else f"{who[0][0]} was the best with {who[0][1]}" + (f", {who[1][0]} with the ball" if len(who) > 1 else "") + ". "
    tell = say + (f"The best all-rounder was {both[0]['player']}, with {plain(both[0]['batting'], 0)} from the bat and {plain(both[0]['bowling'], 0)} from the ball." if both
                                                     else "Nobody got a third of their points from each yet.")
    return dict(bat=bat, ball=ball, both=both, tell=tell, **SG.lines(
        "Three lists from the same points: what each did with the bat, with the ball, and both together (at least a third of their points from each).", f"{both[0]['player']}: {counted(both[0]['points'], 'point')}" if both else "",
        "The best batter, bowler and all-rounder of the season, side by side.", best_label="Best all-rounder"))
