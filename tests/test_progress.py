"""Pages shown at once (stage 6, speed step 4): a slow page is sent with the parts that are ready, the rest marked
"working", and then whole; it's worked out once, and kept like any other answer."""

import threading
import time

import pandas as pd
import pytest

from server import cache as C
from server.progress import progressive


class Career:
    def __init__(self):
        self.matches = pd.DataFrame({"match_id": ["a"]})


def slow_page(calls, gate):
    def build(into, shown):
        calls.append(1)
        into.update(team="A", missing={})
        shown()
        into["first"] = 1
        gate.wait(5)
        into["second"] = 2
        return into
    return build


def test_a_slow_page_comes_in_parts_then_whole_and_is_worked_out_once():
    c, calls, gate = Career(), [], threading.Event()
    build = slow_page(calls, gate)
    part = progressive(c, ("p",), build, ["first", "second"], wait=0.2)
    assert part["working"] == ["second"] and part["first"] == 1 and part["team"] == "A"
    again = progressive(c, ("p",), build, ["first", "second"], wait=0.2)      # asked again: the same work, not a new one
    assert again["working"] == ["second"]
    gate.set()
    whole = progressive(c, ("p",), build, ["first", "second"], wait=2)
    assert "working" not in whole and whole["second"] == 2
    assert calls == [1]
    assert C.ready(c, ("p",))                      # kept like any other answer: the next open is whole at once
    assert progressive(c, ("p",), build, ["first", "second"]) is whole


def test_a_page_whose_parts_are_all_there_is_sent_finished():
    """Found on 24 December with the kept answers on a busy machine: every part of a player's page was there while the last touches were being put to it, and it was sent as if it
    were whole, though what comes after the last part wasn't in it."""
    career = Career()
    let_go = threading.Event()

    def build(into, shown):
        into["title"] = "frame"
        shown()
        into["a"] = 1
        let_go.wait(20)
        into["last touch"] = True
        return into
    threading.Timer(0.5, let_go.set).start()
    got = progressive(career, ("page", "finishing"), build, ["a"], wait=0.1)
    assert got == {"title": "frame", "a": 1, "last touch": True}


def test_a_quick_page_is_sent_whole():
    c = Career()
    got = progressive(c, ("q",), lambda into, shown: dict(into, team="B", missing={}, first=1), ["first"])
    assert got == {"team": "B", "missing": {}, "first": 1}


def test_a_page_that_fails_says_so_to_the_request():
    c = Career()

    def build(into, shown):
        raise KeyError("nobody")
    with pytest.raises(KeyError):
        progressive(c, ("r",), build, [])


def test_the_getting_ready_waits_while_the_page_is_worked_out():
    c, gate, seen = Career(), threading.Event(), []
    busy = [0]

    def mark(d):
        busy[0] += d
        seen.append(busy[0])
    progressive(c, ("s",), slow_page([], gate), ["first", "second"], busy=mark, wait=0.1)
    assert busy[0] == 1               # still being worked out, after the request has its parts
    gate.set()
    for _ in range(100):
        if busy[0] == 0:
            break
        time.sleep(0.02)
    assert seen == [1, 0]


def test_every_part_of_my_team_is_named_for_the_working_marks():
    # the list a page sent in parts uses to mark what's still to come names every part My team has
    import re
    from pathlib import Path
    from server import myteam
    text = (Path(__file__).resolve().parent.parent / "server" / "myteam.py").read_text(encoding="utf-8")
    body = text[text.index("def page(career, team"):text.index("def scouting(")]
    assert re.findall(r'piece\("(\w+)"', body) == myteam.PIECES


def test_work_done_behind_waits_for_the_page_being_worked_out_and_gives_way_between_its_steps():
    """16 December: on a fresh start the Inbox's news, worked out beside My team, made My team take 71 seconds instead
    of 18. News started `behind` waits while a page is worked out for you, and one already started stops at its next
    step (ccstats.keep.give_way) until the page is whole."""
    from ccstats.keep import give_way
    c, order, gate = Career(), [], threading.Event()

    def page(into, shown):
        shown()
        order.append("page starts")
        gate.wait(5)
        order.append("page whole")
        return {"x": 1}

    def news(into, shown):
        order.append("news step 1")
        give_way()
        order.append("news step 2")
        return []

    progressive(c, ("page",), page, ["x"], wait=0.1)                       # a page being worked out for you
    progressive(c, ("news",), news, [], wait=0, behind=True)               # news asked for meanwhile
    time.sleep(0.3)
    assert order == ["page starts"]                                         # it waits for the page
    gate.set()
    progressive(c, ("news",), news, [], wait=3, behind=True)
    assert order == ["page starts", "page whole", "news step 1", "news step 2"]

    c2, order2, gate2, started = Career(), [], threading.Event(), threading.Event()

    def news2(into, shown):
        order2.append("news step 1")
        started.set()
        time.sleep(0.2)                                                     # meanwhile a page is opened
        give_way()
        order2.append("news step 2")
        return []

    def page2(into, shown):
        shown()
        gate2.wait(5)
        order2.append("page whole")
        return {"x": 1}

    progressive(c2, ("news",), news2, [], wait=0, behind=True)
    started.wait(2)
    progressive(c2, ("page",), page2, ["x"], wait=0.05)
    time.sleep(0.5)
    assert order2 == ["news step 1"]                                        # stopped at its next step
    gate2.set()
    progressive(c2, ("news",), news2, [], wait=3, behind=True)
    assert order2 == ["news step 1", "page whole", "news step 2"]
