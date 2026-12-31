"""Stage 5, the program (your answers of 26 November): updates looked for when it opens and offered with a button, safe
(a download that isn't complete and unchanged replaces nothing), every career backed up first; one copy only; it stops
a minute after its last window closes; "What's new" in Settings with a small mark in the menu; the tour of every
section on the first start; the version's fingerprint when the code is packed away. The program itself is built and
started on GitHub's Windows machine (.github/workflows/program.yml)."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sys
import time
import zipfile
from pathlib import Path

import pytest

from desktop import program as PG
from desktop import updates as UP
from server.app import create_app
from serverkit import Live, make_pc


def zip_of(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in files.items():
            z.writestr(n, d)
    return buf.getvalue()


def test_versions_sort_by_date_and_a_hand_built_copy_is_never_newer():
    assert UP.newer("2026.11.27.2", "2026.11.27.1") and UP.newer("2026.12.1.0", "2026.11.30.9")
    assert not UP.newer("2026.11.27.1", "2026.11.27.1") and not UP.newer("dev", "2026.11.27.1")
    assert UP.newer("2026.11.27.1", "dev")


def test_looking_for_an_update():
    """The newest release is asked of GitHub's list (always current), then its own latest.json; the zip is that
    release's own file. Nothing newer, no internet, a broken or half file: no update, and the reason is kept."""
    latest = dict(version="2026.12.01.1", file="x.zip", size=10, sha256="ab", notes=["Faster"])
    rel = {"tag_name": "v2026.12.01.1", "assets": [{"name": "latest.json", "browser_download_url": "https://dl/latest.json"},
                                                   {"name": "x.zip", "browser_download_url": "https://dl/x.zip"}]}

    def gh(latest_json, release=rel):
        return lambda url, t: json.dumps(release).encode() if url == UP.API else latest_json
    got = UP.look("2026.11.27.1", fetch=gh(json.dumps(latest).encode()))
    assert got["version"] == "2026.12.01.1" and got["url"] == "https://dl/x.zip"
    why: list = []
    assert UP.look("2026.12.01.1", fetch=gh(json.dumps(latest).encode()), why=why) is None and "nothing newer" in why[0]
    why = []
    assert UP.look("2026.11.27.1", fetch=gh(b"not json"), why=why) is None and why[0].startswith("couldn't look")
    why = []
    assert UP.look("2026.11.27.1", fetch=lambda url, t: (_ for _ in ()).throw(OSError("no internet")), why=why) is None
    assert "no internet" in why[0]
    assert UP.look("2026.11.27.1", fetch=gh(json.dumps({"version": "2027.1.1.1"}).encode())) is None   # half a file
    no_zip = dict(rel, assets=rel["assets"][:1])
    why = []
    assert UP.look("2026.11.27.1", fetch=gh(json.dumps(latest).encode(), no_zip), why=why) is None and "no x.zip" in why[0]


def test_a_download_is_checked_before_anything_is_replaced(tmp_path):
    good = zip_of({"Cricket Captain Stats Pack/Cricket Captain Stats Pack.exe": b"MZ program", "x/data.txt": b"1"})
    info = dict(version="2026.12.01.1", file="new.zip", size=len(good), sha256=hashlib.sha256(good).hexdigest(),
                url="https://dl/new.zip")
    got = UP.download(info, tmp_path, fetch=lambda url, t: good)
    assert got.read_bytes() == good
    with pytest.raises(UP.NotSafe, match="whole"):
        UP.download(info, tmp_path, fetch=lambda url, t: good[:-5])                      # cut short
    with pytest.raises(UP.NotSafe, match="damaged"):
        UP.download(dict(info, sha256="0" * 64), tmp_path, fetch=lambda url, t: good)   # not the version published
    no_exe = zip_of({"readme.txt": b"hello"})
    with pytest.raises(UP.NotSafe, match="missing"):
        UP.download(dict(info, size=len(no_exe), sha256=hashlib.sha256(no_exe).hexdigest()), tmp_path, fetch=lambda url, t: no_exe)


def test_unpacked_beside_the_one_running_and_the_swap_script(tmp_path):
    install = tmp_path / "Cricket Captain Stats Pack"
    install.mkdir()
    z = tmp_path / "new.zip"
    z.write_bytes(zip_of({"Cricket Captain Stats Pack/Cricket Captain Stats Pack.exe": b"MZ", "Cricket Captain Stats Pack/_internal/a": b"1"}))
    new = UP.unpack(z, install)
    assert (new / UP.EXE).exists() and new.parent.name.endswith(".new")
    script, names = UP.swap_script(), UP.swap_names(install, new, 1234, "/players/J%20Root")
    assert 'PID eq %SP_PID%' in script and names["SP_PID"] == "1234"                 # waits for this program to close
    # with no pipe and no "timeout" (hidden, a piped search waited for ever; "timeout" needs a keyboard), and not for ever
    assert "| find" not in script and "timeout" not in script and f"GEQ {UP.SWAP_WAIT}" in script and "goto closed" in script
    assert script.index('move "%SP_INSTALL%" "%SP_OLD%"') < script.index('move "%SP_NEW%" "%SP_INSTALL%"')
    assert '--open "%SP_OPEN%"' in script and "--update-failed" in script   # reopens; says so if it failed
    # never run from inside the folder it moves (Windows won't move a folder a process is in), and every step logged
    assert 'cd /d "%SP_PARENT%"' in script and '"%SP_LOG%"' in script and '/d "%SP_INSTALL%"' in script
    # everything it names is told to it, and nothing of this PC's is written in it (a script is read in the PC's old alphabet, and "%20" as its second word)
    assert set(re.findall(r"%(SP_[A-Z]+)%", script)) == set(names) and script.isascii()
    assert (names["SP_INSTALL"], names["SP_OLD"], names["SP_NEW"]) == (str(install), f"{install}.old", str(new)) and names["SP_OPEN"] == "/players/J%20Root"
    assert UP.swap_names(install, new, 1, '/x"&calc\n')["SP_OPEN"] == "/x%22&calc"


@pytest.mark.skipif(sys.platform != "win32", reason="the swap is a Windows script")
def test_the_swap_itself_in_a_folder_with_an_accent_and_a_percent(tmp_path, monkeypatch):
    """The real script, run: the new version is in place, opened on the very page, and nothing is left beside it."""
    import pip._vendor.distlib as DL
    out, install = tmp_path / "opened.json", tmp_path / "José 50% off" / "Stats Pack"

    def program(folder, says):          # (a little program that writes down who it is and what it was asked: pip's own launcher with a script in it)
        folder.mkdir(parents=True)
        box = io.BytesIO()
        with zipfile.ZipFile(box, "w") as z:
            z.writestr("__main__.py", f"import json, sys\nopen({str(out)!r}, 'w', encoding='utf-8').write(json.dumps([{says!r}, *sys.argv[1:]]))\n")
        (folder / UP.EXE).write_bytes((Path(DL.__file__).parent / "t64.exe").read_bytes() + b"#!" + sys.executable.encode() + b"\r\n" + box.getvalue())
    program(install, "old")
    new = install.with_name(install.name + ".new")
    program(new, "new")
    monkeypatch.setattr(UP, "LOG", tmp_path / "log.txt")
    monkeypatch.setattr(UP, "WAIT", tmp_path / "wait.txt")
    with monkeypatch.context() as m:
        m.setattr(UP.os, "getpid", lambda: 99999999)          # (a program that has closed)
        UP.run_swap(install, new, "/players/V%20Kohli?view=story&x=1")
    end = time.time() + 60
    while time.time() < end and not (out.exists() and out.read_text(encoding="utf-8") and not install.with_name("Stats Pack.old").exists()):
        time.sleep(0.5)
    assert out.exists(), (tmp_path / "log.txt").read_text(encoding="utf-8", errors="replace")
    assert json.loads(out.read_text(encoding="utf-8")) == ["new", "--open", "/players/V%20Kohli?view=story&x=1"]
    assert (install / UP.EXE).exists() and not new.exists() and not install.with_name("Stats Pack.old").exists()


def test_the_update_backs_up_every_career_first_and_never_half_installs(tmp_path, monkeypatch):
    store, _, _ = make_pc(tmp_path, n=4)
    stopped = []
    prog = PG.Program({"version": "2026.11.27.1"}, tmp_path, stop=lambda: stopped.append(1))
    install = tmp_path / "app" / "Cricket Captain Stats Pack"
    install.mkdir(parents=True)
    monkeypatch.setattr(UP, "install_folder", lambda: install)
    good = zip_of({"Cricket Captain Stats Pack/Cricket Captain Stats Pack.exe": b"MZ"})
    prog.offer = dict(version="2026.12.01.1", file="new.zip", size=len(good), sha256=hashlib.sha256(good).hexdigest(),
                      url="https://dl/new.zip")
    swapped = []
    monkeypatch.setattr(UP, "_fetch", lambda url, t: good)
    monkeypatch.setattr(UP, "run_swap", lambda inst, new, page: swapped.append((inst, new, page)))
    prog.apply_update(store, "/fixtures")
    assert swapped and swapped[0][2] == "/fixtures" and any("before-update" in p.name for p, _ in store.backups("My career"))
    # pressed twice (or in two windows) while it's at it: once
    prog.apply_update(store, "/fixtures")
    assert len(swapped) == 1
    # a damaged download: no backup needed, nothing swapped, the version you have stays, said in plain words
    swapped.clear()
    prog.state["busy"] = False
    prog.offer = dict(prog.offer, sha256="0" * 64)
    prog.apply_update(store, "/")
    assert not swapped and "wasn't installed" in prog.state["error"] and not prog.state["busy"]


def test_stops_a_minute_after_the_last_window_closes(monkeypatch):
    clock = {"t": 0.0}
    monkeypatch.setattr(PG.time, "time", lambda: clock["t"])
    monkeypatch.setattr(PG.time, "sleep", lambda s: clock.__setitem__("t", clock["t"] + s))
    stopped = []
    windows = iter([0] * 10 + [1] * 30 + [0] * 1000)        # opens after 20 s, closed after 80 s
    prog = PG.Program({}, Path("."), stop=lambda: stopped.append(clock["t"]))
    prog.started = 0.0
    prog.watch(lambda: next(windows))
    assert stopped and 80 + PG.IDLE_STOP <= stopped[0] <= 80 + PG.IDLE_STOP + 4
    # never opened at all: waits FIRST_WAIT before giving up on it
    clock["t"], stopped[:] = 0.0, []
    prog = PG.Program({}, Path("."), stop=lambda: stopped.append(clock["t"]))
    prog.started = 0.0
    prog.watch(lambda: 0)
    assert stopped[0] >= PG.FIRST_WAIT + PG.IDLE_STOP - 2


@pytest.fixture
def live(tmp_path):
    store, _, _ = make_pc(tmp_path, n=4)
    info = {"version": "2026.11.27.1", "date": "27 Nov 2026",
            "history": [{"version": "2026.11.27.1", "date": "27 Nov 2026", "notes": ["The Stats Pack is its own program."]}]}
    prog = PG.Program(info, tmp_path)
    s = Live(create_app(store, web=tmp_path / "nothing", watch_every=0, program=prog))
    yield s, store, prog
    s.stop()


def post(s, **b):
    status, _, body = s.post("/api/program", b)
    return status, json.loads(body)


def test_once_asked_to_close_it_always_closes_and_says_why_if_slow(capsys):
    """If something keeps it from closing, what each part is doing goes into program.log, then it closes regardless
    (an update can never be left waiting: found by the real update test on Windows, 27 November)."""
    import threading
    import time
    ended = threading.Event()
    PG.make_sure_it_closes(say_after=0.2, close_after=0.4, end=lambda code: ended.set(), low_level=False)
    assert ended.wait(5)
    time.sleep(0.05)
    said = capsys.readouterr().err
    assert "still closing after" in said and "what each part is doing" in said
    assert "make_sure_it_closes" in said or "watch" in said       # (each part's place in the code, the main one too)
    assert "closed regardless" in said


def test_the_packaged_program_ends_itself_once_everything_is_kept(capsys, monkeypatch):
    """As the packaged program, it ends itself once the site has stopped (Python's own tidying-up could hang for good
    on Windows), saying first what, if anything, was still running; from the code it just returns."""
    ended = []
    PG.end_now(0, end=ended.append)
    assert ended == [0]
    assert "ending (code 0); still running: threads" in capsys.readouterr().err
    monkeypatch.setattr(PG, "run", lambda argv=None: 3)
    monkeypatch.setattr(PG, "end_now", lambda code, end=None: ended.append(("ended", code)))
    assert PG.main([]) == 3 and ended == [0]                       # from the code: no ending by itself
    monkeypatch.setattr(PG.sys, "frozen", True, raising=False)
    PG.main([])
    assert ended[-1] == ("ended", 3)                               # packaged: ends itself, with the code


def test_closing_never_waits_for_the_helpers(tmp_path, monkeypatch):
    """Closing stops the helpers on the other cores at once, even mid-way through their work: waiting for them made
    the program take three minutes to close on a slow PC (found by the window check on Windows, 27 November). Here
    they're slow on purpose, and the site is closed while they're at work."""
    import multiprocessing as mp
    import time

    import slowhelper
    from server import warmers
    from serverkit import FIXTURES
    monkeypatch.setenv("STATS_PACK_HELPERS", "2")
    monkeypatch.setattr(warmers, "start", slowhelper.start)
    store, _, _ = make_pc(tmp_path, n=len(FIXTURES), team="India")
    srv = Live(create_app(store, watch_every=0.5))
    try:
        end = time.time() + 300
        while not mp.active_children() and time.time() < end:
            time.sleep(0.2)
        assert mp.active_children(), "the helpers never started"
    finally:
        t = time.time()
        srv.stop()
    end = time.time() + 15
    while mp.active_children() and time.time() < end:
        time.sleep(0.2)
    assert not mp.active_children(), "helpers still at work after the site closed"
    assert time.time() - t < 15


def test_whats_new_and_the_mark_in_the_menu(live):
    s, store, prog = live
    d = s.json("/api/program")
    assert d["program"] and d["version"] == "2026.11.27.1" and d["updated"] and d["whats_new"][0]["notes"]
    post(s, action="seen")
    assert not s.json("/api/program")["updated"] and store.preferences()["whats_new_seen"] == "2026.11.27.1"
    prog.offer = dict(version="2026.12.01.1", date="1 Dec 2026", notes=["Faster"], file="x.zip", size=1, sha256="0")
    assert s.json("/api/program")["update"] == dict(version="2026.12.01.1", date="1 Dec 2026", notes=["Faster"])


def test_the_tour_of_every_section_once_then_again_on_request(live):
    s, store, _ = live
    tour = s.json("/api/program")["tour"]
    assert [x["key"] for x in tour] == ["my-team", "inbox", "players", "matches", "teams", "seasons", "fixtures",
                                         "leaders", "insights", "settings", "search"]
    post(s, action="tour_done")
    assert s.json("/api/program")["tour"] is None
    post(s, action="tour_again")
    assert len(s.json("/api/program")["tour"]) == 11


def test_one_copy_only(live, tmp_path):
    s, store, _ = live
    PG.lock_file(tmp_path).write_text(json.dumps({"port": s.port, "pid": 1}))
    assert PG.running(tmp_path)["port"] == s.port                   # the copy already running answers
    status, b = post(s, action="focus")
    assert status == 200 and b["windows"] == 0 and not b["opening"]   # no window open: a new one would be opened
    PG.lock_file(tmp_path).write_text(json.dumps({"port": 1, "pid": 1}))
    assert PG.running(tmp_path) is None                            # an old file left by a copy that stopped


def test_no_update_to_install_and_running_from_the_code(live, tmp_path):
    s, _, _ = live
    status, b = post(s, action="update")
    assert status == 400 and "no update" in b["error"]
    plain = Live(create_app(make_pc(tmp_path / "b", n=2)[0], web=tmp_path / "nothing", watch_every=0))
    try:
        assert plain.json("/api/program") == {"program": False, "tour": None, "size": 90, "notes": True}   # no tour, no What's new from the code; the site at 90% (stage 6)
    finally:
        plain.stop()


def test_the_fingerprint_when_the_code_is_packed_away(tmp_path, monkeypatch):
    from ccstats import keep
    root = Path(__file__).resolve().parent.parent
    assert keep.code_fingerprint(root) and keep.code_fingerprint(tmp_path) == ""
    monkeypatch.setattr(keep, "_version", None)
    monkeypatch.setattr(keep, "code_fingerprint", lambda r: "")
    monkeypatch.setattr(keep, "_built_fingerprint", lambda: "abc123def456")
    assert keep.version() == "abc123def456"


def test_the_program_reopens_where_you_left_off(live):
    """Your choice of 14 November: the page you were on is noted (a second after you arrive) and the program opens on
    it next time; never an API address or something that isn't a page; My team when there's none."""
    s, store, _ = live
    assert PG.last_page(store.root) == "/"
    assert post(s, action="page", page="/teams/England?tab=Eras")[0] == 200
    assert PG.last_page(store.root) == "/teams/England?tab=Eras"
    for bad in ("/api/career", "http://elsewhere", "/" + "x" * 500):
        assert post(s, action="page", page=bad)[0] == 400
    assert PG.last_page(store.root) == "/teams/England?tab=Eras"


def test_a_clear_message_when_it_cant_start(tmp_path, monkeypatch):
    """The folder for your careers can't be made (a file is in its way): the program stops and says what happened and
    what to do, never silently."""
    bad = tmp_path / "not-a-folder"
    bad.write_text("x")
    said = tmp_path / "message.txt"
    monkeypatch.setenv("STATS_PACK_HOME", str(bad))
    monkeypatch.setenv("STATS_PACK_MESSAGE_TO", str(said))
    assert PG.main(["--no-window"]) == 1
    text = said.read_text(encoding="utf-8")
    assert "couldn't start" in text and "What happened" in text and "What to do" in text
    # in plain words, never only the computer's error (the Windows check, 3 December)
    assert "a file is where the folder for your careers should be" in text and "rename or move that file" in text


def test_the_plain_reasons_for_not_starting():
    import errno
    happened, todo = PG.plain_reason(PermissionError(13, "Access is denied"))
    assert "didn't let the Stats Pack write" in happened and "close other programs" in todo
    happened, todo = PG.plain_reason(OSError(errno.ENOSPC, "No space left on device"))
    assert "disk is full" in happened and "free some space" in todo
    happened, todo = PG.plain_reason(RuntimeError("odd"))
    assert "something unexpected" in happened and "open it again" in todo


def test_a_second_copy_started_while_the_first_is_starting_never_starts_its_own(tmp_path, monkeypatch):
    # (found by the owner, 10 December: opened four times during a slow first start after an update, four copies
    # started, each with its own window) the first copy locks a file the moment it starts; a second can't, so it waits
    # for the first to answer and brings its window forward instead
    import subprocess
    import sys
    monkeypatch.setenv("STATS_PACK_HOME", str(tmp_path))
    holder = subprocess.Popen([sys.executable, "-c", "import sys, time; sys.path.insert(0, '.'); "
                               "from desktop import program as PG; assert PG.first_copy(); print('held', flush=True); "
                               "time.sleep(30)"], stdout=subprocess.PIPE, text=True,
                              env={**__import__("os").environ, "STATS_PACK_HOME": str(tmp_path)})
    try:
        assert holder.stdout.readline().strip() == "held"
        assert PG.first_copy() is False                       # the first copy is still there: this one steps aside
        assert PG.wait_for_first(tmp_path, seconds=1) is None    # (not answering yet: it waits, then says so)
    finally:
        holder.kill()
        holder.wait()
    assert PG.first_copy() is True                            # once it's gone, the lock is free again


def test_a_window_on_its_way_counts_as_open(live):
    # the first copy asked for its window a moment ago and it hasn't shown yet: opening the program again opens no
    # second window
    import time
    s, _, prog = live
    status, b = post(s, action="focus")
    assert status == 200 and b == {"windows": 0, "opening": False}
    prog.window_asked = time.time()
    assert post(s, action="focus")[1] == {"windows": 0, "opening": True}
    prog.window_asked = time.time() - 120                   # asked long ago and never shown: a window is opened
    assert post(s, action="focus")[1]["opening"] is False


@pytest.mark.parametrize("start", ["ccstats.cores:end_with_the_program", "server.quickcheck:start"])
def test_no_helper_outlives_a_program_closed_by_force(tmp_path, start):
    """24 December: four helpers of a copy closed by force were still there half an hour later, with 3 GB of memory between them. Each ends with the program that started
    it, however that ended."""
    import subprocess
    import time
    module, fn = start.split(":")
    (tmp_path / "prog.py").write_text(f"""import os, sys, time
sys.path.insert(0, {str(Path(__file__).resolve().parents[1])!r})
def here(_): time.sleep(0.3); return os.getpid()
if __name__ == "__main__":
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    from {module} import {fn} as start
    pool = ProcessPoolExecutor(2, mp_context=mp.get_context("spawn"), initializer=start)
    print(*sorted(set(pool.map(here, range(6)))), flush=True)
    time.sleep(600)
""", encoding="utf-8")
    p = subprocess.Popen([sys.executable, str(tmp_path / "prog.py")], stdout=subprocess.PIPE, text=True)
    helpers = [int(x) for x in p.stdout.readline().split()]
    assert helpers and all(_running(x) for x in helpers)
    p.kill()                    # (closed by force: nothing of its own gets to run)
    p.wait(20)
    until = time.time() + 20
    while time.time() < until and any(_running(x) for x in helpers):
        time.sleep(0.2)
    assert [x for x in helpers if _running(x)] == []


def _running(pid: int) -> bool:
    """Whether a program with this number is running (one that ended and waits to be cleared up isn't)."""
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259
    try:
        os.kill(pid, 0)
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z" if Path("/proc").is_dir() else True
    except (OSError, IndexError):
        return False


def test_every_helper_ends_with_the_program():
    """Every place the program starts helpers gives them that start (a new one without it fails here)."""
    root, bad = Path(__file__).resolve().parents[1], []
    for p in [*(root / "server").glob("*.py"), *(root / "ccstats").glob("*.py"), *(root / "desktop").rglob("*.py")]:
        text = p.read_text(encoding="utf-8")
        for m in re.finditer(r"ProcessPoolExecutor\((?!\))[^\n]*(?:\n[^\n]*)?", text):
            if not re.search(r"initializer=(?:end_with_the_program|quickcheck\.start|warmers\.start)", m.group(0)):
                bad.append(f"{p.name}: {m.group(0)[:90]}")
    assert not bad, bad
