"""The match plan (the owner's Opponent preview of 15 December, rebuilt in his order): before a match against a side,
what to do at the toss, the score to make batting first and what to keep them to bowling first, their key and weakest
batters and bowlers among the players they pick now, the average where the match is, your players who must prove
themselves, ideas for the match (their collapses and tail, fast scorers and anchors, their openers and new-ball pair,
who gets whom out and who to bowl at whom, your own weak spots, your best opening and new-ball pairs), the state of the
series and a suggested XI. Everything is worked out from the matches given (one format), so the same plan can be made
again as it would have looked before any match (`before`), which is how "how the plan went" is judged afterwards.

Venues are always from your side: "home" is a match in your country (or at your ground), "away" in theirs, "neutral"
anywhere else. The scorecards don't name the ground, so a venue is its host: the home side's country or ground."""

from __future__ import annotations

import functools

import numpy as np
import pandas as pd

from .bygroup import ANY, of_match, of_matches, of_player, rows_of
from . import hidden
from . import realluck as RL
from .stats import FEW_WAYS, begun, begun_in, KIND, average, counted, named_eleven, often, series_winners
from .stats import on_day

VENUES = ("home", "away", "neutral")
FLIP = {"home": "away", "away": "home", "neutral": "neutral"}
SETTLE_GAMES = 5        # a record of a few games is settled toward 50% by this many games' worth
CALL_EDGE = 6.0         # percentage points in favour before the toss call is more than "either"
SETTLE_INNS = 5         # innings' worth of the usual added before a player is compared (so 2 good innings don't decide it)
MIN_INNS = 3            # innings in this format before a batter is judged
MIN_SPELLS = 3          # spells before a bowler is judged
PROVE_MARK = 4.0        # a last-series mark below this (in 2 games or more): must prove themselves
LEAN = 0.5              # last 5 innings under half their usual: out of form


def _h(a):
    """A value that can be a key: lists, sets and columns of names as a tuple (sets in a set order)."""
    if a is None or isinstance(a, (str, int, float, bool)):
        return a
    if isinstance(a, (set, frozenset)):
        return frozenset(a)
    return tuple(a)


def _remembered(f):
    """Worked out once per career for the same matches, team and players (16 December: a plan and the Inbox's reviews
    of how plans went asked for the same side, batters and bowlers two or three times over); a table is handed out as
    a copy, so whoever changes theirs never changes the next one's."""
    from .keep import on_career

    @functools.wraps(f)
    def g(career, ids, *args):
        key = ("matchplan", f.__name__, frozenset(ids), *(_h(a) for a in args))
        v = on_career(career, key, lambda: f(career, ids, *args))
        return v.copy() if isinstance(v, pd.DataFrame) else v
    return g


@_remembered
def kind_of(career, ids) -> str:
    m = career.matches[career.matches.match_id.isin(set(ids))]
    return KIND.get(m.format.mode().iloc[0], "t20") if len(m) else "t20"


def _played(m: pd.DataFrame) -> pd.DataFrame:
    """Games that finished with a result (or a draw): rain-ruined and abandoned games left out."""
    ok = m.result_type.isin(["win", "draw", "tie"]) & ~m.rain.astype(bool) & m.batted_first.astype(bool)
    return m[ok]


def venue_from(m: pd.DataFrame, team: str) -> pd.Series:
    """home / away / neutral for each match, from `team`'s side."""
    return pd.Series(np.where(m.neutral.astype(bool), "neutral", np.where(m.home == team, "home", "away")), index=m.index)


def hosted(m: pd.DataFrame, me: str, opp: str, venue: str) -> pd.DataFrame:
    """Every game (any two sides) at the kind of venue of this match: in your country for home, theirs for away, on
    neutral grounds for neutral."""
    if venue == "neutral":
        return m[m.neutral.astype(bool)]
    host = me if venue == "home" else opp
    return m[~m.neutral.astype(bool) & (m.home == host)]


def _settled(won: int, lost: int, usual: float = 0.5) -> float:
    """The share won of the games one side won, with SETTLE_GAMES games at the usual share added."""
    return (won + SETTLE_GAMES * usual) / (won + lost + SETTLE_GAMES) * 100


def _both(g: pd.DataFrame, team: str) -> tuple[dict, dict]:
    """(a side's record batting first, and batting second) in these games: each settled toward its own share won there, so that what's left between them is what batting first or second
    made of it. (Until 31 December both went toward 50% with the draws as games not won: a Test side that had batted second in all of its ten there, 3 won, 2 lost and 5 drawn, was
    told to bat first by that alone.)"""
    x = g[g.result_type != "tie"]           # (a tie is neither won nor lost, as in every win percentage)
    won, gone = x.winner == team, ~x.winner.fillna("").isin(["", team])
    usual = won.sum() / max(won.sum() + gone.sum(), 1) if (won | gone).any() else 0.5
    out = []
    for at in (x.batted_first == team, x.batted_first != team):
        n, w, lost = int(at.sum()), int((won & at).sum()), int((gone & at).sum())
        out.append(dict(played=n, won=w, pct=w / n * 100 if n else None, settled=_settled(w, lost, usual)))
    return out[0], out[1]


# --------------------------------------------------------------------------- the toss
def toss(career, ids, me: str, opp: str) -> dict:
    """For each venue: bat or bowl first, from this format at this kind of venue for both teams. Your record batting
    first and second there, theirs at the same ground (your home is their away), and how often the side batting first
    wins at such grounds, each settled so a few games can't decide it (`_both`); the call is made once the lean is
    CALL_EDGE points or more, and from FEW_WAYS games on (`early` before that). Out of the games one of the two sides won: a draw
    was won by neither way of doing it. (With every draw a game batting first hadn't won, "bowl first" was the call at nearly every Test ground until 31 December.)"""
    m = _played(career.matches[career.matches.match_id.isin(set(ids))])
    out = {}
    for v in VENUES:
        mine = m[((m.home == me) | (m.away == me))]
        mine = mine[venue_from(mine, me) == v]
        theirs = m[((m.home == opp) | (m.away == opp))]
        theirs = theirs[venue_from(theirs, opp) == FLIP[v]]
        ground = hosted(m, me, opp, v)
        ground = ground[ground.result_type != "tie"]
        (a1, a2), (b1, b2) = _both(mine, me), _both(theirs, opp)
        bf = int((ground.winner == ground.batted_first).sum())
        second = int((~ground.winner.fillna("").isin([""]) & (ground.winner != ground.batted_first)).sum())
        g_pct = _settled(bf, second)
        # batting first means they bat second: good for you when you win more batting first and they win less chasing
        lean = (a1["settled"] - a2["settled"]) / 2 + (b1["settled"] - b2["settled"]) / 2 + (g_pct - 50)
        games = len({*mine.match_id, *theirs.match_id, *ground.match_id})
        early = games < FEW_WAYS
        call = "either" if early else "bat" if lean >= CALL_EDGE else "bowl" if lean <= -CALL_EDGE else "either"
        out[v] = dict(call=call, early=early, lean=round(float(lean), 1), mine=dict(first=a1, second=a2), theirs=dict(first=b1, second=b2),
                      ground=dict(played=len(ground), first_won=bf, second_won=second, pct=bf / len(ground) * 100 if len(ground) else None),
                      games=games)
    return out


# --------------------------------------------------------------------------- totals
def _first_totals(career, g: pd.DataFrame, innings_no: int = 1) -> pd.DataFrame:
    """The totals of that innings of the match in these games, with who batted and whether they won."""
    inn = begun_in(career)[begun_in(career).match_id.isin(set(g.match_id)) & (begun_in(career).innings_no == innings_no)]
    w = g.set_index("match_id").winner
    return inn.assign(won=inn.team.values == w.reindex(inn.match_id).values)


def venue_average(career, ids, me: str, opp: str) -> dict:
    """The average where the match is (any two sides): the 1st and 2nd innings of the match (in one-day and T20
    cricket batting first and chasing), and how often batting first won there."""
    m = _played(career.matches[career.matches.match_id.isin(set(ids))])
    out = {}
    for v in VENUES:
        g = hosted(m, me, opp, v)
        row = dict(games=len(g))
        for n in (1, 2):
            t = _first_totals(career, g, n)
            row[f"inns{n}"] = float(t.runs.mean()) if len(t) else None
            row[f"inns{n}_n"] = int(len(t))
        out[v] = row
    return out


def scores_multi(career, ids, me: str, opp: str) -> dict:
    """Tests and first-class cricket, by venue: batting first, the 1st-innings total sides batting first made in the
    games they won there (the middle one), and the usual 1st innings; bowling first, the 1st-innings total sides batting
    first lost or drew with (keep them under it), and the usual 2nd innings."""
    m = _played(career.matches[career.matches.match_id.isin(set(ids))])
    out = {}
    for v in VENUES:
        g = hosted(m, me, opp, v)
        t1 = _first_totals(career, g, 1)
        won = t1[t1.won]
        notwon = t1[~t1.won]
        t2 = _first_totals(career, g, 2)
        out[v] = dict(games=len(g), won_with=_mid(won.runs), won_n=len(won), lost_with=_mid(notwon.runs), lost_n=len(notwon),
                      first=_avg(t1.runs), second=_avg(t2.runs))
    return out


def scores_limited(fit: dict | None, section: str, me: str, opp: str) -> dict:
    """One-day and T20 cricket, by venue, from the score-to-aim fit (ccstats.aim): batting first, the total for an even
    game and for a 70% chance; bowling first, the total to keep them under for an even chase and for a 70% chance of
    chasing it (their side of the same fit: how well they bat first, how well you chase)."""
    from . import aim as AIM
    out = {}
    if fit is None or section not in fit["secs"]:
        return out
    for v in VENUES:
        mine = AIM.targets(fit, section, me, opp, v)
        theirs = AIM.targets(fit, section, opp, me, FLIP[v])
        even_t, seventy_t = theirs["even"], theirs["seventy"]
        out[v] = dict(even=int(round(mine["even"])), seventy=int(round(mine["seventy"])),
                      keep_even=int(round(even_t)), keep_seventy=int(round(2 * even_t - seventy_t)),
                      games=int(mine["games"]))
    return out


def their_totals(career, ids, me: str, opp: str) -> dict:
    """Their usual total batting first and what they keep sides to bowling first (the 1st innings of the match), by
    venue from your side (your home is their away), and everywhere; in multi-day cricket their 1st and 2nd innings."""
    m = _played(career.matches[career.matches.match_id.isin(set(ids))])
    theirs = m[(m.home == opp) | (m.away == opp)]
    vs = venue_from(theirs, opp)
    out = {}
    for v in VENUES + ("all",):
        g = theirs if v == "all" else theirs[vs == FLIP[v]]
        t1 = _first_totals(career, g, 1)
        t2 = _first_totals(career, g, 2)
        out[v] = dict(games=len(g), bat_first=_avg(t1[t1.team == opp].runs), bat_first_n=int((t1.team == opp).sum()),
                      keep_to=_avg(t1[t1.team != opp].runs), keep_to_n=int((t1.team != opp).sum()),
                      second=_avg(t2[t2.team == opp].runs), second_n=int((t2.team == opp).sum()),
                      second_keep=_avg(t2[t2.team != opp].runs), second_keep_n=int((t2.team != opp).sum()))
    return out


def _avg(x: pd.Series) -> float | None:
    return float(x.mean()) if len(x) else None


def _mid(x: pd.Series) -> float | None:
    return float(x.median()) if len(x) else None


# --------------------------------------------------------------------------- the side as it is now
@_remembered
def current_side(career, ids, team: str) -> pd.DataFrame:
    """The players they pick now: those in their last series here (or, in a league, their last 5 games), with the
    games they played in it and their usual batting position there; a series of one game so far takes in the one
    before too. Only games of the last two years: five tournament games can go back further, to players long gone (25 December). Ordered by batting position."""
    from .marks import series_key
    from .stillplaying import gone
    m = career.matches[career.matches.match_id.isin(set(ids)) & ((career.matches.home == team) | (career.matches.away == team))]
    cols = ["player", "games", "pos", "bowled"]
    if m.empty:
        return pd.DataFrame(columns=cols)
    m = m[m.date >= m.date.max() - pd.Timedelta(days=730)].sort_values(["date", "match_id"])
    # (a match abandoned without a ball had no side: nobody is left out for it)
    there = set(rows_of(career, career.batting, "team", team, tuple(m.match_id)).match_id)
    m = m[m.match_id.isin(there)] if there else m
    sid = m.series_id.astype(object).fillna("").astype(str)
    if sid.iloc[-1]:
        order = list(dict.fromkeys(series_key(m)[::-1]))
        take = set(m[series_key(m) == order[0]].match_id)
        if len(take) < 2 and len(order) > 1:
            take |= set(m[series_key(m) == order[1]].match_id)
    else:
        take = set(m.match_id.tail(5))
    b, w = rows_of(career, career.batting, "team", team, tuple(take)), rows_of(career, career.bowling, "team", team, tuple(take), "balls")
    d = b.groupby("player").agg(games=("match_id", "nunique"))
    d["pos"] = named_eleven(career, b).groupby("player").position.median().reindex(d.index)          # (one who only bowled, in a match given up before they batted, has no place: last)
    d["bowled"] = w.groupby("player").match_id.nunique().reindex(d.index).fillna(0).astype(int)
    d = d[~d.index.isin(gone(career, team, ids))]            # (with another side since: not theirs any more)
    d = d.reset_index().sort_values(["pos", "games", "player"], ascending=[True, False, True]).reset_index(drop=True)
    d.attrs["matches"] = len(take)
    return d[cols]


# (an empty table keeps its columns: a side with nobody who has batted or bowled here yet, found on the owner's save)
BAT_COLS = ["player", "innings", "runs", "outs", "balls", "average", "sr", "usual_avg", "usual_sr", "rating", "pos", "last",
            "last_avg", "how", "how_pct"]
BOWL_COLS = ["player", "spells", "wickets", "runs", "balls", "average", "economy", "strike_rate", "rating", "new_ball", "wpi",
             "last", "last_wpi"]


@_remembered
def _usual_bat_in(career, ids) -> pd.DataFrame:
    """`_usual_bat` of every innings in these matches: once for all the sides and players asked about there."""
    return _usual_bat(career.batting[career.batting.match_id.isin(set(ids)) & career.batting.did_bat])


@_remembered
def _usual_bowl_in(career, ids) -> tuple[float, float, float]:
    """Everyone's average, economy and strike rate with the ball in these matches."""
    w = career.bowling[career.bowling.match_id.isin(set(ids)) & (career.bowling.balls > 0)]
    R, W, B = w.runs.sum(), max(w.wickets.sum(), 1), max(w.balls.sum(), 1)
    return R / W, R / B * 6, B / W


@_remembered
def _came_on(career, ids) -> pd.DataFrame:
    """Every spell in these matches, with the `order` its bowler came on in (counted among that innings' own bowlers)."""
    w = career.bowling[career.bowling.match_id.isin(set(ids)) & (career.bowling.balls > 0)]
    return w.assign(order=w.groupby(["match_id", "innings_no"]).cumcount() + 1)


def _theirs(career, t: pd.DataFrame, team: str, players: list[str] | None) -> pd.DataFrame:
    """The rows of these players, whoever they played for in these matches (a player's record here is every side's they've been in: 25 December); without
    names, those of the team."""
    return t[t.team == team] if players is None else t[t.player.isin(players)]


def _usual_bat(b: pd.DataFrame) -> pd.DataFrame:
    """Everyone's average and strike rate at each position in these innings."""
    pool = b.groupby("position").agg(runs=("runs", "sum"), outs=("out", "sum"), balls=("balls", "sum"))
    pool["avg"] = pool.runs / pool.outs.replace(0, np.nan)
    pool["sr"] = pool.runs / pool.balls.replace(0, np.nan) * 100
    return pool


@_remembered
def batters(career, ids, team: str, players: list[str] | None = None) -> pd.DataFrame:
    """Each batter's figures here against the usual at the positions they batted at, settled (a few innings at the
    usual added): `rating` 1.0 is the usual; in multi-day cricket it's on average alone, otherwise average × strike
    rate (as the site's best XI). With their last 5 scores, how they usually get out, and their usual position. `players`: these, whoever they played for
    here; without them, everyone who has batted for the team."""
    kind = kind_of(career, ids)
    pool = _usual_bat_in(career, ids)
    me = _theirs(career, career.batting[career.batting.match_id.isin(set(ids)) & career.batting.did_bat], team, players)
    me = me.assign(d=me.match_id.map(of_matches(career, "date"))).sort_values(["d", "innings_no"])        # (once for all of them, not one after the other)
    rows = []
    for p, g in me.groupby("player"):
        n = len(g)
        runs, outs, balls = int(g.runs.sum()), int(g.out.sum()), int(g.balls.sum())
        ua, us = pool.avg.reindex(g.position).to_numpy(), pool.sr.reindex(g.position).to_numpy()
        # the usual at the positions they batted at (a position nobody has been out at yet has no average: left out)
        u_avg = float(np.nanmean(ua)) if np.isfinite(ua).any() else np.nan
        u_sr = float(np.nanmean(us)) if np.isfinite(us).any() else np.nan
        ok_a, ok_s = np.isfinite(u_avg) and u_avg > 0, np.isfinite(u_sr) and u_sr > 0
        set_avg = (runs + SETTLE_INNS * u_avg) / (outs + SETTLE_INNS) if ok_a else np.nan
        set_sr = (runs + SETTLE_INNS * 20 * u_sr / 100) / (balls + SETTLE_INNS * 20) * 100 if ok_s else np.nan
        if not ok_a or (kind != "multi" and not ok_s):
            rating = np.nan
        else:
            rating = set_avg / u_avg if kind == "multi" else (set_avg / u_avg) * (set_sr / u_sr)
        last = g.tail(5)
        how = g[g.out].how_out.astype(str).str.lower()
        how = how.where(~how.str.startswith("c"), "caught").replace({"lbw": "lbw", "b": "bowled"})
        top_how = how.value_counts()
        rows.append(dict(player=p, innings=n, runs=runs, outs=outs, balls=balls, average=runs / outs if outs else np.nan,
                         sr=runs / balls * 100 if balls else np.nan, usual_avg=u_avg, usual_sr=u_sr, rating=float(rating),
                         pos=float(g.position.median()), last=" ".join(f"{int(r)}{'' if o else '*'}" for r, o in zip(last.runs, last.out)),
                         last_avg=average(last.runs.sum(), last.out.sum()),
                         how=top_how.index[0] if len(top_how) else "", how_pct=float(top_how.iloc[0] / top_how.sum() * 100) if len(top_how) else None))
    return pd.DataFrame(rows, columns=BAT_COLS)


@_remembered
def bowlers(career, ids, team: str, players: list[str] | None = None) -> pd.DataFrame:
    """Each bowler's figures here against everyone's, settled: `rating` 1.0 is the usual; T20 on economy, one-day on
    average × economy, multi-day on average × strike rate. With how often they took the new ball (first two on) and
    their last 5 spells."""
    kind = kind_of(career, ids)
    u_avg, u_econ, u_sr = _usual_bowl_in(career, ids)
    me = _theirs(career, _came_on(career, ids), team, players)
    me = me.assign(d=me.match_id.map(of_matches(career, "date"))).sort_values(["d", "innings_no"])
    rows = []
    k = SETTLE_INNS * 30    # balls of the usual added
    for p, g in me.groupby("player"):
        runs, wk, balls = int(g.runs.sum()), int(g.wickets.sum()), int(g.balls.sum())
        s_runs, s_balls, s_wk = runs + k * u_econ / 6, balls + k, wk + k / u_sr
        s_avg, s_econ, s_sr = s_runs / s_wk, s_runs / s_balls * 6, s_balls / s_wk
        if kind == "t20":
            rating = u_econ / s_econ
        elif kind == "one":
            rating = (u_avg / s_avg) * (u_econ / s_econ)
        else:
            rating = (u_avg / s_avg) * (u_sr / s_sr)
        last = g.tail(5)
        rows.append(dict(player=p, spells=len(g), wickets=wk, runs=runs, balls=balls,
                         average=runs / wk if wk else np.nan, economy=runs / balls * 6, strike_rate=balls / wk if wk else np.nan,
                         rating=float(rating), new_ball=float((g.order <= 2).mean() * 100),
                         wpi=wk / len(g), last=" ".join(f"{int(a)}/{int(b)}" for a, b in zip(last.wickets, last.runs)),
                         last_wpi=float(last.wickets.mean())))
    return pd.DataFrame(rows, columns=BOWL_COLS)


def key_players(career, ids, team: str) -> dict:
    """Their key and weakest batters in the top 6 and bowlers, among the players they pick now (current_side) to bat and to bowl
    (whatfor.py; an all-rounder is in both), each judged on its whole record here (MIN_INNS innings, MIN_SPELLS spells)."""
    side = current_side(career, ids, team)
    names = list(side.player)
    bt = batters(career, ids, team, names)
    bw = bowlers(career, ids, team, names)
    top6 = set(side[side.pos <= 6].player)
    # (each by what they're in the side for: a batter who has bowled a few spells is never one of their best bowlers: 23 December)
    from .whatfor import only
    here = set(career.matches[career.matches.match_id.isin(set(ids))].section)
    bt = only(career, here, "bat", bt[bt.innings >= MIN_INNS]) if len(bt) else bt
    bw = only(career, here, "bowl", bw[bw.spells >= MIN_SPELLS]) if len(bw) else bw
    top = bt[bt.player.isin(top6)].sort_values("rating", ascending=False, kind="stable") if len(bt) else bt
    rest = bt[~bt.player.isin(top6)].sort_values("rating", ascending=False, kind="stable") if len(bt) else bt
    bw = bw.sort_values("rating", ascending=False, kind="stable") if len(bw) else bw
    n = len(top)
    key = top.head(min(3, max(1, (n + 1) // 2))) if n else top
    weak = top.iloc[len(key):].tail(2).iloc[::-1] if n > len(key) else top.iloc[0:0]
    weak = weak[weak.rating < 1.0] if len(weak) else weak
    nb = len(bw)
    best_bowl = bw.head(min(2, nb)) if nb else bw
    weak_bowl = bw.iloc[len(best_bowl):].tail(2).iloc[::-1] if nb > len(best_bowl) else bw.iloc[0:0]
    weak_bowl = weak_bowl[weak_bowl.rating < 1.0] if len(weak_bowl) else weak_bowl
    return dict(side=side, batters=bt, bowlers=bw, top=top, rest=rest, key=key, weak=weak, best_bowl=best_bowl,
                weak_bowl=weak_bowl)


# --------------------------------------------------------------------------- your players to watch
def must_prove(career, ids, me: str) -> pd.DataFrame:
    """Your players in the side now whose last series here was a poor one: a series mark under PROVE_MARK (Seasons →
    Series marks), or their last 5 innings or spells under half their usual."""
    from . import marks as MK
    side = current_side(career, ids, me)
    cols = ["player", "why", "mark", "series"]
    if side.empty:
        return pd.DataFrame(columns=cols)
    ids = set(ids)
    s = MK.series_marks(career)
    m = career.matches[career.matches.match_id.isin(ids)]
    keys = set(MK.series_key(m))
    s = s[(s.team == me) & s.series.isin(keys) & s.player.isin(set(side.player))]
    rows = []
    last = s.sort_values("end", kind="stable").groupby("player").tail(1).set_index("player") if len(s) else s
    bt = batters(career, ids, me, list(side.player))
    bw = bowlers(career, ids, me, list(side.player))
    bt = bt.set_index("player") if len(bt) else bt
    bw = bw.set_index("player") if len(bw) else bw
    from .whatfor import jobs
    job = jobs(career, set(m.section))        # (a bowler has to prove their bowling, a batter their batting)
    for p in side.player:
        why = []
        mark = float(last.loc[p, "mark"]) if p in getattr(last, "index", []) else None
        label = str(last.loc[p, "label"]) if mark is not None else ""
        if mark is not None and mark < PROVE_MARK and int(last.loc[p, "games"]) >= 2:
            why.append(f"marked {MK.said(mark)}/10 in {label} ({last.loc[p, 'line']})")
        if p in getattr(bt, "index", []) and bt.loc[p, "innings"] >= 10 and bt.loc[p, "pos"] <= 7 and job.get(p) != "bowl":
            r = bt.loc[p]
            if np.isfinite(r.average) and r.last_avg < LEAN * r.average:
                why.append(f"last 5 innings {r['last']} (averaging {r.last_avg:.1f}, usually {r.average:.1f})")
        if p in getattr(bw, "index", []) and bw.loc[p, "spells"] >= 10 and bw.loc[p, "wpi"] > 0 and job.get(p) != "bat":
            r = bw.loc[p]
            if r.last_wpi < LEAN * r.wpi:
                why.append(f"last 5 spells {r['last']} ({r.last_wpi:.1f} wickets a spell, usually {r.wpi:.1f})")
        if why:
            rows.append(dict(player=p, why="; ".join(why), mark=mark, series=label))
    return pd.DataFrame(rows, columns=cols)


# --------------------------------------------------------------------------- ideas
def collapses_and_tail(career, ids, team: str) -> dict:
    """How often they collapse (4 or more wickets for 30 runs or fewer) and how much their tail adds: runs from the
    fall of the 7th wicket to the end of the innings, theirs against everyone's, when bowled out."""
    from .extras import opponent_preview
    ids = set(ids)
    inn = begun_in(career)[begun_in(career).match_id.isin(ids)]
    fow = career.fow[career.fow.match_id.isin(ids)] if getattr(career, "fow", None) is not None else None
    out = dict(collapses=0, innings=int((inn.team == team).sum()), tail=None, tail_all=None, tail_n=0)
    try:
        out["collapses"] = int(opponent_preview(career, list(ids), team)["collapses"])
    except Exception as e:  # noqa: BLE001 - a side with no games here
        hidden.note(e, f"the match plan: {team}'s collapses")
    if fow is None or fow.empty:
        return out
    seven = fow[fow.wicket == 7].set_index(["match_id", "innings_no"]).score
    done = inn[inn.all_out].set_index(["match_id", "innings_no"])
    both = done.join(seven.rename("at7"), how="inner")
    both["added"] = both.runs - both.at7
    mine = both[both.team == team]
    out.update(tail=float(mine.added.mean()) if len(mine) else None, tail_all=float(both.added.mean()) if len(both) else None,
               tail_n=int(len(mine)))
    return out


def scorers(career, ids, team: str, players: list[str]) -> dict:
    """Their batters in the side now, fast scorers (strike rate 10% or more above the usual at their position) and
    anchors (10% or more below, with an average at least the usual)."""
    bt = batters(career, ids, team, players)
    if bt.empty:
        return dict(fast=bt, anchors=bt)
    bt = bt[(bt.innings >= MIN_INNS) & (bt.pos <= 7)]
    fast = bt[bt.sr >= 1.1 * bt.usual_sr].sort_values("sr", ascending=False, kind="stable")
    anchors = bt[(bt.sr <= 0.9 * bt.usual_sr) & (bt.average >= bt.usual_avg)].sort_values("average", ascending=False, kind="stable")
    return dict(fast=fast, anchors=anchors)


def _stand_avg(s) -> float | None:
    """What these stands average, as everywhere on the site (partnerships.by_wicket): their runs over the ones that were broken; None when none was. (Until 30 December this page took the
    runs a stand, so the same opening stand had two averages on two tabs.)"""
    broken = int((~s.unbroken.astype(bool)).sum()) if len(s) else 0
    return float(s.runs.sum()) / broken if broken else None


def openers(career, ids, team: str) -> dict:
    """Their openers both ways: the opening stand (their usual against everyone's, and their most used pair) and their
    new-ball bowlers (the first two on), with their figures in those spells."""
    from .partnerships import stands
    from .stillplaying import theirs
    ids = set(ids)
    now = theirs(career, ids, team)          # (a pair that stopped opening for them eight years ago was "their most used": only names still theirs)
    s = stands(career, ids)
    first = s[(s.wicket == 1)] if len(s) else s
    out = dict(stand=None, stand_all=None, pair=None, pair_n=0, pair_avg=None, new_ball=[])
    if len(first):
        mine = first[first.team == team] if "team" in first.columns else first.iloc[0:0]
        out.update(stand=_stand_avg(mine), stand_all=_stand_avg(first))
        named = mine[mine.known & mine.batter1.isin(now) & mine.batter2.isin(now)] if len(mine) else mine      # (a stand the scorecard can't name is no pair)
        if len(named):
            pairs = named.assign(pair=[" & ".join(sorted([str(a), str(b)])) for a, b in zip(named.batter1, named.batter2)])
            top = pairs.groupby("pair").runs.agg(["size", "sum"]).sort_values(["size", "sum"], ascending=False, kind="stable")
            out.update(pair=top.index[0], pair_n=int(top["size"].iloc[0]), pair_avg=_stand_avg(pairs[pairs.pair == top.index[0]]))
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
    w = w.assign(order=w.groupby(["match_id", "innings_no"]).cumcount() + 1)
    nb = w[(w.team == team) & (w.order <= 2) & w.player.isin(now)]
    for p, g in nb.groupby("player"):
        out["new_ball"].append(dict(player=p, spells=len(g), wickets=int(g.wickets.sum()),
                                    economy=float(g.runs.sum() / g.balls.sum() * 6) if g.balls.sum() else None))
    out["new_ball"].sort(key=lambda x: -x["spells"])
    out["new_ball"] = out["new_ball"][:3]
    return out


def bowl_at(career, ids, me: str, opp: str, their_batters: list[str], my_players: list[str]) -> list[dict]:
    """Who to bowl at whom: for each of their batters, the bowler of yours who has got them out most often anywhere in
    the career (twice or more, cheapest first), else your bowler who takes the most wickets of batters at that position
    here."""
    b = career.batting[career.batting.did_bat & career.batting.player.isin(their_batters) & career.batting.out
                       & career.batting.bowler.isin(my_players) & (career.batting.how_out != "run out")]
    got = b.groupby(["player", "bowler"]).agg(n=("runs", "size"), runs=("runs", "sum")).reset_index()
    ids = set(ids)
    here = career.batting[career.batting.match_id.isin(ids) & career.batting.out & (career.batting.how_out != "run out")
                          & career.batting.bowler.isin(my_players)]
    pos = career.batting[career.batting.match_id.isin(ids) & career.batting.player.isin(their_batters)
                         & career.batting.did_bat].groupby("player").position.median()
    out = []
    for p in their_batters:
        g = got[(got.player == p) & (got.n >= 2)].sort_values(["n", "runs"], ascending=[False, True])
        if len(g):
            r = g.iloc[0]
            out.append(dict(batter=p, bowler=r.bowler, why=f"has got them out {RL.duel_words(career, tuple(career.matches.match_id), p, r.bowler, their_batters)}", got=True))
            continue
        if p not in pos.index:
            continue
        lo, hi = (1, 3) if pos[p] <= 3 else (4, 7) if pos[p] <= 7 else (8, 11)
        x = here[here.position.between(lo, hi)].groupby("bowler").size().sort_values(ascending=False, kind="stable")
        if len(x):
            out.append(dict(batter=p, bowler=x.index[0], why=f"takes the most wickets of nos. {lo} to {hi} here ({int(x.iloc[0])})"))
    return out


def best_pairs(career, ids, team: str, players: list[str] | None = None) -> dict:
    """Your best opening pair (the most runs a stand, from 3 stands together) and best new-ball pair (the two
    bowlers first on together: wickets and economy in those innings, from 3 innings)."""
    from .partnerships import stands
    ids = set(ids)
    out = dict(opening=[], new_ball=[])
    s = stands(career, ids)
    if len(s) and "team" in s.columns:
        f = s[(s.wicket == 1) & (s.team == team)]
        if players is not None:
            f = f[f.batter1.isin(players) & f.batter2.isin(players)]
        if len(f):
            f = f.assign(pair=[" & ".join(sorted([str(a), str(b)])) for a, b in zip(f.batter1, f.batter2)])
            t = f.assign(broken=~f.unbroken.astype(bool)).groupby("pair").agg(size=("runs", "size"), runs=("runs", "sum"), broken=("broken", "sum"), max=("runs", "max"))
            t["mean"] = t.runs / t.broken.where(t.broken > 0)
            t = t[t["size"] >= 3].sort_values(["mean", "runs"], ascending=False, kind="stable", na_position="first")
            out["opening"] = [dict(pair=k, stands=int(r["size"]), average=float(r["mean"]) if r["mean"] == r["mean"] else None, runs=int(r["runs"]), best=int(r["max"]))
                              for k, r in t.head(3).iterrows()]
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
    w = w.assign(order=w.groupby(["match_id", "innings_no"]).cumcount() + 1)
    nb = w[(w.team == team) & (w.order <= 2)]
    if players is not None:
        nb = nb[nb.player.isin(players)]
    if len(nb):
        g = nb.groupby(["match_id", "innings_no"])
        both = g.filter(lambda x: len(x) == 2)
        if len(both):
            k = both.groupby(["match_id", "innings_no"]).agg(pair=("player", lambda x: " & ".join(sorted(x))),
                                                              wickets=("wickets", "sum"), runs=("runs", "sum"), balls=("balls", "sum"))
            t = k.groupby("pair").agg(innings=("wickets", "size"), wickets=("wickets", "sum"), runs=("runs", "sum"), balls=("balls", "sum"))
            t = t[t.innings >= 3]
            t["wpi"] = t.wickets / t.innings
            t["economy"] = t.runs / t.balls.replace(0, np.nan) * 6
            t = t.sort_values(["wpi", "economy"], ascending=[False, True])
            out["new_ball"] = [dict(pair=k_, innings=int(r.innings), wickets=int(r.wickets), wpi=float(r.wpi),
                                    economy=float(r.economy)) for k_, r in t.head(3).iterrows()]
    return out


# --------------------------------------------------------------------------- the series
def series_state(career, ids, me: str, opp: str, upcoming: pd.DataFrame | None = None) -> dict | None:
    """When the next match between them is part of a series: how it stands (wins each, drawn, games left), from the
    games of that series already played; else the last series between them, finished."""
    m = career.matches[career.matches.match_id.isin(set(ids))]
    both = m[((m.home == me) & (m.away == opp)) | ((m.home == opp) & (m.away == me))].sort_values(["date", "match_id"])
    sid = both.series_id.astype(object).fillna("").astype(str)
    both = both[sid != ""]
    if both.empty:
        return None
    last = both.iloc[-1]
    s = both[both.series_id == last.series_id]
    length = int(last.series_length) if pd.notna(last.series_length) else len(s)
    sw = series_winners(s)            # (a super-over win counts in a series)
    a, b_ = sw.count(me), sw.count(opp)
    drawn = int(len(s) - a - b_)
    left = max(length - len(s), 0)
    if a > b_:
        state = f"{me} lead {a}–{b_}" if left else f"{me} won the series {a}–{b_}"
    elif b_ > a:
        state = f"{opp} lead {b_}–{a}" if left else f"{opp} won the series {b_}–{a}"
    else:
        state = f"level at {a}–{b_}" if left else f"series drawn {a}–{b_}"
    return dict(series=str(last.series_id), played=len(s), length=length, left=left, mine=a, theirs=b_, drawn=drawn,
                state=state, live=bool(left), games=list(s.match_id))


# --------------------------------------------------------------------------- the suggested XI
def suggested_xi(career, ids, me: str, day=None) -> dict:
    """The eleven to pick for the next match: the side's last eleven here, with every change from the side as it is now
    (current_side: their last series, or last 5 games) that makes it stronger, one after the other until none does
    (knocking.changes: like for like, a keeper and enough bowlers kept). So it's never weaker than the last eleven by the
    site's own numbers (23 December: the old rule, everybody's plain record here, gave one 3.4 points of chance worse). Then
    put in batting order: the two who open most, the rest by their usual position; and the new-ball pair (who took it
    most and best). {xi, openers, new_ball, changes ([(who goes out, who comes in)]), last (that match), shape, none}.

    `day`: as it would have been before that day (a match already played), from the matches played before it only, in every
    competition; kept on disk, as such an answer never changes."""
    if day is not None:
        from . import asof
        from .keep import by_matches
        then = asof.before(career, day)
        known = set(then.matches.match_id)
        mine = [i for i in ids if i in known]
        return by_matches(career, "suggested_then", then.matches.match_id, lambda: suggested_xi(then, mine, me),
                          ("ccstats.matchplan", "ccstats.knocking", "ccstats.worth", "ccstats.scouting", "ccstats.stillplaying"), extra=(str(day), me, tuple(sorted(mine))))
    from . import knocking as KN
    from . import worth as W
    from .scouting import _keepers_in, keepers_for
    ids = set(ids)
    m = career.matches[career.matches.match_id.isin(ids) & ((career.matches.home == me) | (career.matches.away == me))]
    out = dict(xi=[], openers=[], new_ball=[], changes=[], last=None, shape={}, none="")
    if m.empty:
        out["none"] = f"{me} haven't played here yet."
        return out
    m = m.sort_values(["date", "match_id"])
    section = str(m.section.iloc[-1])
    now = current_side(career, ids, me)
    was = (W.xis(career, section, me, 1) or [[]])[-1]
    bench = [p for p in now.sort_values(["games", "pos"], ascending=[False, True], kind="stable").player if p not in was]
    was = was + bench[:11 - len(was)]            # (a scorecard that names fewer than eleven)
    names = KN.strongest(career, section, me, was, [p for p in bench if p not in was])
    out["changes"] = [(a, b) for a, b in zip(was, names) if a != b]
    out["last"] = str(m.match_id.iloc[-1])
    # their recent matches here: who has opened, bowled and kept
    recent = set(recent_games(career, ids, me))
    b = career.batting[career.batting.match_id.isin(recent) & (career.batting.team == me)]
    w = career.bowling[career.bowling.match_id.isin(recent) & (career.bowling.team == me) & (career.bowling.balls >= 12)]
    bt, bw = batters(career, ids, me, names), bowlers(career, ids, me, names)
    bt = bt.set_index("player") if len(bt) else pd.DataFrame(columns=["rating", "innings", "pos"])
    bw = bw.set_index("player") if len(bw) else pd.DataFrame(columns=["rating", "spells", "new_ball"])
    games, bowls = b.groupby("player").match_id.nunique(), set(w.player)
    bk = W.book(career, section)
    job = {p: KN.job_of(bk["u"], bk["rows"][p]) if p in bk["rows"] else "bat" for p in names}
    pos = lambda p: float(bt.loc[p, "pos"]) if p in bt.index else 11.0   # noqa: E731
    bowl_r = lambda p: float(bw.loc[p, "rating"]) if p in bw.index and bw.loc[p, "spells"] >= 2 else 0.0   # noqa: E731
    can = keepers_for(career, me)
    keepers = (_keepers_in(career, recent) | _keepers_in(career, ids)) & can & set(names) or can
    keeper = next(iter(sorted((p for p in names if p in keepers), key=lambda p: (-games.get(p, 0), job[p] == "bowl", p))), None)
    opened = b[b.position <= 2].groupby("player").size()
    # batting order: the two who open most (the one who opens most on strike), then by usual position
    first = sorted(names, key=lambda p: (-opened.get(p, 0), pos(p), p))[:2]
    xi = first + sorted((p for p in names if p not in first), key=lambda p: (pos(p), p))

    def role(p):
        what = "opener" if p in first else "" if p == keeper else {"bowl": "bowler", "both": "all-rounder"}.get(job[p], "batter, bowls too" if p in bowls else "batter")
        return ", ".join(x for x in (what, "keeps wicket" if p == keeper else "") if x)
    for i, p in enumerate(xi, 1):
        # (a bowler by their bowling alone, a batter by their batting alone: the owner's rule of 23 December)
        out["xi"].append(dict(no=i, player=p, role=role(p), games=int(games.get(p, 0)),
                              bat="" if job[p] == "bowl" else _bat_line(bt.loc[p] if p in bt.index else None, kind_of(career, ids)),
                              bowl="" if job[p] == "bat" else _bowl_line(bw.loc[p] if p in bw.index else None)))
    # new ball: of the bowlers picked, the two who took it most, then by rating
    nb = sorted([p for p in xi if p in bw.index], key=lambda p: (-float(bw.loc[p, "new_ball"]) * min(1, bw.loc[p, "spells"] / 5), -bowl_r(p), p))[:2]
    out["openers"] = first
    out["new_ball"] = [dict(player=p, share=float(bw.loc[p, "new_ball"]), spells=int(bw.loc[p, "spells"])) for p in nb]
    out["shape"] = dict(bowlers=sum(1 for p in xi if p in bowls or job[p] != "bat"), keeper=bool(keeper), matches=len(recent))
    return out


def recent_games(career, ids, team: str) -> list[str]:
    """The side's last two series here, or its last 10 games where they aren't played in series."""
    from .marks import series_key
    m = career.matches[career.matches.match_id.isin(set(ids)) & ((career.matches.home == team) | (career.matches.away == team))].sort_values(["date", "match_id"])
    if m.empty:
        return []
    if str(m.series_id.astype(object).fillna("").iloc[-1]):
        key = series_key(m)
        return list(m[key.isin(list(dict.fromkeys(key[::-1]))[:2])].match_id)
    return list(m.match_id.tail(10))


def _bat_line(r, kind: str) -> str:
    if r is None or not r.innings:
        return ""
    avg = f"at {r.average:.1f}" if np.isfinite(r.average) else "never out"
    return f"{counted(r.runs, 'run')} {avg}" + ("" if kind == "multi" or not np.isfinite(r.sr) else f", SR {r.sr:.0f}")


def _bowl_line(r) -> str:
    if r is None:
        return ""
    return f"{counted(r.wickets, 'wkt')}, econ {r.economy:.2f}"


# --------------------------------------------------------------------------- how the plan went
EARLY = {"t20": 15, "one": 20, "multi": 25}   # a batter "got early": out for fewer than this


def plan_review(career, match_id: str, team: str, fit_for=None) -> dict | None:
    """_plan_review, kept with the career until its matches change (the Inbox's "How the plan went" and Insights'
    prediction record ask for the same matches; each takes about a second)."""
    if not hasattr(career, "matches"):
        return _plan_review(career, match_id, team, fit_for)
    from .keep import on_career
    return on_career(career, ("plan_review", match_id, team, fit_for is None),
                     lambda: _kept_review(career, match_id, team, fit_for))


def _kept_review(career, match_id: str, team: str, fit_for=None) -> dict | None:
    """_plan_review, kept on disk too under all it rests on (24 December: after every new match each of the last five games in every competition was looked back on
    again, 16 seconds of one page): the match itself, every match before that day in every competition (the plan is worked out on the career as it stood that morning), and
    the games the score to aim for is learnt from (aim.rests_on: a `fit_for` that can't say is never kept). Nothing played later is in it, so a new match needs its own
    look back only, not its whole competition's again."""
    from . import keep as KEEP
    m = career.matches
    at = m[m.match_id == match_id]
    says = getattr(fit_for, "rests_on", None)
    if at.empty or (fit_for is not None and says is None):
        return _plan_review(career, match_id, team, fit_for)
    from .aim import LENGTH
    r = at.iloc[0]
    fit = "" if fit_for is None or KIND.get(r.format, "t20") == "multi" else says(LENGTH.get(r.format, "t20"))
    return KEEP.by_matches(career, "plan_review", [match_id], lambda: _plan_review(career, match_id, team, fit_for), ("ccstats.matchplan", "ccstats.marks", "ccstats.whatfor"),
                           extra=(match_id, team, fit_for is None, fit, KEEP.set_print(career, m.match_id[m.date < r.date])))


def _plan_review(career, match_id: str, team: str, fit_for=None) -> dict | None:
    """After a match: the match plan as it would have looked before it (worked out again from that competition's
    earlier games only) against what happened. Each point says what the plan said and how it went, marked ✓ (went the
    plan's way), ✗ (didn't) or · (no call to judge). `fit_for(length)` hands over the score-to-aim fit (the one curve
    of totals against wins is learned from every game of that length). None when there were too few games before it
    (fewer than 3 of the competition, or the side's first game here)."""
    mm = career.matches.set_index("match_id")
    if match_id not in mm.index:
        return None
    r = mm.loc[match_id]
    if team not in (r.home, r.away) or r.result_type == "no result":
        return None
    opp = r.away if r.home == team else r.home
    m = career.matches
    before = m[(m.section == r.section) & (m.date < r.date)]
    mine_before = before[(before.home == team) | (before.away == team)]
    if len(before) < 3 or mine_before.empty:
        return None
    ids = list(before.match_id)
    kind = KIND.get(r.format, "t20")
    venue = "neutral" if bool(r.neutral) else "home" if r.home == team else "away"
    # what the plan said is worked out on the competition as it stood that morning: on the whole career, whose series marks and jobs know what came after, "had to prove
    # themselves" named other players than the plan had (25 December: in 7 of 12 matches looked back at)
    from . import asof
    from .stillplaying import theirs
    then = asof.before(career, r.date, r.section)
    points: list[dict] = []
    res = "won" if r.winner == team else "lost" if r.winner == opp else "drawn" if r.result_type == "draw" else "tied"

    def point(what: str, said: str, went: str, mark: str, tip: str = ""):
        points.append(dict(what=what, said=said, went=went, mark=mark, tip=tip))

    def nemesis(p: str) -> str:
        """Your bowlers who have got `p` out most here before this match (the owner, 18 December: "how can I improve
        it"), as words."""
        bb = of_player(career, "batting", p, set(ids), only="out")
        mine_bowlers = theirs(career, ids, team)          # (whoever is still yours: "have them ready" named a bowler six years gone)
        n = bb[bb.bowler.isin(mine_bowlers)].bowler.value_counts().head(2)
        if len(n):
            return (f"Your bowlers who have got {p} out most here: "
                    + ", ".join(f"{b} ({often(k)})" for b, k in n.items())
                    + f": have them ready when {p} comes in.")
        inns = career.batting[career.batting.match_id.isin(set(ids)) & (career.batting.player == p)
                              & career.batting.did_bat & (career.batting.opposition == team)]
        outs = int(inns.out.sum())
        return (f"None of the bowlers you have now has got {p} out here yet" + (f": {p} averages {inns.runs.sum() / outs:.0f} against you."
                                                                     if outs else "."))

    # the toss
    t = toss(then, ids, team, opp)[venue]
    bf = r.batted_first == team
    if t["call"] == "either":
        point("Toss", "Too early to say." if t["early"] else "Either way: no clear edge.", f"{team} {'batted' if bf else 'bowled'} first and {res}.", "·")
    else:
        followed = (t["call"] == "bat") == bf
        call = "Bat first" if t["call"] == "bat" else "Bowl first"
        g = t.get("ground", {})
        tip = ""
        if followed and res == "lost":
            tip = (f"The call leaned {counted(abs(t['lean']), 'point')} toward {'batting' if t['call'] == 'bat' else 'bowling'} first "
                   f"(your record, theirs" + (f", and these grounds, where batting first won {g['pct']:.0f}% of {g['played']}"
                                              if g.get("pct") is not None else "") + "). One loss doesn't overturn it; "
                   "if the toss call keeps failing (How your plans have gone, in Opponent preview), go the other way.")
        elif not followed and res == "lost":
            tip = f"Not as the plan said, and {team} lost: next time, {call.lower()}."
        point("Toss", f"{call}.", f"{team} {'batted' if bf else 'bowled'} first ({'as the plan said' if followed else 'not as the plan said'}) "
                                  f"and {res}.", "✓" if followed and res == "won" else "✗" if followed and res == "lost" else "·", tip)
    # the score to make / keep them to
    inn = begun(of_match(career, "innings", match_id))
    first = inn[inn.innings_no == 1]
    total = int(first.runs.iloc[0]) if len(first) else None
    first_bat = career.batting[(career.batting.match_id == match_id) & (career.batting.innings_no == 1)
                               & career.batting.did_bat].sort_values("position", kind="stable")

    def short_tip(target: int) -> str:
        """Batting first and short: how the innings went (the owner, 18 December: "how can I improve it")."""
        top = first_bat.head(3)
        best = first_bat.sort_values("runs", ascending=False, kind="stable").head(1)
        tops = ", ".join(f"{x.player} {int(x.runs)}{'' if x.out else '*'}" for x in top.itertuples())
        # (against what the top three and the rest usually make of such a score here: "did their share" was said of 7, 38 and 6 in a chase of 184, 30 December)
        b = career.batting[career.batting.match_id.isin(set(ids)) & career.batting.did_bat]
        share = b.runs[b.position <= 3].sum() / max(b.runs.sum(), 1)
        want, made = target * share, float(top.runs.sum())
        a, z = want - made, (target - want) - (total - made)
        start = (f" The start cost you: the top three usually make about {want:.0f} of {target:,} here." if a >= 1.5 * max(z, 1) else
                 " The top three did their share: the middle and lower order were short." if z >= 1.5 * max(a, 1) else
                 f" Short all the way down: the top three usually make about {want:.0f} of {target:,} here, the rest {target - want:.0f}.")
        return (f"{target - total:,} short of {target:,}. The top three: {tops}."
                + (f" {best.player.iloc[0]} top-scored with {int(best.runs.iloc[0])}." if len(best) else "") + start)

    k = key_players(then, ids, opp)
    judged_bat = set(k["key"].player) | set(k["weak"].player)

    def over_tip(limit: int) -> str:
        """Bowling first and they made too many: who did it, and who of yours gets them out (unless that batter is
        one of the plan's, whose own row says so)."""
        best = first_bat.sort_values("runs", ascending=False, kind="stable").head(1)
        how = f"{total - limit:,} over the {limit:,}" if limit >= 1 else "You'd be second favourite chasing anything against them"
        if best.empty:
            return f"{how}."
        p, runs = best.player.iloc[0], int(best.runs.iloc[0])
        return (f"{how}: {p} made {runs}"
                + (" (one of the batters the plan named: see that call)." if p in judged_bat else ". " + nemesis(p)))
    if total is not None:
        if kind == "multi":
            s = scores_multi(then, ids, team, opp)[venue]
            if bf and s["won_with"] is not None:
                ok = total >= s["won_with"]
                point("Score to make", f"About {s['won_with']:,.0f} in the first innings (what won batting first there).",
                      f"{team} made {total:,}.", "✓" if ok else "✗", "" if ok else short_tip(int(round(s["won_with"]))))
            elif not bf and s["lost_with"] is not None:
                ok = total <= s["lost_with"]
                point("Total to keep them to", f"Under {s['lost_with']:,.0f} in their first innings.", f"{opp} made {total:,}.",
                      "✓" if ok else "✗", "" if ok else over_tip(int(round(s["lost_with"]))))
        elif fit_for is not None:
            from . import aim as AIM
            sl = scores_limited(fit_for(AIM.LENGTH.get(r.format, "t20")), r.section, team, opp).get(venue)
            if sl:
                if bf:
                    ok = total >= sl["even"]
                    point("Score to make", f"{AIM.to_make(sl['even'], sl['seventy'])}.",
                          f"{team} made {total:,}.", "✓" if ok else "✗", "" if ok else short_tip(int(sl["even"])))
                else:
                    ok = total < sl["keep_even"]
                    point("Total to keep them to", f"{AIM.to_keep(sl['keep_even'], sl['keep_seventy']).capitalize()}.",
                          f"{opp} made {total:,}.", "✓" if ok else "✗", "" if ok else over_tip(int(sl["keep_even"])))
    # their batters to get early, and their weakest
    bar = EARLY[kind]
    b = of_match(career, "batting", match_id, did_bat=True)

    def scores_of(p):
        x = b[b.player == p]
        return x, " & ".join(f"{int(v)}{'' if o else '*'}" for v, o in zip(x.runs, x.out))
    for label, d, want in (("Their key batters", k["key"], "early"), ("Their weakest batters", k["weak"], "early")):
        for p in d.player:
            x, said = scores_of(p)
            if x.empty:
                point(label, f"Get {p} {want}.", f"{p} didn't bat (or didn't play).", "·")
                continue
            # judged on the whole match against the bar for each innings (a two-innings batter has two chances to
            # hurt you and two to be got, so 171 & 8 failed, 12 & 29 worked; one innings: out under the bar worked,
            # twice the bar failed)
            n, runs = len(x), int(x.runs.sum())
            got = bool(x.out.all()) and runs < bar * n
            failed = not got and runs >= 2 * bar * n
            point(label, f"Get {p} early.", f"{p} made {said}.", "✓" if got else "✗" if failed else "·",
                  nemesis(p) if failed else "")
    # your players who had to prove themselves
    pr = must_prove(then, ids, team)
    w = of_match(career, "bowling", match_id, balls=ANY)
    for p in pr.player:
        x, said = scores_of(p)
        y = w[w.player == p]
        if x.empty and y.empty:
            point("Had to prove themselves", f"{p}.", f"{p} didn't play.", "·")
            continue
        bits = ([f"made {said}"] if len(x) else []) + ([f"took {int(y.wickets.sum())}/{int(y.runs.sum())}"] if len(y) else [])
        good = (len(x) and x.runs.max() >= 2 * bar) or (len(y) and y.wickets.sum() >= (3 if kind != "multi" else 4))
        # a low score not out (a few at the end, or the chase won) isn't a failure; it needs an innings out under the
        # bar and nothing better, and no wicket from any bowling
        bad = (not good and len(x) > 0 and bool((x.out & (x.runs < bar)).any()) and x.runs.max() < bar
               and (len(y) == 0 or y.wickets.sum() == 0)) or (not good and len(x) == 0 and len(y) > 0 and y.wickets.sum() == 0)
        point("Had to prove themselves", f"{p}.", f"{p} {' and '.join(bits)}.", "✓" if good else "✗" if bad else "·",
              (f"{p} didn't take the chance. My team → Scouting lists who could come in." if bad else ""))
    # the suggested XI against the side picked
    xi = suggested_xi(career, ids, team, day=r.date)
    if xi["xi"]:
        picked = set(of_match(career, "batting", match_id, team=team).player)
        same = [x["player"] for x in xi["xi"] if x["player"] in picked]
        point("Suggested XI", f"{', '.join(x['player'] for x in xi['xi'])}.", f"{len(same)} of the 11 played.", "·")
    judged = [p for p in points if p["mark"] != "·"]
    hits = sum(p["mark"] == "✓" for p in judged)
    return dict(match_id=match_id, team=team, opp=opp, result=res, venue=venue, points=points, hits=hits, judged=len(judged),
                line=(f"The one call the plan made {'went' if hits else 'did not go'} its way" if len(judged) == 1 else f"{hits} of {len(judged)} calls the plan made went its way" if judged
                      else "No call of the plan to judge")
                + f"; {team} {res}.")


# --------------------------------------------------------------------------- how your plans have gone (18 December)
PLAN_RECORD_GAMES = 5
PLAN_TIPS = 4
# what to do about a kind of call that has failed more often than it worked
PLAN_ADVICE = {
    "Toss": "the toss call has gone wrong more often than right here: try the other call.",
    "Score to make": "your totals batting first keep falling short of what wins here: bat deeper, or aim higher from the start.",
    "Total to keep them to": "they keep making more than the total that wins here: an extra bowler, or your best bowlers at their best batters.",
    "Their key batters": "their best batters keep making big scores: open the bowling at them with the bowlers who have got them out before (the tips below).",
    "Their weakest batters": "even their weaker batters keep getting runs: attack them early rather than wait for the mistake.",
    "Had to prove themselves": "the players who had to prove themselves keep failing: time to look at others (My team → Scouting).",
}
PLAN_KINDS = ["Toss", "Score to make", "Total to keep them to", "Their key batters", "Their weakest batters",
              "Had to prove themselves"]


def plans_record(career, ids, team: str, fit_for=None, last: int = PLAN_RECORD_GAMES) -> dict | None:
    """The owner, 18 December: "make it like I can click and find which plans worked and which failed and how can I
    improve it". The side's last `last` games here, each plan against what happened (plan_review: the same games
    the Inbox's "How the plan went" judges): each game's calls, the record for each kind of call (worked, failed), and
    the things to change (the newest failed call's tip of each kind, the kinds failing most first). None when
    there's nothing to judge."""
    m = career.matches[career.matches.match_id.isin(set(ids)) & ((career.matches.home == team) | (career.matches.away == team))]
    m = m[m.result_type != "no result"].sort_values(["date", "match_id"]).tail(last)
    games, kinds, failed_tips = [], {k: [0, 0] for k in PLAN_KINDS}, {k: [] for k in PLAN_KINDS}
    for r in m.iloc[::-1].itertuples():
        pv = plan_review(career, r.match_id, team, fit_for)
        if not pv or not pv["judged"]:
            continue
        games.append(dict(match_id=r.match_id, date=on_day(r.date), opp=pv["opp"], result=pv["result"],
                          hits=pv["hits"], judged=pv["judged"],
                          worked=[p["what"] for p in pv["points"] if p["mark"] == "✓"],
                          failed=[p["what"] for p in pv["points"] if p["mark"] == "✗"]))
        when = f"v {pv['opp']}, {on_day(r.date)}"
        flat = []
        for p in pv["points"]:
            if p["what"] in kinds and p["mark"] in ("✓", "✗"):
                kinds[p["what"]][0 if p["mark"] == "✓" else 1] += 1
            if p["mark"] == "✗" and p.get("tip") and p["what"] in kinds:
                flat.append(p)
        # the players who didn't take their chance in one game: one line, not one each
        proved = [p for p in flat if p["what"] == "Had to prove themselves"]
        if proved:
            names = [p["said"].rstrip(".") for p in proved]
            failed_tips["Had to prove themselves"].append(dict(
                what="Had to prove themselves", when=when,
                tip=f"{_and(names)} didn't take the chance. My team → Scouting lists who could come in."))
        for p in flat:
            if p["what"] != "Had to prove themselves":
                failed_tips[p["what"]].append(dict(what=p["what"], when=when, tip=p["tip"]))
    if not games:
        return None
    rows = [dict(what=k, worked=v[0], failed=v[1]) for k, v in kinds.items() if v[0] + v[1]]
    weakest = sorted((r for r in rows if r["failed"] > r["worked"]), key=lambda r: r["worked"] - r["failed"])
    # the things to change: the newest tip of each kind that failed, the kinds failing most first (one each, so a game
    # where three things went wrong doesn't crowd out the rest)
    order = sorted((r for r in rows if r["failed"]), key=lambda r: (r["worked"] - r["failed"], PLAN_KINDS.index(r["what"])))
    tips = [failed_tips[r["what"]][0] for r in order if failed_tips[r["what"]]][:PLAN_TIPS]
    return dict(games=games, kinds=rows, tips=tips,
                weakest=[dict(what=r["what"], failed=r["failed"], of=r["worked"] + r["failed"], advice=PLAN_ADVICE[r["what"]])
                         for r in weakest[:2]])


def _and(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
