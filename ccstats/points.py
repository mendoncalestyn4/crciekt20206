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


def batting(runs, balls, kind, pace, counts=None) -> np.ndarray:
    """An innings' points. `kind` and `pace` (the usual runs a ball): one for all, or one for each; `counts`: how much the pace counts, when it's looked up already."""
    runs, balls = np.asarray(runs, float), np.asarray(balls, float)
    return runs + FIFTY * (runs >= 50) + HUNDRED * (runs >= 100) + (_of(PACE, kind) if counts is None else counts) * (runs - balls * np.asarray(pace, float))


def bowling(wickets, balls, conceded, kind, pace, counts=None) -> np.ndarray:
    """A spell's points, likewise (one innings' figures: the haul is counted in it)."""
    wk = np.asarray(wickets, float)
    return (WICKET * wk + HAUL * (wk >= HAUL_FROM)
            + (_of(SAVED, kind) if counts is None else counts) * (np.asarray(balls, float) * np.asarray(pace, float) - np.asarray(conceded, float)))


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
    """One row a player a match: match_id, team, player, bat, bowl (their points with each), points, runs, wickets, conceded; by match, side and player, A to Z."""
    from . import coded as CO
    from .keep import match_flags
    c, u, here = CO.of(career), usual(career), match_flags(career, ids)
    kinds, secs = u.kind.to_dict(), c.sections.tolist()
    kind, bat, ball = (np.array([t.get(s, none) for s in secs]) for t, none in ((kinds, "one"), (u.bat.to_dict(), 0.0), (u.ball.to_dict(), 0.0)))
    b, w = career.batting, career.bowling
    i = np.flatnonzero(here[c.bat.m] & b.did_bat.to_numpy(dtype=bool))
    j = np.flatnonzero(here[c.bowl.m] & (w.balls.to_numpy() > 0))
    P, T = max(len(c.names), 1), max(len(c.teams), 1)
    # (a number for each match, side and player: in the order of the matches' names, then the sides', then the players')
    key = lambda x, rows: (c.by_name[x.m[rows]].astype("int64") * T + x.t[rows]) * P + x.p[rows]   # noqa: E731
    who, at = np.unique(np.concatenate([key(c.bat, i), key(c.bowl, j)]), return_inverse=True)
    n, ib, iw = len(who), at[:len(i)], at[len(i):]
    si, sj = c.sec[c.bat.m[i]], c.sec[c.bowl.m[j]]
    runs, balls = b.runs.to_numpy()[i], b.balls.to_numpy()[i]
    took, sent, gave = w.wickets.to_numpy()[j], w.balls.to_numpy()[j], w.runs.to_numpy()[j]
    out = dict(match_id=c.ids[who // (T * P)], team=c.teams[(who // P) % T], player=c.names[who % P],
               bat=np.bincount(ib, batting(runs, balls, "", bat[si], _of(PACE, kind)[si]), n), bowl=np.bincount(iw, bowling(took, sent, gave, "", ball[sj], _of(SAVED, kind)[sj]), n))
    # (to nine places: the same match is worth the very same number whatever was added up before it, so level is level and a half is a half on every page: 24 December, a player's
    # own average counted as better than itself, and 47.5 was 47 on one page and 48 on the next)
    out["bat"], out["bowl"] = np.round(out["bat"], 9), np.round(out["bowl"], 9)
    out["points"] = np.round(out["bat"] + out["bowl"], 9)
    for name, at_, v in (("runs", ib, runs), ("wickets", iw, took), ("conceded", iw, gave)):
        out[name] = np.bincount(at_, v.astype("float64"), n).astype("int64")
    d = pd.DataFrame(out)
    return d.astype({"match_id": career.matches.match_id.dtype, "team": b.team.dtype, "player": b.player.dtype})[
        ["match_id", "team", "player", "bat", "runs", "bowl", "wickets", "conceded", "points"]]
