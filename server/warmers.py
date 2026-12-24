"""Helpers on the processor's other cores for getting every page ready (your pick of 14 November: "using the whole
processor"). Each helper reads the same career from the same files, works out players' pages with exactly the same code
as the server, and hands the answers back; the server keeps them like any other. The helpers run at low priority, so
the pages you open always come first."""

from __future__ import annotations

import os
import sys
from pathlib import Path

_site = None


def _lower_priority() -> None:
    try:
        if hasattr(os, "nice"):
            os.nice(10)
        elif sys.platform == "win32":
            import ctypes
            k = ctypes.windll.kernel32
            k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)   # below normal
    except Exception:   # noqa: BLE001 - a helper at normal priority still works
        pass


def start(home: str, name: str) -> None:
    """Each helper's start: the same career, as the server sees it (home and away from your schedule included)."""
    global _site
    from ccstats.cores import end_with_the_program
    end_with_the_program()
    _lower_priority()
    from ccstats import keep as KEEP
    from ccstats.local import CareerStore
    from .site import Site
    KEEP.DIR = Path(home) / "kept"
    from ccstats import cores
    cores.MOST_HELPERS = 1      # (a helper is itself one of the cores: it never starts helpers of its own)
    _site = Site(CareerStore(Path(home)))
    _site.current_name = name


def sums(which: int, of: int, stamp: str, mine: list[str]) -> int:
    """The heavy sums every page shares (marks, honours, each competition's excitement ratings and record books),
    worked out on this helper from its own starting point while the server opens your first page: each answer is
    kept on disk the moment it's made, where the server and the other helpers read it (ccstats.keep: a part one of
    them is on is never worked out twice). Returns how many were done."""
    from ccstats import extras, keep as KEEP, marks
    from . import leaderspage, matchpage
    from .cache import _stamp
    c = _site.career()
    if c is None or _stamp(c) != stamp:
        return 0
    KEEP.WORKER = (which, of)
    secs = list(c.matches.groupby("section").size().sort_values(ascending=False, kind="stable").index)
    jobs = [("marks", None), ("honours", None)] + [("ratings", x) for x in secs] + [("records", x) for x in secs]
    done = 0
    for kind, x in KEEP.spread(jobs):
        try:
            if kind == "marks":
                marks.series_marks(c)
            elif kind == "honours":
                extras.honours(c)
            elif kind == "ratings":
                matchpage.ratings(c, x)
            else:
                leaderspage.records_page(c, {"section": x}, mine)
            done += 1
        except Exception:   # noqa: BLE001 - a sum that can't be worked out here is worked out when it's asked for
            pass
    return done


def players(names: list, stamp: str) -> list:
    """Each player's page as the server first opens it: [(key, answer)]; nothing if the career isn't the one the
    server is getting ready (a new match arrived meanwhile)."""
    from . import playerpage
    from .cache import _stamp
    c = _site.career()
    if c is None or _stamp(c) != stamp:
        return []
    skip = set(filter(None, os.environ.get("STATS_PACK_HELPERS_SKIP", "").split("|")))   # (set by the tests only)
    out = []
    for x in names:
        # a name (the page as it first opens), or (name, competition, season): that competition and season's shared
        # parts, worked out through its top run-scorer's page (19 December: on the helpers, not one at a time)
        p, sec, season = x if isinstance(x, tuple) else (x, "", "")
        if p in skip:
            continue
        try:
            picks = playerpage.picks(c, p, sec, season)
            out.append((("player", p) + picks, playerpage.page(c, p, *picks)))
        except Exception:   # noqa: BLE001 - a page that can't be worked out here is worked out when it's asked for
            pass
    return out


def helpers() -> int:
    """How many helpers: every core but one (kept for the server and your browser), at most three (each holds the
    career in memory)."""
    if os.environ.get("STATS_PACK_HELPERS", "").isdigit():   # set by the tests (0: none), never needed otherwise
        return int(os.environ["STATS_PACK_HELPERS"])
    return max(0, min(3, (os.cpu_count() or 1) - 1))
