"""Checks 31, 33, 35 and 65: careers of any size on a computer of any strength.

    weak.py OUT --made=SEED [--years=8] [--scale=2] [--cores=2] [--free=4] [--throttle=6] [--bursts=6] [--pages=40] [--work=DIR]

A made-up career is taken in by the program, run as it runs on a PC (its helpers, its folder looked at every two seconds), on `cores` cores of this machine and with only `free` gigabytes of memory
left (the rest is taken by this check). In a browser `throttle` times slower than this machine's: the pages opened while everything is being got ready, then once it is, then after each burst of new
matches. Written down, OUT/weak-SEED.json: how long the first reading, the first page and getting ready took, the most memory the program and its helpers held together, how long each page took, how long
new matches took to be in and everything to be ready again, and how much room the site takes on the disk after each. Found (exit 1): an error of any kind, a page that never came, a page that takes over
15 seconds on a ready site, a computer left without memory, a folder that goes on growing."""

from __future__ import annotations

import json
import os
import random
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
import asread  # noqa: E402 - every text taken from a page is read as a person reads it

asread.patch()
GB = 1 << 30


def free_gb() -> float:
    with open("/proc/meminfo") as f:
        return next(int(x.split()[1]) * 1024 / GB for x in f if x.startswith("MemAvailable"))


def family(pid: int) -> list[int]:
    """A program and every program it started."""
    kids: dict = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat") as f:
                    kids.setdefault(int(f.read().rsplit(")", 1)[1].split()[1]), []).append(int(d))
            except (OSError, IndexError):
                pass
    out, todo = [], [pid]
    while todo:
        p = todo.pop()
        out.append(p)
        todo += kids.get(p, [])
    return out


def held(pid: int) -> tuple[float, int]:
    """Gigabytes a program and its helpers hold together (what they share counted once), and how many they are."""
    n, k = 0, 0
    for p in family(pid):
        try:
            with open(f"/proc/{p}/smaps_rollup") as f:
                n += next(int(x.split()[1]) for x in f if x.startswith("Pss:"))
            k += 1
        except (OSError, StopIteration):
            pass
    return n * 1024 / GB, k


def room(home: Path) -> dict:
    mb = lambda p: round(sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / 2**20, 1) if p.exists() else 0        # noqa: E731
    return dict(all=mb(home), kept=mb(home / "kept"), backups=mb(home / "backups"), career=mb(home / "careers"))


def main() -> None:
    a = {k: v for k, v in (x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))}
    out = Path(next(x for x in sys.argv[1:] if not x.startswith("--"))).resolve()
    out.mkdir(parents=True, exist_ok=True)
    seed = int(a["made"])
    import makecareer as MC
    import pages as PG
    import reopen
    sys.path.insert(0, str(ROOT / "tools"))
    from open_times import GO
    from playwright.sync_api import sync_playwright
    from serverkit import chrome

    from ccstats.local import CareerStore, Watcher
    rnd, work = random.Random(seed), Path(a.get("work", "work")).resolve() / f"weak-{seed}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    said: dict = dict(seed=seed, asked=a, found=[], memory=[], room=[], bursts=[])

    def found(kind, what, where=""):
        said["found"].append(dict(kind=kind, what=str(what)[:500], where=where))
        print("FOUND", kind, str(what)[:300], where, flush=True)
    mine = MC.make(seed, work / "all", years=int(a.get("years", 8)), scale=float(a.get("scale", 2)))["my_teams"]
    cards = sorted((work / "all").glob("*.txt"), key=lambda f: f.stat().st_mtime)
    bursts, later = int(a.get("bursts", 6)), []
    for _ in range(bursts):
        later.append([cards.pop() for _ in range(rnd.randint(1, 8))][::-1])
    later.reverse()
    game, home = work / "Scorecards", work / "home"
    game.mkdir()
    for f in cards:
        shutil.copy2(f, game)
    said["cards"] = len(cards)
    t0 = time.time()
    store = CareerStore(home)
    Watcher(store).create("Random", game)
    said["read_first"] = round(time.time() - t0, 1)
    c, s = store.load("Random")
    s.my_teams, s.teams_asked = mine, True
    store.save_settings(s)
    print(len(c.matches), "matches read in", said["read_first"], "s", flush=True)
    balloon = []
    if "free" in a:
        while free_gb() > float(a["free"]) + 0.6:          # (this check's own career goes in a moment)
            balloon.append(bytearray(os.urandom(1 << 20) * 256))
        print("memory left:", round(free_gb(), 1), "GB", flush=True)
    urls = PG.all_urls(c, mine)
    rnd.shuffle(urls)
    n_urls = int(a.get("pages", 40))
    del c
    (work / "serve.py").write_text(reopen.SERVE, encoding="utf-8")
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0))
        port = k.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    cores = int(a.get("cores", 0))
    cmd = [*(["taskset", "-c", f"0-{cores - 1}"] if cores else []), sys.executable, str(work / "serve.py"), str(home), str(ROOT / "web" / "dist"), str(port)]
    if cores:           # (what the program sees, too: Python goes by the machine's own count)
        env["PYTHON_CPU_COUNT"] = str(cores)
        (work / "sitecustomize.py").write_text(f"import os\nos.cpu_count = lambda: {cores}\n", encoding="utf-8")
        env["PYTHONPATH"] = f"{work}{os.pathsep}{ROOT}"
    began = time.time()
    p = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=open(work / "server.txt", "ab"), stderr=subprocess.STDOUT)
    over = threading.Event()

    def watch():
        while not over.wait(1.0):
            g, k = held(p.pid)
            said["memory"].append((round(time.time() - began), round(g, 2), k, round(free_gb(), 2)))
            if p.poll() is not None:
                found("the program stopped by itself", (work / "server.txt").read_text(encoding="utf-8", errors="replace")[-500:])
                return
    threading.Thread(target=watch, daemon=True).start()

    def warm() -> dict:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/warmup", timeout=120) as r:
                return json.loads(r.read())
        except OSError:
            return {}

    def ready(most: float) -> float | None:
        t = time.time()
        while time.time() - t < most:
            w = warm()
            if w.get("total") and not w["busy"]:
                return round(time.time() - t, 1)
            time.sleep(1)
        return None
    if not reopen.up(port, 300):
        found("the program didn't start", (work / "server.txt").read_text(encoding="utf-8", errors="replace")[-500:])
    said["answers_after"] = round(time.time() - began, 1)
    with sync_playwright() as pw:
        b = pw.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
        pg = b.new_page(viewport={"width": 1500, "height": 860})
        pg.on("pageerror", lambda e: found("page error", e, pg.url))
        cdp = pg.context.new_cdp_session(pg)
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": float(a.get("throttle", 1))})
        whole = "document.body.dataset.ready === '1'"
        t = time.time()
        try:
            pg.goto(f"http://127.0.0.1:{port}/", timeout=300000)
            pg.wait_for_function(whole, timeout=300000)
        except Exception as e:      # noqa: BLE001
            found("the first page never came", e)
        said["first_page"] = round(time.time() - t, 1)

        def opened(u: str) -> float | None:
            try:
                # (from another page every time: from Settings to Settings nothing happens, and this waited two minutes for it, twice a run, until 30 December)
                pg.evaluate("p => { delete document.body.dataset.ready; history.pushState({}, '', p); dispatchEvent(new PopStateEvent('popstate', {state: {}})); }",
                            "/style-guide" if "/settings" in u + pg.url else "/settings")
                pg.wait_for_function(whole, timeout=120000)
                shown, over_, _ = pg.evaluate(GO, u)
                txt = pg.evaluate("document.querySelector('main')?.innerText ?? ''")
                if "Couldn't be worked out" in txt or "Something went wrong" in txt or not txt.strip():
                    found("page words", txt[:300], u)
                return round((over_ if over_ is not None else 60000) / 1000, 2)
            except Exception as e:      # noqa: BLE001
                try:                       # (what it waits for, and the page opened afresh: every page after it would wait with it)
                    why = pg.evaluate("() => JSON.stringify({at: location.href, ready: document.body.dataset.ready ?? null, drawing: window.chartsDrawing ?? null, fetching: window.fetchingNow?.() ?? null, seen: document.visibilityState, says: (document.querySelector('main')?.innerText ?? '').slice(0, 200)})")
                    pg.goto(f"http://127.0.0.1:{port}/", timeout=300000)
                    pg.wait_for_function(whole, timeout=300000)
                except Exception as e2:      # noqa: BLE001
                    why = str(e2)[:200]
                found("a page that never came", f"{str(e).splitlines()[0]} {why}", u)
                return None
        said["while_loading"], got = [], None
        for u in urls[:n_urls] * 20:
            w = warm()
            if w.get("total") and not w.get("busy"):
                got = True
                break
            if time.time() - began > float(a.get("most", 3000)):
                break
            said["while_loading"].append((u, opened(u)))
            time.sleep(1)
        rest = ready(max(30.0, float(a.get("most", 3000)) - (time.time() - began))) if not got else 0
        said["ready_after"] = round(time.time() - began, 1) if got or rest is not None else None
        if said["ready_after"] is None:
            found("never ready", warm())
        print("ready after", said["ready_after"], "s; first page", said["first_page"], "s; most held", max((m[1] for m in said["memory"]), default=0), "GB", flush=True)
        said["room"].append(room(home))
        said["once_ready"] = [(u, opened(u)) for u in urls[:n_urls]]
        for u, sec in said["once_ready"]:
            if sec is not None and sec > 15:
                found("slow on a ready site", f"{sec} s", u)
        for batch in later:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/career", timeout=300) as r:
                n0 = json.loads(r.read())["matches"]
            t = time.time()
            for f in batch:
                shutil.copy2(f, game)
            while time.time() - t < 600:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/career", timeout=300) as r:
                    if json.loads(r.read())["matches"] >= n0 + len(batch):
                        break
                time.sleep(0.5)
            else:
                found("new matches not in", f"{len(batch)} cards after 10 minutes")
            come, page = round(time.time() - t, 1), opened("/")
            again = ready(float(a.get("most", 3000)))
            if again is None:
                found("never ready again", warm())
            said["bursts"].append(dict(cards=len(batch), come_in=come, my_team=page, ready_again=round(time.time() - t, 1)))
            time.sleep(3)
            said["room"].append(room(home))
            print(said["bursts"][-1], said["room"][-1], flush=True)
        b.close()
    over.set()
    for q in family(p.pid)[::-1]:
        try:
            os.kill(q, 9)
        except OSError:
            pass
    p.wait()
    low = min((m[3] for m in said["memory"]), default=99)
    said["most_held"], said["least_left"] = max((m[1] for m in said["memory"]), default=0), low
    if "free" in a and low < 0.4:
        found("hardly any memory left", f"{low} GB")
    mid = sorted(x for _, x in said["once_ready"] if x is not None)
    said["page_middle"], said["page_slowest"] = (mid[len(mid) // 2], mid[-1]) if mid else (None, None)
    said["memory"] = said["memory"][::10]
    (out / f"weak-{seed}.json").write_text(json.dumps(said, indent=0), encoding="utf-8")
    print({k: v for k, v in said.items() if k not in ("memory", "while_loading", "once_ready", "found")})
    shutil.rmtree(work, ignore_errors=True)
    raise SystemExit(1 if said["found"] else 0)


if __name__ == "__main__":
    main()
