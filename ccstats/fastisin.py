"""Looking text up in a list is quick however many times the list repeats itself (9 December).

pandas looks a text column up in a list (`isin`) by turning every item of the list into a pyarrow value one at a
time, repeats and all. The site asks "is this match among those?" against lists with each match many times over (one
per player in it): 400,000 items made one lookup take 2.3 seconds, found on the owner's save behind Rankings and
Records after new matches. Each item is only needed once, so the list is cut to its different items first: the same
answer (a lookup only asks whether an item is there), about a hundred times faster. Rather than change each of the
site's ~580 lookups (and miss the next one), every text lookup in the engine, the site and the program does this."""

from __future__ import annotations

import functools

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
        return f(self, values, *args, **kw)
    setattr(isin, _DONE, True)
    return isin


def install() -> None:
    try:
        from pandas.core.arrays.string_arrow import ArrowStringArray
    except ImportError:   # (a pandas without it: nothing to speed up)
        return
    if hasattr(ArrowStringArray, "isin"):
        ArrowStringArray.isin = _once_each(ArrowStringArray.isin)


install()
