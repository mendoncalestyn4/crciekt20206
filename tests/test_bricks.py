"""How a page's tiles are laid (web/src/bricks.ts; the owner, 23 December: "too much space"): neat lines when the tiles beside each other end near
enough together, exactly as the page's grid puts them, and bricks when one would stand half empty beside a long one. The sums are the page's own
(window.placeBricks), asked in a browser."""

from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

GAP, SNAP = 16, 160


@pytest.fixture(scope="module")
def place():
    """The built site's own sums (no server: its files are handed to the browser as they are)."""
    pytest.importorskip("playwright")
    import mimetypes

    from playwright.sync_api import sync_playwright

    from serverkit import chrome
    dist = HERE.parent / "web" / "dist"

    def hand(route):
        name = route.request.url.split("http://site.test/", 1)[1].split("?")[0]
        f = dist / name if name and (dist / name).is_file() else None if name.startswith("api/") else dist / "index.html"
        route.fulfill(status=404) if f is None else route.fulfill(body=f.read_bytes(), content_type=mimetypes.guess_type(f.name)[0] or "text/html")
    with sync_playwright() as p:
        br = p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
        pg = br.new_page()
        pg.route("http://site.test/**", hand)
        pg.goto("http://site.test/")
        pg.wait_for_function("window.placeBricks !== undefined")

        def ask(tiles, at=None, was=(), wide=False):
            kids = [dict(span=t[0], high=t[1], lines=t[2] if len(t) > 2 else 1, can=True, at=(at or [-1] * len(tiles))[i], was=i in was) for i, t in enumerate(tiles)]
            return [(r["col"], r["top"], r["more"]) + ((r["wide"],) if wide else ()) for r in pg.evaluate("(k) => window.placeBricks(k)", kids)]
        yield ask
        br.close()


def as_the_grid(tiles):
    """The same tiles as the page's grid puts them: line by line, each as tall as its tallest."""
    out, at, top, line = [], 0, 0, []

    def end():
        nonlocal top, line
        if line:
            high = max(t[1] for _, t in line)
            out.extend((c, top, high - t[1]) for c, t in line)
            top += high + GAP
        line = []
    for t in tiles:
        if at + t[0] > 12:
            end()
            at = 0
        line.append((at, t))
        at += t[0]
    end()
    return out


def test_near_enough_together_is_the_grid_as_before(place):
    rnd = random.Random(3)
    for _ in range(300):
        tiles, base = [], rnd.randint(150, 900)
        for _ in range(rnd.randint(1, 9)):
            spans = rnd.choice([[12], [6, 6], [4, 4, 4], [8, 4], [7, 5], [3, 3, 6]])
            tiles += [(s, base + rnd.randint(0, SNAP)) for s in spans]
        assert place(tiles) == as_the_grid(tiles), tiles


def test_a_short_tile_never_leaves_a_hole_the_next_one_fits(place):
    # marks (8 wide, long) beside who to bring in (4, short): the next narrow one goes under it, and ends level when it nearly does
    assert place([(8, 1100), (4, 400), (4, 600)]) == [(0, 0, 0), (8, 0, 0), (8, 416, 84)]
    # and when it doesn't fit there it starts a line of its own, the short one left as tall as it is
    assert place([(8, 1100), (4, 400), (12, 200)]) == [(0, 0, 0), (8, 0, 0), (0, 1116, 0)]
    # halves: the third goes under the shorter of the two, and the fourth under it when that's still the shorter side; the last ends level
    assert place([(6, 300), (6, 900), (6, 300), (6, 200)]) == [(0, 0, 0), (6, 0, 0), (0, 316, 0), (0, 632, 68)]


def test_a_tile_with_nothing_beside_it_takes_the_whole_line(place):
    """Found on 23 December: the last of eleven charts, a third squad, "Team leaders" for an odd number of sides: half a page of nothing beside each."""
    whole = lambda tiles, **k: [x[3] for x in place(tiles, wide=True, **k)]        # noqa: E731
    assert whole([(6, 300), (6, 310), (6, 300)]) == [False, False, True]
    assert whole([(6, 300), (12, 200), (6, 300), (6, 290)]) == [True, False, False, False]            # (alone because the next is as wide as the page)
    assert whole([(7, 400)]) == [True] and whole([(12, 400)]) == [False]
    # a small box (a plaque, one number) stays small, and so does one that's hardly taller than a line of text; one that has the line keeps it
    assert whole([(4, 300), (4, 300), (4, 300), (4, 300)]) == [False] * 4 and whole([(6, 120)]) == [False] and whole([(6, 120)], was=(0,)) == [True]
    # one beside it, even a short one or one that comes later under another, and it keeps its half
    assert whole([(6, 900), (6, 200)]) == [False, False] and whole([(6, 900), (6, 200), (6, 300)]) == [False] * 3


def test_a_tile_with_two_beside_it_waits_for_both(place):
    # My team's Season (two lines tall) with the ratings and the latest result beside it, though the first ends near it
    assert place([(4, 400, 2), (8, 300), (8, 90)])[:2] == [(0, 0, 6), (4, 0, 0)]
    assert place([(4, 400, 2), (8, 300), (8, 90)])[2][:2] == (4, 316)


def test_no_two_lie_over_each_other_whatever_they_are(place):
    rnd = random.Random(11)
    for _ in range(400):
        tiles = [(rnd.choice([3, 4, 5, 6, 7, 8, 12]), rnd.randint(40, 1500), rnd.choice([1, 1, 1, 2])) for _ in range(rnd.randint(1, 14))]
        said = place(tiles, wide=True)
        got = [x[:3] for x in said]
        boxes = [(c, c + (12 if whole else t[0]), y, y + t[1] + m) for (c, y, m, whole), t in zip(said, tiles)]
        assert all(a >= 0 and b <= 12 and m >= 0 for (a, b, _, _), (_, _, m) in zip(boxes, got))
        for i, p in enumerate(boxes):
            for q in boxes[i + 1:]:
                assert min(p[1], q[1]) <= max(p[0], q[0]) or min(p[3], q[3]) + GAP <= max(p[2], q[2]), (tiles, got)
        # laid again with the columns it settled on: the same picture
        assert place(tiles, [c for c, _, _ in got]) == got or all(x[0] == y[0] for x, y in zip(place(tiles, [c for c, _, _ in got]), got))
