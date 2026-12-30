"""The picked charts about a side (the owner's picks of 23 December, design/chart-ideas/README.md): the sums under them. The words are
server/teamlook.py's. The honours board (21E): the best batters and bowlers with their last five innings; a side against the average side
(33, 37); wins to expect and wins that came (34B); the innings stand by stand (35E); who did the side's work (36F)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import partnerships as PS
from .stats import begun_in, KIND, bars_for

BIG, GOOD = {"t20": 50, "one": 100, "multi": 100}, {"t20": 30, "one": 50, "multi": 50}      # a score in gold, and one in blue
GOOD_HAUL = 3                                                                                 # wickets in blue (gold: a haul that makes the headlines)


def kinds_of(career, ids) -> pd.Series:
    """{match: "multi" / "one" / "t20"} for these matches."""
    m = career.matches[career.matches.match_id.isin(set(ids))]
    return m.set_index("match_id").format.map(KIND).fillna("t20")


def honours(career, ids, team: str, top: int = 6, last: int = 5) -> dict:
    """{bat, bowl, runs, wickets}: the side's `top` run-scorers and wicket-takers in these matches (most first; level on them, the better
    average first), each with the average, the strike rate or economy, how many big scores or hauls (a hundred, or a fifty in a T20; five
    wickets, or four in a T20) and the last innings, the oldest first: [runs or wickets, not out, 2 big / 1 good / 0]."""
    kind, when = kinds_of(career, ids), career.matches.set_index("match_id").date
    b = career.batting[career.batting.match_id.isin(kind.index) & (career.batting.team == team) & career.batting.did_bat]
    w = career.bowling[career.bowling.match_id.isin(kind.index) & (career.bowling.team == team) & (career.bowling.balls > 0)]
    out = dict(bat=[], bowl=[], runs=int(b.runs.sum()), wickets=int(w.wickets.sum()))
    order = lambda d: d.assign(when=d.match_id.map(when), kind=d.match_id.map(kind)).sort_values(["when", "match_id", "innings_no"], kind="stable")   # noqa: E731
    if len(b):
        g = b.groupby("player").agg(runs=("runs", "sum"), outs=("out", "sum"), balls=("balls", "sum"), innings=("runs", "size"))
        g["average"] = g.runs / g.outs.replace(0, np.nan)
        g = g[g.runs > 0].reset_index().sort_values(["runs", "average", "player"], ascending=[False, False, True], kind="stable").head(top)
        d = order(b[b.player.isin(g.player)]) if len(g) else b.assign(kind="", mark=0).head(0)            # (a side that hasn't made a run, or taken a wicket, yet)
        if len(d):
            d["mark"] = (d.runs >= d.kind.map(BIG)).astype(int) + (d.runs >= d.kind.map(GOOD)).astype(int)
        by = {p: x for p, x in d.groupby("player")}
        for r in g.itertuples():
            x = by[r.player]
            out["bat"].append(dict(player=r.player, runs=int(r.runs), innings=int(r.innings), average=None if pd.isna(r.average) else float(r.average),
                                   rate=float(r.runs / r.balls * 100) if r.balls else None, big=int((x.mark == 2).sum()),
                                   last=[[int(q.runs), not q.out, int(q.mark)] for q in x.tail(last).itertuples()]))
    if len(w):
        g = w.groupby("player").agg(wickets=("wickets", "sum"), runs=("runs", "sum"), balls=("balls", "sum"), innings=("runs", "size"))
        g["average"] = g.runs / g.wickets.replace(0, np.nan)
        g = g[g.wickets > 0].reset_index().sort_values(["wickets", "average", "player"], ascending=[False, True, True], kind="stable").head(top)
        d = order(w[w.player.isin(g.player)]) if len(g) else w.assign(kind="", mark=0).head(0)
        if len(d):
            haul = d.kind.map(lambda k: bars_for(k)["headline_haul"])
            d["mark"] = np.where(d.wickets >= haul, 2, (d.wickets >= GOOD_HAUL).astype(int))
        by = {p: x for p, x in d.groupby("player")}
        for r in g.itertuples():
            x = by[r.player]
            out["bowl"].append(dict(player=r.player, wickets=int(r.wickets), innings=int(r.innings), average=float(r.average), rate=float(r.runs / r.balls * 6),
                                    big=int((x.mark == 2).sum()), last=[[int(q.wickets), False, int(q.mark)] for q in x.tail(last).itertuples()]))
    return out


# --------------------------------------------------------------------------- 33 and 37 · against the average side
# (the column of analysis.team_table or extras.team_style, what it's out of, whether more is better)
MEASURES = [("win_pct", "decided", True), ("rpw_for", "lost_wkts", True), ("rr_for", "faced", True), ("first_innings_avg", "first_n", True), ("rpw_against", "taken", False),
            ("rr_against", "bowled", False), ("wkts_per_match", "played", True)]
STYLE = [("sixes_per_match", "matches"), ("boundary_pct", "off_bat"), ("run_rate", "faced"), ("top3_pct", "off_bat"), ("bowled_lbw_pct", "outs"), ("wkts_per_match", "matches"),
         ("economy", "bowled"), ("caught_pct", "outs")]


def against(tables: list[pd.DataFrame], value: str, out_of: str, more: bool = True) -> pd.DataFrame:
    """Every side's figure against the average side's (a table for each competition): value (its games in all of them together), usual (what the
    average side would have from the same games), pct (how much better than that, %; turned round when less is better), place and of.
    Indexed by team, the best first.

    Each competition is measured against its own average side, then added up by what the figure is out of there (wickets, balls,
    matches): so a side as good as the average one in every format is level in any mix of them. (Until 24 December the side's own
    figure was added up by wickets or balls and the average side's by matches: with Tests and T20Is ticked together an ordinary
    side read 9% better than the average with the bat.)"""
    got: dict[str, list[tuple[float, float, float]]] = {}
    for t in tables:
        if t.empty:
            continue
        v = t[value].to_numpy(dtype=float)
        ok = np.isfinite(v)
        if not ok.any():
            continue
        avg = float(v[ok].mean())
        for team, x, n in zip(t.team[ok], v[ok], t[out_of].to_numpy(dtype=float)[ok]):
            if n > 0:
                got.setdefault(team, []).append((float(x), avg, float(n)))
    rows = []
    for team, g in got.items():
        n = sum(q[2] for q in g)
        mine, usual = (g[0][0], g[0][1]) if len(g) == 1 else (sum(q[0] * q[2] for q in g) / n, sum(q[1] * q[2] for q in g) / n)
        rows.append(dict(team=team, value=mine, usual=usual, pct=(mine - usual) / abs(usual) * 100 * (1 if more else -1) if usual else np.nan))
    d = pd.DataFrame(rows, columns=["team", "value", "usual", "pct"]).dropna(subset=["pct"]).sort_values(["pct", "team"], ascending=[False, True], kind="stable").set_index("team")
    d["place"] = d.pct.round(9).rank(ascending=False, method="min").astype(int) if len(d) else pd.Series(dtype=int)
    d["last"] = d.pct.round(9).rank(ascending=True, method="min").astype(int) if len(d) else pd.Series(dtype=int)      # (its place from the other end)
    d["of"] = len(d)
    return d


def third(place: int, of: int) -> str:
    """Which third of the sides a place is in: "strong", "middle" or "weak" (of 12: 1st to 4th, 5th to 8th, 9th to 12th)."""
    k = max(1, round(of / 3))
    return "" if of < 2 else "strong" if place <= k else "weak" if place > of - k else "middle"


# --------------------------------------------------------------------------- 35E · the innings, stand by stand
def _own_way(career, s: pd.DataFrame, venue: str) -> pd.DataFrame:
    """The stands of sides at home (or away) only, when that's what is picked: a side at home is measured against sides at home."""
    if venue not in ("home", "away") or s.empty:
        return s
    m = career.matches.set_index("match_id")
    side = m.home if venue == "home" else m.away
    return s[(s.match_id.map(side) == s.team) & ~s.match_id.map(m.neutral).astype(bool)]


def stand_by_stand(career, groups: list, team: str, venue: str = "all") -> list[dict]:
    """For each wicket the runs the side's stands put on, on average, and the usual side's (every side's stands in the same competition; several: each its own, by the
    side's stands there), how many, the best, and the pair who made most for it (only stands where the card says who batted).

    Runs over every stand, an unbroken one with the runs it had made: laid end to end they're the score of a usual innings. (Until 29 December over the broken ones alone, as a batting average is
    counted: four stands worth 519 with one of them broken were "519 on average, 459 better than usual", the best of them 187, and the innings came to 735. Deep check 16.)"""
    mine, usual = [], []
    for ids in groups:
        s = _own_way(career, PS.stands(career, ids), venue)
        if s.empty or not (s.team == team).any():
            continue
        u = s.groupby("wicket").runs.mean()
        x = s[s.team == team]
        mine.append(x)
        usual.append(x.groupby("wicket").size().rename("n").to_frame().assign(u=lambda d, u=u: d.index.map(u)))
    if not mine:
        return []
    s, u = pd.concat(mine), pd.concat(usual)
    expect = (u.n * u.u).groupby(level=0).sum() / u.n.groupby(level=0).sum()
    known = s[s.known.astype(bool)]
    out = []
    for r in PS.by_wicket(s).itertuples():
        k = known[known.wicket == r.wicket]
        pair = None
        if len(k):
            g = k.sort_values(["runs", "unbroken"], ascending=[False, False]).groupby(["batter1", "batter2"], sort=False)
            t = pd.DataFrame(dict(runs=g.runs.sum(), stands=g.size(), best=g.runs.first(), star=g.unbroken.first())).reset_index()
            b = t.sort_values(["runs", "stands", "batter1", "batter2"], ascending=[False, True, True, True]).iloc[0]
            pair = dict(a=b.batter1, b=b.batter2, runs=int(b.runs), stands=int(b.stands), best=f"{int(b.best)}{'*' if b.star else ''}")
        out.append(dict(wicket=int(r.wicket), average=float(r.runs / r.stands), usual=float(expect[r.wicket]), stands=int(r.stands), best=f"{int(r.best)}{'*' if r.best_unbroken else ''}", pair=pair))
    return out


# --------------------------------------------------------------------------- 36F · who did the side's work
def work(career, groups: list, team: str) -> tuple[pd.DataFrame, dict]:
    """(every player's share of the side's work, most first: player, share %, runs, wickets, matches, bat (more of it with the bat);
    {competition's place in `groups`: the runs a wicket costs there}). The work of a match is the side's runs off the bat and its wickets, a
    wicket at what one costs in that competition in these games. `groups`: (every match picked of the competition, the side's own of them).
    Several competitions: each player's share in each, by the side's matches in it."""
    from .aim import team_shares
    parts, price, games = [], {}, 0
    for i, (ids, own) in enumerate(groups):
        inn = begun_in(career)[begun_in(career).match_id.isin(set(ids))]
        if not len(own) or not inn.wickets.sum():
            continue
        cost = price[i] = float(inn.runs.sum() / inn.wickets.sum())
        sh = team_shares(career, own, team)
        val = sh.runs + sh.wickets * cost
        if not val.sum():                    # (no run and no wicket there yet: no work to share, but matches they played, 25 December)
            price.pop(i)
            parts.append(sh.assign(part=0.0, by_bat=0.0))
            continue
        n = len(set(inn.match_id[(inn.balls > 0) & ((inn.team == team) | (inn.opposition == team))]) & set(own))        # (a washout has no work in it, so it doesn't weigh)
        games += n
        parts.append(sh.assign(part=val / val.sum() * n, by_bat=sh.runs / val.sum() * n))
    if not games:
        return pd.DataFrame(columns=["player", "share", "runs", "wickets", "matches", "bat"]), price
    d = pd.concat(parts).groupby("player").agg(part=("part", "sum"), by_bat=("by_bat", "sum"), runs=("runs", "sum"), wickets=("wickets", "sum"), matches=("matches", "sum")).reset_index()
    d["share"], d["bat"] = d.part / games * 100, d.by_bat * 2 >= d.part
    return d.sort_values(["share", "runs", "player"], ascending=[False, False, True], kind="stable").reset_index(drop=True)[["player", "share", "runs", "wickets", "matches", "bat"]], price
