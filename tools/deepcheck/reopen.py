"""Check 36: the program closed and opened again under pages that stay open. reopen.py OUT --made=SEED [--times=6] [--years=2] [--scale=0.5] [--shots] [--tabs=8] [--stay]

A made-up career on a site in a process of its own, a browser with eight pages open on it. Over and over: the program is stopped (by force every other time), stays away between a second and a
minute, sometimes comes back with new matches in its folder, and starts again at the same address. Every open page has to come round by itself, with nobody touching it: the note that the
program isn't running goes away, the page is whole and says what a fresh page says; what's typed or clicked while it's away says so, and works again after.

`--stay --tabs=50` (check 34): the program stays; fifty pages of every kind are open, new matches come in while all of them are asking, and each has to say in the end what a fresh page says.

OUT/reopen-SEED.jsonl: a line for each thing found."""

from __future__ import annotations

import json
import os
import random
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(Path(__file__).resolve().parent)]

import asread  # noqa: E402 - every text taken from a page is read as a person reads it

asread.patch()

SERVE = """import sys, uvicorn
from pathlib import Path
from ccstats.local import CareerStore
from server.app import create_app
if __name__ == "__main__":
    uvicorn.run(create_app(CareerStore(Path(sys.argv[1])), web=Path(sys.argv[2]), watch_every=1.0), host="127.0.0.1", port=int(sys.argv[3]), log_level="error", timeout_graceful_shutdown=2)
"""


def up(port: int, seconds: float = 90) -> bool:
    t0 = time.time()
    while time.time() - t0 < seconds:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except OSError:
            time.sleep(0.2)
    return False


def main() -> None:
    a = {k: v for k, v in (x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))}
    out = Path(next(x for x in sys.argv[1:] if not x.startswith("--"))).resolve()
    out.mkdir(parents=True, exist_ok=True)
    seed = int(a["made"])
    import makecareer as MC
    from ccstats.local import CareerStore, Watcher
    from playwright.sync_api import sync_playwright
    from serverkit import chrome
    rnd, work = random.Random(seed), Path(a.get("work", "work")).resolve() / f"reopen-{seed}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    mine = MC.make(seed, work / "all", years=int(a.get("years", 2)), scale=float(a.get("scale", 0.5)))["my_teams"]
    cards = sorted((work / "all").glob("*.txt"), key=lambda f: f.stat().st_mtime)
    held, game, home = cards[-30:], work / "Scorecards", work / "home"
    game.mkdir()
    for f in cards[:-30]:
        shutil.copy2(f, game)
    store = CareerStore(home)
    Watcher(store).create("Random", game)
    c, s = store.load("Random")
    s.my_teams, s.teams_asked = mine, True
    store.save_settings(s)
    (work / "serve.py").write_text(SERVE, encoding="utf-8")
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0))
        port = k.getsockname()[1]
    log = open(out / f"reopen-{seed}.jsonl", "w", encoding="utf-8")
    found = [0]

    def note(kind: str, what: str, where: str) -> None:
        found[0] += 1
        log.write(json.dumps(dict(kind=kind, what=what[:700], where=where), ensure_ascii=False) + "\n")
        log.flush()

    def begin():
        p = subprocess.Popen([sys.executable, str(work / "serve.py"), str(home), str(ROOT / "web" / "dist"), str(port)], cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT), "STATS_PACK_NUMBER_CHECK": "0"},
                             stdout=open(work / "server.txt", "ab"), stderr=subprocess.STDOUT)
        if not up(port):
            note("the program didn't start", (work / "server.txt").read_text(encoding="utf-8", errors="replace")[-600:], f"seed {seed}")
            raise SystemExit(1)
        return p

    def come_round(tabs, addresses, whole, t0, seconds, how) -> None:
        for k, pg in enumerate(tabs):
            try:
                pg.wait_for_function(whole, timeout=max(1000, (seconds - (time.time() - t0)) * 1000))
            except Exception:       # noqa: BLE001
                note("a page that never came round", pg.evaluate("document.body.innerText")[:500], f"{pg.url.split(str(port))[-1]} {how}")
                if "shots" in a:
                    pg.screenshot(path=str(out / f"stuck-{seed}-{k}.png"))

    def as_fresh(ctx, tabs, port, whole, words, round_) -> None:
        """Once it's ready again: every page as it stands says what the same page just opened says."""
        t1 = time.time()
        while time.time() - t1 < 240:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/warmup", timeout=30) as r:
                w = json.loads(r.read())
            if w.get("total") and not w.get("busy"):
                break
            time.sleep(1)
        time.sleep(6)
        fresh = ctx.new_page()
        for pg in tabs:
            u = pg.url.split(str(port), 1)[-1]
            fresh.goto(f"http://127.0.0.1:{port}{u}")
            fresh.wait_for_function(whole, timeout=120000)
            time.sleep(1.5)
            x, y = pg.evaluate(words), fresh.evaluate(words)
            if x != y and "/settings" not in u:
                d = next((i for i, (p_, q_) in enumerate(zip(x, y)) if p_ != q_), min(len(x), len(y)))
                note("an open page says something else than a fresh one", f"{x[max(0, d - 60): d + 120]!r} v {y[max(0, d - 60): d + 120]!r}", f"{u}, round {round_}")
                if u == "/":
                    how = "[innerWidth, document.body.dataset.ready, document.visibilityState, ...[...document.querySelectorAll('.ticker, .ticker .tk')].map((k) => `${k.style.display}/${k.dataset.fitHidden ?? ''}/${Math.round(k.getBoundingClientRect().right)}`)].join(' ')"
                    note("the strip", f"open {pg.evaluate(how)} v fresh {fresh.evaluate(how)}", f"round {round_}")
                if "shots" in a:
                    pg.screenshot(path=str(out / f"open-{seed}-{round_}-{tabs.index(pg)}.png"))
                    fresh.screenshot(path=str(out / f"fresh-{seed}-{round_}-{tabs.index(pg)}.png"))
        fresh.close()
    me = (mine or [c.matches.home.iloc[0]])[0]
    m = c.matches[(c.matches.home == me) | (c.matches.away == me)]
    q = lambda x: urllib.request.quote(str(x), safe="")          # noqa: E731
    who = c.batting[c.batting.team == me].player.value_counts().index[0]
    addresses = ["/", f"/players/{q(who)}", f"/matches/{q(m.match_id.iloc[-1])}", f"/teams?team={q(me)}", "/fixtures", "/leaders", "/insights", "/settings"]
    if int(a.get("tabs", 8)) > len(addresses):
        import pages as PG
        more = [u for u in PG.all_urls(c, mine) if u not in addresses]
        addresses += rnd.sample(more, min(len(more), int(a["tabs"]) - len(addresses)))
    stay = "stay" in a
    # (a drawing's words in one order: which of them is written first in it is nothing a reader sees)
    words = """(() => { const m = document.querySelector('main'); if (!m) return ''; const t = [...m.querySelectorAll('svg')].map((s) => [...s.querySelectorAll('text')].map((x) => x.textContent).sort().join('|'));
      const was = [...m.querySelectorAll('svg')].map((s) => [s, s.style.display]); was.forEach(([s]) => { s.style.display = 'none'; }); const out = m.innerText; was.forEach(([s, d]) => { s.style.display = d; }); return out.replace(/^Good (morning|afternoon|evening)/, 'Good day') + '\\n' + t.join('\\n'); })()"""
    whole = "document.body.dataset.ready === '1' && !/isn't running|not running|Reconnecting/i.test(document.body.innerText)"
    p = begin()
    with sync_playwright() as pw:
        b = pw.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
        ctx = b.new_context(viewport={"width": 1500, "height": 900})
        tabs = []
        for u in addresses:
            pg = ctx.new_page()
            pg.on("pageerror", lambda e, u=u: note("page error", str(e), u))
            pg.goto(f"http://127.0.0.1:{port}{u}")
            pg.wait_for_function(whole, timeout=120000)
            tabs.append(pg)
        for round_ in range(int(a.get("times", 6))):
            if stay:
                for f in held[:rnd.randint(1, 4)]:
                    shutil.copy2(f, game)
                    held.remove(f)
                away, force = 0, False
                time.sleep(4)
                come_round(tabs, addresses, whole, time.time(), 180, f"round {round_}")
                as_fresh(ctx, tabs, port, whole, words, round_)
                print(f"seed {seed} round {round_}: {found[0]} found", flush=True)
                continue
            force = round_ % 2 == 0
            if force:
                p.kill()
            else:
                p.send_signal(signal.SIGINT if os.name != "nt" else signal.CTRL_BREAK_EVENT)
            p.wait(timeout=60)
            away = rnd.choice((1, 4, 12, 40, 65))
            time.sleep(min(away, 12))
            # (a click on another page while it's away: it says so in words, never an empty page for ever)
            pg = tabs[1]
            if away >= 12:
                pg.bring_to_front()
                pg.evaluate("[...document.querySelectorAll('nav a')].find((x) => x.getAttribute('href') === '/players')?.click()")
                time.sleep(3)
                t = pg.evaluate("document.body.innerText")
                if not any(x in t for x in ("isn't running", "not running", "open it again", "Open it again", "Reconnecting", "can't be reached", "closed")):
                    note("nothing said while the program is away", t[:400], "/players")
                    if "shots" in a:
                        pg.screenshot(path=str(out / f"away-{round_}.png"))
            time.sleep(max(0, away - 12))
            if rnd.random() < 0.6 and held:
                for f in held[:rnd.randint(1, 4)]:
                    shutil.copy2(f, game)
                    held.remove(f)
            t0 = time.time()
            p = begin()
            come_round(tabs, addresses, whole, t0, 60, f"away {away} s, {'by force' if force else 'closed'}, round {round_}")
            as_fresh(ctx, tabs, port, whole, words, round_)
            pg = tabs[1]              # and it can be gone on with
            pg.bring_to_front()
            pg.evaluate("[...document.querySelectorAll('nav a')].find((x) => x.getAttribute('href') === '/')?.click()")
            try:
                pg.wait_for_function(whole + " && location.pathname === '/'", timeout=30000)
            except Exception:       # noqa: BLE001
                note("a click after it's back does nothing", pg.url, f"round {round_}")
            pg.goto(f"http://127.0.0.1:{port}{addresses[1]}")
            pg.wait_for_function(whole, timeout=120000)
            print(f"seed {seed} round {round_}: away {away} s, {'by force' if force else 'closed'}; {found[0]} found", flush=True)
        b.close()
    p.kill()
    p.wait()
    shutil.rmtree(work, ignore_errors=True)
    print("in all", found[0], "found")
    raise SystemExit(1 if found[0] else 0)


if __name__ == "__main__":
    main()
