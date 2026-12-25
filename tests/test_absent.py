"""25 December (deep check 69): a fault inside the working out of a page used to be answered as "That team hasn't played in this career": the pages took any KeyError for a wrong
address, so nothing showed in Problems and no check saw it. And a part of a page whose sums fell over with a ValueError said Python's own words as if they were "not enough yet"."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from ccstats.absent import Absent, NotYet
from server import styleguide as SG
from server.app import create_app
from serverkit import Live, make_pc

ROOT = Path(__file__).resolve().parents[1]
WORKS = {"_with_career", "kept", "progressive", "fn", "make"}          # what works a page, or a part of one, out
OURS = {"Absent", "BadAsk", "NotYet", "Over", "Refused"}


def _caught(h: ast.ExceptHandler) -> set:
    t = h.type
    return {getattr(x, "id", getattr(x, "attr", "")) for x in (t.elts if isinstance(t, ast.Tuple) else [t])} if t is not None else {"everything"}


@pytest.mark.parametrize("path", sorted((ROOT / "server").glob("*.py")), ids=lambda p: p.stem)
def test_no_page_takes_a_fault_for_a_wrong_address(path):
    """Around what works a page out, only our own kinds of "not there" may be answered in plain words. Everything else is a fault: noted, and said as one."""
    bad = []
    for x in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(x, ast.Try):
            continue
        called = {getattr(c.func, "id", getattr(c.func, "attr", "")) for s in x.body for c in ast.walk(s) if isinstance(c, ast.Call)}
        if not called & WORKS:
            continue
        for h in x.handlers:
            names = _caught(h) - OURS - {"Exception", "BaseException", "everything"}          # (those are noted: tests/test_problems.py)
            if names:
                bad.append(f"{path.name}:{h.lineno} {sorted(names)}")
    assert not bad, bad


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    s = Live(create_app(make_pc(tmp_path_factory.mktemp("absent"), 12)[0], watch_every=0))
    yield s
    s.stop()


@pytest.mark.parametrize("where, what", [("server.teampage.page", "/api/team?tab=Squad"), ("server.playerpage.part", "/api/player_part?name={p}&part=countries"),
                                         ("server.playerpage.filtered", "/api/player_filtered?name={p}"), ("server.matchpage.page", "/api/match/{m}")])
def test_a_fault_inside_a_page_is_said_as_one(live, monkeypatch, where, what):
    c = live.app.state.site.career()
    what = what.replace("{p}", c.batting.player.iloc[0].replace(" ", "%20")).replace("{m}", c.matches.match_id.iloc[0])

    def broken(*a, **k):
        return {}["a number that isn't there"]
    monkeypatch.setattr(where, broken)
    status, _, body = live.get(what)
    assert status == 500 and "Something went wrong" in json.loads(body)["error"]


def test_a_wrong_address_is_still_said_in_plain_words(live):
    status, _, body = live.get("/api/team?team=Nobody%20United")
    assert status == 404 and "hasn't played in this career" in json.loads(body)["error"]
    assert "hasn't batted or bowled" in json.loads(live.get("/api/player?name=Nobody%20At%20All")[2])["absent"]


def test_a_part_that_falls_over_isnt_not_enough_yet(monkeypatch):
    """A ValueError of Python's own in a part of the front page is a fault ("Couldn't be worked out", noted in Problems); only our own words are shown as they are."""
    from fakecareer import Book
    b = Book()
    b.match("m1", "2026-01-01", "A", "B", section="ODIs", fmt="ODI", winner="A")
    b.inns("m1", 1, "A", "B", [("P One", 30, 30, True)]).inns("m1", 2, "B", "A", [("Q One", 10, 20, True)])
    c = b.career()
    monkeypatch.setattr(SG, "calendar", lambda *a, **k: max([]))
    got = SG.build(c, ["A"])["missing"]
    assert "Couldn't be worked out (ValueError" in got["calendar"]

    def none(*a, **k):
        raise NotYet("Nobody has batted yet.")
    monkeypatch.setattr(SG, "calendar", none)
    assert SG.build(c, ["A"])["missing"]["calendar"] == "Nobody has batted yet."


def test_absent_is_no_key_error():
    assert not issubclass(Absent, KeyError)
