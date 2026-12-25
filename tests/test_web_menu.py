"""The menu on the left fills the window from top to bottom, whatever the window's shape (24 December, the owner of their own PC: "it should run full but it cuts a bit short"). At Windows'
own 125% and 150% sizes its last entries were cut off, and in a tall window it stopped three quarters of the way down. No test had looked at a short window: they all had one 900 high or more."""

from __future__ import annotations

import json

import pytest

from server.app import create_app
from serverkit import Live, make_pc
from test_web import WEB
from test_web_program import browser  # noqa: F401 - (a fixture)

LOOK = """() => {
  const list = document.querySelector('.rail-list'), z = parseFloat(getComputedStyle(document.documentElement).zoom), kids = [...list.children].map((e) => e.getBoundingClientRect());
  const navs = [...list.querySelectorAll('a.nav')];
  return { over: list.scrollHeight - list.clientHeight, end: innerHeight - kids.at(-1).bottom, last: innerHeight - navs.at(-1).getBoundingClientRect().bottom, rail: document.querySelector('.rail').getBoundingClientRect().bottom,
           near: Math.min(...kids.slice(1).map((k, i) => k.top - kids[i].bottom)), words: parseFloat(getComputedStyle(navs[0]).fontSize) * z, cut: navs.filter((n) => { const r = document.createRange(); r.selectNodeContents([...n.childNodes].find((c) => c.nodeType === 3)); return r.getBoundingClientRect().width > n.getBoundingClientRect().width; }).map((n) => n.textContent),
           at: navs.map((n) => Math.round(n.getBoundingClientRect().top)),
           marks: [...list.querySelectorAll('.badge')].map((b) => [b.textContent, b.getBoundingClientRect(), b.closest('a.nav').getBoundingClientRect()]).map(([t, b, n]) => [t, b.left >= n.left && b.right <= n.right + 0.5 && b.top >= n.top - 0.5 && b.bottom <= n.bottom]) };
}"""
# (a 1080 screen at Windows' 100%, 125%, 150% and 175%, with the browser's own bars and without; a laptop; a big screen)
WINDOWS = [(1920, 1080), (1920, 945), (1536, 864), (1536, 730), (1280, 720), (1280, 595), (1097, 617), (1366, 650), (2560, 1300), (3840, 2000)]


@pytest.mark.parametrize("size", [90, 100, 80, 70])
def test_the_menu_fills_the_window_and_none_of_it_is_cut(browser, tmp_path, size):          # noqa: F811
    store, _, _ = make_pc(tmp_path, n=6, team="England")
    live = Live(create_app(store, web=WEB, watch_every=0))
    pg, busy = browser.new_page(), [True]
    pg.route("**/api/program", lambda r: r.fulfill(response=(x := r.fetch()), body=json.dumps(dict(x.json(), size=size, tour_done=True, updated=True))))
    pg.route("**/api/inbox", lambda r: r.fulfill(response=(x := r.fetch()), body=json.dumps(dict(x.json(), unread=120))))          # ("99+", the widest count there is)
    pg.route("**/api/warmup*", lambda r: r.fulfill(json=dict(done=45, total=100, busy=busy[0], background=False)))
    pg.route("**/api/events*", lambda r: r.fulfill(content_type="text/event-stream", body='data: {"type":"checked","at":1798129000,"folders":1}\n\n'))

    def looked(ready: bool) -> dict:
        pg.goto(live.url("/settings"))
        pg.wait_for_selector(".rail .watch", timeout=60000)
        pg.wait_for_selector(".rail .badge:has-text('99+')", timeout=60000)
        pg.wait_for_selector(".rail .ready", state="attached" if ready else "detached", timeout=60000)
        # (the size picked, or as much as the page is made smaller to fit a window under 1,280 across: web/src/zoom.ts)
        pg.wait_for_function(f"((z) => z === {size / 100:g} || (z < {size / 100:g} && Math.abs(z * 1280 - innerWidth) < 20))(parseFloat(getComputedStyle(document.documentElement).zoom))")
        return pg.evaluate(LOOK)
    try:
        wrong = []
        for w, h in WINDOWS:
            pg.set_viewport_size({"width": w, "height": h})
            busy[0] = True
            x = looked(True)
            busy[0] = False
            y = looked(False)
            for how, v in (("getting ready", x), ("ready", y)):
                if v["over"] > 0 or v["cut"] or v["words"] < 12 or v["near"] < 0.5 or not 0 <= v["end"] <= 24 or v["last"] > max(140, 0.12 * h) or v["rail"] < h - 0.6 or v["marks"] != [["99+", True], ["new", True]]:
                    wrong.append((w, h, how, {k: a for k, a in v.items() if k != "at"}))
            if x["at"] != y["at"]:
                wrong.append((w, h, "moved when the bar went", x["at"], y["at"]))
        assert not wrong, json.dumps(wrong)[:3000]
    finally:
        pg.close()
        live.stop()
