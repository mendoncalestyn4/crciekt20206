"""Helpers on the processor's other cores for getting every page ready (your pick of 14 November: "using the whole
processor"). Each helper reads the same career from the same files, works pages out with exactly the same code as the
server, and hands the answers back; the server keeps them like any other. The helpers run at low priority, so the pages
you open always come first."""

from __future__ import annotations

import os
import sys
from pathlib import Path

_site = None
_app = None
_noted: list = []       # problems found while working a page out: handed to the server, which keeps the list
_sent: set = set()      # the names of the answers already handed back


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


def work(steps: list, stamp: str, which: tuple = (0, 1)) -> bytes:
    """These steps of getting ready ([(kind, what)], server/app.py: _plan), done here exactly as the server does them; then every answer kept on the way, for
    the server to keep: {done: [(step, seconds)], more: steps found on the way, values: [(name, answer)], problems}. A step that can't be done here is
    left out of `done`, and the server does it itself; nothing at all when the career isn't the one it's getting ready (a new match arrived meanwhile).
    (24 December: only the players' pages were shared out, and every other page waited its turn on the server's one core.)"""
    import pickle
    import time
    from ccstats import keep as KEEP
    from . import progress
    from .cache import _stamp
    out: dict = dict(done=[], more=[], values=[], problems=[])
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
    box = getattr(c, "_kept", None) or {"values": {}}
    new = [(k, v) for k, v in list(box["values"].items()) if k not in _sent]
    _sent.update(k for k, _ in new)
    out["problems"], _noted[:] = list(_noted), []
    out["values"] = new
    try:
        return pickle.dumps(out, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:   # noqa: BLE001 - one answer that can't be sent never holds up the others
        out["values"] = []
        for k, v in new:
            try:
                pickle.dumps(v, protocol=pickle.HIGHEST_PROTOCOL)
                out["values"].append((k, v))
            except Exception:   # noqa: BLE001
                pass
        return pickle.dumps(out, protocol=pickle.HIGHEST_PROTOCOL)


def helpers() -> int:
    """How many helpers: every core but one (kept for the server and your browser), at most three (each holds the
    career in memory)."""
    if os.environ.get("STATS_PACK_HELPERS", "").isdigit():   # set by the tests (0: none), never needed otherwise
        return int(os.environ["STATS_PACK_HELPERS"])
    return max(0, min(3, (os.cpu_count() or 1) - 1))
