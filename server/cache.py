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
A new match in the Sheffield Shield leaves the page of somebody who never played there exactly as it was.

Each is held written small (`Packed`, 24 December): five thousand pages as Python's own lists and names took two gigabytes, written small a thirtieth of
that; they come from the helpers written small already, go to the disk as they are, and one is opened when it's asked for."""

from __future__ import annotations

import contextvars
import hashlib
import os
import pickle
import threading
import time
import zlib
from collections import OrderedDict

import pandas as pd

from ccstats import keep as KEEP

_lock = threading.Lock()
KEEP_FILES = 4          # answer files kept on disk (the newest: a career or two, and the one before the latest match)
RESTS: dict = {}        # {the first word of an answer's name: a function (career, name) giving the fingerprint of all it rests on}
_LAST: dict = {}        # {career's name: the answers of its newest state in this program}, for the next state to carry over from


ASKED: contextvars.ContextVar = contextvars.ContextVar("asked", default=None)     # while a whole page is being got ready: a set that takes the name of every answer it asks for
OPEN = 80               # answers held opened (the last ones asked for)
SMALL = 2000            # an answer smaller than this, written small, isn't worth opening again and again: held as it is


class Packed:
    """An answer written small: opened each time it's asked for."""
    __slots__ = ("data",)

    def __init__(self, data: bytes):
        self.data = data

    def open(self):
        return pickle.loads(zlib.decompress(self.data))


def written(value) -> bytes:
    """An answer written small (an error for one that can't be written)."""
    return zlib.compress(pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL), 1)


def _value(box, key):
    """The answer itself, opened if it's written small (the last few asked for stay opened)."""
    v = box["values"][key]
    if type(v) is not Packed:
        return v
    with _lock:
        if key in box["open"]:
            box["open"].move_to_end(key)
            return box["open"][key]
    got = v.open()
    with _lock:
        box["open"][key] = got
        while len(box["open"]) > OPEN:
            box["open"].popitem(last=False)
    return got


def held(career, key):
    """The answer kept under this name, and whether there is one: (True, the answer), or (False, None)."""
    key, box = KEEP.short(key), getattr(career, "_kept", None)
    return (True, _value(box, key)) if box is not None and key in box["values"] else (False, None)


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
    """An answers file, when it was made by this very version of the site: {stamp, version, values (each written small), rests}; None otherwise (the
    first, small part says so, without reading the rest)."""
    try:
        with open(f, "rb") as fh:
            head = pickle.load(fh)
            if head.get("version") != KEEP.version() or "values" in head:
                return None
            rest = pickle.load(fh)
            return dict(head, values={k: Packed(v) for k, v in rest["values"].items()}, rests=rest["rests"], pages=rest.get("pages", {}))
    except Exception:   # noqa: BLE001 - a damaged or half-written file: everything is worked out again
        return None


def _open(career) -> dict:
    """What is kept of this career's answers: `values` and `rests` for the career exactly as it is, and `before`, the answers of
    its last state that may still hold ({name: (what it rested on, the answer)}): from memory, or the newest file on disk. What that state
    had from the one before it and hadn't come to yet is there too (24 December: matches arrive one burst after another, and what two
    of them passed over in the first seconds was worked out again). `pages_before`: the same of whole pages, each with the answers it's made of (`was`)."""
    out = dict(values={}, rests={}, before={}, pages={}, was={}, pages_before={})
    f = _file(career)
    got = _read(f) if f and f.is_file() else None
    if got and got.get("stamp") == _stamp(career):
        out.update(values=got["values"], rests=got["rests"], pages=got.get("pages", {}))
    last = _LAST.get(getattr(career, "name", None))
    if last is None and RESTS and f and not out["values"]:
        for old in sorted(KEEP.DIR.glob("answers-*.pickle"), key=lambda p: p.stat().st_mtime, reverse=True)[:KEEP_FILES]:
            if old != f and (got := _read(old)) and got["rests"]:
                last = got
                break
    if last is not None:
        # (copied first: the last state's own work may still be putting answers in)
        values, rests, pages = dict(last["values"]), dict(last["rests"]), dict(last.get("pages", {}))
        out["before"] = {k: x for k, x in dict(last.get("before") or {}).items() if k not in values}
        out["before"].update({k: (print_, values[k]) for k, print_ in rests.items() if k in values})
        out["before"] = {k: x for k, x in out["before"].items() if k not in out["values"]}
        was = dict(last.get("was") or {})
        out["pages_before"] = {k: x for k, x in {**dict(last.get("pages_before") or {}), **pages}.items() if k not in out["pages"]}
        out["was"] = {k: values if k in pages else was.get(k, {}) for k in out["pages_before"]}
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
        box = {"stamp": stamp, "values": {}, "rests": {}, "before": {}, "carried": [], "locks": {}, "open": OrderedDict(), "new": False, "saved": time.time(),
               "pages": {}, "was": {}, "pages_before": {}}
        try:
            career._kept = box
        except AttributeError:
            return None
        box.update(_open(career))
    return box


def _latest(career, box) -> None:
    """This state of the career is the one the next carries over from (never one that new matches have taken the place of, whose last work is still coming in)."""
    if not getattr(career, "_gone", False):
        _LAST[getattr(career, "name", None)] = box


def _store(career, box, key, value, rests: str | None) -> None:
    """One answer in its place (and, when it says what it rests on, this state is the one the next carries over from)."""
    if rests is not None:
        box["rests"][key] = rests
        _latest(career, box)
    box["values"][key] = value
    box["new"] = True


def _carried(career, box, key) -> bool:
    """Whether the answer from the career's last state still holds (all it rests on is the same): then it's this state's too."""
    got = box["before"].pop(key, None)          # (in one go: everything may be let go in this very moment, `settled`)
    if got is None:
        return False
    was, value = got
    now = _rests(career, key)
    if now is None or now != was:
        return False
    _store(career, box, key, value, now)
    box["carried"].append(key)
    return True


def kept(career, key, make):
    """`make()`, worked out once per career (and again when its matches change)."""
    KEEP.wanted()
    key = KEEP.short(key)
    asked = ASKED.get()
    if asked is not None:
        asked.add(key)
    with _lock:
        box = _box(career)
        if box is None:            # a career that can't hold it: work it out every time
            return make()
        one = None if key in box["values"] else box["locks"].setdefault(key, threading.Lock())
    if one is None:
        return _value(box, key)
    with one:
        if key not in box["values"] and not _carried(career, box, key):
            value = make()
            _store(career, box, key, value, _rests(career, key))
            return value
    return _value(box, key)


def save(career, every: float = 0) -> bool:
    """Write the career's kept answers to disk if anything new was worked out (and, with `every`, at most that often);
    True when written. Each answer that can't be written is simply left out (it's worked out again next time)."""
    box = getattr(career, "_kept", None)
    f = _file(career)
    if not f or box is None or not box["new"] or time.time() - box["saved"] < every:
        return False
    with _lock:
        values, rests, pages = dict(box["values"]), dict(box["rests"]), dict(box["pages"])
        box["new"], box["saved"] = False, time.time()
    small = {}
    for k, v in values.items():
        if type(v) is not Packed:
            try:
                v = Packed(written(v))
            except Exception:   # noqa: BLE001 - an answer that can't be written is held as it is, and worked out again next time
                continue
            if len(v.data) > SMALL and box["values"].get(k) is values[k]:       # (from now on it's held as it's written)
                box["values"][k] = v
        small[k] = v.data
    head = {"stamp": _stamp(career), "version": KEEP.version()}
    KEEP.DIR.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
    with open(tmp, "wb") as fh:
        pickle.dump(head, fh, protocol=pickle.HIGHEST_PROTOCOL)
        pickle.dump({"values": small, "rests": {k: v for k, v in rests.items() if k in small}, "pages": pages}, fh, protocol=pickle.HIGHEST_PROTOCOL)
        KEEP.to_disk(fh)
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
    key = KEEP.short(key)
    rests = _rests(career, key)
    with _lock:
        box = _box(career)
        if box is not None and key not in box["values"]:
            box["before"].pop(key, None)
            _store(career, box, key, value, rests)


def page_made(career, page, print_: str | None, names, shown=None) -> None:
    """A whole page of the site was worked out, and these are the names of every answer it asked for (ASKED): kept beside the fingerprint of all it rests on
    (pagerests.py), so the next state of the career can carry it over while that's the same. `shown`: the competitions it opened on."""
    if print_ is None:
        return
    with _lock:
        box = _box(career)
        if box is not None:
            box["pages"][page] = (print_, tuple(names), shown)
            box["new"] = True
            _latest(career, box)


def page_carried(career, page, print_, own) -> bool:
    """Whether this page is as it was before the new matches (`print_(shown)`: the fingerprint of all it rests on now, the same as then): then the answers it asks for are
    this state's too, but for those every page shares, which are about the whole career (`own(name, shown)`: whether an answer is about this page's competitions; the
    list of every competition, with how many matches each has, isn't: found 24 December, a page about Tests brought the old one back)."""
    with _lock:
        box = _box(career)
        got = box["pages_before"].get(page) if box is not None else None
        names = [k for k in got[1] if own(k, got[2])] if got is not None else []
        was = box["was"].get(page, {}) if got is not None else {}          # (the answers of the state it was made in, never a later one's)
        there = bool(names) and all(k in box["values"] or k in was for k in names)
    if not there or print_(got[2]) != got[0]:
        return False
    with _lock:
        for k in names:
            if k not in box["values"] and k in was:
                box["values"][k] = was[k]
        box["pages"][page] = got
        box["pages_before"].pop(page, None)
        box["was"].pop(page, None)
        box.setdefault("pages_carried", []).append(page)
        box["new"] = True
        _latest(career, box)
    return True


def ready(career, key) -> bool:
    """Whether an answer is already kept (in memory or read back from disk). The kept answers are read back from disk
    first if they haven't been yet (asked before anything else, it said no to pages kept from the last start: the
    helpers then worked them all out again, found 12 December), and one that still holds from the career's last state counts."""
    key = KEEP.short(key)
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


def pages_carried(career) -> list[str]:
    """The addresses of the site's pages that were carried over from the career's last state (a few of them are compared in the same way)."""
    return list((getattr(career, "_kept", None) or {}).get("pages_carried", []))


def forget(name: str) -> None:
    """Nothing of this career's answers is carried over to its next state (what was saved is being thrown away: found 24 December by the check of the numbers, a wrong
    page came straight back from here)."""
    with _lock:
        _LAST.pop(name, None)


def settled(career) -> None:
    """Everything is ready: what's left of the career's last state is let go (its memory with it)."""
    box = getattr(career, "_kept", None)
    if box is not None:
        with _lock:
            box["before"], box["pages_before"], box["was"] = {}, {}, {}


def aim_fits(career):
    """The score to aim for's fit for each length of game, kept with the career (the slow part, shared by Opponent
    preview and My team)."""
    from ccstats import aim as AIM

    def fit_for(length):
        return kept(career, ("aim_model", length), lambda: AIM.model(career, length))
    fit_for.rests_on = lambda length: AIM.rests_on(career, length)          # (for what's kept of a sum that goes by it)
    return fit_for
