"""Helpers on the processor's other cores for getting every page ready (your pick of 14 November: "using the whole
processor"). Each helper reads the same career from the same files, works pages out with exactly the same code as the
server, and hands the answers back; the server keeps them like any other. The helpers run at low priority, so the pages
you open always come first."""

from __future__ import annotations

import contextlib
import gc
import os
import sys
from pathlib import Path

_site = None
_app = None
_noted: list = []       # problems found while working a page out: handed to the server, which keeps the list
_sent: set = set()      # the names of the answers already handed back
HOLD = 400              # answers a helper holds on to (the newest) once they're handed back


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
    """Each helper's start: the same site on the same career as the server's (home and away from your schedule included), answering nobody."""
    global _site, _app
    from ccstats.cores import end_with_the_program
    end_with_the_program()
    _lower_priority()
    from ccstats import cores
    from ccstats.local import CareerStore
    from .app import create_app
    cores.MOST_HELPERS = 1      # (a helper is itself one of the cores: it never starts helpers of its own)
    _app = create_app(CareerStore(Path(home)), watch_every=0)
    _site = _app.state.site
    _site.current_name = name
    from .cache import RESTS
    RESTS.clear()               # (what still holds from before the new matches the server has carried over itself)
    probs = _app.state.problems
    probs.add = lambda *a, **k: _noted.append((a, k)) or {}
    # everything read so far stays for good: Python's tidying up of memory never goes through it again, and comes round less often (a twelfth of a helper's time,
    # measured on the owner's career)
    with contextlib.suppress(Exception):
        _site.career()
        gc.collect()
        gc.freeze()
        gc.set_threshold(20000, 20, 20)


def awake() -> bool:
    """Nothing but the start itself: asked of each helper the moment new matches are in, so they've read the career by the time the steps are laid out."""
    return _site is not None and _site.career() is not None


def work(steps: list, stamp: str, which: tuple = (0, 1)) -> bytes:
    """These steps of getting ready ([(kind, what)], server/app.py: _plan), done here exactly as the server does them; then every answer kept on the way, for
    the server to keep: {done: [(step, seconds)], more: steps found on the way, values: [(name, answer)], made: {a page's address: (the competitions it opened on, the
    names of the answers it asked for)}, problems}. A step that can't be done here is
    left out of `done`, and the server does it itself; nothing at all when the career isn't the one it's getting ready (a new match arrived meanwhile).
    (24 December: only the players' pages were shared out, and every other page waited its turn on the server's one core.) The answers go written small
    (cache.Packed), as the server holds them; here a player's page is let go once it's handed back (nothing else is made of it), and of the rest the last few hundred stay."""
    import pickle
    import time
    from ccstats import keep as KEEP
    from . import progress
    from .cache import Packed, _stamp, written
    out: dict = dict(done=[], more=[], values=[], made={}, problems=[])
    c = _site.career()
    if c is None or _stamp(c) != stamp:
        return pickle.dumps(out)
    KEEP.WORKER = which
    skip = set(filter(None, os.environ.get("STATS_PACK_HELPERS_SKIP", "").split("|")))   # (set by the tests only)
    for step in steps:
        kind, x = step
        if skip and (x[0] if isinstance(x, tuple) else x) in skip:
            continue
        t = time.perf_counter()
        try:
            out["more"] += _app.state.step(c, kind, x) or []
            progress.settle()
            out["done"].append((step, time.perf_counter() - t))
        except Exception:   # noqa: BLE001 - a page that can't be worked out here is worked out by the server
            pass
    values = (getattr(c, "_kept", None) or {"values": {}})["values"]
    out["problems"], _noted[:] = list(_noted), []
    out["made"] = dict(_app.state.made)
    _app.state.made.clear()
    for k in [k for k in list(values) if k not in _sent]:
        _sent.add(k)
        with contextlib.suppress(Exception):      # (one answer that can't be sent never holds up the others)
            out["values"].append((k, values[k].data if type(values[k]) is Packed else written(values[k])))
        if k[0] == "player":
            del values[k]
    for k in list(values)[:-HOLD]:
        del values[k]
    return pickle.dumps(out, protocol=pickle.HIGHEST_PROTOCOL)


GB = 1 << 30
EACH = 1.3              # gigabytes a helper needs (at least: `each`), and what is left free for the game and everything else on the PC
FREE = 2.5


def _free_memory() -> float | None:
    """Gigabytes of the PC's memory nobody is using now (None when it can't be told)."""
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                    (k, ctypes.c_ulonglong) for k in ("total", "free", "total_page", "free_page", "total_virtual", "free_virtual", "free_extended")]
            st = Status(length=ctypes.sizeof(Status))
            return st.free / GB if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)) else None
        with open("/proc/meminfo") as f:
            return next(int(x.split()[1]) * 1024 / GB for x in f if x.startswith("MemAvailable"))
    except Exception:   # noqa: BLE001 - only a guess at how many helpers there's room for
        return None


def each(matches: int) -> float:
    """Gigabytes a helper needs for a career of so many matches: it holds the career and what it's working on (measured with the whole program at work: 1.05 GB each at 3,100 matches, 2.65 at
    11,570 and 3.5 at 18,200, where three helpers reckoned at 1.3 left a computer of 16 GB with nothing: the deep check of huge careers, 29 December)."""
    return max(EACH, 0.5 + 0.18 * matches / 1000)


def helpers(matches: int = 0) -> int:
    """How many helpers: every core but one (kept for the server and your browser), at most seven, and no more than there's memory for (each holds the career
    and what it's working on; 24 December: it was three at most, whatever the PC had)."""
    if os.environ.get("STATS_PACK_HELPERS", "").isdigit():   # set by the tests (0: none), never needed otherwise
        return int(os.environ["STATS_PACK_HELPERS"])
    free = _free_memory()
    need = each(matches)
    room = min(3, 1 if need > 2 else 3) if free is None else max(1 if need < 2 else 0, int((free - FREE) / need))        # (a huge career on a small computer: worked out by the program itself, slower)
    return max(0, min(7, room, (os.cpu_count() or 1) - 1))
