"""Players at the moments that matter (the stage 2 fix round's picked ideas, 13 November):

- big-match players: each player in finals, semi-finals, qualifiers, eliminators and every other knockout, and in
  series deciders (level with one to play), against their ordinary games; shown once a player has 3 such games;
- record by country: each player's runs and wickets in each host (the home side's country for a national side, the
  home side's ground otherwise), neutral grounds a row of their own;
- bounce-back: how a player does in the game after a poor one (batting: a duck or under 10; bowling: no wicket for 30
  runs or more), against their usual; shown once they have had 3 poor games;
- danger men: a team's three players with the most impact points (the Season review's MVP points) in a season, each
  with their last five innings or spells.

Everything from the scorecards; each format and competition apart (the caller passes the matches of one)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bygroup import of_matches, of_player
from . import teamplay as TP

BIG_MIN = 3       # big games a player needs before their big-match record shows
BOUNCE_MIN = 3    # poor games a player needs before their bounce-back shows
LOW = 10          # under this (or a duck) is a poor innings
DEAR = 30         # no wicket for this many runs or more is a poor spell


def big_match_ids(career, ids) -> set:
    """The big games among these matches: every knockout (finals, semi-finals, qualifiers, eliminators, quarter-finals)
    and every series decider."""
    m = career.matches[career.matches.match_id.isin(ids)]
    big = set(m[m.knockout].match_id)
    s = TP.series_games(career, ids)
    if len(s):
        big |= set(s[s.decider].match_id)
    return big


def _bat(b: pd.DataFrame) -> dict:
    inns, runs, outs, balls = len(b), int(b.runs.sum()), int(b.out.sum()), int(b.balls.sum())
    return dict(innings=inns, runs=runs, outs=outs, balls=balls, average=runs / outs if outs else None,
                strike_rate=runs / balls * 100 if balls else None)


def _bowl(w: pd.DataFrame) -> dict:
    wk, runs, balls = int(w.wickets.sum()), int(w.runs.sum()), int(w.balls.sum())
    return dict(spells=len(w), wickets=wk, runs=runs, balls=balls, average=runs / wk if wk else None,
                economy=runs / balls * 6 if balls else None)


def _who_played(career, ids, players=None) -> pd.DataFrame:
    """Everybody's rows of the batting in these matches (one for each innings, batted or not), or only these players'."""
    if players is not None and len(set(players)) == 1:
        return of_player(career, "batting", next(iter(players)), ids)
    xi = career.batting[career.batting.match_id.isin(ids)]
    return xi if players is None else xi[xi.player.isin(set(players))]


def big_match(career, ids, players=None, team: str = "", big: set | None = None) -> pd.DataFrame:
    """One row per player with BIG_MIN or more big games here: big games and ordinary games, batting and bowling in
    each (runs, average, strike rate; wickets, average, economy). `players` / `team` narrow it down; `big`, the big
    games if already worked out."""
    cols = ["player", "team", "big", "ordinary", "big_bat", "ord_bat", "big_bowl", "ord_bowl"]
    big = big_match_ids(career, ids) if big is None else big
    xi = _who_played(career, ids, players)
    if team:
        xi = xi[xi.team == team]
    rows = []
    for (p, t), g in xi.groupby(["player", "team"]):
        mids = set(g.match_id)
        b_ids = mids & big
        if len(b_ids) < BIG_MIN:
            continue
        o_ids = mids - big
        bat = g[g.did_bat]
        w = of_player(career, "bowling", p, mids)
        w = w[w.team == t]
        rows.append(dict(player=p, team=t, big=len(b_ids), ordinary=len(o_ids),
                         big_bat=_bat(bat[bat.match_id.isin(b_ids)]), ord_bat=_bat(bat[bat.match_id.isin(o_ids)]),
                         big_bowl=_bowl(w[w.match_id.isin(b_ids)]), ord_bowl=_bowl(w[w.match_id.isin(o_ids)])))
    d = pd.DataFrame(rows, columns=cols)
    return d.sort_values(["big", "player"], ascending=[False, True]).reset_index(drop=True)


def host_of(career) -> pd.Series:
    """Match id -> where it was played: the home side (a national side is its country); for a neutral game, the
    tournament's hosts when they were picked ("South Africa", or "South Africa & Zimbabwe" for co-hosts: ccstats/hosts.py),
    else "" (a neutral ground)."""
    from .keep import on_career

    def make():
        m = career.matches
        neutral_at = m["hosted_in"].fillna("") if "hosted_in" in m else ""
        return pd.Series(np.where(m.neutral.astype(bool), neutral_at, m.home), index=m.match_id)
    return on_career(career, ("host_of",), make)


def _sum_bat(runs, outs, balls) -> dict:
    """`_bat` from plain numbers."""
    r, o, b = int(sum(runs)), int(sum(outs)), int(sum(balls))
    return dict(innings=len(runs), runs=r, outs=o, balls=b, average=r / o if o else None, strike_rate=r / b * 100 if b else None)


def _sum_bowl(wickets, runs, balls) -> dict:
    """`_bowl` from plain numbers."""
    k, r, b = int(sum(wickets)), int(sum(runs)), int(sum(balls))
    return dict(spells=len(runs), wickets=k, runs=r, balls=b, average=r / k if k else None, economy=r / b * 6 if b else None)


def by_host(career, ids, players=None, team: str = "") -> pd.DataFrame:
    """One row per player and host: matches, batting and bowling there (host "" is neutral grounds), most matches
    first."""
    cols = ["player", "team", "host", "matches", "bat", "bowl"]
    xi = _who_played(career, ids, players)
    if team:
        xi = xi[xi.team == team]
    if xi.empty:
        return pd.DataFrame(columns=cols)
    from .keep import on_career
    host = on_career(career, ("host_at",), lambda: host_of(career).to_dict())
    # (in plain lists: 24 December; {(player, side, host): [their matches, runs, outs, balls, wickets, runs given, balls bowled]})
    at: dict = {}
    for mid, p, t, did, r, o, b in zip(*(xi[c].tolist() for c in ("match_id", "player", "team", "did_bat", "runs", "out", "balls"))):
        x = at.setdefault((p, t, host[mid]), (set(), [], [], [], [], [], []))
        x[0].add(mid)
        if did:
            x[1].append(r), x[2].append(o), x[3].append(b)   # noqa: E702
    names, here = {p for p, _, _ in at}, set(xi.match_id)
    w = of_player(career, "bowling", next(iter(names)), here) if len(names) == 1 else career.bowling[career.bowling.match_id.isin(here) & career.bowling.player.isin(names)]
    for mid, p, t, k, r, b in zip(*(w[c].tolist() for c in ("match_id", "player", "team", "wickets", "runs", "balls"))):
        x = at.get((p, t, host[mid]))
        if x is not None:
            x[4].append(k), x[5].append(r), x[6].append(b)   # noqa: E702
    rows = [dict(player=p, team=t, host=h, matches=len(x[0]), bat=_sum_bat(*x[1:4]), bowl=_sum_bowl(*x[4:])) for (p, t, h), x in sorted(at.items(), key=lambda q: q[0])]
    d = pd.DataFrame(rows, columns=cols)
    return d.sort_values(["player", "matches", "host"], ascending=[True, False, True]).reset_index(drop=True)


def bounce_back(career, ids, player: str) -> dict:
    """After a poor game (a duck or under 10 with the bat; no wicket for 30+ with the ball), the next game's figures
    against the player's usual: all of it, both innings of a Test (only its first was counted until 25 December, under
    the words "their next game brought"). Each part shows from BOUNCE_MIN such games (`followed`), the next game being
    their next one here that they batted (or bowled) in. In several competitions together the usual is each one's own, as often as they got out (or took a wicket) there
    in those next games (`mixed`): a T20 player's Test runs made every T20 after a duck look a failure too (31 December)."""
    date, section = of_matches(career, "date"), of_matches(career, "section")
    out = {}

    def after(rows: list, poor) -> tuple[int, list, int]:
        """(how many poor ones, what they did in the next game after each, how many games that is): `rows`, the earliest first, each beginning with (date, match, innings)."""
        bad = [poor(x) for x in rows]
        games = _next_games([x[1] for x in rows], bad)
        return sum(bad), [x for x in rows if x[1] in games], len(games)

    def usual(rows: list, then: list, add, per: int) -> dict:
        """`add` of all their rows; with several competitions, its average set to each one's own (`per`: the column that counts what an average is per)."""
        u, by = add(*([x[k] for x in rows] for k in (4, 5, 6))), {}
        for x in rows:
            by.setdefault(section[x[1]], []).append(x)
        if len(by) < 2:
            return dict(u, mixed=False)
        own = {s: add(*([x[k] for x in g] for k in (4, 5, 6)))["average"] for s, g in by.items()}
        for much in (lambda x: float(x[per]), lambda x: 1.0):          # (never out in them: by how many innings)
            w: dict = {}
            for x in then:
                if own[section[x[1]]] is not None:
                    w[section[x[1]]] = w.get(section[x[1]], 0.0) + much(x)
            if sum(w.values()) > 0:
                return dict(u, mixed=True, average=sum(k * own[s] for s, k in w.items()) / sum(w.values()))
        return dict(u, mixed=True, average=None)
    b = of_player(career, "batting", player, ids, only="did_bat")
    b = sorted((date[i], i, n, at, r, o, k) for at, (i, n, r, o, k) in enumerate(zip(*(b[c].tolist() for c in ("match_id", "innings_no", "runs", "out", "balls")))))
    n, then, games = after(b, lambda x: x[4] < LOW and x[5])          # out for a duck or under 10 (a not-out 4* is no failure)
    out["bat"] = dict(poor=n, followed=games, after=_sum_bat(*([x[k] for x in then] for k in (4, 5, 6))), usual=usual(b, then, _sum_bat, 5),
                      shown=games >= BOUNCE_MIN, games=[dict(id=x[1], runs=int(x[4]), out=bool(x[5])) for x in then])
    w = of_player(career, "bowling", player, ids, only="balls")
    w = sorted((date[i], i, n, at, k, r, b_) for at, (i, n, k, r, b_) in enumerate(zip(*(w[c].tolist() for c in ("match_id", "innings_no", "wickets", "runs", "balls")))))
    n, then, games = after(w, lambda x: x[4] == 0 and x[5] >= DEAR)
    out["bowl"] = dict(poor=n, followed=games, after=_sum_bowl(*([x[k] for x in then] for k in (4, 5, 6))), usual=usual(w, then, _sum_bowl, 4),
                       shown=games >= BOUNCE_MIN, games=[dict(id=x[1], wickets=int(x[4]), runs=int(x[5])) for x in then])
    return out


def _next_games(mids: list, poor: list) -> set:
    """The matches straight after one with a poor row in it (`mids`: the rows' matches, in the order played): a Test's second innings is the same game,
    not the one after."""
    games = list(dict.fromkeys(mids))
    bad = {m for m, p in zip(mids, poor) if p}
    return {b for a, b in zip(games, games[1:]) if a in bad}


def danger_men(career, section: str, season: str, team: str, n: int = 3) -> list[dict]:
    """The team's `n` players with the most impact points in this section and season (the MVP points of Season
    review), each with their points, matches, the side of the game the points came from, and their last five innings
    and spells in the section (to the end of that season)."""
    from .mvp import season_mvp
    mv = season_mvp(career, section, season)
    mv = mv[mv.team == team].head(n)
    if mv.empty:
        return []
    m = career.matches
    sec = m[m.section == section]
    end = sec[sec.season == season].date.max()
    ids = set(sec[sec.date <= end].match_id)
    date = m.set_index("match_id").date
    opp_of = {r.match_id: (r.away if r.home == team else r.home) for r in sec.itertuples()}
    out = []
    for r in mv.itertuples():
        b = career.batting[career.batting.match_id.isin(ids) & (career.batting.player == r.player)
                           & (career.batting.team == team) & career.batting.did_bat]
        b = b.assign(date=b.match_id.map(date)).sort_values(["date", "match_id", "innings_no"]).tail(5)
        w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.player == r.player)
                           & (career.bowling.team == team) & (career.bowling.balls > 0)]
        w = w.assign(date=w.match_id.map(date)).sort_values(["date", "match_id", "innings_no"]).tail(5)
        role = "bat" if r.batting >= 2 * max(r.bowling, 0) else "bowl" if r.bowling >= 2 * max(r.batting, 0) else "both"
        out.append(dict(player=r.player, points=float(r.points), matches=int(r.matches), batting=float(r.batting),
                        bowling=float(r.bowling), role=role,
                        innings=[dict(id=x.match_id, date=x.date, opp=opp_of.get(x.match_id, ""), runs=int(x.runs),
                                      balls=int(x.balls), out=bool(x.out)) for x in b.itertuples()],
                        spells=[dict(id=x.match_id, date=x.date, opp=opp_of.get(x.match_id, ""), wickets=int(x.wickets),
                                     runs=int(x.runs), balls=int(x.balls)) for x in w.itertuples()]))
    return out
