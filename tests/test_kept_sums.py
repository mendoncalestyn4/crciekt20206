"""A sum made of some matches only is kept under exactly those and used again after new ones come in elsewhere (ccstats/keep.py). If it goes by anything else as well, it's out of date from
then on, by a little, and nothing shows it. Found on 24 December by a real batch of the owner's cards: a past season's match impact was kept that way while the competition's usual
pace, which every new match moves, went on: 144 where it should have said 145. Read by eye it had been passed as right; so here every sum that's used again is worked out afresh too."""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path
from urllib.parse import quote

import pytest

from ccstats import keep as KEEP
from ccstats.records import by_played
from server import cache as C
from server import playerpage as PP
from test_carried import _opener, build, kept_dir  # noqa: F401 - (the last is a fixture)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "deepcheck"))


SOME = ("Tests", "ODIs", "T20Is", "Indian Premier League", "T20 Blast", "Ranji Trophy", "One-Day Cup")


@pytest.fixture(scope="module")
def cards():
    """Two years of scorecards in seven competitions, of every length and kind."""
    import longcareer as LC
    every = [(n, t.encode()) for n, t in LC.generate(seasons=2)]
    m = build(every).matches
    here = set(m.source[m.section.isin(SOME)])
    return [x for x in every if x[0] in here]


@pytest.mark.parametrize("each", [pytest.param(12, id="one page in twelve"), pytest.param(1, id="every page", marks=pytest.mark.weekly)])
def test_a_kept_sum_used_again_after_new_matches_is_what_it_is_worked_out_again(tmp_path, kept_dir, cards, each):          # noqa: F811
    from kept_sums import watched
    from server import progress
    from server import readyplan as RP
    whole = build(cards)
    order = by_played(whole, whole.matches)
    new = set(order.groupby("section").source.last())                # (the newest match of every competition)
    before = build([x for x in cards if x[0] not in new])
    assert len(before.matches) == len(whole.matches) - whole.matches.section.nunique()
    mine = ["England", "Gujarat Titans"]
    pages = [x for k, x in RP.plan(whole, mine) if k in RP.PAGES][::each]
    # players' pages of a year that's over: its matches are the same ones, and what they're set beside goes on
    where = PP._where(whole)
    for sec in ("Tests", "ODIs", "T20Is"):
        m = whole.matches[whole.matches.section == sec]
        over = m.season.value_counts().index.difference({m.season[m.source.isin(new)].iloc[0]})
        assert len(over), sec
        who = whole.batting[whole.batting.match_id.isin(m.match_id[m.season == over[0]])].player.value_counts().index[:2]
        pages += [f"/api/player?name={quote(p)}&section={sec}&season={quote(over[0])}" for p in who if p in where]
    one = _opener(tmp_path, mine)
    KEEP.DIR = kept_dir

    def open_(career, a):
        one(career, a)
        progress.settle()                     # (a page sent in parts goes on being worked out)
    had = set(before.matches.match_id)
    for a in pages:
        if not a.startswith("/api/match/") or a.rsplit("/", 1)[1] in had:          # (a new match has no page before it's there)
            open_(before, a)
    were = set(KEEP._parts) | {f.stem for f in (KEEP.DIR / "parts").glob("*.pickle")}
    C._LAST.clear()                           # (no page is carried over: each is made again, of the kept sums)
    told, seen = [], Counter()
    with watched(were, told, seen):
        for a in pages:
            open_(whole, a)
    assert not told, told[:10]
    assert sum(seen.values()) > 60 and len(seen) >= 15 and {"fastest", "win_when", "quirks"} <= set(seen), seen
