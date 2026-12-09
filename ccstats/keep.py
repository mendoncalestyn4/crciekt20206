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

import hashlib
import os
import pickle
import threading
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
_disk_dirty: dict[str, object] = {}


def career_print(career) -> str:
    """A career's fingerprint without the site's version: its exact scorecards, its Data check choices, and its tables
    exactly as read (home and away from your schedule included), so a change to how scorecards are read can never
    leave a saved sum out of date."""
    sig = (id(career.matches), len(career.matches))
    got = getattr(career, "_disk_print", None)
    if got and got[0] == sig:
        return got[1]
    import pandas as pd
    h = hashlib.sha1()
    for source in sorted(career.texts):
        h.update(source.encode())
        t = career.texts[source]
        h.update(t.encode() if isinstance(t, str) else bytes(t))
    h.update(career.fixes.to_json().encode())
    from . import local     # the game's name files read (a renamed competition or team)
    h.update(repr(sorted(local._names_read.items())).encode())
    for name in ("matches", "innings", "batting", "bowling", "fow", "fielding"):
        t = getattr(career, name, None)
        if isinstance(t, pd.DataFrame):
            h.update(name.encode() + repr(list(t.columns)).encode() + repr(list(map(str, t.dtypes))).encode())
            if len(t):
                h.update(pd.util.hash_pandas_object(t.astype(str), index=False).to_numpy().tobytes())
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
    full = (code, version_of(*code)) + tuple(key)

    def make_kept():
        store = _disk_store(career)
        if store is not None and full in store:
            return store[full]
        value = make()
        if store is not None:
            with _lock:
                store[full] = value
                _disk_dirty[career_print(career)] = career
        return value
    return on_career(career, ("disk",) + full, make_kept)


def _save_disk() -> None:
    with _lock:
        todo = list(_disk_dirty.items())
        _disk_dirty.clear()
    for fp, career in todo:
        got = getattr(career, "_disk_values", None)
        if not got or got[0] != fp:
            continue
        with _lock:
            values = dict(got[1])
        # sums worked out with code that has since changed are never read again: left out
        values = {k: x for k, x in values.items() if version_of(*k[0]) == k[1]}
        f = DIR / f"sums-{fp}.pickle"
        tmp = f.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            with open(tmp, "wb") as fh:
                pickle.dump(values, fh, protocol=pickle.HIGHEST_PROTOCOL)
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


def on_career(career, key, make):
    """`make()` worked out once per career in memory (kept until its matches change): for a sum several pages ask for
    with the same matches. Two pages asking at once wait for one answer instead of working it out twice."""
    stamp = (id(career.matches), len(career.matches))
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
    if key in box:
        return box[key]
    with one:
        if key not in box:
            box[key] = make()
    return box[key]


def ids_key(ids) -> tuple:
    """A set of matches as a key (the same matches in any order are the same key)."""
    return tuple(sorted(set(map(str, ids))))


def reset() -> None:
    """Forget what's in memory (tests)."""
    with _lock:
        _memos.clear()
        _dirty.clear()
        _disk_dirty.clear()
