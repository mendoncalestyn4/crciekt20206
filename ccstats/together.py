"""Several competitions counted together, fairly (the owner's rule of 23 December, "I want that logic everywhere in the site":
every chart and table for every format together, for one, or for any ticked together).

Each function here stands for the one of the same name in players.py, teamdeep.py, patterns.py ... and gives the same columns.
With one competition it is that function. With several:

* what can be added up is added up: runs, wickets, times, wins;
* a figure set beside another one (big games beside the rest, the last five innings beside the usual) is set beside the same
  player's figure in the same competitions, weighed to the same mix, so a Test average is only ever beside a Test average;
* a list in order of merit goes by how far above the usual of its own competition each one is, never by the raw figures, so
  nobody is ranked lower for playing T20s.

Who is listed follows the rule for bowlers and batters (whatfor.py): a list that judges batting has the players in a side to
bat, one that judges bowling those in it to bowl, all-rounders in both."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import patterns as PT
from . import playerdeep as PD
from . import players as PL
from . import teamdeep as TD
from . import whatfor as WF
from .competitions import brief, ordered
from .stats import KIND, Scope, bars_for, player_tables


# --------------------------------------------------------------------------- the pieces
def apart(career, ids) -> list[tuple[str, list]]:
    """[(competition, its matches among these)], in the agreed order of competitions."""
    m = career.matches[career.matches.match_id.isin(set(ids))]
    return [(s, list(m.match_id[m.section == s])) for s in ordered(career.matches, m.section.unique())]


def kinds(career, ids) -> dict[str, str]:
    """{competition: "t20" / "one" / "multi"} of these matches."""
    m = career.matches[career.matches.match_id.isin(set(ids))]
    return {s: KIND.get(f, "t20") for s, f in m.groupby("section").format.agg(lambda x: x.mode().iloc[0]).items()}


def _sections(career) -> pd.Series:
    return career.matches.set_index("match_id").section


def _spells(career, ids) -> pd.DataFrame:
    d = PL.spells(career, ids)
    return d.assign(section=d.match_id.map(_sections(career)))


def _batters(d: pd.DataFrame) -> set:
    """Those who usually bat in the top seven, over all these innings."""
    pos = d.groupby("player").position.median()
    return set(pos[pos <= 7].index)


def beside(d: pd.DataFrame, on, off, num: str, den: str, floor: float = 0.0) -> pd.DataFrame:
    """For every player, a figure (the sum of `num` over the sum of `den`) in their rows `on`, and the same figure in their rows
    `off` weighed to the same mix of competitions as `on`: columns this, rest, n (rows `on`), others (rows `off`), and the
    sums x, y of `on`. Only competitions with both count, as there is nothing to compare with in the others. `floor`: the
    least a sum of `den` counts as (an average with nobody out). In one competition these are the plain figures."""
    k = ["player", "section"]
    a = d[on].groupby(k).agg(n=(num, "size"), x=(num, "sum"), y=(den, "sum"))
    b = d[off].groupby(k).agg(others=(num, "size"), u=(num, "sum"), v=(den, "sum"))
    j = a.join(b, how="inner").reset_index()
    if j.empty:
        return pd.DataFrame(columns=["n", "others", "x", "y", "this", "rest"])
    j["u"], j["v"] = j.n * j.u / j.others, j.n * (j.v.clip(lower=floor) if floor else j.v) / j.others
    g = j.groupby("player").agg(n=("n", "sum"), others=("others", "sum"), x=("x", "sum"), y=("y", "sum"), u=("u", "sum"), v=("v", "sum")).astype(float)
    y = g.y.clip(lower=floor) if floor else g.y
    g["this"], g["rest"] = g.x / y.where(y > 0), g.u / g.v.where(g.v > 0)
    return g.astype({"n": int, "others": int})[["n", "others", "x", "y", "this", "rest"]]


def rarity(values: pd.Series, by: pd.Series) -> pd.Series:
    """For every innings (or spell), the share of all of them in its own competition that were as good or better: 0.01 is one in
    a hundred. `values`: bigger is better."""
    return values.groupby(by).rank(method="max", ascending=False) / by.groupby(by).transform("size")


def one_in(share: float) -> str:
    """A rarity in words: "1 in 240"."""
    return f"1 in {max(1, round(1 / share)):,}" if share > 0 else "–"


# --------------------------------------------------------------------------- 18 · form guide · 48 · is the form real?
def form_guide(career, ids, last: int = 5, min_innings: int = 6) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(batters, bowlers) as players.form_guide; several competitions: the last five innings in any of them, set beside the
    player's own usual in those same competitions, hottest first by how far above it they are."""
    secs = [s for s, _ in apart(career, ids)]
    bat, bowl = PL.form_guide(career, ids, last, min_innings) if len(secs) <= 1 else _form_guide(career, ids, last, min_innings)
    return WF.only(career, secs, "bat", bat), WF.only(career, secs, "bowl", bowl)


def _form_guide(career, ids, last: int, least: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    k = ["player", "section"]
    inn = PL.innings(career, ids)
    g = inn.groupby(k)
    # (each innings with what the player usually makes, and how often they're out, in that competition)
    n = g.runs.transform("size")
    inn = inn.assign(own=g.runs.transform("sum") / n, outs=g.out.transform("sum").clip(lower=1) / n)
    rows = []
    for p, g in inn[inn.player.isin(_batters(inn))].groupby("player"):
        if len(g) < least:
            continue
        r = g.tail(last)
        recent, usual = r.runs.sum() / max(r.out.sum(), 1), r.own.sum() / r.outs.sum()
        rows.append(dict(player=p, team=g.team.iloc[-1], innings=len(g),
                         last=", ".join(f"{x}{'' if o else '*'} {brief(s)}" for x, o, s in zip(r.runs, r.out, r.section)),
                         recent_avg=recent, career_avg=usual, recent_runs=int(r.runs.sum()), trend=recent - usual, last_date=g.date.iloc[-1]))
    bat = pd.DataFrame(rows, columns=["player", "team", "innings", "last", "recent_avg", "career_avg", "recent_runs", "trend", "last_date"])
    sp = _spells(career, ids)
    g = sp.groupby(k)
    n = g.runs.transform("size")
    sp = sp.assign(own=g.wickets.transform("sum") / n, given=g.runs.transform("sum") / n, sent=g.balls.transform("sum") / n)
    rows = []
    for p, g in sp.groupby("player"):
        if len(g) < least:
            continue
        r = g.tail(last)
        rows.append(dict(player=p, team=g.team.iloc[-1], innings=len(g), last=", ".join(f"{w}/{x} {brief(s)}" for w, x, s in zip(r.wickets, r.runs, r.section)),
                         recent_wpi=r.wickets.mean(), career_wpi=r.own.mean(), recent_econ=r.runs.sum() / r.balls.sum() * 6,
                         career_econ=r.given.sum() / r.sent.sum() * 6, trend=r.wickets.mean() - r.own.mean(), last_date=g.date.iloc[-1]))
    bowl = pd.DataFrame(rows, columns=["player", "team", "innings", "last", "recent_wpi", "career_wpi", "recent_econ", "career_econ", "trend", "last_date"])
    by = lambda d, usual: d.assign(_k=d.trend / d[usual].where(d[usual] > 0)).sort_values(["_k", "player"], ascending=[False, True]).drop(columns="_k").reset_index(drop=True)   # noqa: E731
    return by(bat, "career_avg"), by(bowl, "career_wpi")


def form_is_real(career, ids, last: int = 8, min_innings: int = 12) -> pd.DataFrame:
    """As players.form_is_real, batters only. Several competitions: each of the last eight innings against the player's own
    earlier ones in the same competition (four there at least), by how much their scores there usually jump about."""
    secs = [s for s, _ in apart(career, ids)]
    if len(secs) <= 1:
        return WF.only(career, secs, "bat", PL.form_is_real(career, ids, last, min_innings))
    inn = PL.innings(career, ids)
    inn = inn[inn.player.isin(WF.who(career, secs, "bat"))]
    rows = []
    for p, g in inn.groupby("player"):
        while len(g) >= min_innings:
            recent, before = g.tail(last), g.iloc[:-last]
            by = before.groupby("section").runs.agg(["size", "mean", "std"])
            known = set(by.index[(by["size"] >= 4) & (by["std"] > 0)])
            left = set(recent.section) - known
            if not left:
                break
            g = g[~g.section.isin(left)]       # (nothing earlier there to compare with: that competition is left out)
        else:
            continue
        usual, sd = recent.section.map(by["mean"]), recent.section.map(by["std"])
        z = (recent.runs - usual).sum() / np.sqrt((sd ** 2).sum())
        rows.append(dict(player=p, team=g.team.iloc[-1], recent=recent.runs.mean(), before=usual.mean(), innings=len(g), z=float(z),
                         verdict="Real: hot" if z >= 2 else "Real: cold" if z <= -2 else "Maybe" if abs(z) >= 1 else "Probably luck"))
    d = pd.DataFrame(rows, columns=["player", "team", "recent", "before", "innings", "z", "verdict"])
    return d.reindex(d.z.abs().sort_values(ascending=False).index).reset_index(drop=True)


# --------------------------------------------------------------------------- 8 · the side wins when they fire
def win_when(career, ids, min_times: int = 3) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(batters, bowlers) as players.win_when; several competitions: a big score or a haul by each format's own bar, and the
    win % in the rest of their games weighed to where the big ones came. Most lift first."""
    parts = apart(career, ids)
    secs = [s for s, _ in parts]
    if len(parts) <= 1:
        a, b = PL.win_when(career, ids, min_times)
        return tuple(_kept_attrs(WF.only(career, secs, side, d), d) for side, d in (("bat", a), ("bowl", b)))
    frames = []
    for sec, own in parts:
        bar = bars_for(PL.kind_of_ids(career, own))
        res = PL._outcomes(career, own)
        p = PL._matches_of(career, own)
        r = pd.Series([res.get(k, "NR") for k in zip(p.match_id, p.team)], index=p.index)
        inn, sp = PL.innings(career, own), PL.spells(career, own)
        big = set(zip(inn.match_id[inn.runs >= bar["big"]], inn.player[inn.runs >= bar["big"]]))
        haul = set(zip(sp.match_id[sp.wickets >= bar["haul"]], sp.player[sp.wickets >= bar["haul"]]))
        key = list(zip(p.match_id, p.player))
        frames.append(p.assign(section=sec, w=(r == "W").astype(int), n=r.isin(["W", "L", "D"]).astype(int), bat=[k in big for k in key], bowl=[k in haul for k in key]))
    every = pd.concat(frames, ignore_index=True)
    teams = every.groupby("player").team.agg(lambda t: " / ".join(sorted(set(t))))
    out = []
    for side in ("bat", "bowl"):
        d = every[every.player.isin(WF.who(career, secs, side))]
        yes = d[d[side]].groupby(["player", "section"]).agg(times=("w", "size"), w1=("w", "sum"), n1=("n", "sum"))
        no = d[~d[side]].groupby(["player", "section"]).agg(others=("w", "size"), w0=("w", "sum"), n0=("n", "sum"))
        j = yes.join(no, how="left").reset_index()
        j["e"] = np.where(j.n0 > 0, j.n1 * j.w0 / j.n0.where(j.n0 > 0), 0.0)
        j["m"] = np.where(j.n0 > 0, j.n1, 0)
        g = j.groupby("player").agg(times=("times", "sum"), won_when=("w1", "sum"), n=("n1", "sum"), e=("e", "sum"), m=("m", "sum"))
        g = g[g.times >= min_times]
        t = pd.DataFrame(dict(player=g.index, team=teams.reindex(g.index).to_numpy(), times=g.times.to_numpy(int), won_when=g.won_when.to_numpy(int),
                              pct_when=(g.won_when / g.n.where(g.n > 0) * 100).to_numpy(float), other_games=(d.groupby("player").size().reindex(g.index) - g.times).to_numpy(int),
                              pct_other=(g.e / g.m.where(g.m > 0) * 100).to_numpy(float)))
        t["lift"] = t.pct_when - t.pct_other
        t = t.sort_values(["lift", "times", "player"], ascending=[False, False, True], na_position="last").reset_index(drop=True)
        t.attrs.update(big=None, haul=None)
        out.append(t)
    return out[0], out[1]


def _kept_attrs(new: pd.DataFrame, old: pd.DataFrame) -> pd.DataFrame:
    new.attrs.update(old.attrs)
    return new


def bars_said(career, ids, what: str) -> str:
    """Each format's own bar for a big score ("big"), a haul ("haul"), a big stand ("stand")..., in words: "50+ in T20 and
    one-day games, 100+ in multi-day games"."""
    name = {"t20": "T20s", "one": "one-day games", "multi": "multi-day games"}
    by: dict[int, list[str]] = {}
    here = set(kinds(career, ids).values())
    for k in ("t20", "one", "multi"):
        if k in here:
            by.setdefault(bars_for(k)[what], []).append(name[k])
    return ", ".join(f"{v}+ in {' and '.join(ks)}" for v, ks in by.items())


# --------------------------------------------------------------------------- 12 · heroes in defeat · 13 · carried the team
def heroes_in_defeat(career, ids, top: int = 15) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(innings, spells) in a losing side as players.heroes_in_defeat, with the competition; several competitions: rarest
    first, `share` the share of all the innings (or spells) of its own competition that were as good."""
    if len(apart(career, ids)) <= 1:
        return PL.heroes_in_defeat(career, ids, top)
    inn, sp = PL.innings(career, ids), _spells(career, ids)
    inn = inn.assign(share=rarity(inn.runs * 10000.0 - inn.balls, inn.section))
    sp = sp.assign(share=rarity(sp.wickets * 1000.0 - sp.runs, sp.section))
    lost, sl = inn[inn.result == "L"], sp[sp.result == "L"]
    return (lost.sort_values(["share", "runs", "date"], ascending=[True, False, True]).head(top).reset_index(drop=True),
            sl.sort_values(["share", "wickets", "date"], ascending=[True, False, True]).head(top).reset_index(drop=True))


def carried(career, ids, min_innings: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """As players.carried; several competitions: an innings has to be a real one by its own format's bar."""
    parts = apart(career, ids)
    if len(parts) <= 1:
        return PL.carried(career, ids, min_innings)
    each = [PL.carried(career, own, min_innings)[0] for _, own in parts]
    top = pd.concat([d for d in each if len(d)] or each[:1], ignore_index=True)
    return top.sort_values(["share", "runs"], ascending=False).head(15).reset_index(drop=True), PL.carried(career, ids, min_innings)[1]


# --------------------------------------------------------------------------- 37 · after a hundred
def after_hundred(career, ids, min_hundreds: int = 1) -> pd.DataFrame:
    """As players.after_hundred; several competitions: the next innings in any of them, beside the player's own average in the
    competitions those next innings were in."""
    if len(apart(career, ids)) <= 1:
        return PL.after_hundred(career, ids, min_hundreds)
    inn = PL.innings(career, ids)
    inn = inn[inn.player.isin(set(inn.player[inn.runs >= 100]))]
    inn = inn.assign(after=(inn.runs >= 100).groupby(inn.player).shift(1).fillna(False).astype(bool))
    b = beside(inn, inn.after, pd.Series(True, index=inn.index), "runs", "out", floor=1)
    rows = []
    for p, g in inn.groupby("player"):
        x, n = g[g.after], int((g.runs >= 100).sum())
        if n < min_hundreds or x.empty:
            continue
        rows.append(dict(player=p, team=g.team.iloc[-1], hundreds=n, next_scores=", ".join(f"{r}{'' if o else '*'}" for r, o in zip(x.runs, x.out)),
                         next_avg=float(b.this[p]), average=float(b.rest[p])))
    return pd.DataFrame(rows, columns=["player", "team", "hundreds", "next_scores", "next_avg", "average"]) \
        .sort_values(["hundreds", "player"], ascending=[False, True]).reset_index(drop=True)


# --------------------------------------------------------------------------- the four patterns of Player stories
def pattern(career, ids, situation: str, side: str = "bat", minimum: int = 3) -> pd.DataFrame:
    """As patterns.table, those in a side for this only; several competitions: the rest of a player's cricket weighed to where
    this happened, the biggest gap first as a share of the rest."""
    secs = [s for s, _ in apart(career, ids)]
    if len(secs) <= 1:
        return WF.only(career, secs, side, PT.table(career, ids, situation, side, minimum))
    cols = ["player", "team", "times", "this", "rest", "difference"]
    inn, bm = PT.tag(career, ids)
    d = inn if side == "bat" else bm.assign(section=bm.match_id.map(_sections(career)))
    d = d[d.player.isin(WF.who(career, secs, side))]
    if d.empty:
        return pd.DataFrame(columns=cols)
    yes = pd.Series(True, index=d.index)
    b = lambda c: d[c].fillna(False).astype(bool)   # noqa: E731
    on, off = dict(bounce=lambda: (b("after_fail"), yes), starters=lambda: (b("series_counts") & b("first_match"), b("series_counts") & ~b("first_match")),
                   settling=lambda: (b("season_counts") & b("first_season"), b("season_counts") & ~b("first_season")),
                   halves=lambda: (d.half == "early", d.half == "late"))[situation]()
    g = beside(d, on, off, "runs", "out" if side == "bat" else "wickets")
    g = g[(g.n >= minimum) & (g.others >= minimum)]
    team = d.groupby("player").team.last()
    t = pd.DataFrame(dict(player=g.index, team=team.reindex(g.index).to_numpy(), times=g.n.to_numpy(), this=[dict(average=v) for v in g.this], rest=[dict(average=v) for v in g.rest],
                          difference=((g.this - g.rest) if side == "bat" else (g.rest - g.this)).to_numpy(float)), columns=cols)
    t["_k"] = t.difference / g.rest.where(g.rest > 0).to_numpy(float)
    return t.sort_values(["_k", "times", "player"], ascending=[False, False, True], na_position="last", kind="stable").drop(columns="_k").reset_index(drop=True)


# --------------------------------------------------------------------------- 127 · big games
def clutch(career, ids, min_innings: int = 3) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(batters, bowlers) as teamdeep.clutch, those in a side for this only; several competitions: otherwise is weighed to the
    competitions the big games were in. `kind` in the attrs: "several"."""
    parts = apart(career, ids)
    secs = [s for s, _ in parts]
    if len(parts) <= 1:
        a, b = TD.clutch(career, ids, min_innings)
        return tuple(_kept_attrs(WF.only(career, secs, side, d), d) for side, d in (("bat", a), ("bowl", b)))
    big, fourth = set(), set()
    for _, own in parts:
        x, y = TD.pressure_games(career, own)
        big, fourth = big | x, fourth | y
    then = lambda d: d.match_id.isin(big) | pd.Series([k in fourth for k in zip(d.match_id, d.innings_no)], index=d.index, dtype=bool)   # noqa: E731
    inn, sp = PL.innings(career, ids), _spells(career, ids)
    inn = inn[inn.player.isin(_batters(inn) & WF.who(career, secs, "bat"))]
    sp = sp[sp.player.isin(WF.who(career, secs, "bowl"))].assign(one=1, overs=lambda d: d.balls / 6)
    ib, wb = then(inn), then(sp)
    a, s = beside(inn, ib, ~ib, "runs", "out", floor=1), beside(inn, ib, ~ib, "runs", "balls", floor=1)
    q = (a.n >= min_innings) & (a.others >= min_innings)
    bat = pd.DataFrame(dict(player=a.index, team=inn.groupby("player").team.last().reindex(a.index).to_numpy(), clutch_innings=a.n.to_numpy(), clutch_avg=a.this.to_numpy(float),
                            clutch_sr=s.this.to_numpy(float) * 100, other_avg=a.rest.to_numpy(float), other_sr=s.rest.to_numpy(float) * 100))[q.to_numpy(bool)]
    bat["lift"] = (bat.clutch_avg / bat.other_avg.where(bat.other_avg > 0) - 1) * 100
    w, e, v = beside(sp, wb, ~wb, "wickets", "one"), beside(sp, wb, ~wb, "runs", "overs"), beside(sp, wb, ~wb, "runs", "wickets")
    q = (w.n >= min_innings) & (w.others >= min_innings)
    bowl = pd.DataFrame(dict(player=w.index, team=sp.groupby("player").team.last().reindex(w.index).to_numpy(), clutch_innings=w.n.to_numpy(), clutch_wpi=w.this.to_numpy(float),
                             clutch_econ=e.this.to_numpy(float), other_wpi=w.rest.to_numpy(float), other_econ=e.rest.to_numpy(float), clutch_avg=v.this.to_numpy(float),
                             other_avg=v.rest.to_numpy(float)))[q.to_numpy(bool)]
    bowl["lift"] = (bowl.clutch_wpi / bowl.other_wpi.where(bowl.other_wpi > 0) - 1) * 100
    bat.attrs["kind"] = bowl.attrs["kind"] = "several"
    return tuple(_kept_attrs(d.sort_values(["lift", "player"], ascending=[False, True]).reset_index(drop=True), d) for d in (bat, bowl))


# --------------------------------------------------------------------------- 65 · pairs · 131 · strike-rate pressure
def batting_pairs(career, ids, team: str = "", min_stands: int = 2) -> pd.DataFrame:
    """As players.batting_pairs; several competitions: added up, a big stand by each format's own bar (`stand` in the attrs is
    None then)."""
    parts = apart(career, ids)
    if len(parts) <= 1:
        return PL.batting_pairs(career, ids, team, min_stands)
    d = pd.concat([PL.batting_pairs(career, own, team, 1) for _, own in parts], ignore_index=True)
    g = d.groupby(["pair", "team"]).agg(stands=("stands", "sum"), runs=("runs", "sum"), best=("best", "max"), broken=("broken", "sum"), big_stands=("big_stands", "sum")).reset_index()
    g["average"] = g.runs / g.broken.where(g.broken > 0)
    g = g[g.stands >= min_stands].sort_values(["runs", "pair"], ascending=[False, True]).reset_index(drop=True)
    g.attrs["stand"] = None
    return g


def bowling_pairs(career, ids, team: str = "", min_innings: int = 3) -> pd.DataFrame:
    """As players.bowling_pairs, with `share`: their wickets as a share (%) of what the usual two bowlers in the same
    competitions take in as many innings; several competitions go by it."""
    parts = apart(career, ids)
    if len(parts) <= 1:
        return PL.bowling_pairs(career, ids, team, min_innings)
    each = []
    for _, own in parts:
        d = PL.bowling_pairs(career, own, "", 1)
        usual = d.wickets.sum() / max(d.innings.sum(), 1)
        each.append(d.assign(due=d.innings * usual))
    d = pd.concat(each, ignore_index=True)
    if team:
        d = d[d.team == team]
    g = d.groupby(["pair", "team"])[["innings", "wickets", "runs", "balls", "due"]].sum().reset_index()
    g["per_innings"], g["economy"], g["share"] = g.wickets / g.innings, g.runs / g.balls.where(g.balls > 0) * 6, g.wickets / g.due.where(g.due > 0) * 100
    return g[g.innings >= min_innings].sort_values(["share", "economy", "pair"], ascending=[False, True, True]).reset_index(drop=True)


# --------------------------------------------------------------------------- 16 · Player of the Series · 15 · upsets · 91 · fastest to
def player_of_series(career, ids) -> pd.DataFrame:
    """As players.player_of_series, with the competition: each series by the worth of a wicket in its own."""
    each = [PL.player_of_series(career, own).assign(section=sec) for sec, own in apart(career, ids)]
    return pd.concat([d for d in each if len(d)] or each[:1] or [PL.player_of_series(career, ids).assign(section="")], ignore_index=True)


def upsets(career, sections, top: int = 15) -> pd.DataFrame:
    """As players.upsets, with the competition: the chance each competition's own ratings gave the winner, least likely
    first."""
    each = [PL.upsets(career, s, top).assign(section=s) for s in sections]
    return pd.concat([d for d in each if len(d)] or each[:1], ignore_index=True).sort_values(["chance", "date"], kind="stable").head(top).reset_index(drop=True)


def fastest(career, ids) -> list[tuple[str, pd.DataFrame]]:
    """[(competition, playerdeep.fastest there)]: how many innings (or matches) it took means one format only."""
    return [(sec, PD.fastest(career, own)) for sec, own in apart(career, ids)]


# --------------------------------------------------------------------------- 94 · match impact
def match_impact(career, ids) -> pd.DataFrame:
    """As playerdeep.match_impact, each competition by its own rules, with `section`, `of` (the kind of cricket), `usual` (what the
    average player there has in a match), `times` (the match's impact as so many times that) and `share` (the share of all
    matches played there that were as good: how rare it was)."""
    each = []
    for sec, own in apart(career, ids):
        d = PD.match_impact(career, own)
        mean = float(d.impact.mean()) if len(d) else 0.0
        each.append(d.assign(section=sec, of=d.attrs.get("kind", "one"), usual=mean, times=d.impact / mean if mean else np.nan,
                             share=d.impact.rank(method="max", ascending=False) / max(len(d), 1)))
    if not each:
        return PD.match_impact(career, ids).assign(section="", of="one", usual=0.0, times=0.0, share=1.0)
    d = pd.concat(each, ignore_index=True)
    d.attrs.update(each[0].attrs if len(each) == 1 else dict(kind="several", rpw=None))
    return d


# --------------------------------------------------------------------------- 38 · runs above expected · 39/40 · fair averages
def runs_above_expected(career, ids, min_innings: int = 5) -> pd.DataFrame:
    """As players.runs_above_expected, those in a side to bat, with `worth`: the runs above expected counted in average innings
    there (an average innings in Tests is worth more runs than one in T20Is). Several competitions go by it."""
    parts = apart(career, ids)
    secs = [s for s, _ in parts]
    each = []
    for sec, own in parts:
        d = PL.runs_above_expected(career, own, 1)
        usual = d.runs.sum() / max(d.innings.sum(), 1)
        each.append(d.assign(section=sec, worth=d.above / usual if usual else 0.0))
    if not each:
        return PL.runs_above_expected(career, ids, min_innings).assign(worth=[])
    d = pd.concat(each, ignore_index=True)
    if len(parts) > 1:
        inn = PL.innings(career, ids)
        team, usually = inn.groupby("player").team.last(), inn.groupby("player").position.agg(lambda s: int(s.mode().iloc[0]))
        d = d.groupby("player")[["innings", "runs", "expected", "above", "worth"]].sum().reset_index()
        d["team"], d["usual_position"] = d.player.map(team), d.player.map(usually)
        d["per_innings"] = d.above / d.innings
    d = d[d.innings >= min_innings]
    return WF.only(career, secs, "bat", d.sort_values(["worth", "player"], ascending=[False, True]).reset_index(drop=True))


def _fair(career, ids, side: str, min_innings: int) -> pd.DataFrame:
    """adjusted_averages (or adjusted_bowling) over several competitions: `average` the plain one of them together; `adjusted`
    and `settled` as a share (%) of the usual in the same competitions (100 = usual)."""
    by = PL.adjusted_averages if side == "bat" else PL.adjusted_bowling
    out = "outs" if side == "bat" else "wickets"
    each = []
    for sec, own in apart(career, ids):
        d = by(career, own, 1)
        kind = PL.kind_of_ids(career, own)
        every = PL.innings(career, own) if side == "bat" else PL.spells(career, own)
        base = every.runs.sum() / max((every.out if side == "bat" else every.wickets).sum(), 1)
        each.append(d.assign(own=d.runs / base, met=d.adj_runs / base, k=PL.SHRINK[kind] * d.innings, rely=d[out] / PL.RELIABLE[kind]))
    d = pd.concat(each, ignore_index=True)
    team = d.groupby("player").team.last()
    g = d.groupby("player")[["innings", "runs", out, "own", "met", "k", "rely"]].sum()
    k = g.k / g.innings
    g["average"], g["adjusted"], g["settled"] = g.runs / g[out].where(g[out] > 0), g.met / g[out].where(g[out] > 0) * 100, (g.own + k) / (g[out] + k) * 100
    g["tag"], g["team"] = np.where(g.rely >= 1, "reliable", "still settling"), team
    return g[g.innings >= min_innings].reset_index()


def adjusted_averages(career, ids, min_innings: int = 5) -> pd.DataFrame:
    parts = apart(career, ids)
    d = PL.adjusted_averages(career, ids, min_innings) if len(parts) <= 1 else _fair(career, ids, "bat", min_innings)
    return WF.only(career, [s for s, _ in parts], "bat", d.sort_values(["settled", "player"], ascending=[False, True]).reset_index(drop=True))


def adjusted_bowling(career, ids, min_innings: int = 5) -> pd.DataFrame:
    parts = apart(career, ids)
    d = PL.adjusted_bowling(career, ids, min_innings) if len(parts) <= 1 else _fair(career, ids, "bowl", min_innings)
    return WF.only(career, [s for s, _ in parts], "bowl", d.sort_values(["settled", "player"]).reset_index(drop=True))


# --------------------------------------------------------------------------- 42 · what wins games · 43 · luck
BIG_STANDS = "More big stands"


def what_wins(career, ids) -> pd.DataFrame:
    """As players.what_wins; several competitions: every game counted once, a big stand by each format's own bar."""
    parts = apart(career, ids)
    if len(parts) <= 1:
        return PL.what_wins(career, ids)
    d = pd.concat([PL.what_wins(career, own) for _, own in parts], ignore_index=True)
    d["measure"] = d.measure.str.replace(r"^More \d+\+ stands$", BIG_STANDS, regex=True)
    d = d.assign(won=d.games * d.won_pct / 100).groupby("measure")[["games", "won"]].sum().reset_index()
    d["won_pct"] = d.won / d.games * 100
    return d.sort_values(["won_pct", "measure"], ascending=[False, True])[["measure", "games", "won_pct"]].reset_index(drop=True)


def expected_wins(career, ids) -> pd.DataFrame:
    """As players.expected_wins; several competitions: each one's expected wins added up."""
    parts = apart(career, ids)
    if len(parts) <= 1:
        return PL.expected_wins(career, ids)
    each = [d for d in (PL.expected_wins(career, own) for _, own in parts) if len(d)]
    if not each:
        return PL.expected_wins(career, ids)
    g = pd.concat(each, ignore_index=True).groupby("team")[["played", "decided", "won", "expected"]].sum().reset_index()
    g["luck"] = g.won - g.expected
    g["win_pct"], g["expected_pct"] = g.won / g.decided.where(g.decided > 0) * 100, g.expected / g.decided.where(g.decided > 0) * 100
    return g.sort_values(["luck", "team"], ascending=[False, True]).reset_index(drop=True)


# --------------------------------------------------------------------------- 44 · match-winners · 45 · dependence
def match_winners(career, ids) -> pd.DataFrame:
    """As players.match_winners; several competitions: added up, out of all the side's wins in them."""
    parts = apart(career, ids)
    if len(parts) <= 1:
        return PL.match_winners(career, ids)
    each = [d for d in (PL.match_winners(career, own) for _, own in parts) if len(d)]
    if not each:
        return PL.match_winners(career, ids)
    m = career.matches[career.matches.match_id.isin(set(ids)) & (career.matches.winner != "")]
    g = pd.concat(each, ignore_index=True).groupby(["player", "team"]).match_winning.sum().reset_index()
    g["team_wins"] = g.team.map(m.groupby("winner").size()).fillna(0).astype(int)
    g["share"] = g.match_winning / g.team_wins.where(g.team_wins > 0) * 100
    return g.sort_values(["match_winning", "share", "player"], ascending=[False, False, True]).reset_index(drop=True)


def dependence(career, ids, min_games: int = 5) -> pd.DataFrame:
    """As players.dependence; several competitions: a big score or haul by each format's own bar, and the win % in the rest of
    the games weighed to where those came."""
    parts = apart(career, ids)
    if len(parts) <= 1:
        return PL.dependence(career, ids, min_games)
    frames = []
    for sec, own in parts:
        bar = bars_for(PL.kind_of_ids(career, own))
        res = PL._outcomes(career, own)
        p = PL._matches_of(career, own)
        r = pd.Series([res.get(k, "NR") for k in zip(p.match_id, p.team)], index=p.index)
        b = career.batting[career.batting.match_id.isin(set(own))]
        w = career.bowling[career.bowling.match_id.isin(set(own))]
        on = set(zip(b.match_id[b.runs >= bar["big"]], b.player[b.runs >= bar["big"]])) | set(zip(w.match_id[w.wickets >= bar["haul"]], w.player[w.wickets >= bar["haul"]]))
        frames.append(p.assign(section=sec, w=(r == "W").astype(int), n=r.isin(["W", "L", "D"]).astype(int), fired=[k in on for k in zip(p.match_id, p.player)]))
    d = pd.concat(frames, ignore_index=True)
    by = ["team", "player", "section"]
    j = d[d.fired].groupby(by).agg(a=("w", "size"), w1=("w", "sum"), n1=("n", "sum")).join(d[~d.fired].groupby(by).agg(b=("w", "size"), w0=("w", "sum"), n0=("n", "sum")), how="outer").fillna(0).reset_index()
    j["e"] = np.where(j.n0 > 0, j.n1 * j.w0 / j.n0.where(j.n0 > 0), 0.0)
    j["m"] = np.where(j.n0 > 0, j.n1, 0)
    g = j.groupby(["team", "player"])[["a", "b", "w1", "n1", "e", "m"]].sum().reset_index()
    g = g[(g.a + g.b >= min_games) & (g.a >= 2) & (g.b >= 2)]
    t = pd.DataFrame(dict(team=g.team, player=g.player, games=(g.a + g.b).astype(int), fired=g.a.astype(int), pct_fired=g.w1 / g.n1.where(g.n1 > 0) * 100, pct_not=g.e / g.m.where(g.m > 0) * 100))
    t["gap"] = t.pct_fired - t.pct_not
    t = t.dropna(subset=["gap"]).sort_values(["gap", "player"], ascending=[False, True]).groupby("team").head(1).reset_index(drop=True)
    t.attrs.update(big=None, haul=None)
    return t


# --------------------------------------------------------------------------- 46 · style maps
def styles(career, ids, seasons_of=None, least: dict | None = None) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """(batters, bowlers, usual) for the style maps of several competitions: every figure as a share (%) of the usual in the same
    competitions, 100 = usual. Batters: x their average, y their strike rate; bowlers: x their economy, y the balls they need for a
    wicket (both better low). Those in a side for it, with enough balls (`least`: {kind: balls}, counted in parts of each)."""
    parts = apart(career, ids)
    secs = [s for s, _ in parts]
    bats, bowls = [], []
    for sec, own in parts:
        b, w, _, base = player_tables(career, Scope(sections=[sec], only=tuple(own)))
        need = (least or {}).get(base.kind, 1)
        bats.append(b.assign(due_runs=b.outs * base.average, due_fast=b.balls * base.strike_rate / 100, enough=b.balls / need, above=b.runs_above_average / base.runs_per_innings))
        bowls.append(w.assign(due_cost=w.balls * base.economy / 6, due_wkts=w.balls / base.bowl_strike_rate, enough=w.balls / need, above=w.runs_saved / base.runs_per_innings))
    b = pd.concat(bats, ignore_index=True)
    w = pd.concat(bowls, ignore_index=True)
    join = lambda t: " / ".join(sorted({x for v in t for x in str(v).split(" / ")}))   # noqa: E731
    bt, wt = b.groupby("player").teams.agg(join), w.groupby("player").teams.agg(join)
    b = b.groupby("player")[["runs", "outs", "balls", "due_runs", "due_fast", "enough", "above"]].sum()
    w = w.groupby("player")[["runs", "balls", "wickets", "due_cost", "due_wkts", "enough", "above"]].sum()
    b["average"], b["strike_rate"], b["teams"] = b.runs / b.due_runs.where(b.due_runs > 0) * 100, b.runs / b.due_fast.where(b.due_fast > 0) * 100, bt
    w["economy"], w["strike_rate"], w["teams"] = w.runs / w.due_cost.where(w.due_cost > 0) * 100, w.due_wkts / w.wickets.where(w.wickets > 0) * 100, wt
    b, w = b[b.enough >= 1].reset_index(), w[w.enough >= 1].reset_index()
    return WF.only(career, secs, "bat", b), WF.only(career, secs, "bowl", w), dict(kind="several")


# --------------------------------------------------------------------------- 47 · boom or bust
def boom_or_bust(career, ids, min_innings: int = 8) -> pd.DataFrame:
    """As players.boom_or_bust, those in a side to bat set beside each other. Several competitions: a big score by each format's
    own bar; `low` and `big_`: how many more points of their innings than the usual batter's in the same competitions were under
    ten, and big; the spread against the player's own usual in each."""
    parts = apart(career, ids)
    secs = [s for s, _ in parts]
    cols = ["player", "team", "innings", "mean", "low_pct", "big_pct", "spread", "low", "big_", "label"]
    inn = PL.innings(career, ids)
    inn = inn[inn.player.isin(WF.who(career, secs, "bat"))]
    if inn.empty:
        return pd.DataFrame(columns=cols)
    bar = {s: bars_for(k)["boom"] for s, k in kinds(career, ids).items()}
    inn = inn.assign(lo=(inn.runs < 10).astype(float), hi=(inn.runs >= inn.section.map(bar)).astype(float))
    k = ["player", "section"]
    own = inn.groupby(k).runs.transform("mean")
    inn["shape"] = inn.runs / own.where(own > 0)
    per = inn.groupby(k).agg(n=("runs", "size"), lo=("lo", "mean"), hi=("hi", "mean")).reset_index()
    enough = per[per.n >= min_innings]
    usual = enough.groupby("section")[["lo", "hi"]].median()
    # (a competition where nobody has eight innings yet: its innings all together)
    rest = inn.groupby("section")[["lo", "hi"]].mean()
    usual = usual.reindex(rest.index).fillna(rest)
    per["ulo"], per["uhi"] = per.n * per.section.map(usual.lo), per.n * per.section.map(usual.hi)
    due = per.groupby("player")[["ulo", "uhi"]].sum()
    g = inn.groupby("player").agg(innings=("runs", "size"), mean=("runs", "mean"), low_pct=("lo", "mean"), big_pct=("hi", "mean"), spread=("shape", lambda s: s.std(ddof=0)), team=("team", "last"))
    g[["low_pct", "big_pct"]] *= 100
    g["low"], g["big_"] = g.low_pct - due.ulo / g.innings * 100, g.big_pct - due.uhi / g.innings * 100
    g = g[g.innings >= min_innings].reset_index()
    lo, hi = g.low.round(9), g.big_.round(9)
    g["label"] = np.select([(lo > 0) & (hi > 0), (lo <= 0) & (hi > 0), (lo <= 0) & (hi <= 0)], ["Boom or bust", "Reliable and big", "Steady, rarely big"], "Struggling")
    d = g.sort_values(["spread", "player"], ascending=[False, True])[cols].reset_index(drop=True)
    one = len(parts) == 1
    d.attrs.update(big=bar[secs[0]] if one else None, low_median=float(usual.lo.iloc[0] * 100) if one else 0.0, big_median=float(usual.hi.iloc[0] * 100) if one else 0.0)
    return d
