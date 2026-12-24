"""Pages shown at once (stage 6, speed step 4): a page that takes a while is sent as soon as its first parts are
ready, each part still being worked out marked "working"; the browser asks again every half second and fills each
tile in as its numbers are final (never a number before it's final). The page is worked out once, in the
background, exactly as before, and kept like any other answer (cache.py): later opens get it whole at once."""

from __future__ import annotations

import threading

from ccstats import keep as KEEP

from .cache import held, kept

WAIT = 0.8          # seconds a page is waited for whole before its ready parts are sent
BEHIND_MOST = 90.0  # seconds work started `behind` waits at most for the pages being worked out
_lock = threading.Lock()
_jobs: dict = {}
_front = threading.Condition()
_pages = [0]        # pages being worked out for you now (not `behind`)
_mine = threading.local()


def _give_way() -> None:
    """(ccstats.keep.give_way) Work started `behind` waits here while a page is being worked out for you."""
    if getattr(_mine, "behind", False):
        with _front:
            _front.wait_for(lambda: _pages[0] == 0, timeout=BEHIND_MOST)


KEEP.GIVE_WAY[0] = _give_way


def settle(most: float = 900.0) -> None:
    """Wait until every page being worked out here is whole (a helper hands a page back whole)."""
    import time
    end = time.time() + most
    while time.time() < end:
        with _lock:
            job = next(iter(_jobs.values()), None)
        if job is None:
            return
        job["done"].wait(1.0)


def progressive(career, key, build, pieces, busy=None, wait: float = WAIT, behind: bool = False):
    """The page `build(into, shown)` makes, kept under `key`: whole when it's ready within `wait` seconds (or kept
    already), else what's ready so far with "working": the names in `pieces` not worked out yet (or `pieces(so far)`
    for a page that knows its own). `build` fills
    `into` as it goes and calls `shown()` once the page's frame (its names, lists and picks) is in it. `busy(+1/-1)`
    marks the background work as asked for by you (the getting-ready waits meanwhile). Work started `behind` (the
    Inbox's news, Data check's count: 16 December) starts once no page is being worked out (or after BEHIND_MOST
    seconds), so the page you opened is never slowed by it: on a fresh start My team took 71 seconds with the Inbox
    worked out beside it, 18 alone."""
    there, value = held(career, key)
    if there:
        return value
    jk = (id(career), key)
    with _lock:
        job = _jobs.get(jk)
        if job is None:
            job = dict(into={}, done=threading.Event(), frame=threading.Event(), value=None, error=None)
            _jobs[jk] = job

            def run(job=job):
                if busy:
                    busy(+1)
                _mine.behind = behind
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
                    job["done"].set()
                    job["frame"].set()
                    with _lock:
                        if _jobs.get(jk) is job:
                            del _jobs[jk]
            threading.Thread(target=run, daemon=True, name=f"page {key[0]}").start()
    job["done"].wait(wait)
    if wait <= 0:                    # only started: its answer is kept when it's done
        return None
    if not job["done"].is_set():
        job["frame"].wait()          # (the frame comes in well under a second: the names and picks only)
    if not job["done"].is_set():
        snap = dict(job["into"])
        snap["missing"] = dict(snap.get("missing") or {})
        snap["working"] = pieces(snap) if callable(pieces) else [p for p in pieces if p not in snap]
        if snap["working"]:
            return snap
        job["done"].wait()       # (every piece is there, it's being finished this very moment: the whole page, never one that only looks whole, 24 December)
    if job["error"] is not None:
        raise job["error"]
    return job["value"]
