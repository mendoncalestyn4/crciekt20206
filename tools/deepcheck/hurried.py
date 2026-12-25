"""hurried.py HOME WORK BATCH [options]: matches that arrive while the site is still busy with the ones before (deep checks 62 and 66).

A batch of matches isn't saved in one go. The owner's come in ten to twenty small bursts over several minutes, as they step through the game: 233 cards in 250 seconds, with up to a minute between
two of them. So most of them arrive while the site is still getting ready after the last few. Here the program runs as it does on a PC (its own process, with its helpers), the cards of one batch are
put in its folder with the pauses they really had, somebody has My team open all the while, a robot opens other pages, and the program can be killed on the way and started again. It says how long
each burst took to be in, when My team and everything else were new after the last one, and the memory it took; then every answer it holds is set beside the same answer of a program that starts
from nothing on the same scorecards (batches.py). Not one letter may differ, and no page may answer with an error on the way.

HOME: a careers' folder (only read). WORK: a folder for the run (begun again with the same one, the state before the batch isn't made again). BATCH: which one (batches.py; the last is 27 in the
owner's career), or several ("22-25"), one after the other, each begun as soon as the one before is in (`--rest`: once it's all ready).
--pace 0.5: the pauses halved. --kill 2: the program killed twice on the way. --seed 1. --robots 2. --repo: the version to run. --quick: only the times, nothing compared."""

from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve()
START = time.time()


def say(*a) -> None:
    print(f"{time.time() - START:7.1f}", *a, flush=True)


class Program:
    """The site in a process of its own, as on a PC."""

    def __init__(self, repo: Path, home: Path, log: Path):
        self.repo, self.home, self.log = repo, home, log
        self.start()

    def start(self) -> None:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, STATS_PACK_HOME=str(self.home), STATS_PACK_NUMBER_CHECK="0",
                   PYTHONPATH=os.pathsep.join(filter(None, [os.environ.get("PYTHONPATH", ""), str(self.repo)])))
        self.p = subprocess.Popen([sys.executable, "-m", "server", "--port", str(self.port), "--no-browser"], cwd=self.repo, env=env,
                                  stdout=open(self.log, "a", encoding="utf-8"), stderr=subprocess.STDOUT)
        end = time.time() + 120
        while time.time() < end:
            try:
                self.get("/api/health")
                return
            except (OSError, urllib.error.URLError):
                time.sleep(0.05)
        raise SystemExit("the program didn't start")

    def get(self, path: str, most: float = 300):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=most) as r:
            return json.loads(r.read())

    def tree(self) -> list[int]:
        """The program's process and every helper it has started."""
        return family(self.p.pid)

    def kill(self) -> list[int]:
        """Gone in a moment, as when the PC loses power or the program crashes; its helpers must end by themselves."""
        left = [x for x in self.tree() if x != self.p.pid]
        self.p.send_signal(signal.SIGKILL)
        self.p.wait()
        return left

    def close(self) -> float:
        """Closed the ordinary way (what was worked out is saved); how long it took."""
        t = time.time()
        self.p.send_signal(signal.SIGINT)
        self.p.wait(600)
        return time.time() - t


def _stat(pid: int) -> tuple | None:
    """(its parent, its memory in MB) of a process, None once it's gone."""
    try:
        after = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()
        return (int(after[1]), int(after[21]) * os.sysconf("SC_PAGE_SIZE") / 2**20) if after[0] != "Z" else None
    except (OSError, ValueError, IndexError):
        return None


def family(root: int) -> list[int]:
    kids: dict = {}
    for d in Path("/proc").iterdir():
        if d.name.isdigit() and (s := _stat(int(d.name))):
            kids.setdefault(s[0], []).append(int(d.name))
    out, todo = [], [root]
    while todo:
        x = todo.pop()
        if _stat(x):
            out.append(x)
        todo += kids.get(x, [])
    return out


class Watch:
    """My team left open in a window (with the news stream a browser keeps, by which the program knows there's one), other pages opened by a robot, and the memory and helpers counted, all the while."""

    def __init__(self, p: Program, pages: list[str], robots: int, seed: int):
        self.p, self.pages, self.over, self.off = p, pages, False, False
        self.in_at: list = []            # (when, how many matches the career has)
        self.mine_at: list = []          # (when, how many matches the career had when My team was asked for, and it was whole)
        self.asked, self.wrong, self.slow = Counter(), [], []
        self.most, self.count = 0.0, []
        self.told = threading.Event()        # the window has heard of new matches
        self.threads = [threading.Thread(target=x, daemon=True) for x in (self.window, self.mine, self.memory)]
        self.threads += [threading.Thread(target=self.robot, args=(random.Random(seed * 100 + i),), daemon=True) for i in range(robots)]
        for t in self.threads:
            t.start()

    def ask(self, path: str):
        """An answer, None when the program is being started again; anything else that goes wrong is a find."""
        try:
            return self.p.get(path)
        except urllib.error.HTTPError as e:
            self.wrong.append((path, e.code, e.read()[:300].decode("utf-8", "replace")))
        except Exception as e:  # noqa: BLE001
            if not self.off:
                time.sleep(0.5)
                if not self.off and not self.over:
                    self.wrong.append((path, type(e).__name__, str(e)[:200]))
        return None

    def window(self) -> None:
        while not self.over:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.p.port}/api/events", timeout=60) as r:
                    self.told.set()
                    for line in r:
                        if b'"matches"' in line:
                            self.told.set()
                        if self.over:
                            return
            except Exception:  # noqa: BLE001 - the program is being started again
                time.sleep(0.3)

    def whole(self, path: str) -> None:
        """One of the smaller things every page asks for beside its own, until it's all there."""
        while not self.over and (got := self.ask(path)) is not None and isinstance(got, dict) and got.get("working"):
            time.sleep(0.5)

    def mine(self) -> None:
        n = 0
        while not self.over:
            self.told.wait(0.5)
            self.told.clear()
            got = self.ask("/api/career")
            if got and got["matches"] != n:
                n = got["matches"]
                self.in_at.append((time.time(), n))
                for x in ("/api/theme", "/api/inbox", "/api/names"):        # (all at once, as a browser does)
                    threading.Thread(target=self.whole, args=(x,), daemon=True).start()
                while not self.over:
                    page = self.ask("/api/myteam")
                    if page is not None and not page.get("working"):
                        now = self.ask("/api/career")
                        if now and now["matches"] == n:
                            self.mine_at.append((time.time(), n))
                        break
                    if page is not None and (now := self.ask("/api/career")) and now["matches"] != n:
                        break
                    time.sleep(0.5)

    def robot(self, r: random.Random) -> None:
        while not self.over:
            path = r.choice(self.pages)
            t = time.time()
            got = self.ask(path)
            if got is not None:
                self.asked["whole" if not got.get("working") else "in parts"] += 1
                self.slow.append((round(time.time() - t, 1), path))
            time.sleep(r.uniform(0.5, 5))

    def memory(self) -> None:
        while not self.over:
            all_ = [(x, s) for x in self.p.tree() if (s := _stat(x))]
            self.most = max(self.most, sum(s[1] for _, s in all_))
            self.count.append((time.time(), sum(s[1] > 300 for x, s in all_ if x != self.p.p.pid)))       # (helpers that hold a career)
            time.sleep(1)


def bursts(times: list[float]) -> list[list[int]]:
    """The cards' places, those saved within a second or so of each other together."""
    out: list = []
    for i, t in enumerate(times):
        if not out or t - times[i - 1] > 1.5:
            out.append([])
        out[-1].append(i)
    return out


def compare(grown: Path, fresh: Path, differs) -> Counter:
    """Two files of answers beside each other."""
    from batches import PAGES, plain
    from server import cache as CA
    from server.quickcheck import first_difference
    a, b = CA._read(grown), CA._read(fresh)
    assert a and b and a["stamp"] == b["stamp"], "not the same career"
    text, n = lambda v: json.dumps(plain(v.open()), sort_keys=True), Counter()         # noqa: E731
    for k, v in a["values"].items():
        if k[0] == "got ready":
            continue
        if k not in b["values"]:
            n["only in the hurried one"] += 1
        elif v.data == b["values"][k].data or (x := text(v)) == (y := text(b["values"][k])):
            n["the same"] += 1
        else:
            n["not the same"] += 1
            print(f"{str(k)[:300]} · {first_difference(x, y)[:700].replace('(quick)', '(hurried)').replace('(full redo)', '(from nothing)')}", file=differs, flush=True)
    for k in b["values"]:
        if k[0] in PAGES and k not in a["values"]:
            n["not ready"] += 1
            print(f"{str(k)[:300]} · not ready in the hurried program", file=differs, flush=True)
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("home")
    ap.add_argument("work")
    ap.add_argument("batch")
    ap.add_argument("--pace", type=float, default=1.0)
    ap.add_argument("--kill", type=int, default=0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--robots", type=int, default=2)
    ap.add_argument("--repo", default=str(HERE.parents[2]))
    ap.add_argument("--rest", action="store_true")
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    sys.path[:0] = [str(repo), str(repo / "tests"), str(HERE.parent)]
    from batches import GAP, _name, leaf, store
    from ccstats.local import CareerStore
    from server import readyplan
    source, work = Path(a.home).resolve(), Path(a.work).resolve()
    first, last = (list(map(int, a.batch.split("-"))) * 2)[:2]
    name = _name(source)
    c, s = CareerStore(source).load(name)
    m = c.matches.assign(t=[c.times.get(x) for x in c.matches.source]).sort_values("t", kind="stable", na_position="first")
    batch = (m.t.diff().fillna(0) > GAP).cumsum()
    folder, home = work / "cards" / "Scorecards", work / "home"
    was = [x for x in c.texts if x not in set(m.source)] + list(m.source[batch < first])          # (a card left out of the career is in the folder all along)

    def put(x, when=None) -> None:
        f = folder / leaf(x)
        f.write_text(c.texts[x], encoding="utf-8")
        when = when or c.times.get(x)
        if when:
            os.utime(f, (when, when))
    from server import cache as CA
    from ccstats import keep as KEEP
    ready_for = work / f"before-{first}-{KEEP.version()}"
    if not ready_for.is_dir():
        for old in work.glob("before-*"):
            shutil.rmtree(old)
        for x in (folder.parent, home):
            shutil.rmtree(x, ignore_errors=True)
        folder.mkdir(parents=True)
        for x in was:
            put(x)
        store(home, folder, name, c.fixes, s)
        p = Program(repo, home, work / "server.log")
        whole(p)
        say(f"{len(was)} cards before batch {first}: everything ready")
        p.close()
        ready_for.mkdir()
        shutil.copytree(home, ready_for / "home")
    shutil.rmtree(home, ignore_errors=True)
    shutil.copytree(ready_for / "home", home)
    keep = {leaf(x) for x in was}
    for f in folder.iterdir():
        if f.name not in keep:
            f.unlink()
    r = random.Random(a.seed)
    st = CareerStore(home).load(name)[0]
    mine = list(getattr(s, "my_teams", None) or [])
    pages = [x for k, x in readyplan.plan(st, mine) if k in readyplan.PAGES] + ["/api/player?name=" + urllib.parse.quote(x[0]) for k, x in readyplan.plan(st, mine) if k in ("squad", "player")][:400]
    pages = [urllib.parse.quote(x, safe="/?=&%|+") for x in pages]
    del st
    p = Program(repo, home, work / "server.log")
    whole(p)
    say("opened again; the matches begin to arrive")
    w = Watch(p, pages, a.robots, a.seed)
    for k in range(first, last + 1):
        new = m[batch == k].dropna(subset=["t"])
        sources, times = new.source.tolist(), new.t.tolist()
        parts = bursts(times)
        kills = sorted(r.sample(range(len(parts)), min(a.kill, len(parts))))
        say(f"batch {k}: {len(new)} cards in {len(parts)} bursts over {times[-1] - times[0]:.0f} s" + (f", at a pace of {a.pace}" if a.pace != 1 else ""))
        t0, now = time.time(), time.time()
        for j, part in enumerate(parts):
            due = t0 + (times[part[0]] - times[0]) * a.pace
            while time.time() < due:
                time.sleep(0.05)
            for i in part:
                now = max(now + 0.01, time.time())
                put(sources[i], now)
            if j in kills:
                wait = r.uniform(0.5, 25) * min(1.0, max(a.pace, 0.2))
                time.sleep(wait)
                w.off = True
                left = p.kill()
                time.sleep(4)
                still = [x for x in left if _stat(x)]
                say(f"killed {wait:.0f} s after burst {j + 1}" + (f"; {len(still)} of its {len(left)} helpers still there 4 s later" if still else f"; its {len(left)} helpers ended by themselves"))
                if still:
                    w.wrong.append(("helpers left behind", len(still), ""))
                p.start()
                w.off = False
        end = time.time()
        total = len(was) + sum((batch <= k) & (batch >= first)) - sum(x not in set(m.source) for x in was)
        while not (w.in_at and w.in_at[-1][1] == total):
            time.sleep(0.1)
            if time.time() - end > 300:
                raise SystemExit(f"never in: {w.in_at[-1:]} of {total}")
        say(f"the last card in after {w.in_at[-1][0] - end:.1f} s (the career changed {len(w.in_at)} times so far)")
        if a.rest or k == last:
            while not (w.mine_at and w.mine_at[-1][1] == total):
                time.sleep(0.1)
            say(f"My team is new {w.mine_at[-1][0] - end:.1f} s after the last card")
            said = False
            while True:
                x = p.get("/api/warmup?detail=1")
                if x.get("ready") is not None and not x["busy"] and not said and x["total"]:
                    say(f"everything ready {time.time() - end:.1f} s after the last card ({x['ready']} s of getting ready; {x['done']} pages)")
                    said = True
                if x.get("ready") is not None and not x["busy"] and not x["background"]:
                    break
                time.sleep(0.5)
            say(f"everybody's page {time.time() - end:.1f} s after it; what failed: {x['failed'][:3]}")
            helping = [n for t, n in w.count if t > end]
            say(f"helpers at work after the last card, a look a second: {Counter(helping).most_common()}")
    w.over = True
    say(f"most memory, program and helpers: {w.most / 1024:.1f} GB; pages the robot opened: {dict(w.asked)}, the slowest {sorted(w.slow, reverse=True)[:4]}")
    listed = [x for x in p.get("/api/problems").get("items", []) if x.get("kind") != "scorecard"]
    say(f"wrong answers on the way: {len(w.wrong)} {w.wrong[:5]}; listed in Problems: {[(x.get('where'), str(x.get('what'))[:200]) for x in listed][:5]}")
    say(f"closed in {p.close():.1f} s")
    if a.quick:
        return
    out = work / "fresh.json"
    out.unlink(missing_ok=True)
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [os.environ.get("PYTHONPATH", ""), str(repo)])))
    subprocess.run([sys.executable, str(repo / "tools" / "deepcheck" / "batches.py"), "fresh", str(work / "fresh"), str(folder), str(out), str(source)], check=True, env=env)
    got = json.loads(out.read_text(encoding="utf-8"))
    KEEP.DIR = home / "kept"
    theirs = Path(got["file"])
    say(f"from nothing ready after {got['ready']} s; compared:", dict(compare(home / "kept" / theirs.name, theirs, open(work / "differs.txt", "a", encoding="utf-8"))))
    CA  # noqa: B018


def whole(p: Program, most: float = 3600) -> dict:
    """Waits until every page is ready, everyone else's too."""
    end = time.time() + most
    while time.time() < end:
        x = p.get("/api/warmup?detail=1")
        if x.get("ready") is not None and not x["busy"] and not x["background"]:
            time.sleep(1)
            y = p.get("/api/warmup?detail=1")
            if not y["busy"] and not y["background"]:
                return y
        time.sleep(0.5)
    raise SystemExit("not ready in time")


if __name__ == "__main__":
    main()
