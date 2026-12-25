"""Deep check 23 in the browser (25 December): a player, a side and a career named like a piece of a web page are only ever words, on every page and in what the charts say under the mouse."""

from __future__ import annotations

import pytest
from serverkit import FIXTURES, Live, chrome, make_pc

playwright = pytest.importorskip("playwright.sync_api")
NAME = "I <img src=x onerror=document.title='HIT'>"


def test_a_name_that_looks_like_a_page_is_only_a_name(tmp_path):
    from server.app import create_app
    files = []
    for k, f in enumerate(FIXTURES[:6]):
        t = f.read_text(encoding="utf-8", errors="replace")
        first = next(x for x in t.splitlines() if x[:1].isalpha() and x.endswith(("-", *"0123456789")) and "Innings" not in x and "  " in x)
        name = first.split("  ")[0]
        g = tmp_path / f.name
        g.write_text(t.replace(name.ljust(16), NAME + "  "), encoding="utf-8")
        files.append(g)
    store, folder, _ = make_pc(tmp_path, team="England", files=files)
    live = Live(create_app(store, watch_every=0))
    try:
        names = store.load("My career")[0].batting.player.tolist()
        assert any("<img" in str(n) for n in names), "the name was read as printed"
        with playwright.sync_playwright() as p:
            b = p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
            pg = b.new_page(viewport={"width": 1600, "height": 900})
            heard = 0
            mid = live.json("/api/matches")["matches"][0]["id"]
            for u in ("/", "/players", f"/matches/{mid}", f"/matches/{mid}?view=scorecard", "/leaders", "/leaders/records", "/players/" + NAME, "/insights", "/settings", "/inbox", "/teams", "/leaders/hall?tab=Player of the Match",
                      "/leaders/hall?tab=All-round matches", "/leaders/hall?tab=Batting duos", "/teams/leaders", "/teams/England?section=T20Is", "/teams/England?section=Tests"):
                pg.goto(live.url(u))
                pg.wait_for_timeout(700)
                assert pg.title() != "HIT" and pg.evaluate("document.querySelectorAll('img[src=x], img[onerror]').length") == 0, u
                said = 0
                for c in pg.locator("[data-chart] svg path").all()[:160]:          # (what each chart says under the mouse, bar by bar)
                    box = c.bounding_box()
                    if box and 6 < box["width"] < 900 and 6 < box["height"] < 60:
                        c.scroll_into_view_if_needed()
                        box = c.bounding_box()
                        pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                        pg.wait_for_timeout(30)
                        said += 1
                        if said > 40:
                            break
                heard += said
                assert pg.title() != "HIT", f"{u}: under the mouse"
            assert heard > 20
            b.close()
    finally:
        live.stop()
