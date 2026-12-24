"""Numbers kept with each career until its matches change. The slow sums (every match's excitement rating, the
marks out of 10, scouting) are worked out once and then every page reuses them; two pages asking for the same thing
at once wait for one answer instead of working it out twice.

Kept on disk too (the speed work, your picks of 14 November): every answer is written to the careers' home and read
back at the next start, so a page worked out once opens at once ever after. The file is stamped with the career's
exact scorecards, its Data check choices, its matches as the site sees them (home and away from your schedule
included) and the site's own version (ccstats/keep.py): when any of those changes, nothing in it is used and every
answer is worked out afresh.

But for the answers that are known to rest on part of the career only (`RESTS`, 24 December: a player's page rests on the
competitions they've played in): beside each of those the fingerprint of all it rests on is kept, and when new matches come in
(or the program opens on a career that has grown meanwhile), one whose fingerprint is still the same is carried over as it is.
A new match in the Sheffield Shield leaves the page of somebody who never played there exactly as it was."""

from __future__ import annotations

import hashlib
import os
import pickle
import threading
import time

import pandas as pd

from ccstats import keep as KEEP

_lock = threading.Lock()
KEEP_FILES = 4          # answer files kept on disk (the newest: a career or two, and the one before the latest match)
RESTS: dict = {}        # {the first word of an answer's name: a function (career, name) giving the fingerprint of all it rests on}
_LAST: dict = {}        # {career's name: the answers of its newest state in this program}, for the next state to carry over from


def _stamp(career) -> str:
    """The career's fingerprint, worked out once per career object."""
    s = getattr(career, "_disk_stamp", None)
    if s is None:
        seen = pd.util.hash_pandas_object(career.matches.astype(str), index=False).to_numpy().tobytes()
        s = KEEP.stamp(career, hashlib.sha1(seen).hexdigest())
        try:
            object.__setattr__(career, "_disk_stamp", s)
        except Exception:   # noqa: BLE001
            pass
    # (whether fielding is counted changes the answers: never one career's answers for the other way of counting)
    return s if not getattr(career, "count_fielding", True) else s + "-fielding"


def _file(career):
    if not KEEP.DIR:
        return None
    s = _stamp(career)
    return KEEP.DIR / f"answers-{s[:20]}{'-f' if s.endswith('-fielding') else ''}.pickle"


def _read(f) -> dict | None:
    """An answers file, when it was made by this very version of the site: {stamp, version, values, rests}; None otherwise (the
    first, small part says so, without reading the rest)."""
    try:
        with open(f, "rb") as fh:
            head = pickle.load(fh)
            if head.get("version") != KEEP.version() or "values" in head:
                return None
            return dict(head, **pickle.load(fh))
    except Exception:   # noqa: BLE001 - a damaged or half-written file: everything is worked out again
        return None


def _open(career) -> dict:
    """What is kept of this career's answers: `values` and `rests` for the career exactly as it is, and `before`, the answers of
    its last state that may still hold ({name: (what it rested on, the answer)}): from memory, or the newest file on disk."""
    out = dict(values={}, rests={}, before={})
    f = _file(career)
    got = _read(f) if f and f.is_file() else None
    if got and got.get("stamp") == _stamp(career):
        out.update(values=got["values"], rests=got["rests"])
    last = _LAST.get(getattr(career, "name", None))
    if last is None and RESTS and f and not out["values"]:
        for old in sorted(KEEP.DIR.glob("answers-*.pickle"), key=lambda p: p.stat().st_mtime, reverse=True)[:KEEP_FILES]:
            if old != f and (got := _read(old)) and got["rests"]:
                last = got
                break
    if last is not None:
        out["before"] = {k: (print_, last["values"][k]) for k, print_ in last["rests"].items() if k in last["values"] and k not in out["values"]}
    return out


def _rests(career, key) -> str | None:
    """The fingerprint of all this answer rests on, for the kinds that say it (RESTS); None for the rest."""
    fn = RESTS.get(key[0]) if isinstance(key, tuple) and key else None
    if fn is None:
        return None
    try:
        return fn(career, key)
    except Exception:   # noqa: BLE001 - one that can't be said is simply worked out
        return None


def _box(career) -> dict | None:
    """The career's kept answers, opened (and read back from disk) the first time; None for a career that can't hold them.
    Called with `_lock` held."""
    stamp = (id(career.matches), len(career.matches), getattr(career, "count_fielding", True))
    box = getattr(career, "_kept", None)
    if box is None or box["stamp"] != stamp:
        box = {"stamp": stamp, "values": {}, "rests": {}, "before": {}, "carried": [], "locks": {}, "new": False, "saved": time.time()}
        try:
            career._kept = box
        except AttributeError:
            return None
        box.update(_open(career))
    return box


def _store(career, box, key, value, rests: str | None) -> None:
    """One answer in its place (and, when it says what it rests on, this state is the one the next carries over from)."""
    if rests is not None:
        box["rests"][key] = rests
        _LAST[getattr(career, "name", None)] = box
    box["values"][key] = value
    box["new"] = True


def _carried(career, box, key) -> bool:
    """Whether the answer from the career's last state still holds (all it rests on is the same): then it's this state's too."""
    if key not in box["before"]:
        return False
    was, value = box["before"].pop(key)
    now = _rests(career, key)
    if now is None or now != was:
        return False
    _store(career, box, key, value, now)
    box["carried"].append(key)
    return True


def kept(career, key, make):
    """`make()`, worked out once per career (and again when its matches change)."""
    with _lock:
        box = _box(career)
        if box is None:            # a career that can't hold it: work it out every time
            return make()
        if key in box["values"]:
            return box["values"][key]
        one = box["locks"].setdefault(key, threading.Lock())
    with one:
        if key not in box["values"] and not _carried(career, box, key):
            value = make()
            _store(career, box, key, value, _rests(career, key))
        return box["values"][key]


def save(career, every: float = 0) -> bool:
    """Write the career's kept answers to disk if anything new was worked out (and, with `every`, at most that often);
    True when written. Each answer that can't be written is simply left out (it's worked out again next time)."""
    box = getattr(career, "_kept", None)
    f = _file(career)
    if not f or box is None or not box["new"] or time.time() - box["saved"] < every:
        return False
    with _lock:
        values, rests = dict(box["values"]), dict(box["rests"])
        box["new"], box["saved"] = False, time.time()
    head = {"stamp": _stamp(career), "version": KEEP.version()}
    KEEP.DIR.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
    try:     # written in one go (half the time of trying each answer first: closing on a big career is quicker)
        with open(tmp, "wb") as fh:
            pickle.dump(head, fh, protocol=pickle.HIGHEST_PROTOCOL)
            pickle.dump({"values": values, "rests": rests}, fh, protocol=pickle.HIGHEST_PROTOCOL)
    except (pickle.PicklingError, TypeError, AttributeError):   # an answer that can't be written: the rest are
        keep = {}
        for k, v in values.items():
            try:
                pickle.dumps(v, protocol=pickle.HIGHEST_PROTOCOL)
                keep[k] = v
            except Exception:   # noqa: BLE001
                pass
        with open(tmp, "wb") as fh:
            pickle.dump(head, fh, protocol=pickle.HIGHEST_PROTOCOL)
            pickle.dump({"values": keep, "rests": {k: v for k, v in rests.items() if k in keep}}, fh, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, f)
    old = sorted(KEEP.DIR.glob("answers-*.pickle"), key=lambda p: p.stat().st_mtime, reverse=True)[KEEP_FILES:]
    for p in old:
        try:
            p.unlink()
        except OSError:
            pass
    KEEP.save()
    return True


def put(career, key, value) -> None:
    """An answer worked out elsewhere (a helper on another core, from the same scorecards and code), kept like any
    other; one already kept is left as it is."""
    rests = _rests(career, key)
    with _lock:
        box = _box(career)
        if box is not None and key not in box["values"]:
            box["before"].pop(key, None)
            _store(career, box, key, value, rests)


def ready(career, key) -> bool:
    """Whether an answer is already kept (in memory or read back from disk). The kept answers are read back from disk
    first if they haven't been yet (asked before anything else, it said no to pages kept from the last start: the
    helpers then worked them all out again, found 12 December), and one that still holds from the career's last state counts."""
    with _lock:
        box = _box(career)
        if box is None:
            return False
        one = box["locks"].setdefault(key, threading.Lock()) if key in box["before"] else None
    if one is not None:
        with one:
            _carried(career, box, key)
    return key in box["values"]


def carried(career, first: str) -> list:
    """The names of the answers of this kind that were carried over from the career's last state (some of them are worked out again from
    scratch and compared after every new match: quickcheck.py)."""
    return [k for k in (getattr(career, "_kept", None) or {}).get("carried", []) if k[0] == first]


def settled(career) -> None:
    """Everything is ready: what's left of the career's last state is let go (its memory with it)."""
    box = getattr(career, "_kept", None)
    if box is not None:
        with _lock:
            box["before"] = {}


def aim_fits(career):
    """The score to aim for's fit for each length of game, kept with the career (the slow part, shared by Opponent
    preview and My team)."""
    from ccstats import aim as AIM
    return lambda length: kept(career, ("aim_model", length), lambda: AIM.model(career, length))
