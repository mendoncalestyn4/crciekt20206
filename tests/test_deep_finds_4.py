"""What counting a career of twelve real seasons from its scorecards and looking at its pages found (design/deepcheck/finds.md, from 417 on; 30 December), each with a test of its own."""

from __future__ import annotations

import pandas as pd
import pytest

from ccstats import records as RC
from fakecareer import Book
from server import deepbat as DB
from server import playerpage as PP
from server import teamlook as TK


def _times(c, order, step=1) -> dict:
    """The files' times: the matches of `order` saved one after another, `step` seconds apart."""
    return dict(zip(c.matches.set_index("match_id").source[list(order)], range(1_790_000_000, 1_790_000_000 + step * len(order), step) if step else [1_790_000_000] * len(order)))


def _named_by_day(n: int = 40) -> Book:
    """`n` matches, one every nine days, each named after its day as the game names its files ("1 Apr 2031", "10 Apr 2031"): the order of the names isn't the order of the days."""
    b = Book()
    for i in range(n):
        d = pd.Timestamp("2031-04-01") + pd.Timedelta(days=9 * i)
        b.match(f"{d.day} {d:%b} {d.year}", str(d.date()), "A", "B", winner="A")
        b.inns(f"{d.day} {d:%b} {d.year}", 1, "A", "B", [(f"A{q}", 10 + i, 20, True) for q in range(1, 12)])
    return b


def test_a_folder_that_lost_its_times_is_read_by_date():
    """Find 417: scorecards copied or unpacked by a program get the time of the copying, in the order of their names: the last five, every run of wins and the ratings followed the alphabet."""
    c = _named_by_day().career()
    by_date = list(c.matches.sort_values("date").match_id)
    names = sorted(by_date)
    assert names != by_date
    c.times = _times(c, names)                      # (stamped one after another as they were unpacked)
    assert list(RC.played_order(c).match_id) == by_date


def test_the_games_own_times_still_say_what_was_played_last():
    """The other way round: a scorecard the game dates months ahead (a tour match) was still played when it was saved, and a folder all of one time goes by date."""
    c = _named_by_day().career()
    by_date = list(c.matches.sort_values("date").match_id)
    played = [m for m in by_date if m != by_date[30]]
    played.insert(3, by_date[30])
    c.times = _times(c, played, 3600)
    assert list(RC.played_order(c).match_id) == played
    c.times = _times(c, by_date, 0)
    assert list(RC.played_order(c).match_id) == by_date


def test_few_matches_go_by_the_times_they_have():
    """Under twenty matches nothing can be told from the times' order, so they're believed, as ever."""
    c = _named_by_day(6).career()
    names = sorted(c.matches.match_id)
    c.times = _times(c, names)
    assert list(RC.played_order(c).match_id) == names


def test_the_last_ten_innings_are_in_the_order_they_were_played():
    """Find 418: two matches of one day (a name the game gives to two players) stood the wrong way round in "Last 10 innings", which went by date and innings alone."""
    b = Book()
    for i, runs in enumerate((11, 22, 33)):
        b.match(f"m{i}", f"2031-05-0{i + 1}", "A", "B", winner="A")
        b.inns(f"m{i}", 1, "A", "B", [("Two Sides", runs, 20, True)] + [(f"A{q}", 5, 9, True) for q in range(2, 12)])
    for mid, no, runs in (("z", 1, 44), ("a", 2, 55)):                                 # (played z first, then a, both on 9 May; z has its innings first too, a second)
        b.match(mid, "2031-05-09", "A", "B", winner="A")
        b.inns(mid, no, "A", "B", [("Two Sides", runs, 20, no == 1)] + [(f"A{q}", 5, 9, True) for q in range(2, 12)])
    c = b.career()
    for order, last in ((["m0", "m1", "m2", "z", "a"], ["44", "55*"]), (["m0", "m1", "m2", "a", "z"], ["55*", "44"])):
        c.times = _times(c, order, 60)
        mine = c.batting[c.batting.player == "Two Sides"]
        card = PP._card(c, "Two Sides", c.matches, mine, c.bowling.iloc[0:0])
        assert card["last10_said"] == ["11", "22", "33", *last]


def test_a_thousand_in_a_sentence_has_its_comma():
    """Find 419: "Best at home: 24.1 in 1204 overs", "were given 1012 in 90 matches"."""
    t = pd.DataFrame(dict(where=["home", "away"], average=[24.1, 31.0], overs=[1204.0, 1100.0], innings=[100, 90]))
    said = PP.split_shows(t, "where", "average", 27.0, "overs", low_better=True)
    assert "in 1,204 overs" in said and "in 1,100" in said
    import inspect
    assert "were given {b:,} in" in inspect.getsource(DB)


@pytest.mark.parametrize("pct", [0.0, 1e-13, -1e-13])
def test_exactly_average_is_said_the_same_whatever_the_last_digit(monkeypatch, pct):
    """Find 420: a side exactly at the average was "the most of 12" or "the fewest of 12" by the last digit of a sum."""
    sides = pd.DataFrame(dict(value=[5.0, 6.0, 4.0], usual=[5.0] * 3, pct=[pct, 20.0, -20.0], place=[2, 1, 3], last=[2, 3, 1], of=[3] * 3), index=["A", "B", "C"])
    monkeypatch.setattr(TK.TL, "against", lambda *a, **k: sides)
    ways = TK._ways([None], "A")
    assert ways and all(w["z"] == 0.0 and w["called"] == "Like most sides" and w["place"] == "2nd fewest of 3" for w in ways), [w["place"] for w in ways]


def test_a_race_between_two_as_near_as_each_other_has_no_leader():
    """Find 427: "N Roy about 1 more match; O Ghosh about 1 more match, N Roy gets there first", with 47 wickets each."""
    from ccstats import races as RA
    b = Book()
    for k in range(10):
        b.match(f"r{k}", f"2030-01-{1 + k:02d}", "Eng", "Ind", winner="Eng")
        b.inns(f"r{k}", 1, "Eng", "Ind", [("A1", 95, 150, True), ("A2", 95, 150, True)])
        b.inns(f"r{k}", 2, "Ind", "Eng", [("B1", 30, 60, True)])
    c = b.career()
    r = RA.races(c, c.matches.match_id, "Test").iloc[0]
    assert r.leader == "" and r.close and r.text.endswith("there's nothing between them.") and [x["games"] for x in r.runners] == [1, 1], r.text


@pytest.mark.parametrize("held", [True, False])
def test_a_ranking_one_match_old(held):
    """Find 426: "was number one for 1 of the 1 match"."""
    from server import ranklook as RK
    day = pd.Timestamp("2031-04-01")
    said = RK.thrones([dict(players=["P One"], matches=1, start=day, to=day)], {"P One": "A"}, {"P One": 1} if held else {}, "batting", "Tests")["tell"]
    assert said.startswith("P One was number one after the only match with a ranking.") and " 1 " not in said and ("Nobody" in said) is not held, said


def test_a_gap_that_went_the_other_way_is_never_called_real():
    """Find 429: Player stories, Win when they fire: "✔ Real" beside a side that won 18 points less often when the player made 50, as what is to be expected is that it wins more."""
    from ccstats import realluck as RL
    t = dict(own={}, pooled=0.25, mean={"yes": 0.2}, se={"yes": 0.01}, tau2=0.0001)
    there = lambda won: RL.judge(t, "P", "yes", 20, 20.0, 20 * won, 60, 60.0, 0.0)      # noqa: E731
    up, down = there(0.15), there(-0.12)
    assert up["gap"] > 0 and up["state"] == RL.REAL
    assert down["gap"] < 0 < down["expect"] and down["state"] == RL.LUCK
