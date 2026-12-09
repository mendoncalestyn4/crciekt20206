"""Pages shown at once (stage 6, speed step 4): a page that takes a while is sent as soon as its first parts are
ready, each part still being worked out marked "working"; the browser asks again every half second and fills each
tile in as its numbers are final (never a number before it's final). The page is worked out once, in the
background, exactly as before, and kept like any other answer (cache.py): later opens get it whole at once."""

from __future__ import annotations

import threading

from .cache import kept

WAIT = 0.8          # seconds a page is waited for whole before its ready parts are sent
_lock = threading.Lock()
_jobs: dict = {}


def progressive(career, key, build, pieces, busy=None, wait: float = WAIT):
    """The page `build(into, shown)` makes, kept under `key`: whole when it's ready within `wait` seconds (or kept
    already), else what's ready so far with "working": the names in `pieces` not worked out yet (or `pieces(so far)`
    for a page that knows its own). `build` fills
    `into` as it goes and calls `shown()` once the page's frame (its names, lists and picks) is in it. `busy(+1/-1)`
    marks the background work as asked for by you (the getting-ready waits meanwhile)."""
    box = getattr(career, "_kept", None)
    if box is not None and key in box["values"]:
        return box["values"][key]
    jk = (id(career), key)
    with _lock:
        job = _jobs.get(jk)
        if job is None:
            job = dict(into={}, done=threading.Event(), frame=threading.Event(), value=None, error=None)
            _jobs[jk] = job

            def run(job=job):
                if busy:
                    busy(+1)
                try:
                    job["value"] = kept(career, key, lambda: build(job["into"], job["frame"].set))
                except BaseException as e:   # noqa: BLE001 - handed to the request that asked
                    job["error"] = e
                finally:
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
    if job["done"].is_set():
        if job["error"] is not None:
            raise job["error"]
        return job["value"]
    into = job["into"]
    snap = dict(into)
    snap["missing"] = dict(snap.get("missing") or {})
    snap["working"] = pieces(snap) if callable(pieces) else [p for p in pieces if p not in snap]
    return snap
