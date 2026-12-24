"""The match excitement rating (ccstats/excitement.py), as it is since 24 December: each rule on made-up matches worked out by hand, 29 famous real matches
against what people say of them, then the test scorecards."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ccstats import excitement as X
from ccstats.loader import Career
from ccstats.stats import round_half
from serverkit import FIXTURES

NAN = float("nan")


def match(**kw):
    base = dict(super_over="", result_type="win", innings_win=False, margin_runs=NAN, margin_wickets=NAN, winner="B",
                format="T20", rain=False, knockout=False, stage="", series_length=NAN, series_match_no=NAN,
                home="A", away="B")
    return SimpleNamespace(**{**base, **kw})


def innings(*rows):
    """(team, runs, wickets, balls) for each innings, in order."""
    return pd.DataFrame([dict(innings_no=i + 1, team=t, runs=r, wickets=w, balls=b) for i, (t, r, w, b) in enumerate(rows)])


TWO = innings(("A", 160, 7, 120), ("B", 161, 7, 120))


@pytest.mark.parametrize("kw, inn, kind, want, words", [
    (dict(margin_runs=1, winner="A"), TWO, "t20", 1.0, "won by 1 run"),                                           # as tight as it gets
    (dict(margin_runs=13, winner="A"), TWO, "t20", 0.5, "won by 13 runs"),                                        # 12 more: half a finish
    (dict(margin_runs=23, winner="A", format="ODI"), TWO, "one", 0.5, "won by 23 runs"),                          # one-day: 22 more
    (dict(margin_runs=46, winner="A", format="Test"), TWO, "multi", 0.5, "won by 46 runs"),                       # several days: 45 more
    (dict(margin_runs=99, winner="A"), TWO, "t20", 1 / (1 + (98 / 12) ** 2), ""),                                 # nothing worth a word
    (dict(margin_wickets=3), TWO, "t20", 1 - 0.5 * (1 - 0.97), "won by 3 wickets off the last ball"),             # three in hand is half, the last ball nearly all
    (dict(margin_wickets=8), innings(("A", 160, 7, 120), ("B", 161, 2, 113)), "t20", 0.38 / 2, "won by 8 wickets"),    # 7 balls left: half, and eight in hand
    (dict(margin_wickets=6), innings(("A", 160, 7, 120), ("B", 161, 4, 90)), "t20", 0.65 / (1 + (30 / 7) ** 1.7), ""),
    (dict(margin_wickets=1), innings(("A", 160, 7, 120), ("B", 161, 9, 102)), "t20", 1.0, "won by 1 wicket"),
    (dict(margin_wickets=10), innings(("A", 160, 7, 120), ("B", 161, 0, 120)), "t20", 0.2, "won by 10 wickets off the last ball"),
    (dict(result_type="tie", winner=""), TWO, "t20", 1.05, "tied"),
    (dict(result_type="tie", winner="", super_over="B"), TWO, "t20", 1.15, "tied, and a super over"),
    (dict(innings_win=True, margin_runs=50), TWO, "multi", 0.0, ""),
])
def test_the_finish(kw, inn, kind, want, words):
    f, w = X.finish(match(**kw), inn, kind)
    assert f == pytest.approx(want) and w == words


def test_a_closer_win_is_always_the_tighter_finish():
    """The whole kind: fewer runs, fewer wickets in hand, fewer balls left never make a finish less tight, and nothing beats a tie, or a tie a super over."""
    top = 0.0
    for kind, fmt, balls in (("t20", "T20", 120), ("one", "ODI", 300), ("multi", "Test", 0)):
        runs = [X.finish(match(margin_runs=n, winner="A", format=fmt), TWO, kind)[0] for n in range(1, 300)]
        assert all(a >= b for a, b in zip(runs, runs[1:]))
        by_wickets = {}
        for w in range(1, 11):
            chase = lambda left: innings(("A", 160, 7, balls or 500), ("B", 161, 10 - w, (balls or 400) - left))   # noqa: B023, E731
            each = [X.finish(match(margin_wickets=w, format=fmt), chase(left), kind)[0] for left in range(0, 60)]
            assert all(a >= b - 1e-12 for a, b in zip(each, each[1:])), (kind, w)
            by_wickets[w] = each[30]
        assert all(by_wickets[w] >= by_wickets[w + 1] for w in range(1, 10)), by_wickets
        top = max([top, runs[0], *by_wickets.values()])
    assert top <= 1.0 < X.TIE < X.SUPER_OVER


def test_a_win_by_wickets_counts_by_what_the_last_pair_had_to_make():
    """18 December, the owner's pick (idea C): a last pair making 20 is a thriller with overs to spare; one needing 1 isn't."""
    inn = innings(("A", 160, 7, 120), ("B", 161, 9, 60))                       # (60 balls left: only the wickets are tight)
    late = 1 / (1 + (60 / 7) ** 1.7)
    f, words = X.finish(match(margin_wickets=1), inn, "t20", [(9, 141)])        # needed 20 at 141/9: all of a one-wicket win
    assert f == pytest.approx(1.0) and words == "won by 1 wicket, the last pair making 20"
    f, words = X.finish(match(margin_wickets=1), inn, "t20", [(9, 160)])        # needed 1: half of it and a twelfth of the rest
    assert f == pytest.approx(1 - (1 - (0.5 + 0.5 / 12)) * (1 - late)) and words == "won by 1 wicket"
    assert X.finish(match(margin_wickets=1), inn, "t20")[0] == pytest.approx(1.0)      # without the falls of wickets: the wickets alone
    f, words = X.finish(match(margin_wickets=2, format="Test"), innings(("A", 300, 10, 500), ("B", 250, 10, 500), ("A", 150, 10, 300), ("B", 201, 8, 400)),
                        "multi", [(8, 170)], 80.0)
    assert f == pytest.approx(0.85, abs=0.005) and words == "won by 2 wickets, the ninth-wicket pair making 31"


def test_a_draw_counts_by_the_wickets_down_and_the_time_batted_out():
    draw = match(result_type="draw", winner="", format="Test")
    held = innings(("A", 300, 10, 600), ("B", 250, 10, 600), ("A", 200, 4, 300), ("B", 120, 9, 240))
    assert X.finish(draw, held, "multi") == (1.0, "drawn with 9 down")
    for down, want in ((8, 0.8), (7, 0.55), (6, 0.35), (5, 0.2), (2, 0.0)):
        inn = innings(("A", 300, 10, 600), ("B", 250, 10, 600), ("A", 200, 4, 300), ("B", 120, down, 240))
        assert X.finish(draw, inn, "multi")[0] == pytest.approx(want), down
    # 130 overs batted out with five down (Sydney 2021): a rearguard, well above five down alone
    f, words = X.finish(draw, innings(("A", 338, 10, 634), ("B", 244, 10, 604), ("A", 312, 6, 522), ("B", 334, 5, 780)), "multi")
    assert f == pytest.approx(1 - 0.8 * (1 - 70 / 160)) and words == "drawn after batting out 130 overs with 5 down"
    # B needed 300 + 200 - 250 + 1 = 251 and finished 241/5: ten short
    short = innings(("A", 300, 10, 600), ("B", 250, 10, 600), ("A", 200, 4, 300), ("B", 241, 5, 240))
    f, w = X.finish(draw, short, "multi")
    assert f == pytest.approx(1 / (1 + (9 / 25) ** 2)) and w == "drawn 10 runs short of the target"
    # batting third and far ahead with nine down, nobody was hanging on; behind, they were
    far = innings(("A", 400, 10, 700), ("B", 300, 10, 700), ("A", 150, 9, 400))
    assert X.finish(draw, far, "multi") == (0.0, "")
    behind = innings(("A", 250, 10, 700), ("B", 450, 10, 700), ("A", 190, 9, 400))
    assert X.finish(draw, behind, "multi") == (1.0, "drawn with 9 down")


def test_twists_a_comeback_and_what_they_make_together():
    t, words = X.twists(330.0, 5)
    assert t == 1.0 and words == "the favourite changed 5 times"
    t, words = X.twists(165.0, 1)
    assert t == pytest.approx(0.7 / 2 + 0.3 / 5) and words == "the favourite changed once"
    assert X.twists(165.0, 0) == (pytest.approx(0.35), "") and X.twists(40.0, 2)[1] == ""       # (nothing changed hands, or hardly moved: not said)
    for low, want in ((3.0, 1.0), (10.0, 0.78), (20.0, 0.42), (30.0, 0.15), (45.0, 0.0), (15.0, 0.6)):
        assert X.comeback(low, "B 70/7")[0] == pytest.approx(want), low
    assert X.comeback(10.0, "B 70/7")[1] == "a comeback from 10% at B 70/7" and X.comeback(35.0, "B 70/7")[1] == ""
    assert X.comeback(None, None) == (0.0, "") and X.comeback(40.0, "x", True) == (1.0, "won after following on")
    # any one of the three carries a match most of the way; together they get it there
    one = {k: X.START + sum(X.parts(*v, 0, 0, 0).values()) for k, v in dict(finish=(1, 0, 0), twists=(0, 1, 0), comeback=(0, 0, 1)).items()}
    assert one == pytest.approx(dict(finish=1 + 9.2 * 0.74, twists=1 + 9.2 * 0.5, comeback=1 + 9.2 * 0.62))
    p = X.parts(1, 1, 1, 0, 0, 0)
    drama = 9.2 * (1 - 0.26 * 0.5 * 0.38)
    assert sum(p.values()) == pytest.approx(9 + (1 + drama - 9) * 0.6 - 1) and p["finish"] > p["comeback"] > p["twists"] > 0
    assert sum(X.parts(1.15, 1, 1, 1, 1, 1).values()) == pytest.approx(9.0)               # nothing is over 10 (1 to start with)
    assert sum(X.parts(0, 0, 0, 0, 0, 0).values()) == 0


def test_the_stakes():
    series = pd.DataFrame(dict(series_match_no=[1, 2, 3], winner=["A", "B", ""]))
    assert X.stakes(match(series_length=3, series_match_no=3, winner="A"), series) == (1.0, "a series decider")
    assert X.stakes(match(series_length=3, series_match_no=2, winner="B"), series) == (0.5, "levelled the series")
    assert X.stakes(match(series_length=3, series_match_no=2, winner="A"), series) == (0.0, "")
    assert X.stakes(match(knockout=True, stage="Final"), None) == (1.0, "a final")
    assert X.stakes(match(knockout=True, stage="Semi-final"), None) == (0.7, "a semi-final")
    assert X.stakes(match(knockout=True, stage="Eliminator"), None) == (0.7, "an eliminator")   # not "a eliminator"
    # a league game in the race to go through counts as much as a semi-final; a series decider still more
    race = (0.7, "a late league game in the race to go through")
    assert X.stakes(match(), None, race) == race
    assert X.stakes(match(series_length=3, series_match_no=3, winner="A"), series, race) == (1.0, "a series decider")


def test_famous_matches_get_what_people_say_of_them():
    """The owner, 23 December: ratings "realistic towards real cricket". 29 real matches from their scorecards, in a career that knows no others: before,
    Kolkata 2001 got 3.6 and a usual match 2.1. (On the owner's save, which has learnt more, they are 0.6 off on average.)"""
    import famous
    c, said = famous.career()
    d = pd.concat([X.rate(c, g.match_id) for _, g in c.matches.groupby("section")]).set_index("match_id").rating
    off = {name: round(d[mid] - say, 1) for mid, (name, say) in said.items()}
    assert np.mean([abs(v) for v in off.values()]) <= 1.0, off
    assert max(abs(v) for v in off.values()) <= 3.0, off
    assert all(d[mid] >= 6.5 for mid, (_, say) in said.items() if say >= 9), off
    assert all(d[mid] <= 3.6 for mid, (_, say) in said.items() if say <= 2), off
    assert np.corrcoef([d[m] for m in said], [s for _, s in said.values()])[0, 1] >= 0.9, off


@pytest.fixture(scope="module")
def rated():
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    return pd.concat([X.rate(c, g.match_id) for _, g in c.matches.groupby("section")]).set_index("match_id"), c


PARTS = ["finish", "twists", "comeback", "stakes", "show", "shock"]


def test_the_test_scorecards(rated):
    d, c = rated
    assert len(d) == len(c.matches) and d.rating.between(X.START, 10).all() and (d[PARTS] >= 0).all().all()
    assert (d.rating == [round_half(X.START + sum(p)) for p in d[PARTS].to_numpy()]).all()             # the parts add up to it
    for _, g in d.groupby("section"):   # ranked within each section, 1 the best
        assert g.loc[g.rating.idxmax(), "rank"] == 1 and (g["of"] == len(g)).all()
    # England's World Cup chase of 297 against South Africa: 301/9 with a ball to spare, the last pair making 10
    eng = d[(d.result == "England won by 1 wicket")].iloc[0]
    assert "won by 1 wicket with 1 ball left, the last pair making 10" in eng.why and eng.rating >= 7.5
    # the World Cup final: 2 wickets and 6 balls left, 39 still needed at 256/8
    final = d[(d.result == "Australia won by 2 wickets") & (d.stage == "Final")].iloc[0]
    assert "the ninth-wicket pair making 39" in final.why and "a final" in final.why and final.rating >= 8.0
    # a drawn Ranji semi-final (Karnataka through on more wickets left): Gujarat held on with 8 down
    semi = d[d.result == "Karnataka won on more wickets left"].iloc[0]
    assert "drawn after batting out 108 overs with 8 down" in semi.why and "a semi-final" in semi.why and semi.stakes == pytest.approx(0.7, abs=0.02)      # (what goes past 9 counts a little less, shared by every part)
    assert d.why.str.contains("an eliminator").any() and not d.why.str.contains(r"\ba eliminator").any()
    assert not d.why.str.contains("from 0%").any() and np.isfinite(d.rating).all()
    # each reason belongs to a part that gave something
    assert all(not w or v > 0 for whys, vals in zip(d.whys, d[PARTS].to_numpy()) for w, v in zip(whys, vals))


def test_a_new_match_elsewhere_leaves_every_other_rating_as_it_was(monkeypatch):
    """The win chance learns from the whole career, so a new match could move every rating there is (and every one would have to be worked out again): it
    learns from a steady part of it (keep.lessons), so a match in one competition changes that competition's ratings only."""
    from ccstats import keep as K
    monkeypatch.setattr(K, "LESSONS_FROM", 30)
    files = [(f.name, f.read_bytes()) for f in FIXTURES]
    c = Career.build("All", files)
    m = c.matches.sort_values(["date", "match_id"])
    last = m[m.section != "Tests"].iloc[-1]
    less = Career.build("One fewer", [f for f in files if f[0] != last.source])
    assert K.lessons(c) == K.lessons(less) and last.match_id not in K.lessons(c) and len(K.lessons(c)) >= 30
    same = [s for s in m.section.unique() if s != last.section and X.weighing(c, s) == X.weighing(less, s)]
    assert "Tests" in same and len(same) >= 5
    for sec in same:
        a, b = (X.rate(x, x.matches[x.matches.section == sec].match_id) for x in (c, less))
        pd.testing.assert_frame_equal(a, b)


def test_the_lessons_are_a_steady_part_of_the_career():
    from ccstats import keep as K
    make = lambda n: SimpleNamespace(matches=pd.DataFrame(dict(match_id=[f"m{k:04d}" for k in range(n)], date=pd.date_range("2030-01-01", periods=n))))   # noqa: E731
    sizes = {n: len(K.lessons(make(n))) for n in (0, 1, 60, 100, 101, 109, 110, 120, 121, 132, 133, 500, 5365)}
    assert sizes[0] == 0 and sizes[1] == 1 and sizes[60] == 60 and sizes[100] == sizes[101] == sizes[109] == 100 and sizes[110] == sizes[120] == 110
    assert sizes[121] == sizes[132] == 121 and sizes[133] == 133 and all(n / 1.101 <= k <= n for n, k in sizes.items())
    assert K.lessons(make(118)) == K.lessons(make(110)) and "m0000" in K.lessons(make(500)) and "m0499" not in K.lessons(make(500))      # (the oldest)
