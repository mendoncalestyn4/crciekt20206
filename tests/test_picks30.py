"""The charts the owner picked on 30 December (57 to 83, design/chart-ideas/README.md): what each is made of, worked out again by hand on small made-up careers. (Every figure of them is
counted from the cards on every made-up career too: tools/deepcheck/charts_picks30.py.)"""
from __future__ import annotations

import pandas as pd
import pytest

from ccstats import fixtures as FX
from ccstats import planning as PLN
from fakecareer import Book
from server import seasonboards as SB
from server import styleguide as SG


def _one(b: Book, mid: str, day: str, x: str, y: str, winner: str = "", *, section: str = "ODIs", fmt: str = "ODI", result: str = "win", level: str = "International", **k) -> None:
    b.match(mid, day, x, y, section=section, fmt=fmt, level=level, winner=winner, result=result, **k)
    for no, (t, o) in enumerate(((x, y), (y, x)), start=1):
        up = 30 if t == winner else 0
        b.inns(mid, no, t, o, [(f"{t} {q}", 18 + up * (q == 1), 20, True) for q in "ABCDEFGHIJK"])
        b.bowl(mid, no, o, t, [(f"{o} {q}", 60, 40, 2) for q in "GHIJK"])


@pytest.fixture(scope="module")
def two_years():
    """India in two April-to-March years: 2028–29 (ODIs won 3 of 4, a Test lost) and 2029–30 so far (ODIs won 1 of 3, a Test drawn, a T20I tied)."""
    b = Book()
    for k, w in enumerate(("India", "India", "Kenya", "India")):
        _one(b, f"a{k}", f"2028-06-{k + 1:02d}", "India", "Kenya", w)
    _one(b, "a9", "2029-02-01", "India", "England", "England", section="Tests", fmt="Test", series="s1")
    for k, w in enumerate(("Kenya", "India", "Kenya")):
        _one(b, f"b{k}", f"2029-05-{k + 1:02d}", "India", "Kenya", w)
    _one(b, "b8", "2029-07-01", "India", "England", "", section="Tests", fmt="Test", result="draw", series="s2")
    _one(b, "b9", "2029-08-01", "India", "England", "", section="T20Is", fmt="T20I", result="tie")
    return b.career()


def _sched():
    return FX.make_series("India", "England", "Test", 2, "home", "2029-11") + FX.make_series("India", "Kenya", "ODI", 3, "away", "2030-01") + FX.make_series("India", "Kenya", "ODI", 3, "home", "2030-06")


def test_a_board_for_each_format_with_what_is_left_and_last_season(two_years):
    """57C: won, drawn and lost apart, the share won of those three, last season's own, and the matches your schedule still has before the end of March (June is next season's)."""
    got = SB.boards(two_years, "India", SG.calendar(two_years, "India"), _sched(), [])
    rows = {r["section"]: r for r in got["rows"]}
    assert list(rows) == ["Tests", "ODIs", "T20Is"] and got["label"] == "2029–30" and got["before"] == "2028–29"
    assert [(rows[s]["won"], rows[s]["drawn"], rows[s]["lost"], rows[s]["tied"], rows[s]["left"]) for s in rows] == [(0, 1, 0, 0, 2), (1, 0, 2, 0, 3), (0, 0, 0, 1, 0)]
    assert rows["ODIs"]["pct"] == pytest.approx(100 / 3) and rows["ODIs"]["last"]["pct"] == 75 and rows["Tests"]["pct"] == 0 and rows["T20Is"]["pct"] is None and rows["T20Is"]["last"] is None
    assert got["said"] == "1–1–2 (1 tied)" and got["last"]["said"] == "3–2" and got["left"] == 5
    assert got["tell"] == "Furthest behind last season in ODIs: 33% won, 75% then. Still to come this season: 2 in Tests and 3 in ODIs."
    one = SB.boards(two_years, "India", SG.calendar(two_years, "India", ["ODIs"]), _sched(), ["ODIs"])
    assert [r["section"] for r in one["rows"]] == ["ODIs"] and one["left"] == 3 and one["last"]["said"] == "3–1"
    bare = SB.boards(two_years, "India", SG.calendar(two_years, "India"), [], [])
    assert bare["left"] == 0 and "Still to come" not in bare["tell"]


def test_every_match_is_a_ball_and_the_ones_to_come_an_outline(two_years):
    """57A: a season's matches in the order played, the schedule's after them only in the newest season, and "heading for" the chances added up."""
    three = ["Tests", "ODIs", "T20Is"]
    got = SB.balls(two_years, three, "India", "2029–30", _sched())
    odi = next(r for r in got["rows"] if r["name"] == "ODIs")
    assert "".join(x["o"] or "." for x in odi["balls"]) == "LWL..." and got["left"] == 5
    d = SB.to_come(two_years, "India", _sched())
    d = SB.of_year(d, 2029, two_years)
    assert len(d) == 5 and got["head"]["won"] == pytest.approx(1 + d.win.sum() / 100) and got["head"]["lost"] == pytest.approx(2 + d.lose.sum() / 100)
    before = SB.balls(two_years, three, "India", "2028–29", _sched())
    assert before["left"] == 0 and before["head"] is None and before["now"]["said"] == "3–2"
    every = SB.balls(two_years, three, "India", "all", _sched())
    assert [r["name"] for r in every["rows"]] == ["2029–30", "2028–29"] and sum(not x["o"] for x in every["rows"][0]["balls"]) == 5 and all(x["o"] for x in every["rows"][1]["balls"])
    # (one competition: its own season, a year of international cricket, so May and June of 2030 aren't 2029's)
    only = SB.balls(two_years, ["Tests"], "India", "2029", _sched())
    assert "".join(x["o"] or "." for x in only["rows"][0]["balls"]) == "LD.."


def test_the_road_ahead_has_every_series_in_its_month(two_years):
    """58A: a series stands in the month it starts, a stretch of empty months once, one with no month yet at the end."""
    sched = _sched() + FX.make_series("India", "Kenya", "T20I", 2, "home", "")
    tr = FX.tracked(two_years, sched, ("India",))
    pr = PLN.projection(two_years, tr, "India", pd.Timestamp("2029-04-01"), pd.Timestamp("2030-04-01"))
    got = SB.road(two_years, "India", tr, 2029, pr)
    assert [(m["name"], [(s["name"], s["games"]) for s in m["series"]]) for m in got["months"]] == [
        ("November", [("England", "2 Tests")]), ("December", []), ("January", [("Kenya", "3 ODIs")]), ("No month yet", [("Kenya", "2 T20Is")])]
    assert got["now"] == "1–1–2" and got["other"] == 1 and got["low"] <= pr["exp_won"] <= got["high"] + 1
    long = SB.road(two_years, "India", tr := FX.tracked(two_years, FX.make_series("India", "Kenya", "ODI", 1, "home", "2029-09") + FX.make_series("India", "Kenya", "ODI", 1, "home", "2030-03"), ("India",)), 2029,
                   PLN.projection(two_years, tr, "India", pd.Timestamp("2029-04-01"), pd.Timestamp("2030-04-01")))
    assert [m["name"] for m in long["months"]] == ["September", "October to February", "March"]


def test_easy_even_and_hard_hold_every_match_left(two_years):
    """58D: each series in one box by the chance of winning it, the wins to expect added up."""
    got = SB.easy_hard(two_years, ["Tests", "ODIs"], "India", _sched())
    assert got["n"] == 5 and sum(b["n"] for b in got["boxes"]) == 5 and got["season"] == "2029–30"
    d = SB.of_year(SB.to_come(two_years, "India", _sched()), 2029, two_years)
    assert sum(b["expect"] for b in got["boxes"]) == pytest.approx(d.win.sum() / 100)
    for b in got["boxes"]:
        assert all(PLN.level_of(s["win"], s["lose"]) == b["level"] for s in b["rows"])
    assert SB.easy_hard(two_years, ["T20Is"], "India", _sched()) is None and SB.easy_hard(two_years, ["Tests"], "India", []) is None


def test_the_run_a_season_is_on():
    said = lambda o: SB._now([dict(outcome=x) for x in o.split()])   # noqa: E731
    assert said("W W W W W L L L") == ", but lost the last 3" and said("L L W W W W") == ", and won the last 4" and said("W W W") == "" and said("W L W") == "" and said("L L L W NR W W") == ", and won the last 3"
