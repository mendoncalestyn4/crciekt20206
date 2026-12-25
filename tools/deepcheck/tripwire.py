"""tripwire.py: a table made of a list with no rows has columns of text, a yes/no one too; picking rows by it (`d[d.all_out]`) then picks columns instead, and the next line stops with "'DataFrame' object
has no attribute ...": three pages were an error that way for careers with few games (finds 71 and 74, 25 December). It goes unseen until something is asked of the table that's left. With `set_up()` it stops at
the very place, in the test suite (tests/conftest.py) and in the random clicks (clicks.py, counted.py), whatever page it's on."""

import pandas as pd


def set_up() -> None:
    plain = pd.DataFrame.__getitem__
    if getattr(plain, "wired", False):
        return

    def getitem(self, key):
        if type(key) is pd.Series and not len(key) and key.dtype != bool and str(key.dtype) != "boolean":
            raise TypeError(f"rows picked by {key.name or 'a column'} of a table without rows, which isn't yes/no there ({key.dtype}): give the table its types where it's made")
        return plain(self, key)
    getitem.wired = True
    pd.DataFrame.__getitem__ = getitem
