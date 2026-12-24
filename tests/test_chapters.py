"""The match in chapters (ccstats/chapters.py: the owner's pick of 22 December, the tug of war told in chapters) and the
charts with both sides' innings beside each other: on made-up lines worked out by hand, and on every match of the real
cards in the repository."""
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from ccstats import chapters as C
from ccstats import partnerships as P
from ccstats import winprob as W
from ccstats.loader import Career
from ccstats.stats import KIND

FIX = Path(__file__).parent
FIXTURES = sorted((FIX / "fixtures").glob("*.txt"))
NEW = FIX / "fixtures_2026" / "new_playthrough.zip"


@pytest.fixture(scope="module")
def career():
    return Career.build("x", [(p.name, p.read_bytes()) for p in FIXTURES])


@pytest.fixture(scope="module")
def season():
    return Career.build("2026", [(NEW.name, NEW.read_bytes())])


def test_where_the_line_turns():
    v = [50, 60, 67, 51, 61, 55, 83, 69, 75, 84, 92, 93, 94, 95, 66, 100]
    # South Africa v India, 13 February 2030: the turns the owner saw on the picture, an innings break at 7
    assert C.cuts(v, [0, 7], set(), "t20") == [0, 2, 3, 6, 7, 13, 14, 15]
    assert C._turns(v, list(range(8)), 8.0) == [2, 3, 6]
    # a wobble of less than 8 points is no turn, and one long way up is one chapter
    assert C.cuts([50, 55, 52, 60, 58, 70, 100], [0], set(), "t20") == [0, 6]
    # never more than 7 in one-day cricket, however wild; every innings still begins its own chapter
    wild = [50, 90] * 12
    assert len(C.cuts(wild, [0, 12], set(), "one")) - 1 <= 7 and 12 in C.cuts(wild, [0, 12], set(), "one")
    # all out is the same moment as the next innings' start: never a chapter of its own
    assert C.cuts([50, 40, 30, 45, 60], [0, 3], {2}, "t20") == [0, 3, 4]


def test_a_draw_counts_half_over_several_days():
    pts = pd.DataFrame(dict(W=[40.0, 20.0, None], D=[30.0, 60.0, None], L=[30.0, 20.0, None], T=[0.0, 0.0, None]))
    assert C.share(pts, True) == [55.0, 50.0, None] and C.share(pts, False) == [40.0, 20.0, None]


def _match(lines, inns, stands, bat, bowl, row, kind="t20", swing=""):
    line = pd.DataFrame(lines, columns=["label", "innings_no", "wickets", "score", "W"]).assign(D=0.0, L=0.0, T=0.0, note="")
    line.attrs.update(team1="Alpha", team2="Beta", outcome="W" if row["winner"] == "Alpha" else "L")
    points = W.line_points(line, row["result"], kind == "multi")
    return C.chapters(points, line, pd.DataFrame(inns), pd.DataFrame(stands), pd.DataFrame(bat), pd.DataFrame(bowl), SimpleNamespace(**row), kind, swing)


def test_the_words_are_what_the_card_says():
    inns = [dict(innings_no=1, team="Alpha", runs=150, wickets=4, all_out=False, declared=False),
            dict(innings_no=2, team="Beta", runs=100, wickets=10, all_out=True, declared=False)]
    st = [dict(innings_no=1, wicket=w, runs=r, unbroken=u, batter1=a, batter2=b, known=k) for w, r, u, a, b, k in
          [(1, 5, False, "A One", "B Two", True), (2, 90, False, "B Two", "C Three", True), (3, 5, False, "C Three", "D Four", True),
           (4, 30, False, "D Four", "E Five", True), (5, 20, True, "E Five", "F Six", True)]]
    st += [dict(innings_no=2, wicket=w, runs=10, unbroken=False, batter1="", batter2="", known=False) for w in range(1, 11)]
    bat = [dict(innings_no=1, player=p, runs=r, balls=r, out=o) for p, r, o in
           [("A One", 2, True), ("B Two", 40, True), ("C Three", 55, True), ("D Four", 3, True), ("E Five", 25, False), ("F Six", 20, False)]]
    bat += [dict(innings_no=2, player="G Seven", runs=60, balls=50, out=True)]
    bowl = [dict(innings_no=1, player="H Eight", wickets=2, runs=30), dict(innings_no=2, player="A One", wickets=5, runs=12)]
    row = dict(result="Alpha won by 50 runs", winner="Alpha", result_type="win", tiebreak_winner="", margin_wickets=float("nan"), margin_runs=50.0)
    lines = [("Start of innings 1 (Alpha)", 1, 0, 0, 50.0), ("Alpha 5/1", 1, 1, 5, 35.0), ("Alpha 95/2", 1, 2, 95, 70.0),
             ("Alpha 100/3", 1, 3, 100, 50.0), ("Alpha 130/4", 1, 4, 130, 60.0), ("Start of innings 2 (Beta)", 2, 0, 0, 64.0)]
    lines += [(f"Beta {10 * w}/{w}", 2, w, 10 * w, 64.0 + 3 * w) for w in range(1, 11)]
    got = _match(lines, inns, st, bat, bowl, row, swing="Alpha 95/2")
    say = [(c["title"].replace("{t}", c["team"]).replace("{x}", c["batting"]), c["words"], c["side"], c["swing"]) for c in got]
    assert say[0] == ("Beta strike", "a wicket after 5 runs: 5/1", 2, False)
    assert say[1] == ("Two & Three", "90 for the 2nd wicket: 95/2", 1, True)
    # who was out at the 3rd wicket is certain (C Three was in before it and not after): out for 55
    assert say[2] == ("Three falls", "out for 55: 100/3", 2, False)
    assert say[3][0] == "Alpha hit back" and say[3][1] == "50 more for a wicket: 150/4"
    # the whole innings, and the result: all ten for 100
    assert say[4] == ("Alpha run through them", "ten wickets for 100: won by 50 runs", 1, False)
    assert [(c["a"], c["b"]) for c in got] == [(0, 1), (1, 2), (2, 3), (3, 5), (5, 16)]


@pytest.mark.parametrize("which", ["career", "season"])
def test_every_real_match_makes_sense(which, request):
    c = request.getfixturevalue(which)
    m, told = c.matches, 0
    for sec, g in m.groupby("section"):
        kind = W.kind_of_ids(c, g.match_id)
        for row in g.itertuples():
            line = W.match_line(c, row.match_id)
            if len(line) <= 1:
                continue
            pts = W.line_points(line, row.result, kind == "multi")
            of = lambda t: t[t.match_id == row.match_id]    # noqa: E731
            sw = W.biggest_swing(line, kind == "multi")
            got = C.chapters(pts, line, of(c.innings), P.stands(c, [row.match_id]), of(c.batting[c.batting.did_bat]), of(c.bowling), row, kind,
                             sw["at"] if sw else "")
            if not got:
                continue
            told += 1
            assert got[0]["a"] == 0 and got[-1]["b"] == len(pts) - 1 and all(a["b"] == b["a"] for a, b in zip(got, got[1:]))
            assert len(got) <= max(C.MOST[kind], c.innings.match_id.eq(row.match_id).sum())
            v = C.share(pts, kind == "multi")
            names = [x["title"].replace("{t}", x["team"]).replace("{x}", x["batting"]) for x in got]
            assert len(set(names)) == len(names), names        # no title twice in one match
            for x in got:
                assert "{" not in x["title"].replace("{t}", "").replace("{x}", "") and x["words"] and "nan" not in x["words"]
                assert x["before"] == pytest.approx(v[x["a"]], abs=.06) and x["after"] == pytest.approx(v[x["b"]], abs=.06)
                assert x["side"] == (1 if v[x["b"]] - v[x["a"]] > .5 else 2 if v[x["b"]] - v[x["a"]] < -.5 else 0)
                assert x["side"] == 0 or x["gain"] in (row.home, row.away)
                # never across two innings: every point inside is of the innings it began in
                assert all(line.innings_no.iloc[i] == x["no"] for i in range(x["a"], min(x["b"], len(line)))), names
            assert sum(x["swing"] for x in got) == (1 if sw else 0)
            assert not sw or abs(sw["change"]) == pytest.approx(max(abs(b - a) for a, b in zip(v, v[1:])), abs=.06), (row.match_id, sw)       # (as big as the biggest on the chart)
    assert told > (15 if which == "career" else 30)


def test_kinds_are_known():
    assert set(C.MOST) == set(C.TURN) == set(C.CHEAP) == set(C.MANY) == set(C.HAUL) == {"t20", "one", "multi"} == set(KIND.values())
