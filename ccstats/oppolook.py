"""How a side's batters get out and where its runs come from, the sums (the owner's picks of 30 December: 65A, 65B, 66K on the opponent preview, 66H and 66I in its match plan, 66L in Insights,
A side up close; the words are server/oppolook.py's).

"The usual side" is every side in the same competition. Several competitions together: each wicket (or run) beside its own competition's usual, then added up."""

from __future__ import annotations

import pandas as pd

from .batterlook import beyond_chance
from .deepbat import by_place
from .keep import matches_of, on_career
from .stats import begun_in, named_eleven

WAYS = ("caught", "bowled", "lbw", "run out", "stumped")
STRAIGHT = ("bowled", "lbw")
PARTS = (("top", 1, 3), ("middle", 4, 7), ("tail", 8, 11))
HOW = ("sixes", "fours", "run", "extras")
FEW = 4            # times out before anything is said about how to get a batter out
LUCK = 10          # usual dismissals put beside a batter's own, so three out of four isn't a habit yet
LEAN = 0.05        # this much more than usual, steadied so, is where to aim
SETTLE = 3         # usual innings put beside a batter's own before the three are named


def part_of(position) -> str:
    return "top" if position <= 3 else "middle" if position <= 7 else "tail"


def _outs(career, section: str) -> pd.DataFrame:
    """Every wicket in a competition: match_id, innings_no, team (out), player, how_out, bowler, position."""
    def make():
        b = career.batting
        b = b[b.match_id.isin(set(matches_of(career, section))) & b.did_bat.astype(bool) & b.out.astype(bool)]
        return b[["match_id", "innings_no", "team", "player", "how_out", "bowler", "position"]].assign(section=section).reset_index(drop=True)
    return on_career(career, ("every_out", section), make)


def usual_ways(career, section: str) -> dict:
    """The share of all the wickets in a competition that fell each way."""
    def make():
        d = _outs(career, section)
        return {w: float(n / len(d)) for w, n in d.how_out.value_counts().items()} if len(d) else {}
    return on_career(career, ("usual_ways_out", section), make)


def _mine(career, parts, team: str) -> pd.DataFrame:
    return pd.concat([d[(d.team == team) & d.match_id.isin(set(ids))] for s, ids in parts for d in [_outs(career, s)]], ignore_index=True)


def _beside(career, d: pd.DataFrame, way: str) -> float:
    """What share the usual side loses that way, as many wickets in each competition as these."""
    n = d.section.value_counts()
    return float(sum(usual_ways(career, s).get(way, 0.0) * k for s, k in n.items()) / n.sum())


# --------------------------------------------------------------------------- 65A · how to get them out
def ways(career, parts, team: str) -> dict | None:
    """The five ways to be out (and any other that happened): n, share, usual (shares of 1) and whether it's more or fewer than luck would give. The most first."""
    d = _mine(career, parts, team)
    if d.empty:
        return None
    n, got = len(d), d.how_out.value_counts()
    rows = []
    for w in [*WAYS, *[h for h in got.index if h not in WAYS]]:
        k, u = int(got.get(w, 0)), _beside(career, d, w)
        rows.append(dict(way=w, n=k, share=k / n, usual=u, state=beyond_chance(k, n, u)))
    return dict(rows=sorted(rows, key=lambda r: (-r["n"], WAYS.index(r["way"]) if r["way"] in WAYS else 9)), n=n)


# --------------------------------------------------------------------------- 65B · batter by batter
def eleven(career, parts, team: str) -> tuple | None:
    """(the last match, its batting order [(place, player)]) of a side in these competitions: whoever is still theirs (with another side since: nobody you'll meet in it)."""
    from .stillplaying import theirs
    b = career.batting
    b = named_eleven(career, b[b.match_id.isin({i for _, x in parts for i in x}) & (b.team == team) & b.position.between(1, 11)])
    if b.empty:
        return None
    m = career.matches[career.matches.match_id.isin(set(b.match_id))].sort_values(["date", "match_id"], kind="stable").iloc[-1]
    x = b[b.match_id == m.match_id].sort_values(["innings_no", "position"], kind="stable").drop_duplicates("player").sort_values("position", kind="stable")
    now = theirs(career, [i for _, ids in parts for i in ids], team)
    return m, [(int(p), q) for p, q in zip(x.position, x.player) if q in now]


def aims(career, parts, team: str) -> dict | None:
    """Each of the last eleven: how often they've been out each way here (`n` by way, `last`: the latest first) and where to aim: "straight" (bowled and lbw more than usual), "air" (caught
    more than usual), "either", or "" (out too seldom to say). Each batter's own wickets are steadied with LUCK usual ones first."""
    got = eleven(career, parts, team)
    if got is None:
        return None
    m, order = got
    d = _mine(career, parts, team)
    when = career.matches.set_index("match_id").date
    rows = []
    for place, p in order:
        x = d[d.player == p]
        x = x.assign(date=when.reindex(x.match_id).to_numpy()).sort_values(["date", "match_id", "innings_no"], ascending=False, kind="stable")
        n, by = len(x), x.how_out.value_counts()
        row = dict(place=place, player=p, outs=n, ways={w: int(k) for w, k in by.items()}, last=x.how_out.tolist(), aim="", by=0.0)
        if n >= FEW:
            lean = {}
            for aim, some in (("straight", STRAIGHT), ("air", ("caught",))):
                u = sum(_beside(career, x, w) for w in some)
                lean[aim] = (sum(int(by.get(w, 0)) for w in some) + LUCK * u) / (n + LUCK) - u
            aim = max(lean, key=lambda k: lean[k])
            row.update(aim=aim if lean[aim] >= LEAN - 1e-9 else "either", by=lean[aim])
        rows.append(row)
    return dict(match=m, rows=rows)


# --------------------------------------------------------------------------- 66K and 66L · where their runs come from
def _bats(career, section: str) -> pd.DataFrame:
    """Every innings batted in a competition: match_id, innings_no, team, player, position, part, runs, balls, fours, sixes."""
    def make():
        b = career.batting
        b = b[b.match_id.isin(set(matches_of(career, section))) & b.did_bat.astype(bool) & b.position.between(1, 11)]
        return b[["match_id", "innings_no", "team", "player", "position", "runs", "balls", "fours", "sixes"]].assign(part=[part_of(p) for p in b.position], section=section).reset_index(drop=True)
    return on_career(career, ("every_bat", section), make)


def _theirs(career, parts, team: str) -> pd.DataFrame:
    return pd.concat([d[(d.team == team) & d.match_id.isin(set(ids))] for s, ids in parts for d in [_bats(career, s)]], ignore_index=True)


def usual_parts(career, section: str) -> dict:
    """The share of all the runs in a competition each part of the order makes."""
    def make():
        d = _bats(career, section)
        return (d.groupby("part").runs.sum() / d.runs.sum()).to_dict() if d.runs.sum() else {}
    return on_career(career, ("usual_part_runs", section), make)


def parts_of(career, parts, team: str, best: int = 3) -> dict | None:
    """Top order, middle order and tail: the runs, their share, the usual side's, and who of the players still theirs made the most of them there."""
    from .stillplaying import theirs
    d, now = _theirs(career, parts, team), theirs(career, [i for _, ids in parts for i in ids], team)
    whole = float(d.runs.sum())
    if not whole:
        return None
    by = d.groupby("section").runs.sum()
    rows = []
    for key, a, b in PARTS:
        x = d[d.part == key]
        who = x[x.player.isin(now)].groupby("player").runs.sum().sort_values(ascending=False, kind="stable")
        rows.append(dict(part=key, runs=int(x.runs.sum()), share=float(x.runs.sum()) / whole, usual=float(sum(usual_parts(career, s).get(key, 0.0) * r for s, r in by.items()) / whole),
                         who=[(p, int(r)) for p, r in who.items() if r > 0][:best]))
    return dict(rows=rows, runs=int(whole))


def slices(career, parts, team: str) -> dict | None:
    """Every batter who made a run for the side: the runs, and the part of the order they mostly bat in (the most innings; level: the higher). The most runs first."""
    d = _theirs(career, parts, team)
    whole = int(d.runs.sum())
    if not whole:
        return None
    n = d.groupby(["player", "part"]).size()
    rank = {k: i for i, (k, *_) in enumerate(PARTS)}
    home = {}
    for (p, part), k in n.items():
        home[p] = min(home.get(p, (0, 9, "")), (-int(k), rank[part], part))
    runs = d.groupby("player").runs.sum()
    who = sorted(((p, int(r)) for p, r in runs.items() if r > 0), key=lambda x: (-x[1], x[0]))
    return dict(rows=[dict(player=p, runs=r, part=home[p][2]) for p, r in who], runs=whole)


# --------------------------------------------------------------------------- 66H · stop these three
def three(career, parts, team: str, me: str = "") -> dict | None:
    """The three of the last eleven who make the most an innings (steadied with SETTLE usual innings for the places they bat in): runs an innings, a hundred balls, the share of the side's
    runs when they bat, how they get out, and which of your last eleven's bowlers has got them; and what the others make an innings between them."""
    got = eleven(career, parts, team)
    if got is None:
        return None
    from .stillplaying import theirs
    d, outs = _theirs(career, parts, team), _mine(career, parts, team)
    side = d.groupby(["match_id", "innings_no"]).runs.sum()
    ours: set = set()
    if me and me != team:
        w = career.bowling
        w = w[w.match_id.isin({i for _, x in parts for i in x}) & (w.team == me)]
        if len(w):
            late = career.matches[career.matches.match_id.isin(set(w.match_id))].sort_values(["date", "match_id"], kind="stable").match_id.iloc[-1]
            xi = set(career.batting.player[(career.batting.match_id == late) & (career.batting.team == me)])
            ours = (xi or set(w.player[w.match_id == late])) & theirs(career, [i for _, x in parts for i in x], me)
    rows = []
    for place, p in got[1]:
        x = d[d.player == p]
        if x.empty:
            rows.append(dict(place=place, player=p, n=0, runs=0))
            continue
        usual = float(sum(by_place(career, s)[0].get(q, 0.0) for s, q in zip(x.section, x.position)) / len(x))
        o = outs[outs.player == p]
        way = o.how_out.value_counts()
        mine = o[o.bowler.isin(ours)].bowler.value_counts()
        n, r, balls = len(x), int(x.runs.sum()), int(x.balls.sum())
        there = float(side.loc[list(dict.fromkeys(zip(x.match_id, x.innings_no)))].sum())
        rows.append(dict(place=place, player=p, n=n, runs=r, each=r / n, usual=usual, rate=100 * r / balls if balls else None, share=r / there if there else 0.0, steady=(r + SETTLE * usual) / (n + SETTLE),
                         outs=len(o), way=way.index[0] if len(way) else "", times=int(way.iloc[0]) if len(way) else 0, by=[(b, int(k)) for b, k in mine.items()][:1]))
    batted = sorted((r for r in rows if r["n"]), key=lambda r: (-r["steady"], r["place"]))
    if len(batted) < 3:
        return None
    top = batted[:3]
    rest = [r for r in rows if r not in top]
    n = sum(r["n"] for r in rest)
    return dict(match=got[0], top=top, rest=rest, each=sum(r["runs"] for r in rest) / n if n else None)


# --------------------------------------------------------------------------- 66I · in sixes, fours or running?
def _made(career, section: str) -> pd.DataFrame:
    """Every innings of a side in a competition: match_id, team, and its runs in sixes, in fours, run, and extras."""
    def make():
        d = _bats(career, section)
        g = d.assign(sixes=d.sixes * 6, fours=d.fours * 4).groupby(["match_id", "innings_no", "team"], as_index=False)[["sixes", "fours", "runs"]].sum()
        t = begun_in(career)[["match_id", "innings_no", "runs"]].rename(columns={"runs": "total"})
        g = g.merge(t, on=["match_id", "innings_no"], how="left")
        return g.assign(run=g.runs - g.sixes - g.fours, extras=(g.total - g.runs).clip(lower=0), section=section)
    return on_career(career, ("runs_made_how", section), make)


def made(career, parts, team: str, best: int = 5) -> dict | None:
    """How the side's runs are made (sixes, fours, run, extras: shares of 1) beside the usual side, and who of the last eleven hits the most of the boundaries."""
    d = pd.concat([x[(x.team == team) & x.match_id.isin(set(ids))] for s, ids in parts for x in [_made(career, s)]], ignore_index=True)
    whole = float(d[list(HOW)].to_numpy(dtype=float).sum())
    if not whole:
        return None
    us = {}
    for s, r in d.groupby("section")[list(HOW)].sum().sum(axis=1).items():
        e = _made(career, s)[list(HOW)].sum()
        for k in HOW:
            us[k] = us.get(k, 0.0) + float(e[k] / e.sum()) * float(r) / whole
    got = eleven(career, parts, team)
    b = _theirs(career, parts, team)
    who = []
    for place, p in got[1] if got else []:
        x = b[b.player == p]
        six, four, r = int(x.sixes.sum()), int(x.fours.sum()), int(x.runs.sum())
        if six or four:
            who.append(dict(player=p, sixes=six, fours=four, runs=r, share=(6 * six + 4 * four) / r))
    who.sort(key=lambda q: (-(6 * q["sixes"] + 4 * q["fours"]), q["player"]))
    return dict(rows=[dict(how=k, runs=int(d[k].sum()), share=float(d[k].sum()) / whole, usual=us[k]) for k in HOW], runs=int(whole), who=who[:best])
