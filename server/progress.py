"""Pages shown at once (stage 6, speed step 4): a page that takes a while is sent as soon as its first parts are
ready, each part still being worked out marked "working"; the browser asks again every half second and fills each
tile in as its numbers are final (never a number before it's final). The page is worked out once, in the
background, exactly as before, and kept like any other answer (cache.py): later opens get it whole at once."""

from __future__ import annotations

import threading
import time

from ccstats import keep as KEEP

from .cache import held, kept

WAIT = 0.8          # seconds a page is waited for whole before its ready parts are sent
BEHIND_MOST = 90.0  # seconds work started `behind` waits at most for the pages being worked out
_lock = threading.Lock()
_jobs: dict = {}
_front = threading.Condition()
_pages = [0]        # pages being worked out for you now (not `behind`)
_behind = [0]       # and what's worked out behind them (the Inbox's news)
HOLD: list = [None]  # set by the server (app.py): waits while new matches are being taken in
_mine = threading.local()


def _give_way() -> None:
    """(ccstats.keep.give_way) Work started `behind` waits here while a page is being worked out for you."""
    if getattr(_mine, "behind", False):
        with _front:
            _front.wait_for(lambda: _pages[0] == 0, timeout=BEHIND_MOST)


KEEP.GIVE_WAY[0] = _give_way


def behind_now() -> int:
    """How much is being worked out `behind` the page you're on right now."""
    return _behind[0]


def settle(most: float = 900.0) -> None:
    """Wait until every page being worked out here is whole (a helper hands a page back whole)."""
    end = time.time() + most
    while time.time() < end:
        with _lock:
            job = next(iter(_jobs.values()), None)
        if job is None:
            return
        job["done"].wait(1.0)


def _until(event, most: float | None = None) -> bool:
    """Waits for it (`most` seconds at most), for as long as whoever's waiting is wanted themselves; whether it came."""
    end = None if most is None else time.monotonic() + most
    while not event.is_set():
        KEEP.wanted()
        left = 0.25 if end is None else min(0.25, end - time.monotonic())
        if left <= 0:
            return False
        event.wait(left)
    return True


def progressive(career, key, build, pieces, busy=None, wait: float = WAIT, behind: bool = False):
    """The page `build(into, shown)` makes, kept under `key`: whole when it's ready within `wait` seconds (or kept
    already), else what's ready so far with "working": the names in `pieces` not worked out yet (or `pieces(so far)`
    for a page that knows its own). `build` fills
    `into` as it goes and calls `shown()` once the page's frame (its names, lists and picks) is in it. `busy(+1/-1)`
    marks the background work as asked for by you (the getting-ready waits meanwhile). Work started `behind` (the
    Inbox's news, Data check's count: 16 December) starts once no page is being worked out (or after BEHIND_MOST
    seconds), so the page you opened is never slowed by it: on a fresh start My team took 71 seconds with the Inbox
    worked out beside it, 18 alone. A page of the career as it was before new matches (`_gone`: site.py) that nobody
    is waiting for any more ends at its next sum: whoever had it open asks for the new one (24 December: matches come
    in ten to twenty bursts, and My team was worked out for each of them, one beside the other)."""
    there, value = held(career, key)
    if there:
        return value
    jk = (id(career), key)
    with _lock:
        job = _jobs.get(jk)
        if job is None:
            job = dict(into={}, done=threading.Event(), frame=threading.Event(), value=None, error=None, waiting=0)
            _jobs[jk] = job

            def run(job=job):
                if busy:
                    with _front:
                        _behind[0] += behind
                    busy(+1)
                _mine.behind = behind

                def going() -> bool:
                    if HOLD[0] is not None and job["frame"].is_set():        # (what's shown already waits while new matches are read: it's about to be out of date, and they're in sooner)
                        HOLD[0]()
                    return job["waiting"] > 0 or not getattr(career, "_gone", False)
                KEEP.GOING.set(going)        # (this thread's own)
                with _front:
                    if behind:
                        _front.wait_for(lambda: _pages[0] == 0, timeout=BEHIND_MOST)
                    else:
                        _pages[0] += 1
                try:
                    job["value"] = kept(career, key, lambda: build(job["into"], job["frame"].set))
                except BaseException as e:   # noqa: BLE001 - handed to the request that asked
                    job["error"] = e
                finally:
                    if not behind:
                        with _front:
                            _pages[0] -= 1
                            _front.notify_all()
                    if busy:
                        busy(-1)
                        with _front:
                            _behind[0] -= behind
                    with _lock:
                        if _jobs.get(jk) is job:
                            del _jobs[jk]
                    job["done"].set()
                    job["frame"].set()
            job["waiting"] += wait > 0
            threading.Thread(target=run, daemon=True, name=f"page {key[0]}").start()
        else:
            job["waiting"] += wait > 0
    if wait <= 0:                    # only started: its answer is kept when it's done
        return None
    try:
        if not _until(job["done"], wait):
            _until(job["frame"])         # (the frame comes in well under a second: the names and picks only)
        if not job["done"].is_set():
            snap = dict(job["into"])
            snap["missing"] = dict(snap.get("missing") or {})
            snap["working"] = pieces(snap) if callable(pieces) else [p for p in pieces if p not in snap]
            if snap["working"]:
                return snap
            _until(job["done"])      # (every piece is there, it's being finished this very moment: the whole page, never one that only looks whole, 24 December)
    finally:
        with _lock:
            job["waiting"] -= 1
    if isinstance(job["error"], KEEP.Over):       # (it ended in the very moment before you asked for it: worked out after all)
        return progressive(career, key, build, pieces, busy, wait, behind)
    if job["error"] is not None:
        raise job["error"]
    return job["value"]
