"""Going through a table's rows, or a column's values, the quick way (24 December).

pandas hands out a text column's values one at a time, each looked up on its own, and makes a new kind of row (compiled afresh) every time a table's rows are
gone through. The site does both dozens of times for every page. Here the whole column is turned into a plain list first, twenty times quicker, and each kind
of row is made once and kept. And a column of dates is made of each different day once: a career has a hundred thousand innings on four thousand days, and pandas
made every one of them anew (more than half the time the record books took). What comes out is exactly the same: the same values, of the same kinds, in the same
order."""

from __future__ import annotations

import collections
import itertools

import numpy as np
import pandas as pd

KINDS = 2000            # kinds of row kept (each is a table's column names)
FEW_DAYS = 60           # a shorter column of dates is made as pandas makes it
_kinds: dict = {}
_DONE = "_stats_pack_quick"


def _column(self, k: int) -> list:
    """The k-th column's values as a plain list (the odd kinds, that a list would change, as pandas itself goes through them)."""
    get = getattr(self, "_get_column_array", None)
    x = get(k) if get is not None else self.iloc[:, k]
    return x.tolist() if isinstance(x.dtype, (np.dtype, pd.StringDtype)) else list(x)


def itertuples(self, index: bool = True, name: str | None = "Pandas"):
    """pandas' own `itertuples`, from plain lists and with each kind of row made once."""
    fields = (["Index"] if index else []) + list(self.columns)
    lists = ([self.index.tolist()] if index else []) + [_column(self, k) for k in range(len(self.columns))]
    rows = zip(*lists) if lists else itertools.repeat((), len(self))
    if name is None:
        return rows
    key = (name, *fields)
    kind = _kinds.get(key)
    if kind is None:
        if len(_kinds) >= KINDS:
            _kinds.clear()
        kind = _kinds[key] = collections.namedtuple(name, fields, rename=True)
    return map(kind._make, rows)


def _values(self):
    """pandas' own way through a column, from a plain list."""
    return iter(self.tolist()) if isinstance(self.dtype, (np.dtype, pd.StringDtype)) else _values.__wrapped__(self)


def _days(self) -> list:
    """pandas' own list of a column of dates, each different one made once."""
    if self.ndim > 1 or len(self) < FEW_DAYS:
        return _days.__wrapped__(self)
    _, first, which = np.unique(self.asi8, return_index=True, return_inverse=True)
    each = _days.__wrapped__(self[first])
    return [each[k] for k in which.tolist()]


def install() -> None:
    if getattr(pd.DataFrame.itertuples, _DONE, False):
        return
    for f, own in ((itertuples, pd.DataFrame.itertuples), (_values, pd.Series.__iter__), (_days, pd.arrays.DatetimeArray.tolist)):
        setattr(f, _DONE, True)
        f.__wrapped__ = own
    pd.DataFrame.itertuples = itertuples
    pd.Series.__iter__ = _values
    pd.arrays.DatetimeArray.tolist = _days


install()
