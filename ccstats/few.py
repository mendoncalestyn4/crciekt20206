"""The last few of something, kept by name, for work several pages do at once.

A page asks for the same rows a dozen times over, so the last few are held. They were in a plain dict tidied with `d.pop(next(iter(d)))`: safe for one page,
but four pages asking in the same moment can stop one of them with "dictionary changed size during iteration" (25 December: found once in thirteen thousand
pages of the owner's career; `tests/test_many_at_once.py` asks for pages that way on purpose)."""

from __future__ import annotations

import threading


class Few:
    """At most `most` things by name; the one put in first goes first."""

    def __init__(self, most: int):
        self.most, self._d, self._lock = most, {}, threading.Lock()

    def get(self, name):
        with self._lock:
            return self._d.get(name)

    def put(self, name, value):
        """Keeps it, and gives it back."""
        with self._lock:
            self._d[name] = value
            while len(self._d) > self.most:
                del self._d[next(iter(self._d))]
        return value

    def __len__(self) -> int:
        with self._lock:
            return len(self._d)
