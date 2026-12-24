"""Looking text up in a list is quick however many times the list repeats itself (9 December).

pandas looks a text column up in a list (`isin`) by turning every item of the list into a pyarrow value one at a
time, repeats and all. The site asks "is this match among those?" against lists with each match many times over (one
per player in it): 400,000 items made one lookup take 2.3 seconds, found on the owner's save behind Rankings and
Records after new matches. Each item is only needed once, so the list is cut to its different items first: the same
answer (a lookup only asks whether an item is there), about a hundred times faster. Rather than change each of the
site's ~580 lookups (and miss the next one), every text lookup in the engine, the site and the program does this.

16 December: even with each item once, pandas still made a pyarrow value of each item one at a time (5,000 match ids:
8 thousandths of a second a lookup, and a fresh start makes thousands of them: half a minute of the first page). The
items that are text (and any missing value) are now handed to pyarrow as one list: the same answer, 30 times faster. (24 December: without looking at each of them
first, or at all when they're a text column already; a player's page makes 160 such lookups.)

24 December: going through a text column (a loop over it, `set(...)`, `zip(...)`, `itertuples()`) turned it into Python's own text one value at a time as well. All
of it is turned at once: the same values in the same order, about ten times faster (the prediction record went through 31 million)."""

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
    among = getattr(values, "_pa_array", None)        # (another text column: already pyarrow's)
    if among is not None and (pa.types.is_string(among.type) or pa.types.is_large_string(among.type)):
        among = among.combine_chunks() if isinstance(among, pa.ChunkedArray) else among
        among = among if among.type == arr.type else among.cast(arr.type)
    else:
        items = values if isinstance(values, np.ndarray) else list(values)
        try:                                          # (all of it text, or missing, as nearly always: turned at once)
            among = pa.array(items, type=arr.type, from_pandas=True)
        except (pa.ArrowInvalid, pa.ArrowTypeError, pa.ArrowNotImplementedError):
            items = items.tolist() if isinstance(items, np.ndarray) else items
            keep = [v for v in items if isinstance(v, str)]
            if any(_missing(v) for v in items if not isinstance(v, str)):
                keep.append(None)
            among = pa.array(keep, type=arr.type)
    if not len(among):
        return np.zeros(len(self), dtype=bool)
    return pc.is_in(arr, value_set=among).to_numpy(zero_copy_only=False).astype(np.bool_, copy=False)


def _all_at_once(f):
    """`for x in <a text column>` with every value turned into Python's own at once."""
    if getattr(f, _DONE, False):
        return f

    @functools.wraps(f)
    def __iter__(self):
        import pyarrow as pa
        arr = self._pa_array
        if not (pa.types.is_string(arr.type) or pa.types.is_large_string(arr.type)):      # (only text is this simple)
            return f(self)
        got = arr.to_numpy(zero_copy_only=False).tolist()
        if arr.null_count:
            none = self._dtype.na_value
            got = [none if v is None else v for v in got]
        return iter(got)
    setattr(__iter__, _DONE, True)
    return __iter__


def install() -> None:
    try:
        from pandas.core.arrays.string_arrow import ArrowStringArray
    except ImportError:   # (a pandas without it: nothing to speed up)
        return
    if hasattr(ArrowStringArray, "isin"):
        ArrowStringArray.isin = _once_each(ArrowStringArray.isin)
    ArrowStringArray.__iter__ = _all_at_once(ArrowStringArray.__iter__)


install()
