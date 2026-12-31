"""Your winning recipe (round 8, idea 14; the owner's pick of 18 December): the few things that change a team's
results most in a competition, each with the team's win % when it happened and when it didn't (from RECIPE_MIN games
each way), the biggest difference first. Tested on the owner's save: their teams in white-ball games won 78% with a
50+ opening stand, 51% without.

Each ingredient is read from the team's side of every game with a result (draws count as not won):
- a good opening stand (the format's bar: 50 in T20, 60 one-day, 100 multi-day), in their first innings;
- a big score from one batter (50 in T20, 70 one-day, 100 multi-day);
- a big haul from one bowler (4 wickets in white-ball cricket, 5 in multi-day);
- a total above the par (their first innings above the middle first innings here);
- keeping them under the par (the other side's first innings under it);
- few extras given away (under the usual for a side here);
- batting first."""

from __future__ import annotations

import numpy as np
import pandas as pd
from .stats import begun_in

RECIPE_MIN = 10
TOP = {"t20": 50, "one": 70, "multi": 100}
HAUL = {"t20": 4, "one": 4, "multi": 5}


def _of_one(career, ids, team: str) -> pd.DataFrame:
    """`ingredients`, of one competition."""
    from . import partnerships as P
    from .stats import bars_for, kind_of
    m = career.matches[career.matches.match_id.isin(set(ids))]
    kind = kind_of(m)
    mine = m[((m.home == team) | (m.away == team)) & m.result_type.isin(["win", "draw"])]          # (a tie is neither won nor lost, as in every win percentage)
    if mine.empty:
        return pd.DataFrame()
    inn = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id))]
    firsts = inn[inn.team_innings == 1] if "team_innings" in inn else inn.sort_values("innings_no", kind="stable").groupby(
        ["match_id", "team"]).head(1)
    par = float(firsts.runs.median()) if len(firsts) else np.nan
    extras_usual = float(inn.extras.median()) if "extras" in inn and len(inn) else np.nan
    first = firsts.set_index(["match_id", "team"]).runs
    ext = inn.groupby(["match_id", "team"]).extras.sum() if "extras" in inn else pd.Series(dtype=float)
    st = P.stands(career, list(mine.match_id))
    open_ = st[st.wicket == 1].merge(firsts[["match_id", "innings_no"]], on=["match_id", "innings_no"]) \
        .set_index(["match_id", "team"]).runs if len(st) else pd.Series(dtype=float)
    b = career.batting[career.batting.match_id.isin(set(mine.match_id)) & (career.batting.team == team)]
    top = b.groupby("match_id").runs.max()
    w = career.bowling[career.bowling.match_id.isin(set(mine.match_id)) & (career.bowling.team == team)]
    haul = w.groupby(["match_id", "innings_no", "player"]).wickets.sum().groupby("match_id").max()
    good = bars_for(kind)["good_start"]
    rows = []
    for r in mine.itertuples():
        opp = r.away if r.home == team else r.home
        mf, of = first.get((r.match_id, team)), first.get((r.match_id, opp))
        rows.append(dict(
            match_id=r.match_id, won=r.winner == team,
            opening=bool(open_.get((r.match_id, team), 0) >= good),
            top=bool(top.get(r.match_id, 0) >= TOP[kind]),
            haul=bool(haul.get(r.match_id, 0) >= HAUL[kind]),
            above_par=bool(mf is not None and np.isfinite(par) and mf > par),
            under_par=bool(of is not None and np.isfinite(par) and of < par),
            few_extras=bool(np.isfinite(extras_usual) and ext.get((r.match_id, opp), np.inf) < extras_usual),
            bat_first=r.batted_first == team))
    d = pd.DataFrame(rows)
    d.attrs.update(kind=kind, par=par, good=good, extras=extras_usual)
    return d


def ingredients(career, ids, team: str) -> pd.DataFrame:
    """One row per game of `team` here with a result: won (bool) and each ingredient (bool). Every competition by its own bars, par and usual extras (attrs: `bars`, one of
    each competition in the agreed order): one par of 226 for Tests, ODIs and T20Is together was above every T20's total (31 December)."""
    from .together import apart
    parts = [(sec, _of_one(career, own, team)) for sec, own in apart(career, ids)]
    parts = [(sec, d) for sec, d in parts if len(d)]
    if not parts:
        return pd.DataFrame()
    out = pd.concat([d for _, d in parts], ignore_index=True)
    out.attrs["bars"] = [dict(d.attrs, section=sec) for sec, d in parts]
    return out


def recipe(career, ids, team: str) -> list[dict]:
    """[{what, with_n, with_won (%), without_n, without_won (%), diff}] biggest difference first; only ingredients with
    RECIPE_MIN games each way."""
    d = ingredients(career, ids, team)
    if d.empty:
        return []
    bars = d.attrs["bars"]

    def each(value, of=lambda v: f"{v}") -> str:
        """The bar, or each competition's own: "60", "100 in Tests, 60 in ODIs, 50 in T20Is"; past four of them, "its own competition's"."""
        got: dict[str, list[str]] = {}
        for k in bars:
            got.setdefault(of(value(k)), []).append(k["section"])
        if len(got) == 1:
            return next(iter(got))
        return ", ".join(f"{v} in {' and '.join(ss)}" for v, ss in got.items()) if len(bars) <= 4 else ""
    whole = lambda v: f"{v:.0f}"   # noqa: E731
    good, top, haul = each(lambda k: k["good"]), each(lambda k: TOP[k["kind"]]), each(lambda k: HAUL[k["kind"]])
    par, extras = each(lambda k: k["par"], whole), each(lambda k: k["extras"], whole)
    one = lambda v: len(bars) == 1 or v.isdigit()   # noqa: E731
    words = {"opening": f"An opening stand of {good} or more" if one(good) else "A good opening stand for the format" + (f" ({good})" if good else ""),
             "top": f"A batter making {top} or more" if one(top) else "A big score from one batter" + (f" ({top})" if top else ""),
             "haul": f"A bowler taking {haul} wickets or more" if one(haul) else "A big haul from one bowler" + (f" ({haul})" if haul else ""),
             "above_par": f"A first-innings total above the par ({par})" if par else "A first-innings total above the par of its competition",
             "under_par": f"Keeping them under the par ({par}) in their first innings" if par else "Keeping them under the par of its competition in their first innings",
             "few_extras": "Giving away fewer extras than usual" + (f" (under {extras})" if extras else ""),
             "bat_first": "Batting first"}
    out = []
    for col, what in words.items():
        yes, no = d[d[col]], d[~d[col]]
        if len(yes) < RECIPE_MIN or len(no) < RECIPE_MIN:
            continue
        a, b = yes.won.mean() * 100, no.won.mean() * 100
        out.append(dict(what=what, key=col, with_n=len(yes), with_won=float(a), without_n=len(no), without_won=float(b),
                        diff=float(a - b)))
    return sorted(out, key=lambda x: -abs(x["diff"]))


def line(rows: list[dict], team: str, section: str) -> str:
    """'Your winning recipe in ODIs: an opening stand of 60 or more (England won 78%, 51% without).'"""
    if not rows:
        return ""
    r = rows[0]
    what = r["what"][0].lower() + r["what"][1:]
    from .stats import poss
    return (f"{poss(team)} winning recipe in {section}: {what} ({team} won {r['with_won']:.0f}% with it, "
            f"{r['without_won']:.0f}% without).")
