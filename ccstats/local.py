"""Running on the user's own PC: careers saved to disk and a watched
Scorecards folder.

Careers live in Documents\\Cricket Captain Stats Pack\\careers (override with
the STATS_PACK_HOME environment variable), outside the program folder, so
installing a new version of the site never touches them.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import os
import shutil
import re
import threading
import time
import zipfile
import zlib
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import catalogue as CAT
from . import competitions as C
from . import fixtures as FX
from . import keep as KEEP
from . import mend as MEND
from . import names as NM
from .absent import Absent
from .loader import Career, decode


HOME_NAME = "Cricket Captain Stats Pack"


def documents_dir() -> Path:
    """The user's own Documents folder, wherever Windows keeps it: often inside OneDrive (OneDrive\\Documents), or
    moved by the user, which the user folder's "Documents" is not then (found by the Windows set-ups check, 3
    December). Anywhere else, or if Windows can't say: the user folder's Documents."""
    if os.name == "nt":
        try:
            import ctypes
            import uuid
            from ctypes import wintypes
            rfid = ctypes.create_string_buffer(uuid.UUID("FDD39AD0-238F-46AF-ADB4-6C85480369C7").bytes_le, 16)
            out = wintypes.LPWSTR()
            shell = ctypes.windll.shell32
            shell.SHGetKnownFolderPath.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.HANDLE,
                                                   ctypes.POINTER(wintypes.LPWSTR)]
            if shell.SHGetKnownFolderPath(rfid, 0, None, ctypes.byref(out)) == 0 and out.value:
                found = Path(out.value)
                ctypes.windll.ole32.CoTaskMemFree(out)
                return found
        except Exception:  # noqa: BLE001 - Windows couldn't say: the usual place
            pass
    return Path.home() / "Documents"


def home_dir() -> Path:
    """Where careers are kept: STATS_PACK_HOME if set; else Documents\\Cricket Captain Stats Pack in the user's own
    Documents folder. Careers already kept in the user folder's Documents (before OneDrive took Documents over, or
    by an earlier version) stay there, so none is ever left behind."""
    env = os.environ.get("STATS_PACK_HOME")
    if env:
        return Path(env)
    usual = Path.home() / "Documents" / HOME_NAME
    real = documents_dir() / HOME_NAME
    if real != usual and usual.is_dir() and not real.is_dir():
        return usual
    return real


def default_scorecards_folder() -> Path | None:
    """Where Cricket Captain 2026 autosaves scorecards on Windows."""
    appdata = os.environ.get("APPDATA")
    candidates = []
    if appdata:
        candidates.append(Path(appdata) / "Childish Things" / "Cricket Captain 2026" / "Scorecards")
    candidates.append(Path.home() / "AppData" / "Roaming" / "Childish Things" / "Cricket Captain 2026" / "Scorecards")
    for c in candidates:
        if c.is_dir():
            return c
    return None


# --------------------------------------------------------------------------- #
# Folder snapshots
# --------------------------------------------------------------------------- #


def snapshot(folder: Path) -> dict[str, list]:
    """{relative path: [modified time, size]} for every .txt under the folder. (The folder's own list says both on Windows, so no file is looked at one by one: 24 December,
    five thousand of them every two seconds.)"""
    snap, todo, any_case = {}, [(str(folder), "")], os.name == "nt"
    while todo:
        at, under = todo.pop()
        try:
            with os.scandir(at) as here:
                for e in here:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            todo.append((e.path, f"{under}{e.name}/"))
                        elif (e.name.lower() if any_case else e.name).endswith(".txt"):
                            st = e.stat()
                            snap[under + e.name] = [round(st.st_mtime, 3), st.st_size]
                    except OSError:
                        continue
        except OSError:
            continue
    return snap


def _in_order(names) -> list[str]:
    """The files' names in the order they're read: by folder, then by name."""
    return sorted(names, key=Path)


def read_files(folder: Path, names: list[str]) -> list[tuple[str, bytes]]:
    out = []
    for n in names:
        try:
            out.append((n, (Path(folder) / n).read_bytes()))
        except OSError:
            pass  # the game may still be writing it; it will be picked up next time
    return out


# --------------------------------------------------------------------------- #
# Career store
# --------------------------------------------------------------------------- #


@dataclass
class CareerSettings:
    name: str
    folder: str = ""  # watched Scorecards folder, "" if none
    updated: float = 0.0
    my_teams: list = field(default_factory=list)  # the teams you play as (the "My team" page)
    notes: dict = field(default_factory=dict)  # match journal: scorecard file name -> your note
    remembered: dict = field(default_factory=dict)  # last section / season / team picked, so every page opens on it
    fixtures: list = field(default_factory=list)  # your schedule (the Fixtures page)
    goals: list = field(default_factory=list)  # season goals (the Fixtures page)
    teams_asked: bool = False  # the "which teams do you play as?" question was answered (or turned off)
    forecasts: dict = field(default_factory=dict)  # each series' chances before ball one (Fixtures), kept to check
    inbox: dict = field(default_factory=dict)  # the Inbox: {"read": [message ids], "removed": [message ids]}
    fixture_changes: list = field(default_factory=list)  # Fixtures: the recent changes to the schedule, each undoable
    alerts_seen: dict = field(default_factory=dict)  # the alerts already said (each is said once), and where things stood
    alert_log: list = field(default_factory=list)  # what happened, newest last: for the daily summary
    daily: dict = field(default_factory=dict)  # the daily summary: the day it was last shown
    hosts: dict = field(default_factory=dict)  # tournaments' hosts: {"ODI World Cup|2027": ["South Africa"]} (hosts.py)
    untold: list = field(default_factory=list)  # the matches whose news (records, alerts) is still to be told: their files


def write_atomic(path: Path, data: str | bytes) -> None:
    """Write a whole file so nobody can ever read it half-written: write a temporary
    file next to it, then swap it in (another browser tab, or the folder watcher,
    may read it at any moment)."""
    write_beside(path, data)()


def write_beside(path: Path, data: str | bytes):
    """The first half of `write_atomic`: all of it written beside the file, whole and on the disk. Calling what comes back swaps it in, in a moment."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    try:
        with open(tmp, "wb") as fh:
            fh.write(data.encode("utf-8") if isinstance(data, str) else data)
            KEEP.to_disk(fh)
    except BaseException:
        tmp.unlink(missing_ok=True)  # a full disk or any failure: no half-written temp file left behind
        raise
    return lambda: _swapped_in(tmp, path)


def _swapped_in(tmp: Path, path: Path) -> None:
    try:
        for attempt in range(20):  # Windows refuses the swap while another reader has the file open: try again
            try:
                os.replace(tmp, path)
                _JSON_CACHE.pop(str(path), None)
                return
            except PermissionError:
                if attempt == 19:
                    raise
                time.sleep(0.05)
    finally:
        tmp.unlink(missing_ok=True)


_JSON_CACHE: dict[str, tuple[tuple, object, float]] = {}


def read_json(path: Path, fresh: bool = False, only: str | None = None):
    """A saved JSON file; a read that races a save (on a disk without atomic swaps) is tried again.  Pages read
    the settings many times per click, so a file is only read again once it has changed (its size or time).
    Returns a fresh copy each time: callers may change it. `only`: just this one of its values (a KeyError when it has none), without a copy of all the rest."""
    path = Path(path)
    copied = lambda x: copy.deepcopy(x if only is None else x[only])   # noqa: E731
    for attempt in range(5):
        try:
            st = path.stat()
            sig = (st.st_mtime_ns, st.st_size)
            hit = _JSON_CACHE.get(str(path))
            # a cached copy is trusted for 2 seconds at most (a disk with coarse file times, or another copy of the
            # site, could change the file without its size or time showing it), and never when `fresh` is asked
            if not fresh and hit is not None and hit[0] == sig and time.monotonic() - hit[2] < 2.0:
                return copied(hit[1])
            data = json.loads(path.read_text(encoding="utf-8"))
            if len(_JSON_CACHE) > 200:
                _JSON_CACHE.clear()
            _JSON_CACHE[str(path)] = (sig, data, time.monotonic())
            return copied(data)
        except ValueError:
            if attempt == 4:
                raise
            time.sleep(0.05)


DEVICES = {"CON", "PRN", "AUX", "NUL", *(f"{x}{n}" for x in ("COM", "LPT") for n in range(1, 10))}      # (Windows keeps these for itself: no folder can be called one)
LONG = 80               # letters a career's folder has at most: 300 of them is more than a disk takes, and Windows counts the whole path


def _slug(name: str) -> str:
    """A name as a folder's: letters, figures, spaces, - and _ only."""
    s = re.sub(r"[^\w\- ]+", "_", name).strip() or "career"
    if len(s) > LONG:
        s = f"{s[:LONG - 9].strip()}-{_short(name)}"
    return f"{s}_" if s.upper() in DEVICES else s


def _short(name: str) -> str:
    return hashlib.sha1(name.encode("utf-8", "surrogatepass")).hexdigest()[:8]


def _parts_read_back(data: bytes) -> bool:
    """Every part of a career file opens and reads back undamaged (each part checked against its own checksum)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            return zf.testzip() is None
    except (zipfile.BadZipFile, OSError, ValueError):
        return False


class CareerStore:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else home_dir()
        self.careers_dir = self.root / "careers"
        self.mended: list[str] = []      # what a damaged file was put right with, still to be said (ccstats/mend.py)

    def _dir(self, name: str) -> Path:
        """The career's own folder: its name's, or, where another career's name already makes that one ("My/career" and "My_career"; "ENGLAND" and "England" on
        Windows), one with a few letters more. (25 December: the second was written over the first.)"""
        d = self.careers_dir / _slug(name)
        own = self.careers_dir / f"{d.name}-{_short(name)}"
        if own.is_dir() and self._name_in(own) == name:             # (still its own when the other career is gone)
            return own
        return d if self._name_in(d) in (None, name) else own

    @staticmethod
    def _name_in(d: Path) -> str | None:
        """Whose folder it is (None: nobody's yet)."""
        try:
            return str(read_json(d / "settings.json", only="name"))
        except (OSError, ValueError, KeyError):
            return None

    def names(self) -> list[str]:
        if not self.careers_dir.is_dir():
            return []
        out = []
        for d in sorted(self.careers_dir.iterdir()):
            f = d / "settings.json"
            if f.is_file():
                try:
                    out.append(read_json(f, only="name"))
                except (OSError, ValueError, KeyError):
                    pass
        return out

    # what you set on the pages (saved with save_settings); a career save never takes these from a stale copy
    # (24 December: a tournament's host picked, the schedule's own history and the alerts already said could be lost that way)
    YOURS = ("my_teams", "notes", "remembered", "fixtures", "goals", "teams_asked", "forecasts", "inbox", "fixture_changes", "hosts", "daily", "alerts_seen", "alert_log", "untold")

    def save(self, career: Career, settings: CareerSettings, together=contextlib.nullcontext(), then=None, untold=()) -> None:
        """`untold`: the new matches in it whose news is told later, written down with it (closed in the next moment, they're told when it's opened again). `together` (a lock) is held from the moment the career's file changes until `then()` is done: whoever shows the career open puts the new one in its place
        there, so nobody asking in between finds the file changed and reads all of it again (24 December: a page asked for in that moment did)."""
        d = self._dir(career.name)
        d.mkdir(parents=True, exist_ok=True)
        packed = career.to_pack()
        put_in = write_beside(d / "career.stats-pack.zip", packed)          # (the slow part, before anybody waits)
        with together:
            if (d / "settings.json").is_file():
                # the folder watcher loads the settings, rebuilds the career for a few seconds, then saves: anything you
                # changed meanwhile (a schedule edit, a note) is on disk now, so it's taken from there, never overwritten
                # (read here, right before writing, after the slow part)
                try:
                    _, fresh = self.load_settings(career.name, fresh=True)
                    for k in self.YOURS:
                        setattr(settings, k, getattr(fresh, k))
                except (OSError, ValueError, TypeError):
                    pass
            if untold:
                settings.untold = list(dict.fromkeys([*settings.untold, *untold]))[-5000:]
            settings.updated = time.time()
            # (the settings first: stopped between the two, the news still to be told is written down before its matches are in, and a new career's folder is known)
            self._put_settings(d, settings)
            put_in()
            write_atomic(self.root / "last.json", json.dumps({"career": career.name}))
            if then is not None:
                then()
        _write_ready(d / "career.ready.pickle", _ready_key(packed), career)     # (24 December: the next start, and every helper, read all the cards' rows out of the file again)

    def load_settings(self, name: str, fresh: bool = False) -> tuple[Path, CareerSettings]:
        d = self._dir(name)
        raw = read_json(d / "settings.json", fresh=fresh)
        known = {f.name for f in fields(CareerSettings)}  # a newer or older file's other keys are left out
        settings = CareerSettings(**{k: v for k, v in raw.items() if k in known})
        if settings.fixtures:
            settings.fixtures = FX.sound(settings.fixtures)
        return d, settings

    def _put_settings(self, d: Path, settings: CareerSettings) -> None:
        """The settings saved, and a second copy of them, at most once a minute and each time the site opens (mend.py: a file no disk can read back any more took the career out of the list)."""
        text = json.dumps(asdict(settings), indent=1)
        write_atomic(d / "settings.json", text)
        kept = d / MEND.KEPT
        with contextlib.suppress(OSError):
            if not kept.is_file() or not 0 <= time.time() - kept.stat().st_mtime < 60:
                write_atomic(kept, text)

    def save_settings(self, settings: CareerSettings) -> None:
        """Only the settings (e.g. My team), without rewriting the career file."""
        d = self._dir(settings.name)
        if d.is_dir():
            self._put_settings(d, settings)

    def load(self, name: str) -> tuple[Career, CareerSettings]:
        d, settings = self.load_settings(name)
        use_game_names(settings.folder)  # before the matches are read, so a renamed competition is understood
        try:
            career = _ready_copy(d, (d / "career.stats-pack.zip").read_bytes())
        except (FileNotFoundError, zipfile.BadZipFile, zlib.error, KeyError, ValueError, EOFError) as e:       # (gone, or damaged)
            career = MEND.career_back(self, name, e)
        career.name = name
        return career, settings

    # ------------------------------------------------------------ preferences for every career on this PC
    def preferences(self) -> dict:
        """e.g. {"last_teams": [...]}: the teams you picked last time, offered to a new career."""
        try:
            data = read_json(self.root / "preferences.json")
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def save_preference(self, key: str, value) -> None:
        prefs = self.preferences()
        prefs[key] = value
        self.root.mkdir(parents=True, exist_ok=True)
        write_atomic(self.root / "preferences.json", json.dumps(prefs, indent=1))

    def delete(self, name: str) -> None:
        d = self._dir(name)
        for p in d.glob("*"):
            p.unlink()
        d.rmdir()

    # ------------------------------------------------------------ backups
    # Documents\Cricket Captain Stats Pack\backups\<career>\2026-09-28_141500.stats-pack.zip
    BACKUP_EVERY = 7 * 24 * 3600  # seconds
    BACKUPS_KEPT = 8

    def _backup_dir(self, name: str) -> Path:
        return self.root / "backups" / self._dir(name).name

    def backups(self, name: str) -> list[tuple[Path, float]]:
        """(file, time made) for every backup of a career, newest first."""
        d = self._backup_dir(name)
        out = []
        for p in d.glob("*.stats-pack.zip") if d.is_dir() else []:
            try:
                made = time.mktime(time.strptime(p.name.split(".")[0][:17], "%Y-%m-%d_%H%M%S"))
            except ValueError:
                made = p.stat().st_mtime
            out.append((p, made))
        return sorted(out, key=lambda x: x[1], reverse=True)

    def backup(self, name: str, now: float | None = None, note: str = "") -> Path:
        """Copy a career's saved file into its backups folder and keep only the newest few."""
        now = time.time() if now is None else now
        src = self._dir(name) / "career.stats-pack.zip"
        d = self._backup_dir(name)
        d.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y-%m-%d_%H%M%S", time.localtime(now))
        dest = d / f"{stamp}{'_' + _slug(note) if note else ''}.stats-pack.zip"
        k = 2
        while dest.exists():   # two backups in the same second never share a file (one would replace the other)
            dest = d / f"{stamp}{'_' + _slug(note) if note else ''}-{k}.stats-pack.zip"
            k += 1
        write_atomic(dest, src.read_bytes())
        for old, _ in self.backups(name)[self.BACKUPS_KEPT:]:
            old.unlink()
        return dest

    def backup_due(self, name: str, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        b = self.backups(name)
        return not b or now - b[0][1] >= self.BACKUP_EVERY

    def backup_all_due(self, now: float | None = None) -> list[str]:
        """Back up every career whose last backup is a week old (or that has none)."""
        done = []
        for name in self.names():
            if (self._dir(name) / "career.stats-pack.zip").is_file() and self.backup_due(name, now):
                self.backup(name, now)
                done.append(name)
        return done

    def restore(self, name: str, backup: Path) -> Career:
        """Put a backup back as the career.  The current state is backed up first,
        so a restore can itself be undone."""
        data = Path(backup).read_bytes()  # read first: the backup below may prune the oldest file
        if not Career.is_pack(data):
            raise ValueError(f"{backup} is not a career file")
        self.backup(name, note="before-restore")
        d, settings = self.load_settings(name)
        write_atomic(d / "career.stats-pack.zip", data)
        career, _ = self.load(name)
        self.save(career, settings)
        return career

    # ------------------------------------------------------------ stage 4: rename, remove, reset, safe backups
    def rename(self, old: str, new: str) -> None:
        """Give a career a new name: its saved file, settings and backups move with it, the folder it watches stays
        its own, and it stays the one on screen if it was."""
        new = new.strip()
        if not new:
            raise ValueError("Give the career a name.")
        if new == old:
            return
        if new in self.names():
            raise ValueError("A career with that name already exists. Pick another name.")
        if old not in self.names():
            raise Absent(old)
        steps = dict(old=old, new=new, src=self._dir(old).name, dst=self._dir(new).name)
        with MEND.underway(self, do="rename", **steps):
            self.finish_rename(**steps)

    def finish_rename(self, old: str, new: str, src: str, dst: str) -> None:
        """Every step of a rename (`src`, `dst`: the two folders); begun again after a stop anywhere in it, it's finished."""
        a, b = self.careers_dir / src, self.careers_dir / dst
        MEND.moved(a, b)
        for f in ("settings.json", MEND.KEPT):
            if (raw := MEND._json(b / f)) is not None:
                write_atomic(b / f, json.dumps(dict(raw, name=new), indent=1))
        MEND.moved(self.root / "backups" / src, self.root / "backups" / dst)
        Watcher(self).renamed(old, new)
        if self.last_used() is None or (MEND._json(self.root / "last.json") or {}).get("career") == old:
            write_atomic(self.root / "last.json", json.dumps({"career": new}))

    def remove(self, name: str) -> Path | None:
        """Take a career off this PC, with a backup made first (kept in its backups folder). The game's Scorecards
        folder is never touched. Returns the backup."""
        if name not in self.names():
            raise Absent(name)
        made = None
        if (self._dir(name) / "career.stats-pack.zip").is_file():
            made = self.backup(name, note="before-remove")
        folder = self._dir(name).name
        with MEND.underway(self, do="remove", name=name, folder=folder):
            self.finish_remove(name, folder)
        return made

    def finish_remove(self, name: str, folder: str) -> None:
        Watcher(self).forget_career(name)
        shutil.rmtree(self.careers_dir / folder, ignore_errors=True)

    def reset_all(self) -> dict:
        """Delete every career and every backup on this PC, and the answers kept for them (the full reset you asked
        for, 26 November). The game's Scorecards folders and your preferences (the logos folder) are never touched."""
        n_careers, n_backups = len(self.names()), sum(len(self.backups(n)) for n in self._backup_names())
        with MEND.underway(self, do="reset"):
            self.finish_reset()
        return dict(careers=n_careers, backups=n_backups)

    def finish_reset(self) -> None:
        for d in (self.careers_dir, self.root / "backups", self.root / "kept"):
            shutil.rmtree(d, ignore_errors=True)
        for f in ("folders.json", "last.json"):
            (self.root / f).unlink(missing_ok=True)

    def _backup_names(self) -> list[str]:
        d = self.root / "backups"
        return [p.name for p in d.iterdir() if p.is_dir()] if d.is_dir() else []

    def all_backups(self) -> int:
        d = self.root / "backups"
        return sum(1 for _ in d.glob("*/*.stats-pack.zip")) if d.is_dir() else 0

    def room_for_backup(self, name: str) -> tuple[bool, int, int]:
        """(room enough, bytes free, bytes the backup needs with a safe margin): a backup is only made when the disk
        has three times the career file's size plus 50 MB free, so a full disk never leaves half a backup."""
        src = self._dir(name) / "career.stats-pack.zip"
        need = (src.stat().st_size if src.is_file() else 0) * 3 + 50 * 1024 * 1024
        try:
            free = shutil.disk_usage(self.root if self.root.exists() else self.root.parent).free
        except OSError:
            return True, -1, need
        return free >= need, free, need

    def checked_backup(self, name: str, note: str = "", now: float | None = None) -> tuple[Path | None, str]:
        """A backup that tests itself (your pick, 26 November): made only with room on the disk, then opened and
        read back; one that doesn't read back as the same career is made again, once. Returns (the backup, "") or
        (None or the backup, what went wrong in plain words)."""
        ok, free, need = self.room_for_backup(name)
        if not ok:
            return None, (f"Not enough room on the disk for a backup of {name}: {free / 1e6:,.0f} MB free, "
                          f"{need / 1e6:,.0f} MB needed. Free some space and it's made at the next check.")
        src = self._dir(name) / "career.stats-pack.zip"
        if not src.is_file():
            return None, ""
        want = src.read_bytes()
        for attempt in range(2):
            made = self.backup(name, now, note)
            try:
                got = made.read_bytes()
                # read back as the same career: the very bytes of the career's own file, a career file, and every
                # part of it opening with nothing damaged (each part's own check). Rebuilding the whole career from it
                # as well took 9 seconds on a big career for nothing more (12 December): its bytes are the career's.
                if got == want and Career.is_pack(got) and _parts_read_back(got):
                    return made, ""
            except Exception:  # noqa: BLE001 - a backup that can't be read back: made again
                pass
            made.unlink(missing_ok=True)
        return None, f"A backup of {name} didn't read back correctly twice; your career itself is fine. It's tried again at the next check."

    def checked_backup_all_due(self, now: float | None = None) -> tuple[list[str], list[str]]:
        """The weekly backup of every career on this PC, each one checked: (careers backed up, problems)."""
        done, problems = [], []
        for name in self.names():
            if (self._dir(name) / "career.stats-pack.zip").is_file() and self.backup_due(name, now):
                made, why = self.checked_backup(name, now=now)
                if made:
                    done.append(name)
                if why:
                    problems.append(why)
        return done, problems

    def last_used(self) -> str | None:
        f, there = self.root / "last.json", self.names()
        try:
            name = read_json(f, only="career")
        except (OSError, ValueError, KeyError, TypeError):          # (not there, or not to be read: the one with the newest matches, never "no career yet" beside careers)
            when = {n: read_json(self._dir(n) / "settings.json").get("updated") or 0 for n in there}
            return max(there, key=when.__getitem__, default=None)
        return name if name in there else None


# --------------------------------------------------------------------------- #
# The game's name files (a competition or team you renamed in the game)
# --------------------------------------------------------------------------- #

def game_install_folders() -> list[Path]:
    """Where Steam installs Cricket Captain 2026 on Windows (the name files may be kept there)."""
    out = []
    for env, default in (("ProgramFiles(x86)", r"C:\Program Files (x86)"), ("ProgramFiles", r"C:\Program Files")):
        out.append(Path(os.environ.get(env) or default) / "Steam" / "steamapps" / "common" / "Cricket Captain 2026")
    return out


_names_read: dict[str, int] = {}  # name file -> its modified time when it was read


def _ready_copy(d: Path, raw: bytes) -> Career:
    """The career read from its file, or (a near-instant start, your pick of 14 November) from the ready-to-read copy
    kept beside it: Python's own copy of the career as last read, used only when it was made from exactly this career
    file, the same game name files and the site's own version; otherwise the career is read afresh and the copy
    remade. Nothing new to install."""
    import pickle
    key = _ready_key(raw)
    f = d / "career.ready.pickle"
    try:
        with open(f, "rb") as fh:
            got = pickle.load(fh)
        if got.get("key") == key:
            return got["career"]
    except Exception:   # noqa: BLE001 - no copy yet, or one that can't be read: the career is read afresh
        pass
    career = Career.from_pack(raw)
    _write_ready(f, key, career)
    return career


def _ready_key(raw: bytes) -> str:
    """What a ready-to-read copy is stamped with: the code that reads a career (the loader and everything it uses), not the whole site (an update
    that doesn't change how scorecards are read keeps the ready copy: stage 6), the career file itself and the game's name files read."""
    import hashlib
    from . import keep as KEEP
    return hashlib.sha1(KEEP.version_of("ccstats.loader").encode() + raw + repr(sorted(_names_read.items())).encode()).hexdigest()


def _write_ready(f: Path, key: str, career: Career) -> None:
    """The career as it is, for the next start and the helpers on the other cores to read in a moment. (Nothing a page keeps with it goes along.)"""
    import pickle
    from . import keep as KEEP
    try:
        tmp = f.with_name(f.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
        with open(tmp, "wb") as fh:
            pickle.dump({"key": key, "career": KEEP.copy_with(career, report=career.report_as_read())}, fh, protocol=pickle.HIGHEST_PROTOCOL)
            KEEP.to_disk(fh)          # (a copy with a hole in it would be read as if it were whole: every number of it wrong)
        os.replace(tmp, f)
    except Exception:   # noqa: BLE001 - a full disk or a read-only folder: next start reads it afresh
        with contextlib.suppress(OSError):
            tmp.unlink()


def use_game_names(scorecards: str | Path | None) -> bool:
    """Learn the names in the game's own name files (editcompnames.txt and editteamnames.txt) beside the
    Scorecards folder, so a competition or team renamed in the game is understood.  The names the game ships
    with, and the real names, are known already; each file is read again only when it changes.  True when
    something new was read."""
    comps: list[tuple[str, str, str]] = []
    teams: list[tuple[str, str, str]] = []
    for key, path in NM.find_edit_files(scorecards, also=tuple(game_install_folders())).items():
        try:
            stamp = path.stat().st_mtime_ns
            if _names_read.get(str(path)) == stamp:
                continue
            text = decode(path.read_bytes())
            read = NM.parse_comp_file(text) if key == "comp" else NM.parse_team_file(text)
        except (OSError, ValueError):  # a file that can't be read is left out; the names already known stay
            continue
        _names_read[str(path)] = stamp
        (comps if key == "comp" else teams).extend(read)
    if not (comps or teams):
        return False
    C.learn_names(comps, teams)
    CAT.learn(teams)
    FX.NATIONS.update(real for country, shipped, real in teams if country == "International"
                      and not (shipped.startswith("World XI") or real.startswith("World XI")))
    return True


# --------------------------------------------------------------------------- #
# Watching (one record per folder, shared by every career that uses it)
# --------------------------------------------------------------------------- #


@dataclass
class SyncResult:
    career: Career
    settings: CareerSettings
    added: list[str]  # sources of newly loaded matches
    failed: list[tuple[str, str]]  # (source, reason)
    refreshed: bool = False  # the career was rebuilt without new matches (e.g. file times attached)


def _result(career: Career, settings: CareerSettings) -> SyncResult:
    return SyncResult(career, settings, [r.source for r in career.report if r.status == "loaded"],
                      [(r.source, r.message) for r in career.report if r.status == "failed"])


def _times(snap: dict[str, list]) -> dict[str, float]:
    return {n: sig[0] for n, sig in snap.items()}


class Watcher:
    """Knows, for each watched folder, which files it has already seen and
    which career it belongs to.  One folder = one career: if several saves
    write into the same folder, their matches go into that one career."""

    def __init__(self, store: CareerStore):
        self.store = store
        self.path = store.root / "folders.json"
        self._seen: dict = {}      # {folder: (its own date, when) as every file in it was last looked at}

    def _all(self) -> dict:
        try:
            got = read_json(self.path)
        except (OSError, ValueError):
            got = None
        return got if isinstance(got, dict) else {}

    def _whose(self, folder: str, entry: dict) -> str | None:
        """The career that watches this folder: as written down here, or (this list couldn't be read, or the program was stopped before it was written) the one whose own settings
        say so. Its new matches never came in otherwise."""
        names = self.store.names()
        if entry.get("career") in names:
            return entry["career"]
        for n in names:
            with contextlib.suppress(OSError, ValueError, TypeError):
                if self.store.load_settings(n)[1].folder == folder:
                    return n
        return None

    def _write(self, data: dict) -> None:
        self.store.root.mkdir(parents=True, exist_ok=True)
        write_atomic(self.path, json.dumps(data, indent=1))

    def owner(self, folder: str) -> str | None:
        """The career that watches this folder, if any."""
        return self._whose(folder, self._all().get(folder, {}))

    def renamed(self, old: str, new: str) -> None:
        """A career was renamed: the folders it watches stay its own."""
        data = self._all()
        hit = False
        for v in data.values():
            if v.get("career") == old:
                v["career"], hit = new, True
        if hit:
            self._write(data)

    def forget_career(self, name: str) -> None:
        """A career was removed: its folders are no longer watched (a new career can take them)."""
        data = self._all()
        keep = {k: v for k, v in data.items() if v.get("career") != name}
        if keep != data:
            self._write(keep)

    def rescan(self, folder: str) -> None:
        """Forget which files in a folder were already read, so the next sync
        reads them all again (used after restoring a backup: matches still in
        the folder come back, and ones already in the career are skipped)."""
        data = self._all()
        if folder in data:
            data[folder]["snapshot"] = {}
            self._write(data)

    def create(self, name: str, folder: Path, together=contextlib.nullcontext()) -> SyncResult:
        """Start a career on a folder, taking everything already in it. (`together`: as for CareerStore.save, so nobody finds its settings there and its matches not.)"""
        folder_key = str(folder)
        if self.owner(folder_key):
            raise ValueError(f"{folder} is already watched by {self.owner(folder_key)}")
        data = self._all()
        snap = snapshot(folder)
        use_game_names(folder)
        career = Career.build(name, read_files(folder, _in_order(snap)), times=_times(snap))
        settings = CareerSettings(name=name, folder=folder_key)
        self.store.save(career, settings, together)
        data[folder_key] = {"snapshot": snap, "career": name, "times": True}
        self._write(data)
        return _result(career, settings)

    SETTLED = 3.0       # seconds after the last change to a folder in which another could still have the same date

    def _untouched(self, folder: str, every: float) -> bool:
        """Whether nothing can have come to this folder since every file in it was last looked at, less than `every` seconds ago: a new file changes the folder's own date (one
        written over doesn't, so they're all looked at every so often too). Found on 24 December: beside a page being worked out, looking at five thousand files took twenty-five
        seconds, not a fiftieth of one (each file waits its turn), and a new match was that late."""
        was = self._seen.get(folder)
        try:
            return was is not None and was[0] == os.stat(folder).st_mtime_ns and 0 <= time.time() - was[1] < every
        except OSError:
            return False

    def sync(self, folder: str, together=contextlib.nullcontext(), then=None, begun=None, held=None, every: float = 0, later=None) -> SyncResult | None:
        """Add new or changed scorecards to the folder's career.
        Returns None when nothing changed. `then(name, career)`: handed the career the moment its file changes, under the lock `together`
        (CareerStore.save), so the site shows it as it is and never reads it from its file again. `begun()`: called before the files are looked at (whatever else
        is going on can wait a moment, so that takes a fiftieth of a second). `held(name)`: the career as it is, when it's open already (it isn't read from its file a
        second time then). `every`: a folder nothing has come to is looked through again only after this many seconds (0: always). `later(name)`: whether the news of
        this career's new matches is told later (CareerSettings.untold)."""
        path = Path(folder)
        if not path.is_dir() or every and self._untouched(folder, every):
            return None
        data = self._all()
        entry = data.setdefault(folder, {"snapshot": {}})
        name = self._whose(folder, entry)
        if name is None:
            return None
        entry["career"] = name
        if begun is not None:
            begun()
        now, dated = time.time(), path.stat().st_mtime_ns         # (taken before the files are looked at)
        snap = snapshot(path)
        self._seen[folder] = (dated if now - dated / 1e9 > self.SETTLED else None, now)
        changed = _in_order(n for n, sig in snap.items() if entry["snapshot"].get(n) != sig)
        if not changed and not entry.get("times"):
            # a career made before file times were kept: attach them once, so games left
            # over from an earlier playthrough of a season can be told apart
            career, settings = self.store.load(name)
            career = career.add_files([], times=_times(snap))
            self.store.save(career, settings, together, then and (lambda: then(name, career)))
            entry["snapshot"], entry["times"] = snap, True
            self._write(data)
            return SyncResult(career, settings, [], [], refreshed=True)
        if not changed:
            if snap != entry["snapshot"]:  # only deletions: remember them, nothing to load
                entry["snapshot"] = snap
                self._write(data)
            return None
        settings = self.store.load_settings(name)[1]
        # (the game's name files first, as for one read from its file: when something new is in them, every card is read again with it)
        career = held(name) if held is not None and not use_game_names(settings.folder) else None
        if career is None:
            career, settings = self.store.load(name)
        career = career.add_files(read_files(path, changed), times=_times(snap))
        res = _result(career, settings)
        self.store.save(career, settings, together, then and (lambda: then(name, career)), res.added if later is not None and later(name) else ())
        entry["snapshot"], entry["times"] = snap, True
        self._write(data)
        if res.failed:
            self._seen.pop(folder, None)        # (one that's still being saved: looked at again at the next check)
        return res
