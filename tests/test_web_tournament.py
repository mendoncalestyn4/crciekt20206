"""The tournament view and the player filters in a real browser (your request of 1 December): the Tournament tab opens
every part, a single series shows its own; on the player page two series ticked count both, an opponent narrows them,
and Clear filters goes back to everything. No browser errors, and everything fits."""

from __future__ import annotations

import pytest

from serverkit import FIXTURES, LATEST, Live, make_pc
from server.app import create_app
from test_web import FIT, WEB
from test_web_stage5 import browser, opened  # noqa: F401  (the shared browser)


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    store, _, _ = make_pc(tmp_path_factory.mktemp("tour"), team="India", files=[f for f in FIXTURES if f not in LATEST])
    store.save_preference("tour_done", True)
    s = Live(create_app(store, web=WEB, watch_every=0))
    yield s
    s.stop()


def test_the_tournament_tab(browser, live):  # noqa: F811
    pg, said = opened(browser, live, "/seasons?event=Indian Premier League&season=2026")
    try:
        pg.click("button:has-text('Tournament')")
        pg.wait_for_selector("text=The best of the tournament", timeout=60000)
        for title in ("Every team ranked", "Who's batting best", "Who's bowling best", "The best openers",
                      "The best batting pairs", "The best bowling pairs"):
            assert pg.locator(f".tl:has-text(\"{title}\")").count() == 1, title
        assert "Player of the tournament" in pg.inner_text("body") and "S Gill & S Sudharsan" in pg.inner_text("body")
        assert "tab=Tournament" in pg.url
        assert pg.evaluate(f"(\n{FIT}\n)()") == []
        pg.click("button:has-text('Tables, brackets and series')")
        pg.wait_for_selector("text=Knockouts", timeout=60000)
        assert said == [], said
    finally:
        pg.close()


def test_one_series_at_a_glance(browser, live):  # noqa: F811
    pg, said = opened(browser, live, "/seasons?event=ODIs (bilateral series)&season=2026")
    try:
        pg.wait_for_selector("text=The best of the series", timeout=60000)
        assert "Player of the series" in pg.inner_text("body")
        assert pg.evaluate(f"(\n{FIT}\n)()") == [] and said == [], said
    finally:
        pg.close()


def test_the_player_filters(browser, live):  # noqa: F811
    pg, said = opened(browser, live, "/players/S Gill")
    try:
        assert pg.locator("text=Their record with these filters").count() == 0
        for n in (0, 1):     # tick two series (each tick goes into the page's address)
            if pg.locator(".dropmenu").count() == 0:
                pg.click(".drop:has(.droplab:text-is('Series')) .dropbtn")
            pg.locator(".dropmenu input[type=checkbox]").nth(n).click()
            pg.wait_for_function(f"(new URL(location.href).searchParams.get('series') || '').split('|').filter(Boolean).length === {n + 1}",
                                 timeout=60000)
        pg.keyboard.press("Escape")
        pg.wait_for_selector("text=Their record with these filters", timeout=60000)
        pg.wait_for_selector("text=Series by series", timeout=60000)
        assert pg.locator(".t:has(.tl:has-text('Their record with these filters')) tbody tr").count() >= 4
        pg.click(".drop:has(.droplab:text-is('Opponent')) .dropbtn")
        pg.click(".dropmenu .droprow button:has-text('West Indies')")
        pg.wait_for_selector("text=against West Indies", timeout=60000)
        assert pg.evaluate(f"(\n{FIT}\n)()") == []
        pg.click("button:has-text('Clear filters')")
        pg.wait_for_function("!document.body.innerText.includes('Their record with these filters')", timeout=60000)
        assert "series=" not in pg.url and "opps=" not in pg.url
        assert said == [], said
    finally:
        pg.close()
