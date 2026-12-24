"""Every sort keeps level rows in the order they came in (27 November).

pandas sorts with a quick, unsteady method unless told otherwise, and the maths library underneath picks a different
fast method on different processors. So two rows with the same value (the same count, the same total) could swap
places between one computer and another: the frozen copy of every number found it, comparing this machine with
GitHub's Windows machines. Rather than tell each of the site's ~500 sorts separately (and miss the next one), every
sort in the engine, the site and the program is steady by default from here. Where a sort names its own method, that
choice is kept.

A small table (a player's own rows: a page sorts fifty of them) is put in order by Python's own sort, which gives the same order (steady too, blanks last,
either way up) in a fifth of the time (24 December); anything out of the ordinary is left to pandas."""

from __future__ import annotations

import functools

import numpy as np
import pandas as pd

_DONE = "_stats_pack_steady"
SMALL = 300         # rows up to which Python's own sort is quicker
_SHARED = int(pd.__version__.split(".")[0]) >= 3       # (pandas 3: a copy shares its values until one of the two is changed)


def _column(x: pd.Series) -> tuple[list, bool] | None:
    """A column's values as plain ones that compare as pandas compares them, and whether some may be blank (None: not a kind it's sure of)."""
    kind = getattr(x.dtype, "kind", "")
    if isinstance(x.dtype, np.dtype):
        if kind in "iub":
            return x.tolist(), False
        if kind == "f":
            return x.tolist(), True
        if kind == "M":
            v, none = x.to_numpy().astype("int64").tolist(), pd.NaT.value
            return ([None if i == none else i for i in v], True) if none in v else (v, False)
    if kind == "O":               # (words, or anything else that can be compared: names, numbers; a mix that can't is left to pandas)
        return x.tolist(), True
    return None


def order_of(columns: list[pd.Series], up: list[bool]) -> list[int] | None:
    """The rows' numbers in the order these columns put them in (the first counts most; `up`: from the smallest), None when it's better left to pandas."""
    order = list(range(len(columns[0])))
    for x, asc in zip(reversed(columns), reversed(up)):
        got = _column(x)
        if got is None:
            return None
        v, blanks = got
        gone = [i for i in order if v[i] is None or v[i] != v[i]] if blanks else []
        if gone:
            out = set(gone)
            order = [i for i in order if i not in out]
        order.sort(key=v.__getitem__, reverse=not asc)
        order += gone
    return order


def _quick(self, args: tuple, kw: dict):
    """The table (or column) sorted, when it's small and asked for in the ordinary way; None otherwise."""
    if len(self) > SMALL or len(self) < 2 or kw.get("kind") != "stable" or not kw.keys() <= {"by", "ascending", "kind", "ignore_index"}:
        return None
    up = kw.get("ascending", True)
    if isinstance(self, pd.DataFrame):
        by = args[0] if len(args) == 1 else kw.get("by") if not args else None
        by = [by] if isinstance(by, str) else by
        if not isinstance(by, list) or not all(isinstance(b, str) for b in by) or not self.columns.is_unique or not all(b in self.columns for b in by):
            return None
        up = up if isinstance(up, list) else [up] * len(by)
        if len(up) != len(by) or not by:
            return None
        columns = [self[b] for b in by]
    else:
        if args or not isinstance(up, bool):
            return None
        columns, up = [self], [up]
    try:
        order = order_of(columns, [bool(x) for x in up])
    except TypeError:             # (values that can't be compared: pandas says so in its own words)
        return None
    if order is None:
        return None
    out = self.copy(deep=False) if _SHARED and order == list(range(len(order))) else self.take(order)       # (already in order: often, for rows kept by date)
    return out.reset_index(drop=True) if kw.get("ignore_index") else out


def _steady(f):
    if getattr(f, _DONE, False):
        return f

    quick = f.__name__ == "sort_values"

    @functools.wraps(f)
    def sort(self, *args, **kw):
        kw.setdefault("kind", "stable")      # (every option but `by` is named in pandas 2.3 and 3: never positional)
        got = _quick(self, args, kw) if quick else None
        return f(self, *args, **kw) if got is None else got
    setattr(sort, _DONE, True)
    return sort


def install() -> None:
    for cls in (pd.Series, pd.DataFrame):
        cls.sort_values = _steady(cls.sort_values)
        cls.sort_index = _steady(cls.sort_index)


install()
