"""Everybody twice (deep check 63): a career in which every side and every player has a double, who played the same matches in the opposite order. Whatever the site says of somebody's place among
the others (a rank, a number out of so many, a mark out of 20, a share of players they beat) must be the same for the two: the matches are added up in another order, and the last digit of a sum isn't a
reason to put one of them ahead (found that way on 25 December: the place by impact, and by a season's points)."""

from __future__ import annotations

import copy
import re

import pandas as pd
import pytest

import longcareer as LC
from ccstats.loader import Career

TABLES = ("matches", "innings", "batting", "bowling", "fielding", "fow")


def double(name: str) -> str:
    return f"{name}x" if name else name


def doubled(c: Career) -> Career:
    """The career with a second, mirrored one beside it: the same competitions, every name with an x, the last day first."""
    d = copy.copy(c)
    d.__dict__ = {k: v for k, v in c.__dict__.items() if not k.startswith("_")}
    lo, hi = c.matches.date.min(), c.matches.date.max()
    seasons = {}
    for _, g in c.matches.groupby("section"):
        s = sorted(g.season.unique())
        seasons.update({(g.section.iloc[0], a): b for a, b in zip(s, reversed(s))})
    known = {*c.matches.home, *c.matches.away, *c.batting.player, *c.bowling.player}
    for t in TABLES:
        a = getattr(c, t)
        b = a.copy()
        for col in b.columns:
            if col in ("match_id", "source"):
                b[col] = b[col].astype(str).map(lambda v: f"{v}x")
            elif col == "series_id":
                b[col] = b[col].astype(str).map(lambda v: f"{v}x" if v else v)
            elif b[col].dtype == object or str(b[col].dtype) in ("str", "string"):
                b[col] = b[col].map(lambda v: double(v) if v in known else v)
        if "date" in b.columns:
            b["date"] = lo + (hi - b["date"])
        if t == "matches":
            b["season"] = [seasons[k] for k in zip(b.section, b.season)]
        both = pd.concat([a, b.astype(a.dtypes.to_dict())], ignore_index=True)
        setattr(d, t, both)
    d.matches = d.matches.sort_values(["date", "match_id"], kind="stable").reset_index(drop=True)
    d.times = {}
    return d


@pytest.fixture(scope="module")
def twice():
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    d = doubled(c)
    d.count_fielding = False
    assert len(d.matches) == 2 * len(c.matches) and d.matches.match_id.is_unique
    return d


def places(x, at: str = "", out=None) -> dict:
    """{where: what's said} of everything in an answer that says how somebody stands among the others."""
    out = {} if out is None else out
    if isinstance(x, dict):
        for k, v in x.items():
            places(v, f"{at}/{k}", out)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            places(v, f"{at}[{i}]", out)
    elif isinstance(x, (int, float)) and not isinstance(x, bool) and re.search(r"/(place|rank|of|pct_of|score|percentile|beaten|better|overall|last)$|/attributes", at):
        out[at] = x
    elif isinstance(x, str):
        said = re.findall(r"number [\d,]+ of the [\d,]+|\b\d+(?:st|nd|rd|th) of [\d,]+|\b\d+(?:st|nd|rd|th) (?:best|most|highest|lowest)", x)
        if said:
            out[at] = said
    return out


WHEN = re.compile(r"/(form|last5|last10|journey|streak|arc|stretch|season|seasons|acts|marks|now|labels|rolling|history|age|stretches|best_stretch|by_season|season_table|look/rows|bounce)\b|\[\d+\]/(?:date|day)")


def test_two_who_did_the_same_have_the_same_place(twice):
    from server import playerpage as PP
    b = twice.batting[twice.batting.did_bat].merge(twice.matches[["match_id", "section"]], on="match_id")
    wrong, seen = [], 0
    for sec in ("ODIs", "Indian Premier League", "Tests"):
        g = b[(b.section == sec) & ~b.player.str.endswith("x")].groupby("player").runs.agg(["sum", "size"])
        for p in g[g["size"] >= 4].sort_values("sum", ascending=False).index[::7][:14]:
            one, two = (places(PP.page(twice, q, sec)) for q in (p, double(p)))
            for k in sorted(set(one) & set(two)):
                if WHEN.search(k):
                    continue
                seen += 1
                if one[k] != two[k]:
                    wrong.append((sec, p, k, one[k], two[k]))
    assert seen > 900, seen
    assert not wrong, (len(wrong), wrong[:12])
