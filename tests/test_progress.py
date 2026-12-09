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
