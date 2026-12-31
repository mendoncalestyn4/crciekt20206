"""How deep a side's batting goes, and the free runs its bowlers give away: the sums (the owner's picks of 30 December: 69E, 69F, 69G, 71A, 71B; the words are server/deepbat.py's).

"The usual" is always that of the same competition: what everybody makes in that place, what every side makes once its first three are done, how often a side wins from there. Several
competitions together: each innings (or match) beside its own competition's usual, then added up. A side at home is measured against sides at home, one away against sides away."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .keep import ids_key, matches_of, on_career
from .stats import begun_in, named_eleven, win_pct

FEW = 20           # innings of a side in these matches before they have a usual of their own; under it the whole competition's
GROUP = 10         # innings in one of the three groups (fail, do their job, shine) before that group has one
RANKED = 3         # innings (or matches) before a side is on a list
GROUPS = ("fail", "job", "shine")


def _there(m: pd.DataFrame, team: pd.Series, venue: str) -> np.ndarray:
    """Which rows are a side at that venue; `m` are the matches of the rows, one for one."""
    if venue == "all":
        return np.ones(len(m), dtype=bool)
    neutral = m.neutral.to_numpy(dtype=bool)
    return neutral if venue == "neutral" else (m["home" if venue == "home" else "away"].to_numpy() == team.to_numpy()) & ~neutral


def _here(career, d: pd.DataFrame, ids, side: str, venue: str) -> pd.DataFrame:
    d = d[d.match_id.isin(set(ids))]
    m = career.matches.set_index("match_id").loc[d.match_id]
    return d[_there(m, d[side], venue)]


def innings(career, section: str, ids=None, venue: str = "all") -> pd.DataFrame:
    """Every innings of a side: match_id, innings_no, team, first (runs of the first three), gone (how many of them were out), mid (4 to 7), tail (8 to 11), later (somebody after the
    first three batted), total, o (W, L, D, T or NR, for the side batting)."""
    key = ("deep_innings", section, None if ids is None else ids_key(ids), venue)

    def make():
        some = list(matches_of(career, section)) if ids is None else ids
        b = _here(career, career.batting, some, "team", venue)
        b = b[b.did_bat.astype(bool) & b.position.between(1, 11)]
        first, mid = b.position.le(3).to_numpy(), b.position.between(4, 7).to_numpy()
        run = b.runs.to_numpy(dtype=float)
        b = b[["match_id", "innings_no", "team"]].assign(first=run * first, gone=b.out.astype(int).to_numpy() * first, mid=run * mid, tail=run * ~(first | mid), later=(~first).astype(int))
        d = b.groupby(["match_id", "innings_no", "team"], as_index=False)[["first", "gone", "mid", "tail", "later"]].sum()
        d = d.merge(begun_in(career)[["match_id", "innings_no", "runs"]].rename(columns={"runs": "total"}), on=["match_id", "innings_no"], how="left")
        m = career.matches.set_index("match_id").loc[d.match_id]
        won, kind = m.winner.fillna("").to_numpy(), m.result_type.to_numpy()
        d["o"] = np.select([won == d.team.to_numpy(), won != "", kind == "draw", kind == "tie"], ["W", "L", "D", "T"], "NR")
        d["section"] = section
        return d
    return on_career(career, key, make)


# --------------------------------------------------------------------------- 69E · man by man
def by_place(career, section: str, ids=None, venue: str = "all") -> tuple[pd.Series, float]:
    """What the usual batter makes an innings in each place (1 to 11), and in the first seven together."""
    def make():
        for some in (ids, None):
            b = _here(career, career.batting, matches_of(career, section) if some is None else some, "team", venue)
            b = b[b.did_bat.astype(bool) & b.position.between(1, 11)]
            if some is None or b.position.eq(1).sum() >= FEW:
                break
        return b.groupby("position").runs.mean().reindex(range(1, 12)), float(b.runs[b.position.le(7)].mean())
    return on_career(career, ("usual_place", section, None if ids is None else ids_key(ids), venue), make)


def men(career, parts: list[tuple[str, list]], team: str, venue: str = "all") -> dict | None:
    """The eleven of the side's last match in these, in batting order: n (innings), runs (an innings; None without one), usual (what the usual batter makes in that place), enough (half of
    what the usual first seven make), and how far down the batting goes: to the last one who makes enough before two in a row don't. (One who hasn't batted yet counts as the usual one there.)"""
    every = [i for _, x in parts for i in x]
    b = _here(career, career.batting, every, "team", venue)
    b = b[(b.team == team) & b.position.between(1, 11)]
    if b.empty:
        return None
    m = career.matches[career.matches.match_id.isin(set(b.match_id))].sort_values(["date", "match_id"])
    full = set(named_eleven(career, b).match_id)
    if not full:
        return None
    last = m[m.match_id.isin(full)].iloc[-1]
    x = b[b.match_id == last.match_id]
    x = x[x.innings_no == x.innings_no.min()].sort_values("position", kind="stable")
    sec = dict(zip(m.match_id, m.section))
    b = b[b.did_bat.astype(bool)]
    b = b.assign(section=b.match_id.map(sec))
    ids = dict(parts)
    us = {s: by_place(career, s, ids[s], venue) for s in {*b.section, last.section}}
    out = []
    for r in x.itertuples():
        mine = b[b.player == r.player]
        n = mine.groupby("section").runs.size().to_dict() or {last.section: 0}
        w = {s: k or 1 for s, k in n.items()}
        spread = lambda f: sum(f(s) * k for s, k in w.items()) / sum(w.values())   # noqa: E731, B023
        place = int(r.position)
        usual, seven = spread(lambda s: float(us[s][0].get(place, np.nan))), spread(lambda s: us[s][1])      # noqa: B023
        out.append(dict(place=place, player=r.player, n=len(mine), runs=float(mine.runs.mean()) if len(mine) else None, usual=None if np.isnan(usual) else usual, enough=seven / 2))
    makes = [(q["usual"] or 0.0 if q["runs"] is None else q["runs"]) >= q["enough"] for q in out]
    stop = next((i for i in range(len(makes) - 1) if not makes[i] and not makes[i + 1]), len(makes))
    good = [i for i in range(stop) if makes[i]]
    return dict(men=out, makes=makes, deep=out[good[-1]]["place"] if good else 0, match=last)


# --------------------------------------------------------------------------- 69F · when the top three fail
def lines(career, section: str) -> tuple[int, int]:
    """Where the first three fail and where they shine, in runs: under two-thirds of what the usual first three make together in the competition, and that or more (to the nearest five; fixed
    for the competition, whatever the season)."""
    u = _counted(innings(career, section))["first"].mean()
    u = 0.0 if np.isnan(u) else float(u)
    low = max(5, int(5 * np.floor(u * 2 / 3 / 5 + 0.5)))
    return low, max(low + 5, int(5 * np.floor(u / 5 + 0.5)))


def _counted(d: pd.DataFrame) -> pd.DataFrame:
    """Without ties and matches without a result (neither won nor lost)."""
    return d[d.o.isin(["W", "L", "D"])]


def grouped(career, section: str, ids=None, venue: str = "all") -> pd.DataFrame:
    """The innings with their group. One that ended with the first three still there, short of the failing line, is left out: there was no more to make (a small target, rain)."""
    d = _counted(innings(career, section, ids, venue))
    low, high = lines(career, section)
    d = d.assign(group=np.select([d["first"] < low, d["first"] < high], ["fail", "job"], "shine"))
    return d[~((d.group == "fail") & (d.gone < 3))]


def top_three(career, parts: list[tuple[str, list]], team: str, venue: str = "all") -> list[dict]:
    """The three groups: the side's innings in each (latest first), how often they won and what they made, and the same of the usual side."""
    here = {s: grouped(career, s, ids, venue) for s, ids in parts}
    out = []
    when = career.matches.set_index("match_id")
    for g in GROUPS:
        mine = pd.concat([d[(d.team == team) & (d.group == g)] for d in here.values()])
        n = {s: int(((d.team == team) & (d.group == g)).sum()) for s, d in here.items()}
        w = {s: k for s, k in n.items() if k} or {s: 1 for s in here}
        us = []
        for s, k in w.items():
            for d in (here[s], grouped(career, s, None, venue), grouped(career, s)):
                d = d[d.group == g]
                if len(d) >= GROUP:
                    break
            if len(d):
                us.append((k, win_pct(*(int((d.o == o).sum()) for o in "WLD")), float(d.total.mean())))
        tot = sum(k for k, *_ in us)
        mine = mine.assign(date=when.date.reindex(mine.match_id).to_numpy()).sort_values(["date", "match_id", "innings_no"], ascending=False, kind="stable")
        out.append(dict(group=g, innings=mine, n=len(mine), won=int((mine.o == "W").sum()), total=float(mine.total.mean()) if len(mine) else None,
                        usual_win=sum(k * w_ for k, w_, _ in us) / tot if tot else None, usual_total=sum(k * t for k, _, t in us) / tot if tot else None))
    return out


# --------------------------------------------------------------------------- 69G · whose batting goes deepest
def deepest(career, parts: list[tuple[str, list]], team: str, venue: str = "all") -> tuple[pd.DataFrame, dict]:
    """Every side's runs an innings from its middle order and its tail (innings in which somebody after the first three batted), the most first; several competitions: as a share (%) of what the
    usual side makes there after the first three. And the usual side's own."""
    d = pd.concat([innings(career, s, ids, venue).query("later > 0") for s, ids in parts])
    if d.empty:
        return pd.DataFrame(), {}
    one = d.section.nunique() == 1
    us = d.groupby("section").apply(lambda g: pd.Series(dict(after=(g["mid"] + g["tail"]).mean(), first=g["first"].mean())), include_groups=False)
    d = d.assign(due=d.section.map(us["after"]), due1=d.section.map(us["first"]))
    t = d.groupby("team").agg(n=("mid", "size"), mid=("mid", "sum"), tail=("tail", "sum"), first=("first", "sum"), due=("due", "sum"), due1=("due1", "sum")).reset_index()
    by = t.n if one else t.due / 100
    t["first"] = t["first"] / (t.n if one else (t.due1 / 100).where(t.due1 > 0))
    t["mid"], t["tail"] = t["mid"] / by.where(by > 0), t["tail"] / by.where(by > 0)
    t["after"] = t["mid"] + t["tail"]
    t = t[(t.n >= RANKED) | (t.team == team)].dropna(subset=["after"]).sort_values(["after", "team"], ascending=[False, True], kind="stable").reset_index(drop=True)
    t["place"] = t.after.round(6).rank(method="min", ascending=False).astype(int)
    return t, dict(after=float(us["after"].iloc[0]) if one else 100.0, first=float(us["first"].iloc[0]) if one else 100.0, one=one)


# --------------------------------------------------------------------------- 71A · free runs given away
def free(career, parts: list[tuple[str, list]], team: str, venue: str = "all") -> tuple[pd.DataFrame, dict]:
    """The wides and no-balls each side's bowlers give away a match, the fewest first; several competitions: as a share (%) of what the usual side gives away in them. Byes and leg byes, which
    no bowler is charged with, stand beside them."""
    each = []
    for s, ids in parts:
        i = _here(career, begun_in(career), ids, "opposition", venue)
        if len(i):
            g = i.groupby("opposition").agg(n=("match_id", "nunique"), wides=("wides", "sum"), no_balls=("no_balls", "sum"), byes=("byes", "sum"), leg_byes=("leg_byes", "sum"))
            each.append(g.assign(due=(g.wides.sum() + g.no_balls.sum()) / g.n.sum() * g.n))
    if not each:
        return pd.DataFrame(), {}
    one = len(each) == 1
    t = pd.concat(each).groupby(level=0).sum().rename_axis("team").reset_index()
    every = t[["n", "wides", "no_balls", "due"]].sum()
    t["gave_w"], t["gave_n"] = t.wides, t.no_balls
    by = t.n if one else (t.due / 100).where(t.due > 0)
    for k in ("wides", "no_balls"):
        t[k] = t[k] / by
    t["byes"], t["leg_byes"] = t.byes / t.n, t.leg_byes / t.n
    t["value"] = t.wides + t.no_balls
    t = t[(t.n >= RANKED) | (t.team == team)].dropna(subset=["value"]).sort_values(["value", "team"], kind="stable").reset_index(drop=True)
    t["place"] = t.value.round(6).rank(method="min").astype(int)
    return t, dict(value=float((every.wides + every.no_balls) / every.n) if one else 100.0, no_balls=float(every.no_balls / every.n) if one else None, one=one, any=bool(every.wides + every.no_balls))


# --------------------------------------------------------------------------- 71B · given and got
def given(career, ids, team: str) -> pd.DataFrame:
    """Each match's wides and no-balls, the latest first: gave (the side's bowlers) and got (the other side's), with the opponent, the result and the match."""
    i = begun_in(career)[begun_in(career).match_id.isin(set(ids)) & ((begun_in(career).team == team) | (begun_in(career).opposition == team))]
    i = i.assign(free=i.wides + i.no_balls)
    gave, got = i[i.opposition == team].groupby("match_id").free.sum(), i[i.team == team].groupby("match_id").free.sum()
    m = career.matches[career.matches.match_id.isin(set(i.match_id))].sort_values(["date", "match_id"], ascending=False, kind="stable")
    opp = m.away.where(m.home == team, m.home)
    o = np.select([m.winner == team, m.winner == opp, m.result_type == "draw", m.result_type == "tie"], ["W", "L", "D", "T"], "NR")
    return pd.DataFrame(dict(match_id=m.match_id, date=m.date, section=m.section, opp=opp, o=o, gave=m.match_id.map(gave).fillna(0).astype(int), got=m.match_id.map(got).fillna(0).astype(int))).reset_index(drop=True)
