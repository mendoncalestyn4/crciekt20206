"""The career's batting and bowling as whole numbers (24 December: the speed work). A sum over every innings there is, player by player and competition by
competition, spends most of its time comparing names; with every name and every match told by a number once, it adds up a hundred thousand rows in a few
thousandths of a second. Used by the sums that go through the whole career; each gives exactly what the plain one gave (tests/test_carried.py)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd


def of(career) -> SimpleNamespace:
    """names (every player, A to Z), sections (A to Z), teams (A to Z), ids (the matches' names, A to Z); for each match its section (`sec`), its place in the order
    of date (`when`: by date, then match_id) and among the names (`by_name`); and for `bat` and `bowl`, row by row: m (the match's row in career.matches), p (the player's number), t (the team's), -1 where there's none."""
    from .keep import on_career

    def make():
        ms, a, w = career.matches, career.batting, career.bowling
        at = pd.Index(ms.match_id)
        codes, names = pd.factorize(pd.concat([a.player, w.player], ignore_index=True), sort=True)
        tc, teams = pd.factorize(pd.concat([a.team, w.team], ignore_index=True), sort=True)
        sec, sections = pd.factorize(ms.section, sort=True)
        when = np.empty(len(ms), dtype="int64")
        when[ms.reset_index(drop=True).sort_values(["date", "match_id"], kind="stable").index.to_numpy()] = np.arange(len(ms))
        k = len(a)
        ids = ms.match_id.to_numpy(dtype=object)
        by_name = np.empty(len(ms), dtype="int64")
        order = sorted(range(len(ids)), key=ids.__getitem__)
        by_name[order] = np.arange(len(ms))
        return SimpleNamespace(ids=ids[order], by_name=by_name, names=np.asarray(names, dtype=object), sections=np.asarray(sections, dtype=object), teams=np.asarray(teams, dtype=object), sec=sec, when=when,
                               bat=SimpleNamespace(m=at.get_indexer(a.match_id), p=codes[:k], t=tc[:k]), bowl=SimpleNamespace(m=at.get_indexer(w.match_id), p=codes[k:], t=tc[k:]))
    return on_career(career, ("coded",), make)


def total(key: np.ndarray, n: int, *values) -> list[np.ndarray]:
    """For each key 0 to n-1, the sum of each of these columns (whole numbers up to 2 to the 53rd: exact)."""
    return [np.bincount(key, v.astype("float64"), n) for v in values]


def median(key: np.ndarray, values: np.ndarray, n: int) -> np.ndarray:
    """For each key 0 to n-1, the middle value (the two middle ones' mean), nan where there is none."""
    order = np.lexsort((values, key))
    k, v = key[order], values[order].astype("float64")
    size = np.bincount(k, minlength=n)
    start = np.concatenate([[0], np.cumsum(size)[:-1]])
    out = np.full(n, np.nan)
    has = size > 0
    lo, hi = start[has] + (size[has] - 1) // 2, start[has] + size[has] // 2
    out[has] = (v[lo] + v[hi]) / 2
    return out
