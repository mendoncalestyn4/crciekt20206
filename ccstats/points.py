"""What a performance is worth: the one points rule of the whole site (the owner, 23 December: "try to find all rating and numbers and fix their logic to very
realistic result"; the trials: design/ratings/README.md). Match impact, Player of the Series, match-winners, a tournament's awards, the season's most
valuable, best and worst of a match and all-round matches all count the same way, in every format.

* a run is a point; a fifty 10 more, a hundred another 10
* a wicket is 16; four or more in an innings 20 more
* white-ball cricket: half of the runs made above the usual pace for the balls faced, and every run saved against the usual economy
* cricket over several days, where pace matters less: a quarter of the runs saved, nothing for the pace of the runs

Before, a wicket was worth the runs a wicket costs (33 in a Test), so a bowler's two wickets were a fifty, and what a Test bowler gave away wasn't counted. On
the owner's 5,365 matches the site's best player is now the game's own Player of the Match in 66% of multi-day matches, 75% of one-day games and 70% of T20s
(29%, 47% and 66% before); where that award went to one of the winners, the site's best of them is the same player in 80%, 93% and 85%. No fielding anywhere.

The usual pace is the whole competition's, so a match is worth the same on every page."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .stats import KIND

FIFTY, HUNDRED, WICKET, HAUL, HAUL_FROM = 10, 10, 16, 20, 4
PACE = {"t20": 0.5, "one": 0.5, "multi": 0.0}
SAVED = {"t20": 1.0, "one": 1.0, "multi": 0.25}
RULE = "a run 1, a fifty 10 more and a hundred another 10; a wicket 16, four or more in an innings 20 more"
WHITE = "half the runs above the usual pace, and the runs saved against the usual economy"
MULTI = "a quarter of the runs saved against the usual economy"


def rule(kind: str) -> str:
    """The rule in words, for a page's note: `kind` "multi", another, or "several" (both ways of counting)."""
    last = MULTI if kind == "multi" else f"in white-ball cricket {WHITE}, over several days {MULTI}" if kind == "several" else WHITE
    return f"{RULE}; {last}"


def usual(career) -> pd.DataFrame:
    """Each competition's usual pace: `bat`, runs a ball off the bat, `ball`, runs a ball given away by its bowlers (section -> both); its kind."""
    from .keep import on_career

    def make():
        m = career.matches.set_index("match_id")
        b, w = career.batting[career.batting.did_bat], career.bowling
        bat = b.groupby(b.match_id.map(m.section))[["runs", "balls"]].sum()
        ball = w.groupby(w.match_id.map(m.section))[["runs", "balls"]].sum()
        d = pd.DataFrame(dict(bat=bat.runs / bat.balls.clip(lower=1), ball=ball.runs / ball.balls.clip(lower=1)))
        return d.reindex(sorted(m.section.unique())).fillna(0.0).assign(kind=m.groupby("section").format.first().map(KIND).fillna("one"))
    return on_career(career, ("points_usual",), make)


def batting(runs, balls, kind, pace) -> np.ndarray:
    """An innings' points. `kind` and `pace` (the usual runs a ball): one for all, or one for each."""
    runs, balls = np.asarray(runs, float), np.asarray(balls, float)
    return runs + FIFTY * (runs >= 50) + HUNDRED * (runs >= 100) + _of(PACE, kind) * (runs - balls * np.asarray(pace, float))


def bowling(wickets, balls, conceded, kind, pace) -> np.ndarray:
    """A spell's points, likewise (one innings' figures: the haul is counted in it)."""
    wk = np.asarray(wickets, float)
    return WICKET * wk + HAUL * (wk >= HAUL_FROM) + _of(SAVED, kind) * (np.asarray(balls, float) * np.asarray(pace, float) - np.asarray(conceded, float))


def _of(table: dict, kind):
    return table.get(kind, table["one"]) if isinstance(kind, str) else np.array([table.get(k, table["one"]) for k in kind], float)


def by_innings(career, ids) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(every innings batted, every spell bowled) in these matches, each with its points, `pts`."""
    ids = set(ids)
    sec, u = career.matches.set_index("match_id").section, usual(career)
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat]
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
    sb, sw = b.match_id.map(sec), w.match_id.map(sec)
    return (b.assign(pts=batting(b.runs, b.balls, sb.map(u.kind).to_numpy(), sb.map(u.bat).to_numpy(float))),
            w.assign(pts=bowling(w.wickets, w.balls, w.runs, sw.map(u.kind).to_numpy(), sw.map(u.ball).to_numpy(float))))


def by_match(career, ids) -> pd.DataFrame:
    """One row a player a match: match_id, team, player, bat, bowl (their points with each), points, runs, wickets, conceded, hauls (of four or more)."""
    b, w = by_innings(career, ids)
    key = ["match_id", "team", "player"]
    bat = b.groupby(key).agg(bat=("pts", "sum"), runs=("runs", "sum")).reset_index()
    ball = w.groupby(key).agg(bowl=("pts", "sum"), wickets=("wickets", "sum"), conceded=("runs", "sum")).reset_index()
    d = bat.merge(ball, on=key, how="outer").fillna(dict(bat=0.0, bowl=0.0, runs=0, wickets=0, conceded=0))
    d["points"] = d.bat + d.bowl
    for c in ("runs", "wickets", "conceded"):
        d[c] = d[c].astype(int)
    return d.sort_values(key).reset_index(drop=True)
