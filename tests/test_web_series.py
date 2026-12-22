"""The series graphic on My team when a series isn't three plain results (found reading the code again, 23 December): a
washed-out one-day match was counted as "drawn", and with a scorecard missing the graphic numbered the cards wrongly
and said "still to come" for a series that was over. In a real browser, on made-up series."""

from __future__ import annotations

import random
import re
from datetime import date

import pytest

import longcareer as LC
from serverkit import Live, make_pc
from server.app import create_app
from test_web import FIT, WEB
from test_web_stage5 import browser, opened  # noqa: F401  (the shared browser)


def three_odis(two_up: bool = False) -> tuple[str, str, list[tuple[str, str]]]:
    """A made-up three-match one-day series: the hosts, the visitors and its cards (`two_up`: one whose first two matches
    the same side won)."""
    for seed in range(5, 60):
        rng, files = random.Random(seed), []
        world = LC.World(2026, 1, rng)
        world.season_begins(2026)
        LC._tours(world, 2026, date(2026, 6, 10), rng, files)
        every = [(n, t) for n, t in files if n.endswith("_odi.txt")]
        for odis in (every[i:i + 3] for i in range(0, len(every), 3)):
            won = [re.search(r"^(.+) won by", t, re.M).group(1) if " won by" in t else "" for _, t in odis]
            if won[0] and won[2] and (won[0] == won[1]) == two_up:
                host, guest = odis[0][1].splitlines()[1].split(" v ")
                return host, guest, odis
    raise AssertionError("no such series made")


def washed_out(card: str) -> str:
    """The same match stopped for good after the first innings, as the game prints it."""
    lines = card.split("\n")
    second = [i for i, x in enumerate(lines) if re.search(r" - 1st Innings", x)][1]
    return "\n".join([*lines[:second - 2], "*" * 60, "Match abandoned", "*" * 60, ""])


@pytest.fixture(params=["one washed out", "a card missing", "one played", "won with one to play"])
def case(request, tmp_path):
    host, guest, cards = three_odis(two_up=request.param == "won with one to play")
    if request.param == "one washed out":
        cards[1] = (cards[1][0], washed_out(cards[1][1]))
    elif request.param == "a card missing":
        del cards[1]
    elif request.param == "one played":
        del cards[1:]
    else:
        del cards[2:]
    files = []
    for n, t in cards:
        (tmp_path / "cards").mkdir(exist_ok=True)
        files.append(tmp_path / "cards" / n)
        files[-1].write_text(t, encoding="utf-8")
    store, _, _ = make_pc(tmp_path, team=host, files=files)
    store.save_preference("tour_done", True)
    live = Live(create_app(store, web=WEB, watch_every=0))
    yield request.param, live, host, guest
    live.stop()


def test_every_match_of_the_series_has_its_place(browser, case):  # noqa: F811
    which, live, host, guest = case
    d = live.json(f"/api/myteam?team={host}")["tug"]
    won, lost = d["story"]["won"], d["story"]["lost"]
    lead = host if won > lost else guest if lost > won else ""
    pg, said = opened(browser, live, "/")
    try:
        pg.wait_for_selector(".tvg .tv-t", timeout=60000)
        line, cards = pg.inner_text(".tvg .tv-t").upper(), pg.locator(".tvg .tv-c")
        heads = [cards.nth(i).locator(".h b").inner_text().upper() for i in range(cards.count())]
        assert heads == ["1ST ODI", "2ND ODI", "3RD ODI"]
        body = [cards.nth(i).inner_text() for i in range(3)]
        tile = pg.locator(".t:has(.tvg)").inner_text().upper()
        listed = pg.locator(".t:has-text('Series this season') .li .tag").first.inner_text()
        if which == "one washed out":
            assert d["story"]["results"][1] == "NR" and "1 NO RESULT" in line and "DRAWN" not in line and "TO PLAY" not in line
            assert "no result" in body[1] and (f"{lead.upper()} WIN THE ODI SERIES" in line if lead else "SHARED" in line)
            assert listed.split()[0] in ("won", "lost", "drew") and "THE END-OF-SERIES GRAPHIC" in tile
        elif which == "a card missing":
            assert "no scorecard" in body[1] and "still to come" not in "".join(body) and "TO PLAY" not in line
            assert "1 SCORECARD MISSING" in line and (f"{lead.upper()} WERE AHEAD IN THE ODI SERIES" in line if lead else "LEVEL IN" in line)
            assert "OVER, WITH A SCORECARD MISSING" in tile and "UNDER WAY" not in tile
        elif which == "won with one to play":
            assert "1 TO PLAY" in line and f"{lead.upper()} HAVE WON THE ODI SERIES" in line and "still to come" in body[2]
            assert listed == ("won 2–0" if won else "lost 0–2") and "UNDER WAY" in tile
        else:
            assert "2 TO PLAY" in line and f"{lead.upper()} LEAD THE ODI SERIES" in line and all("still to come" in x for x in body[1:])
            assert listed == ("lead 1–0" if won else "trail 0–1") and "UNDER WAY" in tile
        assert pg.evaluate(f"(\n{FIT}\n)()") == [] and said == [], said
    finally:
        pg.close()
