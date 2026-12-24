"""Two players (or up to four) side by side, the picked way (the owner's picks of 23 December: 31A the fight card, 32F the start, the peak
and now, 32H whose is it?): the sums under them. The words are server/comparelook.py's. Several competitions together: a rate (an
average, an economy) is each competition's against its own usual first, then added up, so more is always better there; runs, wickets and
hundreds are plain counts."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .stats import KIND, bars_for

STRETCH = (50, 40, 30, 25, 20, 15, 10, 5)      # innings in each of the three rounds: as many as both have twice over
MARKS = {"bat": (10000, 7500, 5000, 2500, 1000, 500, 250), "bowl": (500, 400, 300, 200, 100, 50, 25)}


def innings(career, secs: list[str], ids, player: str, side: str) -> pd.DataFrame:
    """The player's innings here, the oldest first: made (runs, or wickets), cost (times out, or runs given away), balls, not_out, section,
    kind, season, date, `due`: with the bat what the usual batter there makes for the same dismissals, with the ball what the usual bowler
    there gives away for the same wickets."""
    m = career.matches[career.matches.section.isin(secs) & career.matches.match_id.isin(set(ids))].set_index("match_id")
    if side == "bat":
        b = career.batting[career.batting.match_id.isin(m.index) & career.batting.did_bat]
        each = b.groupby(b.match_id.map(m.section))
        usual = each.runs.sum() / each.out.sum().replace(0, np.nan)
        d = b[b.player == player]
        d = pd.DataFrame(dict(match_id=d.match_id, no=d.innings_no, made=d.runs, cost=d.out.astype(int), balls=d.balls, not_out=~d.out.astype(bool)))
        d["due"] = d.cost * d.match_id.map(m.section).map(usual)
    else:
        w = career.bowling[career.bowling.match_id.isin(m.index) & (career.bowling.balls > 0)]
        each = w.groupby(w.match_id.map(m.section))
        usual = each.runs.sum() / each.wickets.sum().replace(0, np.nan)
        d = w[w.player == player]
        d = pd.DataFrame(dict(match_id=d.match_id, no=d.innings_no, made=d.wickets, cost=d.runs, balls=d.balls, not_out=False))
        d["due"] = d.made * d.match_id.map(m.section).map(usual)
    d["section"], d["date"], d["season"] = d.match_id.map(m.section), d.match_id.map(m.date), d.match_id.map(m.season).astype(str)
    d["kind"] = d.match_id.map(m.format).map(KIND).fillna("one")
    return d.sort_values(["date", "match_id", "no"], kind="stable").reset_index(drop=True)


def rate(d: pd.DataFrame, side: str, several: bool) -> float | None:
    """The batting or bowling average over some innings; several competitions: % of the usual there, more always better."""
    if side == "bat":
        return float(d.made.sum() / max(d.due.sum() if several else d.cost.sum(), 1e-9) * (100 if several else 1)) if d.cost.sum() else None
    if several:
        return float(d.due.sum() / d.cost.sum() * 100) if d.cost.sum() and d.made.sum() else None
    return float(d.cost.sum() / d.made.sum()) if d.made.sum() else None


def peak(d: pd.DataFrame, n: int, side: str, several: bool) -> tuple[float, int] | None:
    """(the best average over `n` innings in a row, where it starts)."""
    top = d.made if side == "bat" else d.due if several else d.cost
    low = (d.due if several else d.cost) if side == "bat" else d.cost if several else d.made
    a, b = top.rolling(n).sum().to_numpy(dtype=float), low.rolling(n).sum().to_numpy(dtype=float)
    with np.errstate(all="ignore"):
        v = np.where(b > 0, a / b, np.nan)
    if not np.isfinite(v).any():
        return None
    up = side == "bat" or several
    i = int(np.nanargmax(v) if up else np.nanargmin(v))
    return float(v[i] * (100 if several else 1)), i - n + 1


def rounds(each: dict[str, pd.DataFrame], side: str, several: bool) -> dict | None:
    """{n, rounds: [{name, values: {player: (value, first season, last season)}}]}: the first n innings, the best n in a row and the last n;
    None while somebody has too few."""
    least = min((len(d) for d in each.values()), default=0)
    n = next((x for x in STRETCH if least >= 2 * x), None)
    if n is None:
        return None
    out: dict[str, dict] = {"start": {}, "peak": {}, "now": {}}
    for p, d in each.items():
        for name, x in (("start", d.head(n)), ("now", d.tail(n))):
            v = rate(x, side, several)
            out[name][p] = None if v is None else (v, x.date.iloc[0].year, x.date.iloc[-1].year)
        top = peak(d, n, side, several)
        out["peak"][p] = None if top is None else (top[0], d.date.iloc[top[1]].year, d.date.iloc[top[1] + n - 1].year)
    return dict(n=n, rounds=out)


def things(each: dict[str, pd.DataFrame], side: str, several: bool, last: int, by_season: bool) -> list[dict]:
    """[{id, values: {player: number}, dec, low (fewer is better), unit}]: what can belong to one of them."""
    out = []
    kinds = {k for d in each.values() for k in d.kind.unique()}

    def add(what, fn, dec=0, low=False, unit=""):
        got = {p: fn(d) for p, d in each.items()}
        if all(v is not None and np.isfinite(v) for v in got.values()):
            out.append(dict(id=what, values=got, dec=dec, low=low, unit=unit))
    pct = "%" if several else ""
    down = side == "bowl" and not several                  # a bowling average is better the smaller it is
    add("total", lambda d: int(d.made.sum()))
    add("average", lambda d: rate(d, side, several), dec=0 if several else 1, low=down, unit=pct)
    if side == "bat":
        if "multi" not in kinds and not several:
            add("strike_rate", lambda d: d.made.sum() / d.balls.sum() * 100 if d.balls.sum() else None, dec=1)
        big = {"t20": 50}.get(next(iter(kinds)), 100) if len(kinds) == 1 else 100
        add("hundreds", lambda d: int((d.made >= 100).sum()))
        if kinds == {"multi"}:
            add("doubles", lambda d: int((d.made >= 200).sum()))
        add("high", lambda d: int(d.made.max()) if len(d) else None)
        add("fifties", lambda d: int(((d.made >= 50) & (d.made < 100)).sum()))
        season_mark = 1000 if big == 100 and "multi" in kinds else 500
    else:
        if "multi" not in kinds and not several:
            add("economy", lambda d: d.cost.sum() / d.balls.sum() * 6 if d.balls.sum() else None, dec=2, low=True)
        if not several:
            add("balls", lambda d: d.balls.sum() / d.made.sum() if d.made.sum() else None, dec=1, low=True)
        add("hauls", lambda d: int((d.made >= d.kind.map(lambda k: bars_for(k)["headline_haul"])).sum()))
        if kinds == {"multi"}:
            add("tens", lambda d: int((d.groupby("match_id").made.sum() >= 10).sum()))
        season_mark = 50 if "multi" in kinds else 25
    if by_season:
        tot = {p: d.groupby("season").made.sum() for p, d in each.items()}
        add("best_season", lambda d: int(d.groupby("season").made.sum().max()) if len(d) else None)
        both = set.intersection(*(set(t.index) for t in tot.values())) if tot else set()
        if both:
            on_top = {p: sum(all(tot[p][s] > t[s] for q, t in tot.items() if q != p) for s in both) for p in tot}
            out.append(dict(id="on_top", values=on_top, dec=0, low=False, unit="", of=len(both)))
    if last:
        add("lately", lambda d: rate(d.tail(last), side, several), dec=0 if several else 1, low=down, unit=pct)
    if by_season:
        add("big_seasons", lambda d: int((d.groupby("season").made.sum() >= season_mark).sum()))
        out[-1]["mark"] = season_mark
    if side == "bat":
        add("ducks", lambda d: int(((d.made == 0) & ~d.not_out).sum()), low=True)
    mark = next((x for x in MARKS[side] if all(d.made.sum() >= x for d in each.values())), None)
    if mark:
        add("to_mark", lambda d: int((d.made.cumsum() >= mark).to_numpy().argmax()) + 1, low=True)
        out[-1]["mark"] = mark
    return out


def owners(values: dict[str, float], dec: int, low: bool) -> list[str]:
    """Who has the best of it, as the page would print the numbers: nobody when they're all level."""
    shown = {p: round(float(v), dec) for p, v in values.items()}
    best = min(shown.values()) if low else max(shown.values())
    who = [p for p, v in shown.items() if v == best]
    return [] if len(who) == len(shown) else who
