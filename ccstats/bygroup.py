"""Going through a table player by player, quickly (24 December: the speed work).

`for p, g in d.groupby("player")` makes a small table for every player, and every figure asked of it (`g.runs.sum()`) takes a thousand times longer than adding
the numbers up: a second or two for the players of one competition. `each` hands over the same rows, in the same order, as plain arrays."""

from __future__ import annotations

import weakref

import numpy as np
import pandas as pd

from .few import Few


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


class Grouped:
    """A table's rows by the values of one column (or of two or three together), sorted as `groupby` sorts them, with each figure added up in one go: what
    `groupby(...).agg(...)` gives, many times quicker on the small tables the pages are full of (24 December). A row without one of the values is left out.
    `keys`: the groups (an Index, or a MultiIndex); the figures come as arrays in their order."""

    def __init__(self, d: pd.DataFrame, *by: str):
        parts = [pd.factorize(d[k], sort=True) for k in by]
        code, names = parts[0][0].astype("int64"), parts[0][1]
        for c, more in parts[1:]:
            code = np.where((code < 0) | (c < 0), -1, code * max(len(more), 1) + c)
        self.has = code >= 0
        code = code[self.has]
        if len(by) == 1:
            self.keys, self.at = pd.Index(names, name=by[0]), code
        else:
            u, self.at = np.unique(code, return_inverse=True)
            levels = []
            for _, more in reversed(parts[1:]):
                levels.append(more[u % max(len(more), 1)])
                u = u // max(len(more), 1)
            self.keys = pd.MultiIndex.from_arrays([names[u], *reversed(levels)], names=list(by))
        self.d, self.n = d, len(self.keys)

    def col(self, x) -> np.ndarray:
        return (self.d[x].to_numpy() if isinstance(x, str) else np.asarray(x))[self.has]

    def size(self) -> np.ndarray:
        return np.bincount(self.at, minlength=self.n).astype("int64")

    def sum(self, x) -> np.ndarray:
        """The column (or these values, one a row) added up: whole numbers stay whole."""
        x = self.col(x)
        got = np.bincount(self.at, x.astype("float64"), self.n)
        return got if x.dtype.kind == "f" else got.astype("int64")

    def max(self, x) -> np.ndarray:
        x = self.col(x)
        top = np.full(self.n, x.min() if len(x) else 0, dtype=x.dtype)
        np.maximum.at(top, self.at, x)
        return top

    def median(self, x) -> np.ndarray:
        from .coded import median
        return median(self.at, self.col(x), self.n)

    def nunique(self, x) -> np.ndarray:
        """How many different values there are (missing ones left out)."""
        codes, names = pd.factorize(self.col(x))
        k = self.at[codes >= 0] * max(len(names), 1) + codes[codes >= 0]
        return np.bincount(np.unique(k) // max(len(names), 1), minlength=self.n).astype("int64")

    def _rows(self) -> np.ndarray:
        return np.flatnonzero(self.has)

    def last(self) -> np.ndarray:
        """Where each group's last row stands in the table."""
        out = np.full(self.n, -1, dtype="int64")
        out[self.at] = self._rows()              # (the last one written stays)
        return out

    def best(self, x) -> np.ndarray:
        """Where each group's row with the highest value stands in the table: the last one of several level."""
        x, rows = self.col(x), self._rows()
        order = np.lexsort((np.arange(len(x)), x, self.at))
        out = np.full(self.n, -1, dtype="int64")
        out[self.at[order]] = rows[order]
        return out


def most_often(who: pd.Series, what: pd.Series) -> dict:
    """{each of `who`: the whole number they have most often in `what`; of several level, the smallest}: as `groupby(who)[what].agg(lambda s: int(s.mode().iloc[0]))`."""
    ok = what.notna().to_numpy()
    p, names = pd.factorize(who.to_numpy()[ok])
    v = what.to_numpy()[ok].astype("int64")
    if not len(v):
        return {}
    low = int(v.min())
    wide = int(v.max()) - low + 1
    pair, n = np.unique(p.astype("int64") * wide + (v - low), return_counts=True)
    order = np.lexsort((pair, -n, pair // wide))                  # (each one's, the most first, then the smallest)
    first = np.unique(pair[order] // wide, return_index=True)[1]
    return {names[k // wide]: int(k % wide + low) for k in pair[order][first].tolist()}


class _Rows:
    """Where each value of a table's column stands, found once for every value there is; with each row's match (its row in career.matches) and which rows have
    something in a column, once they're asked for."""

    def __init__(self, career, t: pd.DataFrame, col: str):
        self.t = weakref.ref(t)                                     # (the table itself isn't held on to: another taking its place in memory is seen by this)
        codes, names = pd.factorize(t[col])
        order = np.argsort(codes, kind="stable")
        order = order[int(np.searchsorted(codes[order], 0)):]       # (a row without one has the code -1)
        cut = np.searchsorted(codes[order], np.arange(1, len(names)))
        self.at = dict(zip(names, np.split(order, cut))) if len(names) else {}
        self._match, self._has, self.career = None, {}, career
        self.lately = Few(24)                                       # the last few asked for: {(value, its list of matches, only): (that list, the rows)}
        self.rows = Few(12)                                         # and the rows themselves, by which they are (asked for in several ways)

    def match(self, t: pd.DataFrame) -> np.ndarray:
        if self._match is None:
            self._match = at_matches(self.career, t.match_id)
        return self._match

    def has(self, t: pd.DataFrame, col: str) -> np.ndarray:
        if col not in self._has:
            self._has[col] = t[col].to_numpy().astype(bool)
        return self._has[col]


NONE = np.empty(0, dtype=int)


def _found(career, t: pd.DataFrame, col: str) -> _Rows:
    """Where each value of this table's column stands. (Kept by the table's place in memory; another table that has taken it gets one of its own, put there whole:
    never half of one and half of the other for a page asking in that moment.)"""
    from .keep import on_career
    box = on_career(career, ("rows_by", col, id(t)), lambda: [_Rows(career, t, col)])
    r = box[0]
    if r.t() is not t:
        r = box[0] = _Rows(career, t, col)
    return r


def rows_of(career, t: pd.DataFrame, col: str, value, ids=None, only: str = "") -> pd.DataFrame:
    """The rows of a table of the career's (or one kept with it) whose column `col` is `value`, in their order: as `t[t[col] == value]`, but found once for
    every value there is instead of looking through every row each time (a player's page asks dozens of times). `ids`: only in these matches; `only`: those
    where this column isn't nought (did_bat, balls, out)."""
    from .keep import match_flags
    r = _found(career, t, col)
    # (one page asks for the same rows a dozen times over; a set of matches could change meanwhile, a column of a table or a tuple can't)
    key = (value, id(ids), only) if ids is None or isinstance(ids, (tuple, frozenset, pd.Series, pd.Index)) else None
    got = r.lately.get(key) if key else None
    if got is not None and got[0] is ids:
        return got[1].copy(deep=False)
    at = r.at.get(value, NONE)
    if ids is not None and len(at):
        at = at[match_flags(career, ids)[r.match(t)[at]]]
    if only and len(at):
        at = at[r.has(t, only)[at]]
    which = at.tobytes()
    d = r.rows.get(which)
    if d is None:
        d = r.rows.put(which, t.iloc[at])
    if key:
        r.lately.put(key, (ids, d))
    return d.copy(deep=False)


def of_player(career, table: str, player: str, ids=None, only: str = "") -> pd.DataFrame:
    """One player's rows of the career's `table` ("batting" or "bowling"), in its order (rows_of)."""
    return rows_of(career, getattr(career, table), "player", player, ids, only)


def places(career, table: str, player: str) -> tuple:
    """(the career's `table`, where this player's rows stand in it, each one's match: its row in career.matches, or -1): of_player for a sum that goes through a few
    columns of dozens of players' rows, without making a table of each (that takes half a thousandth of a second)."""
    t = getattr(career, table)
    r = _found(career, t, "player")
    at = r.at.get(player, NONE)
    return t, at, r.match(t)[at]


ANY = object()      # (of_match: any but nought)


def of_match(career, table: str, match_id, **where) -> pd.DataFrame:
    """One match's rows of the career's `table`, in its order: as `t[t.match_id == match_id]`, but found once for every match (rows_of). `where`: only those with
    these values too (did_bat=True, innings_no=1, team="Kent"; ANY: anything but nought)."""
    d = rows_of(career, getattr(career, table), "match_id", match_id)
    for col, v in where.items():
        x = d[col]
        d = d[x > 0] if v is ANY else d[x] if v is True else d[x == v]
    return d


def got_out(career, bowler: str, ids=None) -> pd.DataFrame:
    """Everybody this bowler got out (their rows of the batting), in these matches, in its order."""
    return rows_of(career, career.batting, "bowler", bowler, ids, "out")


def at_matches(career, match_ids) -> np.ndarray:
    """Each match's row in career.matches (-1 where there's none), found once for every match there is."""
    from .keep import on_career
    return on_career(career, ("match_at",), lambda: pd.Index(career.matches.match_id)).get_indexer(match_ids)


def of_matches(career, col: str) -> dict:
    """{match: its value in this column of career.matches}, as Python's own (kept with the career)."""
    from .keep import on_career
    return on_career(career, ("of_matches", col), lambda: dict(zip(career.matches.match_id.tolist(), career.matches[col].tolist())))


def beside_match(career, d: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """`d` with these columns of its matches beside it: as `d.merge(career.matches[["match_id", *cols]], on="match_id", how="left")`, without looking every
    match there is up again each time."""
    at = at_matches(career, d.match_id)
    m = career.matches
    if (at < 0).any() or any(c in d for c in cols):         # (never, in the career's own tables)
        return d.merge(m[["match_id", *cols]], on="match_id", how="left")
    return pd.concat([d.reset_index(drop=True), m[cols].iloc[at].reset_index(drop=True)], axis=1)
