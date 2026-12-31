"""What a computer switched off in the middle leaves half done, put right when the site is opened again (25 December, deep check 29: the program was stopped at every single step of every
change it can make. Closed while a career was being renamed, its files were in two folders and the site didn't open any more).

A change of more than one step (a career renamed, removed, everything deleted) is written down first, in underway.json, and crossed out when it's done: found still there, it's finished.
A file that can't be read (a disk's own fault, or a power cut on a computer whose site is older than this) comes from the copy kept beside it, the newest whole backup and the
Scorecards folder, and it's said in Settings → Problems."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
from pathlib import Path

from .absent import Absent
from .loader import Career

UNDERWAY = "underway.json"
PACK, SETTINGS, KEPT = "career.stats-pack.zip", "settings.json", "settings.kept.json"


def _json(path: Path) -> dict | None:
    try:
        got = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) else None


@contextlib.contextmanager
def underway(store, **what):
    """A change of several steps, written down until it's done."""
    from .local import write_atomic
    f = store.root / UNDERWAY
    write_atomic(f, json.dumps(what))
    yield
    with contextlib.suppress(OSError):
        f.unlink()


def moved(src: Path, dst: Path) -> None:
    """Everything in one folder put in another, and the first one gone; begun again, it goes on where it was."""
    if src == dst or not src.is_dir():
        return
    dst.mkdir(parents=True, exist_ok=True)
    for f in list(src.iterdir()):
        if f.is_file():
            os.replace(f, dst / f.name)
    shutil.rmtree(src, ignore_errors=True)


def opened(store) -> list[str]:
    """Called once, when the site opens and nobody has asked for anything yet: what was put right, in plain words."""
    said: list[str] = []
    what = _json(store.root / UNDERWAY)
    if what is not None:
        with contextlib.suppress(OSError, ValueError, KeyError, Absent):
            if what["do"] == "rename":
                store.finish_rename(**{k: v for k, v in what.items() if k != "do"})
            elif what["do"] == "remove":
                store.finish_remove(what["name"], what["folder"])
            elif what["do"] == "reset":
                store.finish_reset()
    with contextlib.suppress(OSError):
        (store.root / UNDERWAY).unlink(missing_ok=True)
    if store.careers_dir.is_dir():
        for d in sorted(p for p in store.careers_dir.iterdir() if p.is_dir()):
            with contextlib.suppress(OSError):
                said += settings_back(store, d)
    sweep(store.root)
    return said


def sweep(root: Path) -> None:
    """The half-written files of a program that was stopped (each is written beside the real one first, and never read): a career's is megabytes, and they stayed for ever."""
    for at in (root, *sorted((root / "careers").glob("*")), *sorted((root / "backups").glob("*"))):
        for f in at.glob("*.tmp") if at.is_dir() else []:
            with contextlib.suppress(OSError):
                f.unlink()
        for f in at.glob(".*.tmp") if at.is_dir() else []:
            with contextlib.suppress(OSError):
                f.unlink()


def settings_back(store, d: Path) -> list[str]:
    """A career's folder whose settings can't be read (the career wasn't in the list any more, as if it had never been): the copy kept beside them, or its name and its folder alone."""
    from .local import write_atomic
    has = (d / PACK).is_file()
    got = _json(d / SETTINGS)
    if got is not None and got.get("name"):
        if has or got.get("folder") or any((store.root / "backups" / d.name).glob("*.zip")):
            good = (d / SETTINGS).read_bytes()
            if not (d / KEPT).is_file() or (d / KEPT).read_bytes() != good:
                write_atomic(d / KEPT, good)
            return []
        shutil.rmtree(d, ignore_errors=True)            # (a career from uploaded files, stopped before its matches were saved: it never was one)
        return []
    kept = _json(d / KEPT)
    if kept is None or not kept.get("name"):
        if not has:
            if not any(d.iterdir()):
                shutil.rmtree(d, ignore_errors=True)
            return []
        name = d.name
        with contextlib.suppress(Exception):
            name = Career.name_in(((d / PACK).read_bytes()))
        folder = next((k for k, v in (_json(store.root / "folders.json") or {}).items() if isinstance(v, dict) and v.get("career") == name), "")
        kept = dict(name=name, folder=folder)
    write_atomic(d / SETTINGS, json.dumps(kept, indent=1))
    return [f"The settings of {kept['name']} (your teams, notes, schedule and goals) couldn't be read, so "
            + ("the copy kept from earlier was put in their place." if len(kept) > 2 else "they start again; the matches are all there.")]


def career_back(store, name: str, why: Exception) -> Career:
    """The career's file can't be read: its newest whole backup in its place, and every scorecard in its folder read again (nothing is lost but Data check choices made since). The file as it
    was is kept beside it."""
    from .local import Watcher, _in_order, _parts_read_back, read_files, snapshot, write_atomic
    f = store._dir(name) / PACK
    if f.is_file() and Career.is_pack(data := f.read_bytes()) and _parts_read_back(data):
        raise why               # (the file is whole: whatever is wrong is the site's own, and no backup is better)
    folder = store.load_settings(name)[1].folder
    with contextlib.suppress(OSError):
        os.replace(f, f.with_name("career.damaged.zip"))
    for b, _ in store.backups(name):
        data = b.read_bytes()
        if Career.is_pack(data) and _parts_read_back(data):
            write_atomic(f, data)
            if folder:
                Watcher(store).rescan(folder)
            gone = "was gone" if isinstance(why, FileNotFoundError) else f"couldn't be read ({type(why).__name__})"
            store.mended.append(f"The file of {name} {gone}, so its newest backup is in its place"
                                + (", and the matches since come back from your Scorecards folder." if folder else "."))
            return Career.from_pack(data)
    if folder and Path(folder).is_dir():
        snap = snapshot(Path(folder))
        career = Career.build(name, read_files(Path(folder), _in_order(snap)), times={n: sig[0] for n, sig in snap.items()})
        write_atomic(f, career.to_pack())
        if not isinstance(why, FileNotFoundError):          # (else the program was stopped while the career was being added: that's all this is)
            store.mended.append(f"The file of {name} couldn't be read ({type(why).__name__}) and there was no backup, so every match was read again from your Scorecards folder.")
        return career
    raise why
