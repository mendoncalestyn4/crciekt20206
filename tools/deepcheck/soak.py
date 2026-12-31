"""The deep check's week-long run (design/DEEP_CHECK_PLAN.md, check 13): the site run as the program runs it, for days,
on a career made from a copy of a save's scorecards with the newest ones held back. They arrive as they do when you
play: a few matches in a row (a burst of 2 to 8, a quarter to a whole minute apart, some saved in two halves as the
game sometimes does), then a break of half an hour to an hour. A robot browses like a person (a browser going from page
to page with pauses, scrolling, opening tabs and links), and every three hours a ten-minute flood asks the server for
every page it has seen, three at a time, as fast as it answers (check 17). Everything is written down: errors in the
browser, server errors, pages that never came, how long each took, how long each new match took to be in, how long the
site took to be ready again after each burst, and the server's memory, threads and open files every minute.

It picks up where it was after a restart (its state is in <work>/state.json), so the check-ins only start it again.

    python -I tools/deepcheck/soak.py --cards <scorecards dir> --work <work dir> --web web/dist
        [--hold 1200] [--every 45] [--hours 150]
    python tools/deepcheck/soak.py --made 69001 --out out --work <work dir> --web web/dist --hours 5.4 --every 20      (a made-up career, on GitHub's machines; comes back with a fault when it found one)

Read <work>/summary.json for how it's going. Pass: no errors of any kind, every match in within two minutes, ready
again within ten minutes of each burst, pages fast once ready, memory and page times on the last day like the first."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from pathlib import Path

REPO = Path(os.environ.get("REPO", Path(__file__).resolve().parents[2]))
sys.path[:0] = [str(REPO), str(REPO / "tests"), str(Path(__file__).resolve().parent)]
import asread  # noqa: E402 - every text taken from a page is read as a person reads it

asread.patch()

BAD = re.compile(r".{0,40}\b(?:NaN|undefined|Infinity|Couldn't be worked out|Something went wrong|Traceback)\b.{0,40}")
MY_TEAMS = ["England", "Gujarat Titans", "Titans"]


def now() -> float:
    return time.time()


class Log:
    """The run's notebook: a line a minute (log.jsonl), every problem (problems.jsonl) and the summary (summary.json)."""

    def __init__(self, work: Path, state: dict):
        self.work, self.state = work, state
        self.lock = threading.Lock()
        self.problems: list = []
        self.seen: set = set()
        self.pages = deque(maxlen=5000)       # (when, url, seconds)
        self.api = deque(maxlen=20000)        # (when, path, seconds, status)
        self.cards = []                        # (card, seconds to be in)
        self.ready = []                        # after each burst: how long until the site said ready again
        self.minutes = 0

    def problem(self, kind: str, where: str, what: str) -> None:
        key = (kind, where[:80], what[:120])
        with self.lock:
            self.state.setdefault("problem_count", 0)
            self.state["problem_count"] += 1
            if key in self.seen:
                return
            self.seen.add(key)
            row = dict(at=time.strftime("%Y-%m-%d %H:%M:%S"), kind=kind, where=where[:200], what=what[:600])
            self.problems.append(row)
            with open(self.work / "problems.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")

    def minute(self, row: dict) -> None:
        with open(self.work / "log.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")


def proc_status() -> dict:
    out = {}
    try:
        for line in open("/proc/self/status"):
            if line.startswith(("VmRSS:", "Threads:")):
                k, v = line.split(":", 1)
                out[k] = int(v.split()[0])
        out["fds"] = len(os.listdir("/proc/self/fd"))
    except OSError:
        pass
    return dict(rss_mb=round(out.get("VmRSS", 0) / 1024), threads=out.get("Threads", 0), fds=out.get("fds", 0))


def make_career(cards_dir: Path, work: Path, hold: int, state: dict) -> None:
    """The career from every card but the newest `hold`, as the program makes one, your teams picked."""
    from ccstats.local import CareerStore, Watcher
    home, game = work / "home", work / "game"
    shutil.rmtree(home, ignore_errors=True)
    shutil.rmtree(game, ignore_errors=True)
    game.mkdir(parents=True)
    cards = sorted(cards_dir.glob("*.txt"), key=lambda f: (f.stat().st_mtime, f.name))
    held = cards[-hold:] if hold else []
    for f in cards[:len(cards) - len(held)]:
        shutil.copy2(f, game / f.name)
    t = now()
    store = CareerStore(home)
    Watcher(store).create("Soak", game)
    _, s = store.load_settings("Soak")
    s.my_teams = MY_TEAMS
    s.teams_asked = True
    store.save_settings(s)
    state.update(made=True, held=[str(f) for f in held], next=0, made_in=round(now() - t), cards=len(cards),
                 elapsed=0.0, starts=0, problem_count=0)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards")
    ap.add_argument("--made", type=int, help="a made-up career of this seed instead of cards")
    ap.add_argument("--years", type=int, default=8)
    ap.add_argument("--scale", type=float, default=2.0)
    ap.add_argument("--out", help="where the notebook goes at the end")
    ap.add_argument("--work", required=True)
    ap.add_argument("--web", required=True)
    ap.add_argument("--hold", type=int, default=1200)
    ap.add_argument("--every", type=float, default=45, help="minutes between bursts of new matches, on average")
    ap.add_argument("--flood-every", type=float, default=180, help="minutes between floods")
    ap.add_argument("--flood-for", type=float, default=10, help="minutes each flood lasts")
    ap.add_argument("--hours", type=float, default=150)
    a = ap.parse_args()
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    sf = work / "state.json"
    state = json.loads(sf.read_text(encoding="utf-8")) if sf.is_file() else {}

    def save_state():
        tmp = sf.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
        os.replace(tmp, sf)
    if a.made and not state.get("made"):
        import makecareer as MC
        MY_TEAMS[:] = MC.make(a.made, work / "cards", years=a.years, scale=a.scale)["my_teams"]
        a.cards = work / "cards"
    if not state.get("made"):
        make_career(Path(a.cards), work, a.hold, state)
        save_state()
    state["starts"] = state.get("starts", 0) + 1
    save_state()
    log = Log(work, state)
    if (work / "problems.jsonl").is_file():
        for line in open(work / "problems.jsonl", encoding="utf-8"):
            try:
                r = json.loads(line)
                log.problems.append(r)
                log.seen.add((r["kind"], r["where"][:80], r["what"][:120]))
            except ValueError:
                pass

    from playwright.sync_api import sync_playwright
    from serverkit import Live, chrome
    from server.app import create_app
    from ccstats.local import CareerStore
    import pages as PG

    from snap import own_pages
    live = Live(create_app(CareerStore(work / "home"), web=own_pages(Path(a.web), work / "dist"), watch_every=2))
    site = live.app.state.site
    game = work / "game"
    stop = threading.Event()
    started = now()
    elapsed0 = state.get("elapsed", 0.0)
    api_seen: list = []
    api_lock = threading.Lock()

    def matches_now() -> int:
        c = site.career()
        return 0 if c is None else len(c.matches)

    flood = threading.Event()        # set while a flood is on

    def warm_now() -> dict:
        try:
            return live.json("/api/warmup")
        except Exception:  # noqa: BLE001
            return {}

    def getting_ready() -> bool:
        """The site is getting ready: busy, or not yet started on it (just after a start, before the getting-ready
        has its plan, /api/warmup says 0 of 0 and not busy: a page then was judged as on a ready site)."""
        w = warm_now()
        return bool(w.get("busy")) or not w.get("total")

    # ---- the new matches, in bursts, as when you play a few matches in a row
    def add_one(src: Path, rnd: random.Random) -> None:
        before = matches_now()
        t0 = now()
        try:
            if rnd.random() < 0.2:      # saved in two halves, the second a moment later
                data = src.read_bytes()
                (game / src.name).write_bytes(data[: len(data) // 2])
                time.sleep(1.5)
                (game / src.name).write_bytes(data)
                at = src.stat().st_mtime          # (stamped like the cards around it: a card of 2028 saved "in 2026" looked left over from an earlier playthrough, and was set aside as it should be)
                os.utime(game / src.name, (at, at))
            else:
                shutil.copy2(src, game / src.name)
        except OSError as e:
            log.problem("feeder", src.name, repr(e))
        while matches_now() == before and now() - t0 < 300 and not stop.is_set():
            time.sleep(1)
        took = round(now() - t0, 1)
        log.cards.append((src.name, took))
        if matches_now() == before:
            log.problem("new match not in", src.name, f"not in the career after {took} s (matches {before})")
        elif took > 120:
            log.problem("new match slow", src.name, f"{took} s to be in")

    def feeder():
        rnd = random.Random(state.get("next", 0))
        while not stop.is_set():
            held = state.get("held", [])
            if state.get("next", 0) >= len(held):
                stop.wait(60)
                continue
            stop.wait(rnd.uniform(a.every * 60 * 2 / 3, a.every * 60 * 4 / 3))
            if stop.is_set():
                return
            n = rnd.randint(2, 8)
            flooded = flood.is_set()
            for j in range(n):
                k = state.get("next", 0)
                if k >= len(held) or stop.is_set():
                    break
                if j:
                    stop.wait(rnd.uniform(15, 60))
                add_one(Path(held[k]), rnd)
                state["next"] = k + 1
                save_state()
            # how long until the site says ready again
            t0 = now()
            while not stop.is_set() and now() - t0 < 1800:
                w = warm_now()
                flooded = flooded or flood.is_set()
                if w and not w.get("busy"):
                    break
                time.sleep(2)
            took = round(now() - t0, 1)
            log.ready.append(dict(at=time.strftime("%Y-%m-%d %H:%M"), cards=n, seconds=took, flood=flooded))
            if took > 600 and not flooded:
                log.problem("ready slow after new matches", f"{n} new matches", f"{took} s to be ready again")

    # ---- every few hours, a flood: the server asked for every page it has seen, three at a time, flat out
    def hammer(seed: int):
        rnd = random.Random(seed)
        while not stop.is_set():
            if not flood.is_set():
                stop.wait(5)
                continue
            with api_lock:
                path = rnd.choice(api_seen) if api_seen else "/api/myteam"
            t0 = now()
            status = 0
            try:
                # (the path as the browser asked for it, already in web form: never quoted twice)
                with urllib.request.urlopen(f"http://127.0.0.1:{live.port}{path}", timeout=300) as r:
                    status = r.status
                    r.read()
            except urllib.error.HTTPError as e:
                status = e.code
            except Exception as e:  # noqa: BLE001
                log.problem("api failed", path, repr(e)[:300])
            took = now() - t0
            log.api.append((now(), path, took, status))
            if status >= 500:
                log.problem("server error", path, f"status {status}")
            stop.wait(rnd.uniform(0.2, 2.0))

    def flooder():
        while not stop.is_set():
            stop.wait(a.flood_every * 60)
            if stop.is_set():
                return
            flood.set()
            state["floods"] = state.get("floods", 0) + 1
            stop.wait(a.flood_for * 60)
            flood.clear()

    # ---- a line a minute
    def monitor():
        while not stop.is_set():
            stop.wait(60)
            w = warm_now()
            recent = [x for x in list(log.pages) if x[0] > now() - 600]
            api_recent = [x for x in list(log.api) if x[0] > now() - 600]
            pts = sorted(x[2] for x in recent)
            ats = sorted(x[2] for x in api_recent)
            row = dict(at=time.strftime("%Y-%m-%d %H:%M"), hours=round((elapsed0 + now() - started) / 3600, 2),
                       matches=matches_now(), arrived=state.get("next", 0), warm=w, **proc_status(),
                       pages_10min=len(pts), page_p50=round(pts[len(pts) // 2], 2) if pts else None,
                       page_p95=round(pts[int(len(pts) * .95)], 2) if pts else None, api_10min=len(ats),
                       api_p95=round(ats[int(len(ats) * .95)], 2) if ats else None,
                       problems=state.get("problem_count", 0), flood=flood.is_set(), floods=state.get("floods", 0))
            log.minute(row)
            state["elapsed"] = elapsed0 + now() - started
            save_state()
            summary = dict(row, started_runs=state.get("starts"), made_in=state.get("made_in"),
                           cards_in=len(log.cards), slowest_cards=sorted(log.cards, key=lambda x: -x[1])[:5],
                           ready_after_bursts=log.ready[-20:],
                           slowest_ready=sorted(log.ready, key=lambda x: -x["seconds"])[:5],
                           problems_listed=log.problems[-30:], problem_kinds=sorted({p["kind"] for p in log.problems}))
            (work / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
            if state["elapsed"] >= a.hours * 3600:
                stop.set()

    threads = [threading.Thread(target=feeder, daemon=True), threading.Thread(target=monitor, daemon=True),
               threading.Thread(target=flooder, daemon=True)]
    threads += [threading.Thread(target=hammer, args=(i,), daemon=True) for i in range(3)]
    for t in threads:
        t.start()

    # ---- the robot in the browser
    rnd = random.Random(1000 + state.get("starts", 0))
    urls: list = []
    urls_at = 0.0
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
        pg = b.new_page(viewport={"width": 1600, "height": 900})
        here = [""]
        pg.on("console", lambda m: log.problem("browser error", here[0], m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: log.problem("page error", here[0], str(e)))

        def seen(r):
            if "/api/" in r.url and not any(x in r.url for x in ("/api/events", "/api/warmup", "/api/health")):
                path = "/api/" + r.url.split("/api/", 1)[1]
                with api_lock:
                    if path not in api_seen:
                        api_seen.append(path)
                        if len(api_seen) > 3000:
                            api_seen.pop(rnd.randrange(len(api_seen)))
            if "/api/" in r.url and r.status >= 500:
                log.problem("server error", here[0], f"{r.status} {r.url.split('/api/')[-1][:120]}")
        pg.on("response", seen)

        def look(pg, u: str, took: float, busy: bool) -> None:
            """A page that came: its words and how long it took, judged by what the site was doing meanwhile."""
            if flood.is_set():
                if took > 120:
                    log.problem("page slow in a flood", u, f"{took:.1f} s")
            elif busy:
                if took > 60:
                    log.problem("page slow while getting ready", u, f"{took:.1f} s")
            elif took > 15:
                log.problem("page slow", u, f"{took:.1f} s")
            txt = pg.evaluate("document.querySelector('main')?.innerText ?? ''")
            for mt in BAD.finditer(txt):
                log.problem("page words", u, mt.group(0))
            if not txt.strip():
                log.problem("page empty", u, "nothing in it")
        while not stop.is_set():
            if now() - urls_at > 1800 or not urls:       # the pages again every half hour, as the career grows
                try:
                    c = site.career()
                    urls = PG.all_urls(c, site.my_teams(c)) if c is not None else ["/"]
                    m = c.matches
                    urls += [f"/matches/{x}" for x in m.match_id.sample(min(40, len(m)), random_state=rnd.randrange(10**6))]
                    pl = c.batting.player.drop_duplicates()
                    urls += [f"/players/{x}" for x in pl.sample(min(40, len(pl)), random_state=rnd.randrange(10**6))]
                except Exception as e:  # noqa: BLE001
                    log.problem("robot", "page list", repr(e))
                    urls = ["/"]
                urls_at = now()
            u = rnd.choice(urls)
            here[0] = u
            busy = getting_ready()
            t0 = now()
            try:
                pg.goto(live.url(u), timeout=120000)
                pg.wait_for_function("document.body.dataset.ready === '1'", timeout=180000)
                took = now() - t0
                log.pages.append((now(), u, took))
                look(pg, u, took, busy)
                r = rnd.random()
                if r < 0.3:
                    pg.mouse.wheel(0, rnd.choice([800, 2000, 6000]))
                elif r < 0.55:
                    # a tab or a link on the page, as a person would click
                    links = pg.evaluate("""[...document.querySelectorAll('main a[href^="/"], main [role=tab]')]
                                           .map((e, i) => i).slice(0, 400)""")
                    if links:
                        i = rnd.choice(links)
                        el = pg.locator('main a[href^="/"], main [role=tab]').nth(i)
                        busy = getting_ready()
                        t0 = now()
                        try:
                            el.click(timeout=15000)
                        except Exception:  # noqa: BLE001 - (the page drew itself anew with a match just in, and that link went: a person would click the next)
                            continue
                        pg.wait_for_function("document.body.dataset.ready === '1'", timeout=180000)
                        here[0] = pg.url.split(str(live.port), 1)[-1]
                        took = now() - t0
                        log.pages.append((now(), here[0], took))
                        look(pg, here[0], took, busy)
            except Exception as e:  # noqa: BLE001
                log.problem("page never came", here[0], str(e).splitlines()[0][:300])
            stop.wait(rnd.uniform(2.0, 15.0))
        b.close()
    live.stop()
    state["elapsed"] = elapsed0 + now() - started
    state["finished"] = state["elapsed"] >= a.hours * 3600
    save_state()
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        for f in ("summary.json", "problems.jsonl", "log.jsonl"):
            if (work / f).is_file():
                shutil.copy2(work / f, out / f"soak-{a.made}-{f}")
        print(state.get("problem_count", 0), "problems;", (out / f"soak-{a.made}-summary.json").read_text(encoding="utf-8")[-3000:])
        if log.problems:
            raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - written down for the check-in, then out
        Path(sys.argv[sys.argv.index("--work") + 1], "crash.txt").write_text(traceback.format_exc(), encoding="utf-8")
        raise
