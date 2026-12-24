"""How long every page takes to be whole on the screen, opened the way it's opened from the menu: in the browser, on a site that has got itself ready.

    python tools/open_times.py <home> <pages.json> <out.json> [rounds]

<home>: the site's folder with a career in it (a copy is used). <pages.json>: the pages' addresses, a list or the keys of what tools/page_times.py found. Each page is opened from another one (My team
in between), and timed from the click until all its numbers are there (`shown`) and until it has also been fitted and every chart drawn (`whole`); the middle one of the rounds counts."""

from __future__ import annotations

import json
import os
import shutil
import statistics
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(os.environ.get("FIXED_REPO") or Path(__file__).resolve().parents[1])
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

GO = """(p) => new Promise((done) => {
  const t0 = performance.now(); let shown = 0, began = false;
  delete document.body.dataset.ready;
  history.pushState({}, "", p); dispatchEvent(new PopStateEvent("popstate", {state: {}}));
  const look = () => {
    const now = performance.now() - t0, busy = (window.fetchingNow?.() ?? 0) > 0;
    began ||= busy || now > 40;
    if (!shown && began && !busy && document.querySelector(".t, table, .empty") && !document.querySelector(".skel, .loading")) shown = now;
    if (document.body.dataset.ready === "1") return done([shown || now, now, document.querySelectorAll("*").length]);
    if (now > 60000) return done([shown, null, 0]);
    requestAnimationFrame(look);
  };
  requestAnimationFrame(look);
})"""


def main() -> None:
    home, pages, out = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3])
    rounds = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    pages = [p for p in pages if p not in ("/",)] + ["/"]
    from playwright.sync_api import sync_playwright
    from serverkit import Live, chrome

    from ccstats.local import CareerStore
    from server.app import create_app
    work = Path(tempfile.mkdtemp(prefix="open_times"))
    try:
        shutil.copytree(home, work / "home")
        live = Live(create_app(CareerStore(work / "home"), web=ROOT / "web" / "dist", watch_every=2.0))
        t = time.time()
        while True:
            w = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{live.port}/api/warmup?detail=1", timeout=600).read())
            if w.get("ready") is not None and not w["busy"] and not w.get("background"):
                break
            time.sleep(0.3)
        print("the site ready after", round(time.time() - t, 1), "s", flush=True)
        got: dict = {p: [] for p in pages}
        errors: list = []
        with sync_playwright() as pw:
            b = pw.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
            pg = b.new_page(viewport={"width": 1440, "height": 900})
            pg.on("pageerror", lambda e: errors.append(str(e)[:300]))
            pg.goto(f"http://127.0.0.1:{live.port}/", timeout=120000)
            pg.wait_for_function("document.body.dataset.ready === '1'", timeout=120000)
            for k in range(rounds):
                for p in pages:
                    pg.evaluate(GO, "/players" if p == "/" else "/")
                    got[p].append(pg.evaluate(GO, p))
                print("round", k + 1, "done", round(time.time() - t, 1), "s", flush=True)
            b.close()
        live.stop()
        mid = lambda p, i: None if any(x[i] is None for x in got[p]) else round(statistics.median(x[i] for x in got[p]) / 1000, 3)   # noqa: E731
        res = {p: dict(shown=mid(p, 0), whole=mid(p, 1), parts=got[p][-1][2]) for p in pages}
        out.write_text(json.dumps(dict(pages=res, errors=errors), indent=0))
        slow = sorted(((v["whole"] if v["whole"] is not None else 999, v["shown"], p) for p, v in res.items()), reverse=True)
        print(len(res), "pages; errors:", errors[:5])
        for w_, s_, p in slow[:60]:
            print(f"{w_:7.2f} {s_ or 0:7.2f}  {p}")
        print("middle", statistics.median(x[0] for x in slow))
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
