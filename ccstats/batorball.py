"""Bat or ball: what was behind each win and each defeat (round 9, N7; the owner's pick of 23 December).

Every match a side won or lost: how many runs its batting was worth above (or below) the usual, and how many its bowling
was, each against the usual of that competition in that season (April to March, as the game's year runs):

* multi-day cricket: an innings is worth its runs less what the wickets it lost usually cost (the season's runs a
  wicket), both innings together;
* one-day and T20 cricket: its runs less what the balls it used usually bring, less (or plus) the wickets it lost beyond
  the usual for those balls, each at what a wicket is worth there (COST);
* a side's bowling is the other side's batting turned round.

In a defeat the weaker of the two was mainly to blame; in a win the stronger of the two was mainly behind it. A match
with no winner has neither. Checked on the owner's save (England, Tests, whole career): 57% of the defeats mainly the
bowling."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .seasonal import april_year
from .stats import begun_in, KIND

COST = {"t20": 5.6, "one": 8.8}   # what a wicket is worth in runs of the innings total (measured on 1,042 T20Is, 1,124 ODIs)
SEASON_MIN = 20                   # innings of a year before it's its own usual (else the competition's, all years)
USUAL_MIN = 10                    # innings before there's a usual at all
NEAR = {"t20": 5, "one": 8, "multi": 20}     # runs between the two that say "a little more", not "mainly"
COLS = ["match_id", "team", "opposition", "section", "season", "date", "kind", "won", "bat", "bowl", "mainly", "near"]


def _counted(career) -> pd.DataFrame:
    """The innings a usual is made from: a ball bowled, and a result."""
    i = begun_in(career)
    return i[(i.balls > 0) & i.match_id.map(career.matches.set_index("match_id").result_type).ne("no result")]


def _usuals(career, sections) -> dict:
    """{(section, year): (runs a wicket, runs a ball, wickets a ball)} for every April-to-March year of these
    competitions: its own when it has SEASON_MIN innings, else the competition's over all its years, else the same kind
    of cricket's in the whole career; None with fewer than USUAL_MIN innings even then."""
    m = career.matches.set_index("match_id")
    i = _counted(career)
    i = i.assign(section=i.match_id.map(m.section), year=i.match_id.map(m.date).map(april_year),
                 kind=i.match_id.map(m.format).map(KIND))

    def rate(d):
        r, w, b = d.runs.sum(), d.wickets.sum(), d.balls.sum()
        return (r / w if w else np.nan, r / b, w / b) if b and w else None
    kinds = {k: g for k, g in i.groupby("kind")}
    out: dict = {}
    for sec, g in i[i.section.isin(set(sections))].groupby("section"):
        whole = g if len(g) >= USUAL_MIN else kinds.get(g.kind.iloc[0], g)
        base = rate(whole) if len(whole) >= USUAL_MIN else None
        for year, s in g.groupby("year"):
            out[(sec, year)] = rate(s) if len(s) >= SEASON_MIN else base
    return out


def table(career, ids) -> pd.DataFrame:
    """One row per side of every match in `ids` that had a winner (COLS)."""
    from .keep import by_matches
    m = career.matches[career.matches.match_id.isin(set(ids))]
    # (the usual comes from the whole competition, so its matches are part of what's kept)
    around = career.matches[career.matches.section.isin(set(m.section))].match_id
    kinds = set(m.format.map(KIND))
    # (as _usuals counts them: a washed-out game's innings made it look like enough, so the answer was kept under this competition's matches alone, while its usual came from
    # every one of its kind of cricket: matches of another one came in and it stayed as it was, 25 December)
    sec = _counted(career).match_id.map(career.matches.set_index("match_id").section).value_counts()
    if any(sec.get(s, 0) < USUAL_MIN for s in set(m.section)):
        around = career.matches[career.matches.format.map(KIND).isin(kinds)].match_id
    return by_matches(career, "batorball", around, lambda: _table(career, set(m.match_id)), ("ccstats.batorball", "ccstats.stats"),
                      extra=tuple(sorted(m.match_id))).copy()


def _table(career, ids: set) -> pd.DataFrame:
    m = career.matches[career.matches.match_id.isin(ids) & career.matches.result_type.eq("win")]
    if m.empty:
        return pd.DataFrame(columns=COLS)
    usual = _usuals(career, set(m.section))
    info = m.set_index("match_id")
    i = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id)) & (begun_in(career).balls > 0)].copy()
    i["kind"] = i.match_id.map(info.format).map(KIND)
    key = list(zip(i.match_id.map(info.section), i.match_id.map(info.date).map(april_year)))
    u = [usual.get(k) for k in key]
    i["avg"], i["rpb"], i["wpb"] = ([x[j] if x else np.nan for x in u] for j in range(3))
    cost = i.kind.map(COST)
    i["v"] = np.where(i.kind == "multi", i.runs - i.wickets * i.avg,
                      i.runs - i.balls * i.rpb - (i.wickets - i.balls * i.wpb) * cost)
    bat = i.groupby(["match_id", "team"]).v.agg(lambda x: x.sum(min_count=1))
    rows = []
    for r in m.itertuples():
        a, b = bat.get((r.match_id, r.home), np.nan), bat.get((r.match_id, r.away), np.nan)
        if not (np.isfinite(a) and np.isfinite(b)):
            continue          # (nothing to go by: too few games to have a usual, or a side that never batted)
        kind = KIND.get(r.format, "one")
        for team, opp, own, theirs in ((r.home, r.away, a, b), (r.away, r.home, b, a)):
            won, bowl = r.winner == team, -theirs
            mainly = ("bat" if own > bowl else "ball") if won else ("bat" if own < bowl else "ball")
            rows.append(dict(match_id=r.match_id, team=team, opposition=opp, section=r.section, season=str(r.season),
                             date=r.date, kind=kind, won=won, bat=float(own), bowl=float(bowl), mainly=mainly,
                             near=abs(own - bowl) < NEAR[kind]))
    return pd.DataFrame(rows, columns=COLS)


def shares(d: pd.DataFrame) -> dict:
    """{'lost': {n, bat, ball}, 'won': {...}}: how many defeats and wins were mainly the batting or the bowling."""
    out = {}
    for k, won in (("lost", False), ("won", True)):
        q = d[d.won == won]
        bat = int((q.mainly == "bat").sum())
        out[k] = dict(n=len(q), bat=bat, ball=len(q) - bat)
    return out


def of_match(career, match_id: str) -> pd.DataFrame:
    """The match's two rows (empty when nobody won it, or there's no usual to go by yet)."""
    return table(career, [match_id])


def runs_said(v: float) -> str:
    """"48 runs above the usual", "1 run below the usual", "level with the usual"."""
    k = int(round(v))
    return "level with the usual" if k == 0 else f"{abs(k):,} run{'' if abs(k) == 1 else 's'} {'above' if k > 0 else 'below'} the usual"


def line(r) -> str:
    """One match in words, for the match page: what was behind it, with both sides of it in runs. (`r`: a row of table)"""
    what = {"bat": "batting", "ball": "bowling"}
    main, other = what[r.mainly], what["ball" if r.mainly == "bat" else "bat"]
    a, b = (r.bat, r.bowl) if r.mainly == "bat" else (r.bowl, r.bat)
    how = "a little more the" if r.near else "mainly the"
    return (f"{r.team} {'won it' if r.won else 'lost it'}, {how} {main}: worth {runs_said(a)}, the {other} {runs_said(b)}.")
