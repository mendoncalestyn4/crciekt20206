"""Pulling the plug (deep check 29): the program stopped at every single step of every kind of saving there is, then opened again.

    python tools/deepcheck/plug.py OUT [--part=1/4] [--only=rename,backup] [--power] [--cards=9] [--at=K] [--every=N]

Each change (a career added, matches coming in, a note, a schedule, two names joined, a backup, one put back, a career renamed, removed, everything deleted, the answers kept) is done over
and over from the same start, and stopped at its 1st step on the disk, then its 2nd, and so on to its last: before the step, or in the middle of writing. Then the site is opened again as
it would be, and what it shows has to be the career exactly as it was before the change or exactly as it is after it: never anything between, no match lost, every backup whole, nothing
left lying about (what the answers kept leave is thrown away by their own tidying up, ccstats/keep.py). `--power`: the computer itself goes off: whatever was written and not yet asked onto the disk (os.fsync) comes back as zeros, as Windows does.

`--trouble=full` (deep check 30): not stopped, but from that step on nothing more can be written; `--trouble=busy`: that one step is refused, once (a virus scanner holding the file).
The change is made or it isn't, never half; and tried again once the disk is well, it's made.

OUT/plug.jsonl: a line for each thing found."""

from __future__ import annotations

import builtins
import contextlib
import errno
import hashlib
import io
import json
import os
import random
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from ccstats import datacheck as DC  # noqa: E402
from ccstats import fixtures as FX  # noqa: E402
from ccstats import keep as KEEP  # noqa: E402
from ccstats import local as L  # noqa: E402
from server import cache, settingspage  # noqa: E402
from server.app import create_app  # noqa: E402

NAME = "My career"
FORK = hasattr(os, "fork") and "--inside" not in sys.argv       # (`--inside`: as on Windows, where a program can't be copied)


# --------------------------------------------------------------------------- the plug
class Off(BaseException):
    """The plug is out."""


class Plug:
    """Counts every step on the disk under `root`, and stops this process at the `at`-th: before it, or, when it's a file being written, after half of it. `inside`: the process goes on
    (Windows can't copy one), but nothing on the disk changes any more, whatever is tried."""
    last: Plug | None = None

    def __init__(self, root: Path, at: int, half: bool, power: bool, inside: bool = False, trouble: str = ""):
        self.inside, self.dead, self.trouble = inside, False, trouble
        Plug.last = self
        self.root, self.at, self.half, self.power, self.n, self.safe, self.unsafe = str(root), at, half, power, 0, set(), {}
        self.real = dict(replace=os.replace, rename=os.rename, unlink=os.unlink, rmdir=os.rmdir, mkdir=os.mkdir, fsync=os.fsync, open=builtins.open, ioopen=io.open)

    def off(self) -> None:
        if self.trouble == "busy":
            raise PermissionError(errno.EACCES, "the file is in use")
        if self.trouble == "full":
            self.dead = True
            raise OSError(errno.ENOSPC, "No space left on device")
        if self.power:
            for path, ino in self.unsafe.items():        # (whatever wasn't asked onto the disk: a file of the right length, zeros from some point on: from the first letter, or further in)
                with contextlib.suppress(OSError):
                    st = os.stat(path)
                    if st.st_ino == ino and ino not in self.safe:
                        with self.real["open"](path, "r+b") as fh:
                            good = 0 if self.half else st.st_size // 2
                            fh.seek(good)
                            fh.write(b"\0" * (st.st_size - good))
        if self.inside:
            self.dead = True
            raise Off
        os._exit(9)

    def step(self, path) -> bool:
        """Whether this step is the one (a file being written: `half` of it is)."""
        if not str(path).startswith(self.root):
            return False
        if self.dead and not self.trouble:
            raise Off
        self.n += 1
        return self.n == self.at

    def on(self) -> None:
        def one(name, which=0):
            real = self.real[name]

            def f(*a, **k):
                if self.step(a[-1] if name in ("replace", "rename") else a[0]):
                    self.off()
                out = real(*a, **k)
                if name in ("replace", "rename") and str(a[0]) in self.unsafe:
                    self.unsafe[str(a[1])] = self.unsafe.pop(str(a[0]))
                return out
            return f
        for name in ("replace", "rename", "unlink", "rmdir", "mkdir"):
            setattr(os, name, one(name))

        def fsync(fd):
            self.safe.add(os.fstat(fd).st_ino)
            return self.real["fsync"](fd)
        os.fsync = fsync

        def opened(file, mode="r", *a, **k):
            if not any(x in mode for x in "wax+") or not str(file).startswith(self.root):
                return self.real["open"](file, mode, *a, **k)
            hit = self.step(file)
            if self.dead and self.trouble == "full" or hit and not self.half:
                self.off()
            fh = self.real["open"](file, mode, *a, **k)
            self.unsafe[str(file)] = os.fstat(fh.fileno()).st_ino
            if hit:
                real = fh.write

                def write(data):
                    if self.trouble == "busy":
                        return real(data)
                    real(data[: len(data) // 2])
                    fh.flush()
                    self.off()
                return Half(fh, write)
            return fh
        builtins.open = io.open = opened

    def back(self) -> None:
        for name in ("replace", "rename", "unlink", "rmdir", "mkdir", "fsync"):
            setattr(os, name, self.real[name])
        builtins.open, io.open = self.real["open"], self.real["ioopen"]


class Half:
    """A file in which the first thing written is cut in two."""

    def __init__(self, fh, write):
        self._fh, self.write = fh, write

    def __getattr__(self, k):
        return getattr(self._fh, k)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self._fh.close()


# --------------------------------------------------------------------------- what is changed
def site_of(home: Path):
    return create_app(L.CareerStore(home), web=home / "nothing", watch_every=0).state.site


def _joined(site):
    c = site.career()
    ps = DC.players(c)
    for a in ps:
        for b in ps:
            if a < b:
                with contextlib.suppress(DC.Refused):
                    return DC.change(c, "join", dict(name=a, keep=b))[0]
    raise SystemExit("no two names to join")


def _join(site):
    fixes = _joined(site)
    site.store.checked_backup(NAME, note="before-data-check")
    career, settings = site.raw(NAME), site.settings(NAME)
    new = career.with_fixes(fixes)
    site.store.save(new, settings, together=site.lock, then=lambda: site.keep(NAME, new))


def _restore(site):
    """As Settings → Backups does it."""
    put = getattr(settingspage, "put_back", None)
    file = site.store.backups(NAME)[-1][0]
    if put is not None:
        put(site, NAME, file)
        return
    site.store.restore(NAME, file)
    s = site.settings(NAME)
    if s and s.folder:
        site.watcher.rescan(s.folder)
    site.forget(NAME)


def _answers(site):
    from server.app import create_app as again
    app = again(site.store, web=site.store.root / "nothing", watch_every=0)
    from serverkit import Live
    s = Live(app)
    for u in ("/api/career", "/api/fixtures?tab=Goals", "/api/leaders"):
        s.get(u)
    c = app.state.site.career()
    cache.save(c)
    KEEP.save()


def _new_cards(site, more: Path):
    for f in sorted(more.iterdir()):
        shutil.copy2(f, Path(site.settings(NAME).folder) / f.name)
    site.sync(later=True)


CHANGES = {
    "arrive": _new_cards,
    "note": lambda s, m: s.set_note(s.career().matches.source.iloc[0], "Well played"),
    "schedule": lambda s, m: s.update_settings(lambda st: (st.fixtures.extend(FX.make_series("England", "India", "ODI", 3, "home", "2030-01")), st.goals.append(dict(id="g", kind="no1", team="England", section="ODIs")))),
    "teams": lambda s, m: (s.update_settings(lambda x: setattr(x, "my_teams", ["Australia"])), s.store.save_preference("last_teams", ["Australia"])),
    "backup": lambda s, m: s.store.checked_backup(NAME),
    "join": lambda s, m: _join(s),
    "restore": lambda s, m: _restore(s),
    "rename": lambda s, m: s.store.rename(NAME, "A new name"),
    "remove": lambda s, m: s.store.remove(NAME),
    "reset": lambda s, m: s.store.reset_all(),
    "add": lambda s, m: settingspage.add_folder(s, "Another", str(m)),
    "answers": lambda s, m: _answers(s),
}
ALWAYS_WHOLE = ("arrive", "add")


# --------------------------------------------------------------------------- what is there afterwards
def seen(home: Path, sync: bool = True) -> dict:
    """The site opened again: every career with its matches, figures, notes, schedule and backups, and anything that shouldn't be there."""
    L._JSON_CACHE.clear()
    KEEP.forget() if hasattr(KEEP, "forget") else None
    site = site_of(home)
    start = getattr(site, "opened_again", None)
    if start is not None:
        start()
    if sync:
        site.sync()
        site.sync()
    out: dict = dict(current=site.current(), careers={})
    for n in site.names():
        s = site.settings(n)
        c = site.raw(n)
        text = "\n".join(sorted(c.batting.astype(str).agg("|".join, axis=1))) if c is not None else ""
        out["careers"][n] = dict(matches=len(c.matches), cards=sorted(c.texts), numbers=hashlib.sha1(text.encode()).hexdigest()[:10], runs=int(c.batting.runs.sum()), merges=dict(c.fixes.merges),
                                 notes=dict(s.notes), fixtures=[(r["series"], r["no"]) for r in s.fixtures], goals=[g["kind"] for g in s.goals], teams=list(s.my_teams), folder=s.folder,
                                 owner=site.watcher.owner(s.folder) if s.folder else None)
    out["backups"] = {d.name: [L._parts_read_back(p.read_bytes()) for p in sorted(d.glob("*.zip"))] for d in sorted((home / "backups").iterdir())} if (home / "backups").is_dir() else {}
    out["stray"] = sorted(str(p.relative_to(home)) for p in home.rglob("*") if p.is_file() and ".tmp" in p.name and p.relative_to(home).parts[0] != "kept")
    out["extra"] = sorted(p.name for p in (home / "careers").iterdir() if p.is_dir()) if (home / "careers").is_dir() else []
    return out


def inside(fn) -> tuple[int, str]:
    """`fn` in this very process (Windows)."""
    Plug.last = None
    try:
        return 0, json.dumps(fn(), default=str)
    except Off:
        return 9, ""
    except SystemExit:
        return 3, ""
    except Exception:  # noqa: BLE001
        if Plug.last is not None and Plug.last.dead and not Plug.last.trouble:       # (the plug came out in another thread, the site's own server as it started: found on Windows)
            return 9, ""
        return 1, traceback.format_exc()


def child(fn) -> tuple[int, str]:
    """`fn` in a process of its own (a copy of this one): how it ended, and what it said."""
    if not FORK:
        return inside(fn)
    fd, path = tempfile.mkstemp()
    os.close(fd)
    pid = os.fork()
    if not pid:
        code = 0
        try:
            out = fn()
            Path(path).write_text(json.dumps(out, default=str), encoding="utf-8")
        except SystemExit:
            code = 3
        except BaseException:  # noqa: BLE001
            Path(path).write_text(traceback.format_exc(), encoding="utf-8")
            code = 1
        os._exit(code)
    _, st = os.waitpid(pid, 0)
    said = Path(path).read_text(encoding="utf-8")
    os.unlink(path)
    return os.waitstatus_to_exitcode(st), said


def start(home: Path, folder: Path, cards: list[Path]) -> None:
    """A career on this PC as it might be: a watched folder, your team, a note, a schedule, a goal, two backups (the older with fewer matches)."""
    folder.mkdir(parents=True)
    for f in cards[:-2]:
        shutil.copy2(f, folder / f.name)
    site = site_of(home)
    settingspage.add_folder(site, NAME, str(folder))
    site.store.checked_backup(NAME, now=time.time() - 3 * 86400)
    for f in cards[-2:]:
        shutil.copy2(f, folder / f.name)
    site.sync()
    site.store.checked_backup(NAME, now=time.time() - 86400)
    site.update_settings(lambda x: (setattr(x, "my_teams", ["England"]), x.notes.update({"a": "an old note"}), x.fixtures.extend(FX.make_series("England", "Australia", "Test", 2, "home", "2029-05"))))
    site.sync()


def main() -> None:
    args = dict(a[2:].split("=", 1) if "=" in a else (a[2:], "1") for a in sys.argv[1:] if a.startswith("--"))
    out = Path([a for a in sys.argv[1:] if not a.startswith("--")][0])
    out.mkdir(parents=True, exist_ok=True)
    part, parts = (int(x) for x in args.get("part", "1/1").split("/"))
    from serverkit import FIXTURES
    cards = [Path(f) for f in FIXTURES]
    rnd = random.Random(7)
    more = rnd.sample(cards, 2)
    cards = [f for f in cards if f not in more][: int(args.get("cards", 9))]
    base = Path(tempfile.mkdtemp(prefix="plug-"))
    (base / "more").mkdir()
    for f in more:
        shutil.copy2(f, base / "more" / f.name)
    code, said = child(lambda: start(base / "home0", base / "folder0", cards))
    assert code == 0, said
    log = open(out / f"plug-{part}{'p' if 'power' in args else ''}.jsonl", "w", encoding="utf-8")
    tried, bad, every = 0, 0, int(args.get("every", 1))

    def fresh() -> tuple[Path, Path]:
        """The same start again (at the same place: the career remembers where its folder is)."""
        for d in ("home", "folder"):
            shutil.rmtree(base / d, ignore_errors=True)
            shutil.copytree(base / f"{d}0", base / d)
        f = base / "home" / "folders.json"
        f.write_text(f.read_text(encoding="utf-8").replace("folder0", "folder"), encoding="utf-8")
        for f in (base / "home" / "careers").glob("*/settings.json"):
            f.write_text(f.read_text(encoding="utf-8").replace("folder0", "folder"), encoding="utf-8")
        return base / "home", base / "folder"
    trouble = args.get("trouble", "")
    names = [n for n in (args["only"].split(",") if "only" in args else CHANGES)]
    for name in names:
        home, _ = fresh()
        code, said = child(lambda: seen(home))
        assert code == 0, (name, said)
        before = json.loads(said)

        def whole(at=0, half=False, home=home):
            L._JSON_CACHE.clear()
            plug = Plug(home, at, half, "power" in args, not FORK, trouble)
            site = site_of(home)
            plug.on()
            try:
                CHANGES[name](site, base / "more")
            except OSError as e:
                if not trouble:
                    raise
                plug.back()
                if name == "arrive" and at:                    # (the folder is looked at every two seconds: the next look takes them in)
                    site.sync()
                return f"refused: {type(e).__name__}"
            finally:
                plug.back()
            return plug.n
        fresh()
        code, said = child(whole)
        assert code == 0, (name, said)
        steps = int(said)
        code, said = child(lambda: seen(home))
        assert code == 0, (name, said)
        after = json.loads(said)
        print(name, steps, "steps", flush=True)
        for at in range(1 + len(name) % every, steps + 1, every):
            if (at % parts) != part - 1 or ("at" in args and at != int(args["at"])):
                continue
            for half in (False, True):
                fresh()
                code, said = child(lambda: whole(at, half))
                if trouble and code == 0:
                    tried += 1
                    code, said = child(lambda: seen(home))
                    found = compare(name, before, after, json.loads(said)) if code == 0 else [f"it doesn't open: {said[-900:]}"]
                    for f in found:
                        bad += 1
                        log.write(json.dumps(dict(change=name, step=at, of=steps, half=half, trouble=trouble, what=f)) + "\n")
                        log.flush()
                    continue
                if code == 0:
                    continue            # (it took another way through this time, or there was nothing to cut in half)
                tried += 1
                if code != 9:
                    found = [f"it didn't stop as it should: {code} {said[-600:]}"]
                else:
                    code, said = child(lambda: seen(home))
                    if code:
                        found = [f"it doesn't open again: {said[-900:]}"]
                    else:
                        found = compare(name, before, after, json.loads(said))
                for f in found:
                    bad += 1
                    log.write(json.dumps(dict(change=name, step=at, of=steps, half=half, power="power" in args, what=f)) + "\n")
                    log.flush()
    print("in all", tried, "times stopped,", bad, "things found", flush=True)
    shutil.rmtree(base, ignore_errors=True)
    if bad:
        raise SystemExit(1)


def compare(name: str, before: dict, after: dict, now: dict) -> list[str]:
    out = []
    if now["stray"]:
        out.append(f"left lying about: {now['stray'][:4]}")
    if any(not all(v) for v in now["backups"].values()):
        out.append(f"a backup that isn't whole: {now['backups']}")
    if sum(map(len, now["backups"].values())) < min(sum(map(len, x["backups"].values())) for x in (before, after)):
        out.append(f"fewer backups than before or after: {now['backups']}")
    if now["extra"] not in (before["extra"], after["extra"]):
        out.append(f"folders of careers: {now['extra']}")
    if name in ALWAYS_WHOLE and name == "arrive" and now["careers"] != after["careers"]:
        out.append("the matches in the folder aren't all in: " + differs(after["careers"], now["careers"]))
    elif now["careers"] not in (before["careers"], after["careers"]):
        out.append("neither as before nor as after: " + differs(before["careers"], now["careers"]) + " | " + differs(after["careers"], now["careers"]))
    if now["current"] not in (before["current"], after["current"]):
        out.append(f"on screen: {now['current']!r}, not {before['current']!r} or {after['current']!r}")
    return out


def differs(a: dict, b: dict) -> str:
    if sorted(a) != sorted(b):
        return f"careers {sorted(b)}, not {sorted(a)}"
    return "; ".join(f"{n}: {k} {str(b[n][k])[:120]}, not {str(a[n][k])[:120]}" for n in a for k in a[n] if a[n][k] != b[n][k] and k != "cards")[:700] or "the same"


if __name__ == "__main__":
    main()
