"""Going through a table player by player, quickly (24 December: the speed work).

`for p, g in d.groupby("player")` makes a small table for every player, and every figure asked of it (`g.runs.sum()`) takes a thousand times longer than adding
the numbers up: a second or two for the players of one competition. `each` hands over the same rows, in the same order, as plain arrays."""

from __future__ import annotations

import numpy as np
import pandas as pd


def each(d: pd.DataFrame, by: str, *cols: str):
    """(key, column, column...) for every different value of the column `by`, in the order `groupby` gives them (sorted; rows without a value left out), each
    column holding that key's rows in the order they come in `d`."""
    codes, keys = pd.factorize(d[by], sort=True)
    order = np.argsort(codes, kind="stable")
    order = order[int(np.searchsorted(codes[order], 0)):]       # (the rows without a value have the code -1)
    codes = codes[order]
    if not len(codes):
        return
    cut = [0, *(np.flatnonzero(np.diff(codes)) + 1).tolist(), len(codes)]
    data = [d[c].to_numpy()[order] for c in cols]
    names = list(keys)
    for a, z in zip(cut[:-1], cut[1:]):
        yield names[codes[a]], *[x[a:z] for x in data]


def of_player(career, table: str, player: str, ids=None, only: str = "") -> pd.DataFrame:
    """One player's rows of the career's `table` ("batting" or "bowling"), in its order: as `career.batting[career.batting.player == player]`, but found
    once for everybody instead of looking through every row there is each time (a player's page asks dozens of times). `ids`: only in these matches; `only`:
    those where this column isn't nought (did_bat, balls, out)."""
    from .keep import on_career
    t = getattr(career, table)

    def make():
        codes, names = pd.factorize(t.player)
        order = np.argsort(codes, kind="stable")
        order = order[int(np.searchsorted(codes[order], 0)):]       # (a row without a player has the code -1)
        cut = np.searchsorted(codes[order], np.arange(1, len(names)))
        return dict(zip(names, np.split(order, cut))) if len(names) else {}
    at = on_career(career, ("rows_by_player", table, id(t)), make)
    d = t.iloc[at.get(player, np.empty(0, dtype=int))]
    if ids is not None:
        d = d[d.match_id.isin(ids if isinstance(ids, (set, frozenset, pd.Series)) else set(ids))]
    return d[d[only].astype(bool)] if only else d
