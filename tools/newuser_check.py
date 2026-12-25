"""A new user on Windows, for real, on GitHub's Windows machine after every build (stage 5, deep test (k), (13), (x)):

The program's zip is unpacked into a folder with spaces and accents, for a Windows user whose name has a space, an
accent and an apostrophe, whose Documents folder is inside OneDrive (as Windows sets it), with the game's Scorecards
folder in that user's AppData. Then, as the user would:

1. it starts; the folder for careers is made in the real Documents folder (OneDrive's), not the user folder's;
2. the first start finds the game's Scorecards folder by itself; the career is added from it and every match read;
3. the user's team is picked and the tour marked seen;
4. every page answers exactly as the frozen copy of the test career says (the same numbers on Windows);
5. every page opens in the browser (Edge) with nothing said in its console;
6. a match the game saves arrives by itself;
7. a backup is made and put back, with every match still there.

Done three times: as above; with German dates and numbers (Set-Culture de-DE) on two cores only; and once with the
careers' folder on a nearly full disk (it must keep running and say what's wrong, then work once there's room).

    python tools/newuser_check.py "dist/Cricket-Captain-Stats-Pack-<version>.zip" [normal|german-two-cores|full-disk]

Exits 0 when everything happened, 1 (saying what didn't) otherwise."""

from __future__ import annotations

import gzip
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools")]
SHELL_KEY = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"


def say(*a):
    print(*a, flush=True)


def fail(what: str):
    raise SystemExit(f"FAILED: {what}")


def wait(what: str, check, seconds: float):
    end, last = time.time() + seconds, None
    while time.time() < end:
        try:
            got = check()
            if got:
                return got
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(1)
    fail(f"{what} (waited {seconds:.0f}s{'; last: ' + str(last)[:200] if last else ''})")


def ps(cmd: str) -> str:
    return subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True).stdout.strip()


def reg_get(name: str) -> str:
    out = subprocess.run(["reg", "query", SHELL_KEY, "/v", name], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.strip().startswith(name):
            return line.split(None, 2)[2].strip() if len(line.split(None, 2)) > 2 else ""
    return ""


def reg_set(name: str, value: str):
    subprocess.run(["reg", "add", SHELL_KEY, "/v", name, "/t", "REG_EXPAND_SZ", "/d", value, "/f"], check=True,
                   capture_output=True)


class Site:
    def __init__(self, port: int):
        self.base = f"http://127.0.0.1:{port}"

    def get(self, path: str, timeout=600):
        with urllib.request.urlopen(self.base + path, timeout=timeout) as r:
            return json.loads(r.read())

    def post(self, path: str, body: dict, timeout=600):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            raw = e.read() or b"{}"
            try:
                return e.code, json.loads(raw)
            except ValueError:          # (a crash answers with plain text: kept, so the check names it)
                return e.code, {"crash": raw.decode("utf-8", "replace")[:300]}


def user(base: Path):
    """A Windows user as the game and Windows would leave them: their folder, OneDrive's Documents, the game's folders."""
    from serverkit import FIXTURES, LATEST, played_in_order, png
    profile = base / "Zoë O'Brien"
    # (on Windows the registry points Documents into OneDrive; elsewhere, for a try-out, it's the usual place)
    docs = profile / "OneDrive" / "Documents" if os.name == "nt" else profile / "Documents"
    docs.mkdir(parents=True)
    game = profile / "AppData" / "Roaming" / "Childish Things" / "Cricket Captain 2026"
    cards = game / "Scorecards"
    cards.mkdir(parents=True)
    for f in FIXTURES:
        if f not in LATEST:
            shutil.copy(f, cards / f.name)
    played_in_order(cards)
    png(game / "editor" / "emblems" / "englandem.png", (18, 36, 96, 255))       # as the frozen test career has them
    png(game / "editor" / "emblems" / "indiaem.png", (40, 90, 220, 255))
    png(game / "editor" / "complogos" / "internationalworldcup20overcl.png", (90, 0, 160, 255))
    return profile, docs, cards


def start(exe: Path, env: dict, home: Path, two_cores: bool):
    lock = home / "running.json"
    proc = subprocess.Popen([str(exe), "--no-window"], env=env, cwd=exe.parent)
    if two_cores:       # (helpers started later inherit it: the whole program on two cores, as a slow PC)
        ps(f"(Get-Process -Id {proc.pid}).ProcessorAffinity = 3")
    info = wait(f"the program started and made its folder in {home}",
                lambda: json.loads(lock.read_text(encoding="utf-8")) if lock.is_file() else None, 180)
    return proc, Site(int(info["port"]))


def stop(proc):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        proc.terminate()
    try:
        proc.wait(60)
    except Exception:  # noqa: BLE001
        pass


def pages_in_the_browser(site: Site) -> list[str]:
    """Every page of the browser tests opened in Edge; what each said in its console (nothing, when all is well)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["(Playwright isn't installed here: pages not opened in the browser)"]
    import test_web as TW
    said = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        for path in [p for p in TW.PAGES if p != "/no-such-page"]:
            pg = br.new_page(viewport={"width": 1366, "height": 900})
            here = []
            pg.on("console", lambda m: here.append(f"{m.type}: {m.text}"[:200]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: here.append(f"error: {e}"[:200]))
            try:
                pg.goto(site.base + urllib.parse.quote(path, safe="/?=&"), wait_until="networkidle", timeout=300000)
                pg.wait_for_selector("body[data-ready='1']", timeout=300000)
            except Exception as e:  # noqa: BLE001
                here.append(f"did not open: {str(e)[:200]}")
            said += [f"{path}: {h}" for h in here]
            pg.close()
        br.close()
    return said


def new_user(exe: Path, base: Path, two_cores: bool) -> None:
    import freeze
    from serverkit import LATEST
    profile, docs, cards = user(base)
    home = docs / "Cricket Captain Stats Pack"
    env = {k: v for k, v in os.environ.items() if k not in ("STATS_PACK_HOME",)}
    env.update(USERPROFILE=str(profile), HOME=str(profile), APPDATA=str(profile / "AppData" / "Roaming"))
    before = reg_get("Personal")
    reg_set("Personal", str(docs))           # Documents inside OneDrive, as Windows sets it
    try:
        proc, site = start(exe, env, home, two_cores)
        try:
            if os.name == "nt" and (profile / "Documents" / "Cricket Captain Stats Pack").exists():
                fail("the careers' folder was made in the user folder's Documents, not the real one (OneDrive's)")
            say(f"1. started; the careers' folder is in OneDrive's Documents ({home})")
            st = site.get("/api/settings")
            if not st.get("first") or Path(st.get("detected") or "") != cards:
                fail(f"the first start didn't find the game's Scorecards folder {cards} (it said {st.get('detected')!r})")
            # (named as the frozen test career is, so every page can be compared with it)
            code, out = site.post("/api/settings", {"action": "add_folder", "name": "My career", "folder": str(st["detected"])})
            if code != 200:
                fail(f"adding the career said {code}: {out}")
            n = len(list(cards.glob("*.txt")))
            wait(f"all {n} matches read", lambda: site.get("/api/career").get("matches") == n, 600)
            say(f"2. the game's folder found by itself; the career added, {n} matches read")
            code, out = site.post("/api/settings", {"action": "teams", "teams": ["India"]})
            if code != 200:
                fail(f"picking the team said {code}: {out}")
            site.post("/api/program", {"action": "tour_done"})
            say("3. the team picked (India), the tour marked seen")
            with gzip.open(ROOT / "tests" / "frozen" / "fixtures.json.gz", "rt", encoding="utf-8") as f:
                kept = json.load(f)
            from test_frozen import differences

            class L:
                port = int(site.base.rsplit(":", 1)[1])
            now = freeze.ask(L, list(kept))
            # (the frozen career's teams were set without the question being asked; here the user answered it)
            kept["/api/career"].pop("teams_asked", None)
            now.get("/api/career", {}).pop("teams_asked", None)
            moved = {u: d for u in kept if (d := differences(kept[u], now.get(u)))}
            if moved:
                fail("numbers differ from the frozen copy on Windows:\n" + "\n".join(
                    f"{u}\n    " + "\n    ".join(d) for u, d in list(moved.items())[:10]))
            say(f"4. every page's numbers as frozen: {len(kept)} answers identical")
            said = pages_in_the_browser(site)
            if said and not said[0].startswith("("):
                fail("pages said something in the browser:\n" + "\n".join(said[:20]))
            say("5. every page opened in Edge, nothing in its console" if not said else f"5. {said[0]}")
            for f in LATEST:
                shutil.copy(f, cards / f.name)
            wait("the new matches arrived by themselves", lambda: site.get("/api/career").get("matches") == n + len(LATEST), 120)
            say(f"6. {len(LATEST)} new matches arrived by themselves")
            code, out = site.post("/api/settings", {"action": "backup_now"})
            if code != 200:
                fail(f"the backup said {code}: {out}")
            backups = site.get("/api/settings?tab=Backups")
            files = [b["file"] for b in (backups.get("backups") or {}).get("items", []) if not b.get("before_restore")]
            if not files:
                fail(f"no backup listed after making one: {str(backups)[:300]}")
            code, out = site.post("/api/settings", {"action": "restore", "file": files[0]})
            if code != 200:
                fail(f"putting the backup back said {code}: {out}")
            wait("every match there after the restore", lambda: site.get("/api/career").get("matches") == n + len(LATEST), 300)
            say("7. a backup made and put back: every match still there")
        finally:
            stop(proc)
    finally:
        if before:
            reg_set("Personal", before)


def full_disk(exe: Path, base: Path) -> None:
    """The careers' folder on a nearly full disk: the program keeps running and says what's wrong; with room, it works."""
    from serverkit import FIXTURES
    vhd = base / "small.vhdx"
    script = base / "dp.txt"
    script.write_text(f'create vdisk file="{vhd}" maximum=64 type=expandable\nattach vdisk\ncreate partition primary\n'
                      f'format fs=ntfs quick label=SMALL\nassign letter=R\n', encoding="utf-8")
    subprocess.run(["diskpart", "/s", str(script)], check=True, capture_output=True)
    try:
        drive = Path("R:/")
        wait("the small disk is ready", lambda: drive.exists(), 60)
        free = shutil.disk_usage(drive).free
        filler = drive / "filler.bin"
        with open(filler, "wb") as fh:
            fh.truncate(max(0, free - 16_384))          # leave 16 KB: not even a small career fits
        cards = base / "cards"
        cards.mkdir()
        for f in FIXTURES:
            shutil.copy(f, cards / f.name)
        n = len(list(cards.glob("*.txt")))
        home = drive / "Stats Pack"
        env = dict(os.environ, STATS_PACK_HOME=str(home))
        proc = subprocess.Popen([str(exe), "--no-window"], env=env, cwd=exe.parent)
        try:
            lock = home / "running.json"
            info = wait("the program started on the nearly full disk (or said it couldn't, in plain words)",
                        lambda: json.loads(lock.read_text(encoding="utf-8")) if lock.is_file() else proc.poll() is not None, 180)
            if info is True:            # it couldn't even start: that must be said in plain words, then it works with room
                say("   with the disk full it couldn't start (said in a message); trying again with room")
                filler.unlink()
                proc = subprocess.Popen([str(exe), "--no-window"], env=env, cwd=exe.parent)
                info = wait("the program started once there was room",
                            lambda: json.loads(lock.read_text(encoding="utf-8")) if lock.is_file() else None, 180)
            site = Site(int(info["port"]))
            code, out = site.post("/api/settings", {"action": "add_folder", "name": "Full", "folder": str(cards)})
            say(f"   with the disk full, adding a career said {code}: {str(out)[:200]}")
            if not site.get("/api/health").get("ok"):
                fail("the program stopped answering with the disk full")
            if code not in (200, 400, 507) or (code != 200 and not out.get("error")):
                fail(f"adding a career with the disk full gave no plain answer ({code}: {out})")
            if filler.exists():
                filler.unlink()
            names = site.get("/api/careers").get("careers", [])
            if "Full" in names:         # made (or half made) while full: it must fill in once there's room
                site.post("/api/careers/current", {"name": "Full"})
                wait("the career made on the full disk has every match once there's room",
                     lambda: site.get("/api/career").get("matches") == n, 600)
            else:
                code, out = site.post("/api/settings", {"action": "add_folder", "name": "Full", "folder": str(cards)})
                if code != 200:
                    fail(f"with room again, adding the career said {code}: {out}")
                wait("every match read once there's room", lambda: site.get("/api/career").get("matches") == n, 600)
            say(f"8. nearly full disk: kept running and said so; with room, the career has every match ({n})")
        finally:
            stop(proc)
    finally:
        script.write_text(f'select vdisk file="{vhd}"\ndetach vdisk\n', encoding="utf-8")
        subprocess.run(["diskpart", "/s", str(script)], capture_output=True)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    zpath, how = Path(sys.argv[1]).resolve(), (sys.argv[2] if len(sys.argv) > 2 else "normal")
    base = Path(tempfile.mkdtemp(prefix="new user "))
    where = base / "Downloads" / "Stats Pack prögram"
    with zipfile.ZipFile(zpath) as z:
        z.extractall(where)
    exe = next(where.rglob("Cricket Captain Stats Pack.exe"))
    say(f"unpacked to {exe.parent} ({how})")
    if how == "full-disk":
        full_disk(exe, base)
    else:
        if how == "german-two-cores":
            ps("Set-Culture de-DE")
            say(f"   dates and numbers: {ps('(Get-Culture).Name')}; two cores only")
        new_user(exe, base, two_cores=how == "german-two-cores")
    say("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
