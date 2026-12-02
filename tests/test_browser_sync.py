"""In a real browser: a page opened (a bookmark, a new tab) just as the game saves new scorecards opens as asked,
with the new matches in it; a page left open takes them in by itself and stays where it is. (The new site's version of
the old site's test, moved at the switch-over.) Skipped where Playwright and Chromium aren't installed."""
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from serverkit import Live, chrome  # noqa: E402
from test_real_names import card  # noqa: E402

from ccstats import local as L  # noqa: E402
from server.app import create_app  # noqa: E402

WEB = Path(__file__).parent.parent / "web" / "dist"
CHROME = chrome()
playwright = pytest.importorskip("playwright.sync_api")


@pytest.fixture
def site(tmp_path):
    assert (WEB / "index.html").is_file(), "web/dist is missing: run npm run build in web/"
    home, folder = tmp_path / "home", tmp_path / "Scorecards"
    folder.mkdir()
    (folder / "a.txt").write_text(card("T20", "Somerset", "Surrey", "T20 Blast", "4 Jul 2027"), encoding="utf-8")
    store = L.CareerStore(home)
    L.Watcher(store).create("Mine", folder)
    s = store.load_settings("Mine")[1]
    s.my_teams = ["Somerset"]
    store.save_settings(s)
    live = Live(create_app(store, web=WEB, watch_every=0.5))
    yield live, folder
    live.stop()


def matches(live) -> int:
    return live.json("/api/career")["matches"]


def wait_for(cond, seconds=30):
    t0 = time.time()
    while time.time() - t0 < seconds and not cond():
        time.sleep(0.25)
    return cond()


def test_pages_open_as_asked_while_new_matches_arrive(site):
    live, folder = site
    with playwright.sync_playwright() as pw:
        try:
            br = pw.chromium.launch(**({"executable_path": CHROME} if CHROME else {}), args=["--no-sandbox"])
        except Exception as e:  # noqa: BLE001 - no browser on this machine
            pytest.skip(f"no Chromium for Playwright: {e}")
        try:
            for n, page in enumerate(("fixtures", "leaders/records"), start=2):
                said: list[str] = []
                (folder / f"{n}.txt").write_text(card("T20", "Surrey", "Somerset", "T20 Blast", f"1{n} Jul 2027"),
                                                 encoding="utf-8")
                pg = br.new_page()        # opened at once, while the new scorecard is being read
                pg.on("pageerror", lambda e: said.append(str(e)))
                pg.on("console", lambda m: said.append(m.text) if m.type == "error" else None)
                pg.goto(live.url(f"/{page}"), wait_until="networkidle", timeout=120000)
                pg.wait_for_selector("body[data-ready='1']", timeout=60000)
                assert pg.url.rstrip("/").endswith(page), pg.url      # not sent to My team
                assert wait_for(lambda: matches(live) == n), matches(live)   # the new match is in the career
                pg.reload(wait_until="networkidle")
                pg.wait_for_selector("body[data-ready='1']", timeout=60000)
                assert pg.url.rstrip("/").endswith(page), pg.url
                assert said == [], said
                pg.close()
            pg = br.new_page()
            pg.goto(live.url("/seasons/honours"), wait_until="networkidle", timeout=120000)
            pg.wait_for_selector("body[data-ready='1']", timeout=60000)
            (folder / "open.txt").write_text(card("T20", "Somerset", "Surrey", "T20 Blast", "25 Jul 2027"),
                                             encoding="utf-8")
            assert wait_for(lambda: matches(live) == 4), matches(live)
            pg.wait_for_selector(".toast", timeout=30000)            # the open page is told
            assert "1 new match" in pg.inner_text(".toasts")
            assert pg.url.rstrip("/").endswith("seasons/honours"), pg.url   # and stays where it is
        finally:
            br.close()
