"""25 December (deep checks 29 and 30): the program stopped in the middle, the computer switched off, a file no disk can read back. The site opens again with everything as it was before the
change or as it is after it, says what it had to put right, and no match is lost. (Before: closed while a career was being renamed, the site didn't open any more; a career whose settings
couldn't be read was gone from the list; with the list of folders damaged, no new match ever came in.)"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ccstats import keep as KEEP
from ccstats import local as L
from ccstats import mend as MEND
from server.app import create_app
from serverkit import FIXTURES, Live, make_pc

ROOT = Path(__file__).resolve().parents[1]
NAME = "My career"


@pytest.mark.parametrize("power", [False, True])
def test_stopped_at_any_step_of_any_change(tmp_path, power):
    """tools/deepcheck/plug.py: every change there is, stopped at one step in seven (every step once a week)."""
    every = 1 if os.environ.get("WEEKLY") else 7
    r = subprocess.run([sys.executable, str(ROOT / "tools/deepcheck/plug.py"), str(tmp_path), f"--every={every}", *(["--power"] if power else [])], capture_output=True, text=True,
                       timeout=3000 if every == 1 else 600)
    found = "".join(f.read_text(encoding="utf-8") for f in tmp_path.glob("*.jsonl"))
    assert r.returncode == 0 and " 0 things found" in r.stdout and not found, (r.stdout[-600:], r.stderr[-1500:], found[:3000])


@pytest.fixture
def home(tmp_path):
    store, folder, _ = make_pc(tmp_path, n=8, team="England")
    st = store.load_settings(NAME)[1]
    st.notes = {"a": "an old note"}
    store.save_settings(st)
    if not store.backups(NAME):
        store.checked_backup(NAME)
    return store, Path(folder)


def _again(store):
    """The site opened again on what's on the disk: its site, what it said when it opened, and what is in Settings → Problems after its first look at the folders."""
    L._JSON_CACHE.clear()
    app = create_app(L.CareerStore(store.root), web=store.root / "nothing", watch_every=0)
    s = Live(app)
    try:
        app.state.site.career()
        events = app.state.site.sync()
        said = " ".join(p["what"] for p in s.json("/api/problems")["problems"]) + " ".join(e.get("what", "") for e in events)
        return app.state.site, said
    finally:
        s.stop()


BAD = {"zeros": lambda b: b"\0" * len(b), "half": lambda b: b[: len(b) // 2], "nothing": lambda b: b"", "holes": lambda b: b[: len(b) // 3] + b"\0" * (len(b) // 3) + b[len(b) // 3 * 2:]}


@pytest.mark.parametrize("how", list(BAD))
def test_a_file_no_disk_can_read_back(home, how):
    store, folder = home
    d = store._dir(NAME)
    _again(store)
    good = {f: (d / f).read_bytes() for f in (MEND.PACK, MEND.SETTINGS, MEND.KEPT)}
    lists = {f: (store.root / f).read_bytes() for f in ("folders.json", "last.json")}
    # the settings: the copy kept beside them
    (d / MEND.SETTINGS).write_bytes(BAD[how](good[MEND.SETTINGS]))
    site, said = _again(store)
    assert site.names() == [NAME] and site.settings(NAME).my_teams == ["England"] and site.settings(NAME).folder == str(folder) and "couldn't be read" in said, said
    # both copies: the name and the folder alone, every match still there
    for f in (MEND.SETTINGS, MEND.KEPT):
        (d / f).write_bytes(BAD[how](good[f]))
    site, said = _again(store)
    assert site.names() == [NAME] and site.settings(NAME).folder == str(folder) and len(site.career().matches) == 8 and "start again" in said
    (d / MEND.SETTINGS).write_bytes(good[MEND.SETTINGS])
    # the matches: the newest backup, and those since from the folder
    (d / MEND.PACK).write_bytes(BAD[how](good[MEND.PACK]))
    site, said = _again(store)
    assert len(site.career().matches) == 8 and "newest backup is in its place" in said and site.settings(NAME).notes == {"a": "an old note"}
    assert (d / "career.damaged.zip").is_file()
    # and with no backup: all of them from the folder
    for b, _ in store.backups(NAME):
        b.unlink()
    (d / MEND.PACK).write_bytes(BAD[how](good[MEND.PACK]))
    site, said = _again(store)
    assert len(site.career().matches) == 8 and "every match was read again" in said
    # the list of folders: new matches come in all the same; what was on screen: the career there is
    for f, was in lists.items():
        (store.root / f).write_bytes(BAD[how](was))
    (folder / FIXTURES[9].name).write_bytes(FIXTURES[9].read_bytes())
    site, _ = _again(store)
    assert site.current() == NAME and len(site.career().matches) == 9 and json.loads((store.root / "folders.json").read_text(encoding="utf-8"))[str(folder)]["career"] == NAME


@pytest.mark.parametrize("backup", [True, False])
def test_a_careers_file_that_is_gone(home, backup):
    """31 December (deep check 55): the file of the matches gone (a cleaner, a hand slipped), everything else there: "No career is open yet" on every page, and since nothing new was in the
    folder its cards were never read again. It's put back at the first page asked for: the newest backup and the folder, or the folder alone."""
    store, _ = home
    _again(store)
    if not backup:
        for b, _ in store.backups(NAME):
            b.unlink()
    d = store._dir(NAME)
    (d / MEND.PACK).unlink()
    (d / "career.ready.pickle").unlink(missing_ok=True)
    site, said = _again(store)
    assert len(site.career().matches) == 8 and site.settings(NAME).notes == {"a": "an old note"} and ("was gone, so its newest backup is in its place" in said) == backup, said
    # nothing to put it back from: no career, and no fault either
    (d / MEND.PACK).unlink()
    st = store.load_settings(NAME)[1]
    st.folder = ""
    store.save_settings(st)
    for b, _ in store.backups(NAME):
        b.unlink()
    L._JSON_CACHE.clear()
    from server.site import Site
    assert Site(L.CareerStore(store.root)).career() is None


def test_a_whole_file_is_never_swapped_for_a_backup(home, monkeypatch):
    """A fault of the site's own while it reads a career: said as it is, and the file stays where it is."""
    store, _ = home
    f = store._dir(NAME) / MEND.PACK
    was = f.read_bytes()
    (f.with_name("career.ready.pickle")).unlink(missing_ok=True)

    def fault(data):
        raise ValueError("a fault of the site's own")
    monkeypatch.setattr(L.Career, "from_pack", staticmethod(fault))
    with pytest.raises(ValueError, match="own"):
        store.load(NAME)
    assert f.read_bytes() == was and not store.mended


def test_a_kept_answer_with_a_hole_in_it_is_worked_out_again(tmp_path, monkeypatch):
    """A table of numbers half written reads as a table with noughts in it, unless its own sum says it's whole."""
    import numpy as np
    monkeypatch.setattr(KEEP, "DIR", tmp_path)
    KEEP._put("k", np.arange(50_000))
    f = tmp_path / "parts" / "k.pickle"
    good = f.read_bytes()
    KEEP._parts.clear()
    assert KEEP._find("k")[0]
    f.write_bytes(good[:200_000] + b"\0" * 100_000 + good[300_000:])
    KEEP._parts.clear()
    assert KEEP._find("k") == (False, None)


def test_everything_that_must_last_is_asked_onto_the_disk():
    """Whoever swaps a file in has asked it onto the disk first, or signs it."""
    fine = {"numbercheck.py", "problems.py"}          # (the place the number check has come to, and the list of problems: begun again when they can't be read)
    for p in sorted([*(ROOT / "ccstats").glob("*.py"), *(ROOT / "server").glob("*.py")]):
        t = p.read_text(encoding="utf-8")
        swaps = t.count("os.replace(tmp")
        if swaps and p.name not in fine:
            assert t.count("to_disk(fh)") - t.count("def to_disk") + t.count("fh.write(signed(") >= swaps, p.name
