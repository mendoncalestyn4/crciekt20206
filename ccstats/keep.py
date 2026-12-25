"""Sums kept on disk between starts (the speed work, your picks of 14 November).

Two kinds:

- `memo(kind)`: answers that depend only on what they're worked out from (one innings' batting order and fall of
  wickets, say). Each is stored under its own inputs, so it can never be out of date: a new match only adds its own
  answers, and the rest are read back. Kept in one file per kind, shared by every career.
- `stamp(...)`: the fingerprint of a career's exact scorecards and choices, for things kept per career (the server's
  page answers): when any scorecard or choice changes, the stamp changes and the old answers are never used.

Every file is named with the site's own version (a fingerprint of its code), so an update never reads answers worked
out by older code. Nothing here is needed for the numbers to be right: with no folder set (tests, a fresh PC) or a
file that can't be read, everything is simply worked out again.
"""

from __future__ import annotations

import contextlib
import contextvars
import hashlib
import os
import pickle
import threading
import time
import zlib
from pathlib import Path

DIR: Path | None = None          # set by the server: <home>/kept
_lock = threading.Lock()
_memos: dict[str, dict] = {}
_dirty: set[str] = set()
_version: str | None = None


def version() -> str:
    """A fingerprint of the site's own code (the engine and the server): any change to either is a new version."""
    global _version
    if _version is None:
        _version = code_fingerprint(Path(__file__).resolve().parent.parent) or _built_fingerprint() or "unknown"
    return _version


def code_fingerprint(root: Path) -> str:
    """The fingerprint of the engine's and the server's code files under `root` ("" when they aren't there)."""
    h = hashlib.sha1()
    n = 0
    for part in ("ccstats", "server"):
        for f in sorted((root / part).glob("*.py")):
            h.update(f.name.encode())
            h.update(f.read_bytes())
            n += 1
    return h.hexdigest()[:12] if n else ""


# --------------------------------------------------------------------------- the code each saved sum uses (stage 6)
PACKAGES = ("ccstats", "server")


_FROM = None


def _uses(f: Path, package: str) -> set[str]:
    """The site's own modules one code file uses, read from every import line in it (those inside functions too):
    `from .x import`, `from . import x`, `from ccstats import x`, `from ccstats.x import`, `import server.x`. (A line
    like that inside a note counts too: that only ever makes a stamp cover more, never less.)"""
    import re
    global _FROM
    if _FROM is None:
        _FROM = (re.compile(r"^[ \t]*from[ \t]+(\.*)([\w.]*)[ \t]+import[ \t]+(\([^)]*\)|[^\n#;]+)", re.M),
                 re.compile(r"^[ \t]*import[ \t]+([^\n#;]+)", re.M))
    try:
        text = f.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return set()
    out: set[str] = set()
    for dots, mod, names in _FROM[0].findall(text):
        names = [n.split(" as ")[0].strip() for n in names.strip("()").replace("\n", " ").split(",")]
        bits = [b for b in mod.split(".") if b]
        if len(dots) == 1:
            if bits:
                out.add(f"{package}.{bits[0]}")
            else:
                out |= {f"{package}.{n}" for n in names if n}
        elif not dots and bits and bits[0] in PACKAGES:
            if len(bits) > 1:
                out.add(f"{bits[0]}.{bits[1]}")
            else:
                out |= {f"{bits[0]}.{n}" for n in names if n}
    for group in _FROM[1].findall(text):
        for a in group.split(","):
            bits = a.split(" as ")[0].strip().split(".")
            if bits[0] in PACKAGES and len(bits) > 1:
                out.add(f"{bits[0]}.{bits[1]}")
    return out


def module_prints(root: Path) -> dict[str, str]:
    """For every module of the engine and the server under `root`: a fingerprint of its own code and of every module it
    uses, all the way down ({} when the code files aren't there). Worked out from the code files here, and written into
    the program when it's built (desktop/build.json), where the code files are packed away."""
    files = {f"{part}.{f.stem}": f for part in PACKAGES for f in sorted((root / part).glob("*.py"))}
    uses = {m: {u for u in _uses(f, m.split(".")[0]) if u in files and u != m} for m, f in files.items()}
    out = {}
    for m in files:
        seen, todo = set(), [m]
        while todo:
            x = todo.pop()
            if x not in seen:
                seen.add(x)
                todo += sorted(uses[x] - seen)
        h = hashlib.sha1()
        for x in sorted(seen):
            h.update(x.encode() + b"\0" + files[x].read_bytes() + b"\0")
        out[m] = h.hexdigest()[:16]
    return out


_prints: dict[str, str] | None = None
_scoped: dict[tuple, str] = {}


def _module_prints() -> dict[str, str]:
    global _prints
    if _prints is None:
        got = module_prints(Path(__file__).resolve().parent.parent)
        if not got:
            import json
            f = Path(__file__).resolve().parent.parent / "desktop" / "build.json"
            try:
                got = dict(json.loads(f.read_text(encoding="utf-8")).get("modules", {}))
            except (OSError, ValueError, TypeError):
                got = {}
        _prints = got
    return _prints


def version_of(*modules: str) -> str:
    """A fingerprint of just the code a saved sum is worked out with: the modules named ("ccstats.marks"), every module
    they use (all the way down), and the Python, pandas and numpy versions. An update that touches none of them keeps
    the saved sum; one that touches any of them has it worked out afresh, so it can never be out of date. When the
    code can't be looked at, it's the whole site's version (every update works everything out afresh)."""
    key = tuple(sorted(modules))
    if key not in _scoped:
        import sys
        import numpy as np
        import pandas as pd
        prints = _module_prints()
        h = hashlib.sha1(f"{sys.version_info[:2]}|{pd.__version__}|{np.__version__}".encode())
        if all(m in prints for m in key):
            for m in key:
                h.update(f"{m}={prints[m]};".encode())
        else:
            h.update(b"site=" + version().encode())
        _scoped[key] = h.hexdigest()[:12]
    return _scoped[key]


def _built_fingerprint() -> str:
    """In the program (stage 5) the code files are packed away, so the fingerprint is the one worked out from them when
    the program was built (desktop/build.json): a new version is still always a new fingerprint."""
    import json
    f = Path(__file__).resolve().parent.parent / "desktop" / "build.json"
    try:
        return str(json.loads(f.read_text(encoding="utf-8")).get("code", ""))
    except (OSError, ValueError):
        return ""


# the code each kind of memo is worked out with (its file is stamped with that code only, so an update that doesn't
# change how scorecards are read keeps every scorecard read in)
MEMO_CODE = {"parsed": ("ccstats.loader",), "stands": ("ccstats.partnerships",)}


def _file(kind: str) -> Path | None:
    v = version_of(*MEMO_CODE[kind]) if kind in MEMO_CODE else version()
    return DIR / f"memo-{kind}-{v}.pickle" if DIR else None


def memo(kind: str) -> dict:
    """The kept answers of one kind ({inputs: answer}), read from disk the first time."""
    with _lock:
        if kind not in _memos:
            got: dict = {}
            f = _file(kind)
            if f and f.is_file():
                try:
                    with open(f, "rb") as fh:
                        got = pickle.load(fh)
                except Exception:   # noqa: BLE001 - a damaged or half-written file: worked out again
                    got = {}
            _memos[kind] = got
        return _memos[kind]


def changed(kind: str) -> None:
    """New answers of this kind were added: written to disk at the next `save()`."""
    with _lock:
        _dirty.add(kind)


def to_disk(fh) -> None:
    """What was written is really on the disk before the file takes its name: without it a computer switched off seconds later has the file, the right length, with nothing or half of it in
    it (25 December), and half a table of numbers reads as if it were whole."""
    fh.flush()
    with contextlib.suppress(OSError):          # (a folder on another computer may not know how)
        os.fsync(fh.fileno())


def signed(value) -> bytes:
    """An answer as one of thousands of small files holds it, with a sum of its own at the end (asking each onto the disk takes far longer than checking it when it's read)."""
    data = pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL)
    return data + zlib.crc32(data).to_bytes(4, "big")


def read_signed(data: bytes):
    if len(data) < 5 or zlib.crc32(memoryview(data)[:-4]) != int.from_bytes(data[-4:], "big"):
        raise ValueError("not whole")
    return pickle.loads(data)


def save() -> None:
    """Write every kind with new answers (to a temporary file first, so a crash never leaves half a file)."""
    if not DIR:
        return
    DIR.mkdir(parents=True, exist_ok=True)
    _save_disk()
    with _lock:
        todo = [(k, dict(_memos[k])) for k in _dirty if k in _memos]
        _dirty.clear()
    DIR.mkdir(parents=True, exist_ok=True)
    for kind, values in todo:
        f = _file(kind)
        tmp = f.with_suffix(f".{os.getpid()}.tmp")
        with open(tmp, "wb") as fh:
            pickle.dump(values, fh, protocol=pickle.HIGHEST_PROTOCOL)
            to_disk(fh)
        os.replace(tmp, f)
    # files made by other code than each kind's own are never read again
    for old in DIR.glob("memo-*.pickle"):
        mine = _file(old.stem[len("memo-"):].rsplit("-", 1)[0])
        if mine is not None and old.name != mine.name:
            try:
                old.unlink()
            except OSError:
                pass


def stamp(career, *extra) -> str:
    """A career's fingerprint: its exact scorecards (every file's text), its Data check choices, and anything else
    its answers depend on, with the site's version."""
    h = hashlib.sha1(version().encode())
    for source in sorted(career.texts):
        h.update(source.encode())
        t = career.texts[source]
        h.update(t.encode() if isinstance(t, str) else bytes(t))
    h.update(career.fixes.to_json().encode())
    for x in extra:
        h.update(repr(x).encode())
    return h.hexdigest()


# --------------------------------------------------------------------------- heavy sums kept on disk, across updates
DISK_FILES = 4      # per-career files kept (the newest: a career or two, and the one before the latest match)
_disk_dirty: dict[str, dict] = {}       # {a career's print: its sums, to be written at the next save} (never the career itself: 24 December, every state of it since the last save was held, half a gigabyte each)


def career_print(career) -> str:
    """A career's fingerprint without the site's version: its exact scorecards, its Data check choices, and its tables
    exactly as read (home and away from your schedule included), so a change to how scorecards are read can never
    leave a saved sum out of date."""
    sig = (id(career.matches), len(career.matches))
    got = getattr(career, "_disk_print", None)
    if got and got[0] == sig:
        return got[1]
    from . import local     # the game's name files read (a renamed competition or team)
    # (every row of every table is in its match's own fingerprint: match_prints. 24 December: they were all written out as text and gone through a second time,
    # a second for each start, each new match and each helper)
    h = hashlib.sha1(repr((career.fixes.choices(), sorted(local._names_read.items()), _schema(career), set_print(career, career.matches.match_id))).encode())
    fp = h.hexdigest()[:20]
    try:
        object.__setattr__(career, "_disk_print", (sig, fp))
    except Exception:   # noqa: BLE001
        pass
    return fp


def _disk_store(career) -> dict | None:
    """The career's heavy sums kept on disk ({(code, its version, key...): value}), read the first time."""
    if not DIR or not all(hasattr(career, x) for x in ("texts", "fixes")):
        return None     # (a career made up in memory, with no scorecards to stamp it by: kept in memory only)
    fp = career_print(career)
    got = getattr(career, "_disk_values", None)
    if got and got[0] == fp:
        return got[1]
    values: dict = {}
    f = DIR / f"sums-{fp}.pickle"
    if f.is_file():
        try:
            with open(f, "rb") as fh:
                values = pickle.load(fh)
        except Exception:   # noqa: BLE001 - a damaged or half-written file: worked out again
            values = {}
    try:
        object.__setattr__(career, "_disk_values", (fp, values))
    except Exception:   # noqa: BLE001
        return None
    return values


def on_disk(career, key, make, code: tuple[str, ...]):
    """`make()` worked out once per career and kept on disk, so it survives restarts and updates: stamped with the
    career's exact scorecards and tables (career_print) and only the code it's worked out with (`code`: modules such
    as "ccstats.marks", version_of). An update that changes any of that code works it out afresh."""
    code = tuple(sorted(code))
    full = (code, version_of(*code), _fielding(career)) + tuple(key)

    def make_kept():
        store = _disk_store(career)
        if store is not None and full in store:
            return store[full]
        if store is not None and DIR is not None:
            # shared live with the helpers on the other cores (each sum in its own file until the next save)
            sk = "disk-" + hashlib.sha1(repr((career_print(career), full)).encode()).hexdigest()
            value = _shared(sk, make)
        else:
            value = make()
        if store is not None:
            with _lock:
                store[full] = value
                _disk_dirty[career_print(career)] = store
        return value
    return on_career(career, ("disk",) + full, make_kept)


def _save_disk() -> None:
    with _lock:
        todo = list(_disk_dirty.items())
        _disk_dirty.clear()
    for fp, store in todo:
        with _lock:
            values = dict(store)
        # sums worked out with code that has since changed are never read again: left out
        values = {k: x for k, x in values.items() if version_of(*k[0]) == k[1]}
        f = DIR / f"sums-{fp}.pickle"
        tmp = f.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            with open(tmp, "wb") as fh:
                pickle.dump(values, fh, protocol=pickle.HIGHEST_PROTOCOL)
                to_disk(fh)
            os.replace(tmp, f)
        except Exception:   # noqa: BLE001 - a full disk: worked out again next time
            try:
                tmp.unlink()
            except OSError:
                pass
            continue
    old = sorted(DIR.glob("sums-*.pickle"), key=lambda p: p.stat().st_mtime, reverse=True)[DISK_FILES:]
    for p in old:
        try:
            p.unlink()
        except OSError:
            pass


_oc_lock = threading.Lock()
GIVE_WAY: list = [None]   # set by the server (progress.py): how work done behind the page you're on waits for it


def give_way() -> None:
    """A point where work done behind the page you're on (the Inbox's news) stops while a page is being worked out for
    you, and goes on once it's whole (16 December). Called only where that work holds nothing a page could need."""
    f = GIVE_WAY[0]
    if f is not None:
        f()


class Over(BaseException):
    """Work nobody wants any more ends with this. Not an ordinary error (`Exception`): nothing on the way that puts up with errors may take it for one, and keep half a page."""


GOING: contextvars.ContextVar = contextvars.ContextVar("going", default=None)     # says whether what's being worked out here is still wanted; None: always


def wanted() -> None:
    """Called between the steps of long work (every kept sum asked for is one): ends it, once it isn't wanted any more. (24 December: a batch of matches is saved in ten to
    twenty bursts, seconds apart; the pages of the career as it was before the last of them went on being worked out beside the new ones, each slowing the others.)"""
    f = GOING.get()
    if f is not None and not f():
        raise Over()


def copy_with(career, **tables):
    """A copy of the career with some of its tables changed (home and away from your schedule or the tournament
    hosts), carrying none of the base's kept answers, fingerprints or memos: they describe the base's tables, and a
    copy reusing them would show the base's answers (its saved answers' file, its sums) for different tables. Every
    copy of a career is made here (18 December)."""
    import copy
    c2 = copy.copy(career)
    for k in [k for k in vars(c2) if k.startswith("_")]:
        del c2.__dict__[k]
    for k, v in tables.items():
        setattr(c2, k, v)
    return c2


_THESE: dict = {}        # what was worked out for the very same lists of matches lately: {(what, the list's own place in memory ...): (what keeps them there, answer)}
_these_lock = threading.Lock()
THESE = 64


def _for_these(ids, what: tuple, make, *along):
    """`make()` for this very list of matches, kept while it's one of the last few asked for (a page asks for the same one dozens of times over). Only for
    lists that never change (a column of a table, a tuple); a set is gone through each time."""
    if not (isinstance(ids, (tuple, frozenset)) or type(ids).__name__ in ("Series", "Index")):
        return make()
    key = (*what, id(ids), *(id(x) for x in along))
    with _these_lock:
        got = _THESE.get(key)
    if got is not None and got[0][0] is ids:
        return got[1]
    value = make()
    with _these_lock:
        _THESE[key] = ((ids, *along), value)            # (holding the list itself, so no other can take its place in memory meanwhile)
        while len(_THESE) > THESE:
            _THESE.pop(next(iter(_THESE)))
    return value


LONG = 24           # a list in a name longer than this is said by its fingerprint


def short(key):
    """The name something is kept under, with the fingerprint of any long list in it (all the matches it's about) in the list's place. (24 December: thousands of
    answers were each kept under a name of up to five thousand matches; the names took far more memory, and disk, than the answers.)"""
    if type(key) is not tuple or not any(type(x) in (tuple, frozenset) and len(x) > LONG for x in key):
        return key

    def said(x):
        return "#" + hashlib.sha1("\x1f".join(map(str, x) if type(x) is tuple else sorted(map(str, x))).encode()).hexdigest()[:24]
    return tuple(_for_these(x, ("short",), lambda x=x: said(x)) if type(x) in (tuple, frozenset) and len(x) > LONG else x for x in key)


def ids_key(ids) -> str:
    """These matches as a short key for something kept in memory (the same matches in any order, or named twice, are the same key)."""
    return _for_these(ids, ("key",), lambda: hashlib.sha1("|".join(sorted(set(map(str, ids)))).encode()).hexdigest())


def each_section(career, secs, ids=None) -> list[tuple]:
    """[(competition, those of these matches that are its: None for all of them)] for these competitions in turn: what everybody's sums are made and kept by, so any
    formats ticked together are the sums of each put together, never worked out again (24 December: a page of five formats took four seconds, one of one a quarter)."""
    if ids is None:
        return [(s, None) for s in secs]

    def make():
        here = set(ids.tolist() if hasattr(ids, "tolist") else ids)
        out = []
        for s in secs:
            whole = matches_of(career, s)
            some = tuple(i for i in whole if i in here)
            out.append((s, None if len(some) == len(whole) else some))
        return out
    return _for_these(ids, ("each_section", *secs), make, career.matches)


def matches_of(career, section: str) -> tuple:
    """Every match of a competition, in the career's order."""
    def make():
        out: dict = {}
        for i, s in zip(career.matches.match_id.tolist(), career.matches.section.tolist()):
            out.setdefault(s, []).append(i)
        return {s: tuple(x) for s, x in out.items()}
    return on_career(career, ("matches_of_each",), make).get(section, ())


def ids_in(career, section: str, season: str = ""):
    """A competition's matches (or one season's of them), as that part of the column of career.matches: the very same list each time it's asked for, so whatever is
    kept by a list of matches is found at once."""
    def make():
        m = career.matches
        return m[(m.section == section) & ((m.season == season) if season else True)].match_id
    return on_career(career, ("ids_in", section, season), make)


def set_in(career, section: str) -> frozenset:
    """A competition's matches, as a set (the same one each time)."""
    return on_career(career, ("set_in", section), lambda: frozenset(ids_in(career, section)))


def sections_of(career, ids) -> tuple:
    """The competitions these matches are in, in the order they first come in the career."""
    def make():
        here = set(ids.tolist() if hasattr(ids, "tolist") else ids)
        return tuple(dict.fromkeys(s for i, s in zip(career.matches.match_id.tolist(), career.matches.section.tolist()) if i in here))
    return _for_these(ids, ("sections_of",), make, career.matches)


def match_flags(career, ids):
    """For each row of career.matches whether it's one of these, and one more at the end that never is (for the row -1: no such match)."""
    import numpy as np

    def make():
        at = on_career(career, ("match_row",), lambda: {x: i for i, x in enumerate(career.matches.match_id.tolist())})
        flags = np.zeros(len(career.matches) + 1, dtype=bool)
        flags[[at.get(x, -1) for x in (ids.tolist() if hasattr(ids, "tolist") else ids)]] = True
        flags[-1] = False
        return flags
    return _for_these(ids, ("flags",), make, career.matches)


def on_career(career, key, make):
    """`make()` worked out once per career in memory (kept until its matches change): for a sum several pages ask for
    with the same matches. Two pages asking at once wait for one answer instead of working it out twice."""
    wanted()
    key = short(key)
    stamp, one = (id(career.matches), len(career.matches), _fielding(career)), None
    with _oc_lock:
        box = getattr(career, "_on_career", None)
        if box is None or box.get("_stamp") != stamp:
            box = {"_stamp": stamp, "_locks": {}}
            try:
                object.__setattr__(career, "_on_career", box)
            except Exception:   # noqa: BLE001 - a career that can't hold it: worked out every time
                box = None
        if box is not None and key not in box:
            one = box["_locks"].setdefault(key, threading.RLock())
    if box is None:
        return make()
    few = FEW.get(key[0]) if isinstance(key, tuple) and key else None
    if few is not None:
        return _one_of_few(box, key, make, few, one)
    if key in box:
        return box[key]
    with one:
        if key not in box:
            box[key] = make()
    return box[key]


# everybody's sums in one set of matches, megabytes each, worth holding only while pages about those matches are being made: the last few sets of each kind (24 December:
# getting every page ready held all of them, two gigabytes in each of the four processes)
FEW = {"as_of": 2, "some_innings": 4, "story_seasons": 6, "situations": 6, "batting_by_slot": 6, "duels_due": 8, "duels": 24, "spell_book": 8, "story_worth": 8, "every_score": 8,
       "luck_valued": 6, "luck_sums": 600, "luck_trait": 100, "everybodys": 400, "finishers_of": 60, "rows_by": 400, "in_order": 60, "meetings": 12}
_turn = [0]


def _one_of_few(box: dict, key, make, most: int, one):
    """`on_career` for the kinds held only for the last few sets of matches asked for (FEW)."""
    used = box.setdefault("_used", {})
    if one is not None:
        with one:
            if key not in box:
                value = make()
                with _oc_lock:
                    box[key] = value
                    _turn[0] += 1
                    used[key] = _turn[0]
                    same = sorted((k for k in used if k[0] == key[0]), key=used.get)
                    for k in same[:-most]:
                        box.pop(k, None)
                        used.pop(k, None)
                        box["_locks"].pop(k, None)
                return value
    with _oc_lock:                      # (the tidying above goes through the same list)
        value = box.get(key, box)
        if value is not box:
            _turn[0] += 1
            used[key] = _turn[0]
    return make() if value is box else value          # (let go in this very moment: worked out again)


LATELY = 12


def lately(career, key, make):
    """`make()` kept for the last few keys asked for: what the parts of one page ask for several times over and no other page will (one player's own innings
    here: kept for good, everybody's would fill the memory)."""
    box = on_career(career, ("lately", key[0]), dict)
    with _oc_lock:
        if key in box:
            box[key] = box.pop(key)          # (the latest asked for last)
            return box[key]
    value = make()
    with _oc_lock:
        box[key] = value
        while len(box) > LATELY:
            box.pop(next(iter(box)))
    return value


# --------------------------------------------------------------------------- sums kept by the matches they're made of
# (stage 6, "the quick way", the owner's answer of 9 December): a sum worked out from a set of matches only (one
# competition's season, one team's games) is kept under the exact contents of those matches. When new matches come
# in, every sum whose matches didn't change is reused as it is, in this career and the next (a new match makes a new
# career), and kept on disk across starts; only the sums that take in a changed match are worked out again. A match's
# contents are every row the scorecard reading made for it (the match, its innings, batting, bowling, falls of
# wickets and fielding, exactly as read), so a change anywhere in a match, or to how it was read (a season or a stage
# put right by a later match), makes it a new match for this.
TABLES = ("matches", "innings", "batting", "bowling", "fow", "fielding")
PART_MEMORY = 3000      # sums held in memory (the newest: all of one state of a big career, a quarter of a gigabyte); the rest are read back from disk when asked for
_parts: dict = {}
_parts_lock = threading.Lock()

# Work shared between the server and its helpers on the other cores (stage 6, "as fast as you can"): each worker goes
# through a sum's parts from its own starting point (`spread`), and a part one worker is working out is claimed on disk,
# so the others take the next part instead of doing it twice, and wait for it only when they need it themselves.
WORKER = (0, 1)          # (which, of how many): set in each helper; the server is worker 0
CLAIM_STALE = 10.0       # a claim not refreshed for this long is from a worker that stopped (closed, or new matches)
CLAIM_BEAT = 2.0         # how often a worker refreshes the claims it holds
_held: set = set()
_beat: list = []


def _heartbeat() -> None:
    """Refresh this worker's claims every few seconds while it works them out (so a stopped worker's claim goes
    stale at once and nobody waits for it)."""
    while True:
        time.sleep(CLAIM_BEAT)
        with _parts_lock:
            keys = list(_held)
        for k in keys:
            try:
                os.utime(DIR / "claims" / k)
            except OSError:
                pass


def spread(items: list) -> list:
    """`items` as this worker goes through them: the server from the start, each helper from its own share of the way
    along (every item still done, in the same order after the start), so the workers meet rather than queue."""
    i, n = WORKER
    if n <= 1 or len(items) < 2:
        return list(items)
    k = (len(items) * i) // n
    return list(items[k:]) + list(items[:k])


def _claim(key: str) -> bool:
    """Claim part `key` for this worker; False when another worker holds a fresh claim on it."""
    if DIR is None:
        return True
    d = DIR / "claims"          # (a folder of their own, which is nearly always empty: beside the parts, thousands of files, finding a stopped helper's took seconds)
    f = d / key
    try:
        d.mkdir(parents=True, exist_ok=True)
        fd = os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        with _parts_lock:
            _held.add(key)
            if not _beat:
                _beat.append(threading.Thread(target=_heartbeat, daemon=True, name="claims"))
                _beat[0].start()
        return True
    except FileExistsError:
        try:
            if time.time() - f.stat().st_mtime > CLAIM_STALE or f.read_text(encoding="utf-8").strip() == str(os.getpid()):
                f.unlink(missing_ok=True)
                return _claim(key)
        except OSError:
            return True
        return False
    except OSError:
        return True


def _unclaim(key: str) -> None:
    with _parts_lock:
        _held.discard(key)
    if DIR is not None:
        try:
            (DIR / "claims" / key).unlink(missing_ok=True)
        except OSError:
            pass


def let_go(pids) -> None:
    """The claims of these processes, helpers that have just been stopped, are nobody's any more: whoever needs one of their parts works it out at once, and doesn't
    wait for the claim to go stale."""
    pids = {str(x) for x in pids}
    if DIR is None or not pids or not (DIR / "claims").is_dir():
        return
    for f in list((DIR / "claims").iterdir()):
        try:
            if f.read_text(encoding="utf-8").strip() in pids:
                f.unlink(missing_ok=True)
        except OSError:
            pass


_HASHED: dict = {}       # {a table's id: (the table itself, weakly held, its matches' fingerprints)}: a copy of a career with other home sides has the same batting


def _table_prints(name: str, t) -> tuple:
    """One table's part: its matches, and for each the sum of its rows' fingerprints (each row's with its place in the match). Worked out once for a table."""
    import weakref
    import numpy as np
    import pandas as pd
    got = _HASHED.get(id(t))
    if got is not None and got[0]() is t:
        return got[1]
    mix = np.uint64(0x9E3779B97F4A7C15)
    rows = pd.util.hash_pandas_object(t, index=False).to_numpy(dtype="uint64")
    codes, uniq = pd.factorize(t.match_id, sort=False)
    # each row's place in its match (0, 1, 2 ...): the rows put match by match, as they come
    order = np.argsort(codes, kind="stable")
    start = np.zeros(len(uniq) + 1, dtype="int64")
    np.cumsum(np.bincount(codes, minlength=len(uniq)), out=start[1:])
    pos = np.empty(len(codes), dtype="uint64")
    pos[order] = (np.arange(len(codes)) - start[codes[order]]).astype("uint64")
    with np.errstate(over="ignore"):
        h = rows ^ ((pos + np.uint64(1)) * mix)
        h = h * np.uint64(0xBF58476D1CE4E5B9) + np.uint64(len(name))
        acc = np.add.reduceat(h[order], start[:-1]) if len(uniq) else np.zeros(0, dtype="uint64")
    value = (list(uniq), [f"{name[0]}{v:x}" for v in acc.tolist()])
    k = id(t)
    _HASHED[k] = (weakref.ref(t, lambda _, k=k: _HASHED.pop(k, None)), value)
    return value


def match_prints(career) -> dict:
    """{match_id: a fingerprint of everything read for that match}, worked out once per career."""
    def make():
        import pandas as pd
        out: dict = {}
        for name in TABLES:
            t = getattr(career, name, None)
            if not isinstance(t, pd.DataFrame) or not len(t) or "match_id" not in t:
                continue
            for mid, v in zip(*_table_prints(name, t)):          # (the table's initial and its sum, as text)
                out[mid] = out.get(mid, "") + v
        # and when it was played (the order you played matches in goes by when the game saved each card: records.played_order; one without a time, an upload,
        # goes by the others', so it's the time it goes by that counts: 24 December)
        if "source" in career.matches:
            from .records import played_order
            order = played_order(career)
            for mid, at in zip(order.match_id.tolist(), order.saved_at.tolist()):
                out[mid] = out.get(mid, "") + f"t{at!r}"
        return out
    return on_career(career, ("match_prints",), make)


def _match_numbers(career) -> tuple:
    """({match: its row}, two whole numbers for each match made of its fingerprint): a set of matches is told from any other by the sums of theirs, whatever
    order they're named in. (24 December: every match named one after the other took 12 thousandths of a second a key, thousands of times over.)"""
    def make():
        import numpy as np
        prints = match_prints(career)
        raw = b"".join(hashlib.sha1(f"{mid}={v}".encode()).digest()[:16] for mid, v in prints.items())
        return {str(mid): i for i, mid in enumerate(prints)}, np.frombuffer(raw, dtype="<u8").reshape(-1, 2)
    return on_career(career, ("match_numbers",), make)


def set_print(career, ids) -> str:
    """The exact contents of these matches (in any order, each once) as a short text."""
    at, numbers = _match_numbers(career)
    mine = set(ids) if isinstance(ids, (set, frozenset, dict)) else set(ids.tolist() if hasattr(ids, "tolist") else ids)
    mine = {str(i) for i in mine}
    rows = [at[i] for i in mine if i in at]
    a, b = numbers[rows].sum(axis=0).tolist() if rows else (0, 0)
    gone = sorted(mine.difference(at)) if len(rows) < len(mine) else []
    return f"{len(mine)}:{a:x}:{b:x}:{gone!r}"


def _schema(career) -> str:
    """The tables' columns and types (part of every key: a change to what's read is a change to every sum)."""
    got = getattr(career, "_schema_print", None)
    if got is None:
        h = hashlib.sha1()
        for name in TABLES:
            t = getattr(career, name, None)
            if t is not None and hasattr(t, "columns"):
                h.update(name.encode() + repr(list(t.columns)).encode() + repr(list(map(str, t.dtypes))).encode())
        got = h.hexdigest()[:16]
        try:
            object.__setattr__(career, "_schema_print", got)
        except Exception:   # noqa: BLE001
            pass
    return got


def _fielding(career) -> str:
    """Whether the career counts catches and stumpings (stats.counts_fielding): part of every kept sum's name, since
    marks, impact and the rest differ with it (found 9 December: tests side by side, a career counting fielding and one
    not in the same program, read each other's kept series marks)."""
    return "fielding" if bool(getattr(career, "count_fielding", True)) else "no fielding"


def part_key(career, kind: str, ids, code: tuple[str, ...], extra=()) -> str:
    """The key a sum of these matches is kept under: what it is, the code it's worked out with, anything else it
    depends on (`extra`), and the exact contents of each of its matches."""
    return hashlib.sha1(f"{kind}|{version_of(*code)}|{_schema(career)}|{_fielding(career)}|{extra!r}|{set_print(career, ids)}".encode()).hexdigest()


def by_matches(career, kind: str, ids, make, code: tuple[str, ...], extra=()):
    """`make()`, a sum worked out only from the matches `ids` (and `extra`), kept under their exact contents: reused in
    any career where those matches are exactly the same, and kept on disk across starts. Two pages asking at once
    wait for one answer."""
    if not all(hasattr(career, x) for x in ("matches", "batting")):
        return make()
    key = part_key(career, kind, ids, code, extra)
    return on_career(career, ("part", key), lambda: _shared(key, make))


FEW_GROUPS = 2


def by_groups(career, kind: str, groups: dict, make, code: tuple[str, ...], extra: dict | None = None, want=None):
    """A sum worked out group by group (each competition's own), every group's kept under the exact contents of its matches: {group: its ids}, and
    `make([groups])` gives {group: answer} for any of them in one go. After a new match only its own group's is missing and is worked out alone; when more
    than a few are (a first start, an update), all of them are in one go, by one worker while the others wait for it, because one pass over every match is far
    quicker than one for each competition (24 December: 2.5 seconds against 13). The answers of all of them, or of the one group `want`."""
    code = tuple(code)
    keys = on_career(career, ("group_keys", kind), lambda: {g: part_key(career, kind, ids, code, (extra or {}).get(g, ())) for g, ids in groups.items()})
    asked = list(groups) if want is None else [want]
    out: dict = {}

    def look(gs) -> list:
        """Those of these groups that aren't there yet; the others' answers are taken in."""
        gone = []
        for g in gs:
            found, value = _find(keys[g])
            if found:
                out[g] = value
            else:
                gone.append(g)
        return gone
    missing = look(asked)
    if missing and sum(not _there(k) for k in keys.values()) > FEW_GROUPS:
        def every():
            todo = [g for g in groups if not _there(keys[g])]
            for g, value in make(todo).items():
                _put(keys[g], value)
            return True
        _shared("many-" + hashlib.sha1("|".join([kind, *sorted(keys.values())]).encode()).hexdigest(), every)
        missing = look(missing)
        if len(missing) > FEW_GROUPS:        # (tidied away since)
            for g, value in make(missing).items():
                _put(keys[g], value)
            missing = look(missing)
    for g in missing:
        out[g] = _shared(keys[g], lambda g=g: make([g])[g])
    return out if want is None else out[want]


LESSONS_FROM, LESSONS_STEP = 100, 1.1


def lessons(career) -> frozenset:
    """The matches that whatever is learnt from the whole career (the win chance's shapes, how sharply wickets and time decide a last innings) is learnt
    from: the oldest 100, 110, 121, 133 ... of them, the longest such row the career fills (under 100: every one). So the lessons are the same until the
    career has grown by a tenth, and one new match changes the numbers of its own competition only, not every match's ever played; and the same career
    always learns the same, however it was put together."""
    def make():
        m = career.matches[["match_id", "date"]].sort_values(["date", "match_id"])
        n, step = len(m), LESSONS_FROM
        while int(step * LESSONS_STEP) <= n:
            step = int(step * LESSONS_STEP)
        return frozenset(m.match_id.head(step) if n > LESSONS_FROM else m.match_id)
    return on_career(career, ("lessons",), make)


def _said(x) -> bytes:
    """A value made of numbers, words, lists and tables of numbers, written out so that the same values are always the same text (a number to its last digit)."""
    if isinstance(x, dict):
        return b"{" + b",".join(sorted(_said(k) + b":" + _said(v) for k, v in x.items())) + b"}"
    if isinstance(x, (tuple, list)):
        return b"(" + b",".join(map(_said, x)) + b")"
    if hasattr(x, "tobytes") and hasattr(x, "shape"):
        return f"{x.dtype}{x.shape}".encode() + x.tobytes()
    return repr(x).encode()


def learnt(career) -> str:
    """The fingerprint of what the whole career teaches: the win chance's shapes, what innings usually add, how sharply wickets and time decide a last innings. It goes by what
    was learnt, never by the matches it was learnt from (24 December: a batch of new cards gives 28 old matches their season's new name, "2036/37" for "2036", and two of them
    a player's fuller name; nothing learnt from them moved, but everything resting on it was worked out again, every page of the site)."""
    from . import timeleft, winmodel
    return on_career(career, ("learnt",), lambda: hashlib.sha1(_said([winmodel._taught(career), timeleft._taught(career)])).hexdigest())


def learnt_there(career, section: str) -> tuple:
    """What else of the lessons one competition's chances go by: which of its own matches are among them (a match never judges itself), and how many overs a match there has
    (told from the others of its format while it has few)."""
    from . import timeleft

    def make():
        m = career.matches
        ids, among = m.match_id[m.section == section], lessons(career)
        some = sorted(i for i in ids if i in among)
        return hashlib.sha1("|".join(some).encode()).hexdigest() if len(some) < len(ids) else "all", tuple(sorted(timeleft.length(career, section).items()))
    return on_career(career, ("learnt_there", section), make)


def _there(key: str) -> bool:
    """Whether a part is kept, in memory or on disk (without reading it)."""
    with _parts_lock:
        if key in _parts:
            return True
    return DIR is not None and (DIR / "parts" / f"{key}.pickle").is_file()


def _find(key: str) -> tuple:
    """(True, the part kept under this key), from memory or from disk; (False, None) when there's none."""
    with _parts_lock:
        if key in _parts:
            return True, _parts[key]
    f = DIR / "parts" / f"{key}.pickle" if DIR else None
    if f is not None and f.is_file():
        try:
            with open(f, "rb") as fh:
                old = time.time() - os.fstat(fh.fileno()).st_mtime > USED_EVERY
                value = read_signed(fh.read())
            if old:             # (its date says when it was last of use: `tidy` goes by it)
                os.utime(f)
            _remember(key, value)
            return True, value
        except Exception:   # noqa: BLE001 - a damaged file: worked out again
            pass
    return False, None


USED_EVERY = 3600.0         # seconds: how exactly a part's date says when it was last read
PARTS_MOST, PARTS_LEFT = 600 * 2**20, 400 * 2**20       # the room the parts may take on the disk, and what's left when they've been tidied up


def tidy(since: float) -> int:
    """Once everything is ready: the parts that haven't been of use for longest are thrown away when all of them take more room than they may (never one made or read since
    `since`, the start of this round), and so is what a program stopped in the middle of writing left behind. How many went. (24 December: every burst of new matches adds
    the sums of the competitions they're in, and nothing was ever thrown away: one batch of the owner's added 150 MB. A part needed after all is worked out again.)"""
    if DIR is None:
        return 0
    n, parts, stale = 0, [], time.time() - 3600
    for name in ("", "claims", "parts"):
        try:
            with os.scandir(DIR / name) as here:
                for e in here:
                    if not e.is_file():
                        continue
                    st = e.stat()
                    if name == "parts" and e.name.endswith(".pickle"):
                        parts.append((st.st_mtime, st.st_size, e.path))
                    elif (name == "claims" or e.name.endswith((".tmp", ".claim"))) and st.st_mtime < stale:
                        parts.append((0.0, 0, e.path))
        except OSError:
            continue
    parts.sort()
    room = sum(size for _, size, _ in parts)
    much = room > PARTS_MOST
    for at, size, path in parts:
        if at and (not much or room <= PARTS_LEFT or at >= since):
            break
        try:
            os.unlink(path)
            n, room = n + 1, room - size
        except OSError:         # (open somewhere: next time)
            pass
    return n


def _put(key: str, value) -> None:
    """Keep a part under this key, in memory and in its own file on disk."""
    _remember(key, value)
    if DIR:
        try:
            d = DIR / "parts"
            d.mkdir(parents=True, exist_ok=True)
            tmp = d / f"{key}.{os.getpid()}.{threading.get_ident()}.tmp"
            with open(tmp, "wb") as fh:
                fh.write(signed(value))
            os.replace(tmp, d / f"{key}.pickle")
        except Exception:   # noqa: BLE001 - a full disk: kept in memory, worked out again next start
            pass


def _shared(key: str, make):
    """`make()` kept under `key` in memory and in its own file on disk, shared live with the helpers on the other
    cores: read back if any worker has it; waited for if another worker is on it (a claim); else worked out here."""
    def find():
        return _find(key)

    def work():
        found, value = find()
        if found:
            return value
        mine = _claim(key)
        if not mine:
            # another worker is on this very part: wait for its answer (read from disk) while its claim is kept
            # fresh, then work it out here (a worker that stopped mid-part is never waited for)
            c = DIR / "claims" / key
            while True:
                wanted()
                time.sleep(0.05)
                found, value = find()
                if found:
                    return value
                try:
                    if time.time() - c.stat().st_mtime > CLAIM_STALE:
                        break
                except OSError:
                    break
            found, value = find()
            if found:
                return value
        try:
            value = make()
            _put(key, value)
        finally:
            if mine:        # (after the answer is on disk, so a worker waiting for it finds it)
                _unclaim(key)
        return value
    return work()


def _remember(key, value) -> None:
    with _parts_lock:
        _parts[key] = value
        while len(_parts) > PART_MEMORY:
            _parts.pop(next(iter(_parts)))


def reset() -> None:
    """Forget what's in memory (tests)."""
    with _lock:
        _memos.clear()
        _dirty.clear()
        _disk_dirty.clear()
    with _parts_lock:
        _parts.clear()
