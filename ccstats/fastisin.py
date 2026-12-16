"""Looking text up in a list is quick however many times the list repeats itself (9 December).

pandas looks a text column up in a list (`isin`) by turning every item of the list into a pyarrow value one at a
time, repeats and all. The site asks "is this match among those?" against lists with each match many times over (one
per player in it): 400,000 items made one lookup take 2.3 seconds, found on the owner's save behind Rankings and
Records after new matches. Each item is only needed once, so the list is cut to its different items first: the same
answer (a lookup only asks whether an item is there), about a hundred times faster. Rather than change each of the
site's ~580 lookups (and miss the next one), every text lookup in the engine, the site and the program does this.

16 December: even with each item once, pandas still made a pyarrow value of each item one at a time (5,000 match ids:
8 thousandths of a second a lookup, and a fresh start makes thousands of them: half a minute of the first page). The
items that are text (and any missing value) are now handed to pyarrow as one list: the same answer, 30 times faster."""

from __future__ import annotations

import functools

import math

import numpy as np
import pandas as pd

_DONE = "_stats_pack_once_each"
FEW = 64    # lists shorter than this are looked up as they are (cutting them would cost more than it saves)


def _once_each(f):
    if getattr(f, _DONE, False):
        return f

    @functools.wraps(f)
    def isin(self, values, *args, **kw):
        try:
            if len(values) > FEW:
                values = pd.unique(values if hasattr(values, "dtype") else pd.array(list(values), dtype=object))
        except Exception:   # noqa: BLE001 - anything unusual is looked up exactly as pandas would
            pass
        if not args and not kw:
            try:
                return _direct(self, values)
            except Exception:   # noqa: BLE001 - anything unusual is looked up exactly as pandas would
                pass
        return f(self, values, *args, **kw)
    setattr(isin, _DONE, True)
    return isin


def _missing(v) -> bool:
    return v is None or v is pd.NA or v is pd.NaT or (isinstance(v, float) and math.isnan(v))


def _direct(self, values):
    """What pandas works out (only text items count, and a missing item finds the missing values), in one go."""
    import pyarrow as pa
    import pyarrow.compute as pc
    arr = self._pa_array
    if not pa.types.is_string(arr.type) and not pa.types.is_large_string(arr.type):
        raise TypeError("not plain text")
    items = values.tolist() if hasattr(values, "tolist") else list(values)
    keep = [v for v in items if isinstance(v, str)]
    if any(_missing(v) for v in items if not isinstance(v, str)):
        keep.append(None)
    if not keep:
        return np.zeros(len(self), dtype=bool)
    return np.array(pc.is_in(arr, value_set=pa.array(keep, type=arr.type)), dtype=np.bool_)


def install() -> None:
    try:
        from pandas.core.arrays.string_arrow import ArrowStringArray
    except ImportError:   # (a pandas without it: nothing to speed up)
        return
    if hasattr(ArrowStringArray, "isin"):
        ArrowStringArray.isin = _once_each(ArrowStringArray.isin)


install()
