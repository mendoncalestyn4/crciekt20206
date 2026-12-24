"""The 29 famous real matches of design/ratings/famous_matches.py (their scorecards' totals, balls and falls of wicket, and what people say of each, 0 to
10) as a career, for the tests of the match rating and the win chance."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd

from fakecareer import Book

_spec = importlib.util.spec_from_file_location("famous_matches", Path(__file__).parent.parent / "design" / "ratings" / "famous_matches.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
REAL = _mod.REAL


def career():
    """(the career, {match_id: (name, what people say)})."""
    b, said, fow, more = Book(), {}, [], {}
    for k, r in enumerate(REAL):
        name, kind, section, fmt, inns, winner, margin, stakes, say = r
        mid, day = f"famous-{k:02d}", f"2026-{1 + k // 28:02d}-{1 + k % 28:02d}"
        played = _mod.innings(r)
        teams = list(dict.fromkeys(t for t, *_ in played))
        home, away = teams[0], teams[1]
        res = "draw" if margin == "draw" else "tie" if margin in ("tie", "super over") else "win"
        series = f"s{k}" if stakes in ("decider", "level") else ""
        if series:              # (the matches of the series before it: results alone)
            other = next(t for t in teams if t != winner)
            before = [other] if stakes == "level" else [other, winner]
            for n, w in enumerate(before, start=1):
                b.match(f"{mid}-before-{n}", "2025-12-01", home, away, section=section, fmt=fmt, winner=w, series=series, no=n, length=3)
        b.match(mid, day, home, away, section=section, fmt=fmt, winner=winner if res == "win" else "", result=res, series=series,
                no=len(before) + 1 if series else None, length=3 if series else None, stage={"final": "Final", "semi": "Semi-final"}.get(stakes, ""))
        more[mid] = dict(margin_runs=float(margin[1]) if margin[0] == "runs" else None, margin_wickets=float(margin[1]) if margin[0] == "wickets" else None,
                         innings_win=margin == "innings", super_over=winner if margin == "super over" else "", tiebreak_winner=winner if margin == "super over" else "")
        for n, (team, runs, balls, falls) in enumerate(played, start=1):
            down = next(w for t, x, w, *_ in [inns[n - 1]])
            b.i.append(dict(match_id=mid, innings_no=n, team=team, opposition=next(t for t in teams if t != team), runs=runs, wickets=down, balls=balls))
            fow += [dict(match_id=mid, innings_no=n, team=team, wicket=w, score=s) for w, s in enumerate(falls, start=1)]
        said[mid] = (name, say)
    c = b.career("Famous")
    for col in ("margin_runs", "margin_wickets", "innings_win", "super_over", "tiebreak_winner"):
        c.matches[col] = [more.get(m, {}).get(col, {"innings_win": False, "super_over": "", "tiebreak_winner": ""}.get(col)) for m in c.matches.match_id]
    c.matches[["margin_runs", "margin_wickets"]] = c.matches[["margin_runs", "margin_wickets"]].astype(float)
    c.fow = pd.DataFrame(fow)
    c.count_fielding = False
    return c, said
