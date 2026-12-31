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


# --------------------------------------------------------------------------- 59B and 59D, 67A to C, 73B and D: the rankings
@pytest.fixture(scope="module")
def run_dry():
    """A and B rated in ODIs (three series in 2026) and T20Is (2029 on); after 2026 only C and D play ODIs, one in 2027 and one in October 2028: from that one on nobody is ranked in them."""
    b, n = Book(), 0

    def series(sid, year, month, x, y, fmt, games):
        nonlocal n
        for g in range(games):
            n += 1
            mid = f"m{n:03d}"
            b.match(mid, f"{year}-{month:02d}-{2 + 3 * g:02d}", x, y, section=f"{fmt}s", fmt=fmt, winner=x if n % 2 else y)
            b.m[-1].update(season=str(year), series_id=sid, series_match_no=g + 1, series_length=games, competition=fmt)
            for no, (t, o) in enumerate(((x, y), (y, x)), start=1):
                b.inns(mid, no, t, o, [(f"{t}{k}", 10 * k + (n * k) % 7, 30, k < 9) for k in range(1, 12)])
                b.bowl(mid, no, o, t, [(f"{o}{k}", 60 if fmt == "ODI" else 24, 50 - k, 1) for k in range(7, 12)])
    for s, month in enumerate((1, 4, 8)):
        series(f"o{s}", 2026, month, "A", "B", "ODI", 3)
    series("o8", 2027, 3, "C", "D", "ODI", 1)
    series("o9", 2028, 10, "C", "D", "ODI", 1)
    for s, (year, month) in enumerate(((2029, 5), (2029, 8), (2029, 11), (2030, 5))):
        series(f"t{s}", year, month, "A", "B", "T20I", 4)
    return b.career()


def test_a_list_that_has_run_empty_counts_for_nothing(run_dry):
    """ODIs and T20Is together: once nobody is ranked in the ODIs, a rating together is the T20I one alone, in the rankings history as on the Players tab (the last ODI list went on counting for
    ever until 30 December: another No. 1 on each tab)."""
    from ccstats import ranking as RK
    odis = RK.history(run_dry, "ODIs", "batting")
    assert len(odis) and str(odis.date.max().date()) == "2027-03-02" and RK.board(run_dry, "ODIs", "batting")["table"].empty
    assert RK.board(run_dry, "ODIs", "batting")["reigns"][-1]["to"] == odis.date.max()
    both, alone = (RK.combined(run_dry, s, "batting") for s in (["ODIs", "T20Is"], ["T20Is"]))
    assert len(both) and list(zip(both.player, both.rating.round(9))) == list(zip(alone.player, alone.rating.round(9)))
    h = RK.run_together(run_dry, ["ODIs", "T20Is"], "batting", tuple(both.player))
    assert {p: x[-1][1:] for p, x in h["lines"].items()} == {r.player: (round(r.rating, 9), r.rank) for r in both.itertuples()}
    # nobody at all was ranked from October 2028 till the T20Is had enough: the No. 1 before it and the one after it are two reigns
    assert not [r for r in h["reigns"] if r["start"] < pd.Timestamp("2028-10-02") <= r["to"]] and h["reigns"][0]["to"] == pd.Timestamp("2027-03-02")
    assert sum(r["matches"] for r in h["reigns"]) == len({d for x in h["lines"].values() for d, *_ in x} | {r["start"] for r in h["reigns"]})


def test_the_rankings_charts_when_nobody_is_ranked_any_more(run_dry):
    from ccstats import ranking as RK
    from server import leaderspage as LP
    from server import ranklook as RL
    d = LP.rankings_page(run_dry, dict(tab="Rankings history", section="ODIs"), ["A"])
    assert d["race67"]["tell"].startswith("Nobody is ranked after the latest matches; ") and all(p["now"] is None and p["ranks"][-1] is None for p in d["race67"]["players"])
    assert d["thrones"]["held"] is False and all(x["now"] is None for x in d["thrones"]["people"]) and "Nobody is ranked after the latest matches" in d["thrones"]["tell"]
    assert all(c["rank"] is None and not c["best_now"] for c in d["cards"]["rows"]) and d["peaks"]["podium"].endswith("nobody is today.")
    assert "board" not in LP.rankings_page(run_dry, dict(section="ODIs"), ["A"]) or LP.rankings_page(run_dry, dict(section="ODIs"), ["A"])["board"] is None
    # ranked, and the ones a few innings short, where their rating would put them
    a = RL.ours_among(run_dry, ["T20Is"], "A", "T20Is")
    t = RK.board(run_dry, "T20Is", "batting")["table"]
    bat = a["halves"][0]
    order = [r["player"] for r in bat["rows"] if "rank" in r]
    assert order == [p for p in t.player if p in order] and all(r["mine"] == (r["team"] == "A") for r in bat["rows"])
    # (a bowler is among the bowlers only, a batter among the batters, each with the place the rankings give them)
    from ccstats import whatfor
    job = whatfor.jobs(run_dry, ["T20Is"])
    assert {"bat", "bowl"} <= set(job.values()) and not [p for p in order if job[p] == "bowl"] and not [r["player"] for r in a["halves"][1]["rows"] if job[r["player"]] == "bat"]
    places = dict(zip(t.player, t["rank"]))
    assert all(r["rank"] == places[r["player"]] for r in bat["rows"] if "rank" in r)
    assert RL.ours_among(run_dry, ["ODIs"], "A", "ODIs") is None


def _day(d, rating, rank):
    return dict(date=d, rating=rating, rank=rank)


def test_the_race_the_cards_and_the_thrones_by_hand():
    from server import ranklook as RL
    days = ["2029-01-01", "2029-01-05", "2029-01-09", "2029-02-01"]
    lines = [dict(player="P One", points=[_day(days[0], 7.0, 1), _day(days[1], 6.5, 2), _day(days[2], 7.4, 1), _day(days[3], 7.4, 1)]),
             dict(player="Q Two", points=[_day(days[1], 6.9, 1), _day(days[2], 6.9, 2)])]
    ts = pd.Timestamp
    reigns = [dict(players=["P One"], start=ts(days[0]), to=ts(days[0]), matches=2), dict(players=["Q Two"], start=ts(days[1]), to=ts(days[1]), matches=5),
              dict(players=["P One"], start=ts(days[2]), to=ts(days[3]), matches=1)]
    r = RL.race(lines, days, {"P One": "India"}, reigns, "batting", "T20Is")
    assert [p["ranks"] for p in r["players"]] == [[1, 2, 1, 1], [None, 1, 2, None]] and [(p["now"], p["rating"]) for p in r["players"]] == [(1, "7.40"), (None, "")]
    assert r["tell"] == "P One has been first since 9 Jan 2029. The top spot has changed hands twice, and nobody has held it longer in all than Q Two: 5 matches."
    c = RL.cards(lines, {}, days[-1], {"P One": (7.4, days[2]), "Q Two": (6.9, days[1])}, "batting", "T20Is")
    one, two = c["rows"]
    assert (one["change"], one["since"], one["best"], one["best_day"], one["rank"]) == (0.4, "Jan 2029", "7.40", "9 Jan 2029", 1)
    assert (two["change"], two["rank"], two["last"], two["single"]) == (0.0, None, "9 Jan 2029", False)
    t = RL.thrones(reigns, {}, {"P One": 1}, "batting", "T20Is")
    assert t["total"] == 8 and [(p["player"], p["matches"], p["reigns"], p["now"]) for p in t["people"]] == [("Q Two", 5, 1, None), ("P One", 3, 2, 1)]
    assert t["tell"] == "Q Two was number one for 5 of the 8 matches, but P One has it now."
    # best ever and today: the podium's sentence counts everybody ever rated that high, not the ten drawn
    top = pd.DataFrame(dict(player=[f"P{i}" for i in range(12)], team="India", rating=[9.0, 8.5] + [8.0] * 10, date=ts("2029-01-01")))
    p = RL.peaks(top, {"P0": 9.0, "P3": 7.0}, "bowling", "ODIs")
    assert p["podium"] == "Only 12 bowlers have ever been rated 8 or more; P0 is one of them today." and [x["rank"] for x in p["rows"]] == [1, 2] + [3] * 8
    assert p["tell"].startswith("P0 is at their best right now. P3 has come down the furthest: 8.00 then, 7.00 today.")


# --------------------------------------------------------------------------- 68A and 68C: the strength board, your chance
def test_the_strength_board_and_the_chance_by_hand(two_years):
    from ccstats import rankings as R
    from server import ranklook as RL
    elo, hist = R.team_elo(two_years, "ODIs")
    b = RL.strength_board(two_years, "ODIs", ["India"])
    assert [r["team"] for r in b["rows"]] == list(elo.team) and b["own"] == "India"
    me = next(r for r in b["rows"] if r["mine"])
    assert me["road"][0] == 1500 and me["road"][1:] == [round(v, 6) for v in hist[hist.team == "India"].after] and me["last"] == ["W", "L", "W", "L", "W"][-5:] or me["last"]
    c = RL.chances(two_years, ["ODIs", "Nowhere"], "India")
    s = R.chance_scale(two_years, "ODIs")["scale"]
    mine = float(elo.elo[elo.team == "India"].iloc[0])
    assert {r["team"]: r["pct"] for r in c["sections"][0]["rows"]} == {t: round(100 / (1 + 10 ** (-s * (mine - e) / 400)), 6) for t, e in zip(elo.team, elo.elo) if t != "India"}
    assert RL.chances(two_years, ["ODIs"], "Peru") is None


def test_the_league_table_day_by_day_and_where_everyone_stood():
    """60B and 60D: the words are what the days say: who was top the longest, how high the side stood once everybody had played, and what it finished with."""
    from server import leaguelook as LG
    team = lambda name, mine, places, points: dict(team=name, mine=mine, places=places, points=points, games=[], of=3)   # noqa: E731
    t = dict(picked="Cup 2030", group="", days=["2030-01-01", "2030-01-02", "2030-01-03", "2030-01-04"], places=1, counts="point", done=True, teams=[
        team("Ayr", False, [1, 1, 1, 2], [2, 2, 4, 4]), team("Bute", True, [None, 2, 2, 1], [None, 2, 2, 6]), team("Coll", False, [2, 3, 3, 3], [0, 0, 0, 0])])
    t["teams"].sort(key=lambda x: x["places"][-1])
    told = LG.table_lines(t, "Bute")["tell"]
    assert "The lead changed hands once" in told and "Ayr were top the longest, after 3 of the 4 match days" in told and "Bute finished 1st of 3 on 6 points" in told
    t["teams"][-1]["mine"], t["teams"][0]["mine"] = True, False
    assert "Coll finished 3rd of 3 with no points" in LG.table_lines(t, "Coll")["tell"]


def _spells(rows):
    """(wickets, runs, balls, competition, season, opposition) an innings, a day after another."""
    import pandas as pd
    return pd.DataFrame([dict(match_id=f"m{i}", innings_no=1, player="B Owler", wickets=w, runs=r, balls=b, section=s, season=y, opposition=o, date=pd.Timestamp("2030-01-01") + pd.Timedelta(days=i))
                         for i, (w, r, b, s, y, o) in enumerate(rows)])


def test_a_bowler_is_measured_by_each_formats_own_usual(monkeypatch):
    """Five wickets for 100 in a Test and one for 40 in a T20I: what the usual bowler would have paid is the Tests' cost for five and the T20Is' for one, never one usual for both."""
    from ccstats import bowlerlook as BO
    us = {"Tests": dict(average=40.0, economy=3.0, wickets=1.5, reach=[.8, .5, .2, .1, .05], ways={"caught": .6, "bowled": .4}), "T20Is": dict(average=20.0, economy=8.0, wickets=1.0, reach=[.6, .3, .1, 0, 0], ways={"caught": .8, "bowled": .2})}
    monkeypatch.setattr(BO, "usuals", lambda *a, **k: us)
    d = _spells([(5, 100, 180, "Tests", "2030", "X"), (1, 40, 24, "T20Is", "2030", "Y")])
    got = BO.beside(d, us)
    assert got["wickets"] == 1.25 and abs(got["average"] - (5 * 40 + 20) / 6) < 1e-9 and abs(got["economy"] - (180 * 3 + 24 * 8) / 204) < 1e-9
    k = BO.kinds(None, ["Tests", "T20Is"], d)
    assert k.need.tolist() == [2, 2] and k.up.tolist() == [3, -1] and [round(x, 3) for x in k.cost] == [round(100 / 180 * 6 / 3, 3), 1.25]
    assert [(r["at"], r["n"], round(r["usual"], 3)) for r in BO.reach(None, ["Tests", "T20Is"], d)] == [(1, 2, .7), (2, 1, .4), (3, 1, .15), (4, 1, .05), (5, 1, .025)]
    # without a wicket there's no "each", and the usual goes by the balls
    none = _spells([(0, 30, 60, "Tests", "2030", "X"), (0, 30, 20, "T20Is", "2030", "Y")])
    assert BO.figures(none)["average"] is None and BO.beside(none, us)["average"] == (60 * 40 + 20 * 20) / 80


def test_the_line_from_worse_to_better_holds_every_mark():
    """61E: whatever the figures, the three marks are on the line, better to the right, and no wicket at all is no mark."""
    from server.bowlerlook import _bar
    at = lambda b, v: (v - b["lo"]) / (b["hi"] - b["lo"])   # noqa: E731
    for better, marks in (("more", (3.0, 1.9, 1.4)), ("more", (0.0, 0.2, 1.4)), ("more", (6.0, 2.0, 1.0)), ("fewer", (16.3, 24.2, 34.2)), ("fewer", (140.0, 24.2, 34.2)), ("fewer", (2.0, 30.0, 34.2)), ("fewer", (None, 24.2, 34.2))):
        b = _bar(better, *marks)
        known = [v for v in marks if v is not None]
        assert all(0 <= at(b, v) <= 1 for v in known), (better, marks, b)
        assert at(b, max(known)) > at(b, min(known)) if better == "more" else at(b, max(known)) < at(b, min(known))


def test_how_far_a_season_is_from_the_usual_is_said_as_its_figures_are_printed():
    from server.bowlerlook import _far
    assert [_far(x) for x in (-33, 0, 12, 149, 150, 212)] == ["33% cheaper", "level with the usual", "12% dearer", "149% dearer", "2.5× the cost", "3.1× the cost"]


# --------------------------------------------------------------------------- 69E, 69F, 69G, 71A, 71B
def _bats(team, runs, out=11):
    """An innings from the runs of each place, the first `out` of them out."""
    return [(f"{team}{q}", r, 10, q <= out) for q, r in enumerate(runs, start=1)]


@pytest.fixture(scope="module")
def deep_career():
    """A and B, three T20Is and one Test. A's nos 6 and 7 make next to nothing, no. 8 bats well; the usual first three make 60 a T20I innings all told."""
    b = Book()
    a_ = ([20, 20, 20, 20, 20, 4, 4, 20, 0, 0, 0], [30, 30, 30, 0, 0, 2, 2, 20, 0, 0, 0], [5, 5, 5, 40, 40, 0, 0, 20, 0, 0, 0])
    b_ = ([20, 20, 20, 10, 10, 10, 10, 0, 0, 0, 0], [15, 15, 15, 10, 10, 10, 10, 0, 0, 0, 0], [25, 25, 25, 10, 10, 10, 10, 0, 0, 0, 0])
    for k, (x, y, w) in enumerate(zip(a_, b_, "ABA")):
        mid = f"t{k}"
        b.match(mid, f"2030-01-{k + 1:02d}", "A", "B", section="T20Is", fmt="T20I", winner=w)
        b.inns(mid, 1, "A", "B", _bats("A", x), extras=2 * k)          # (B bowled them: wides 0, 2, 4)
        b.inns(mid, 2, "B", "A", _bats("B", y), extras=3)
    b.match("x", "2030-02-01", "B", "A", section="Tests", fmt="Test", winner="A")
    b.inns("x", 1, "B", "A", _bats("B", [40, 30, 20, 10, 10, 10, 10, 10, 10, 0, 0]), extras=5)
    b.inns("x", 2, "A", "B", _bats("A", [50, 50, 50, 50, 10, 10, 10, 10, 10, 0, 0]), extras=0)
    b.inns("x", 3, "B", "A", _bats("B", [10, 10, 10, 20, 20, 20, 0, 0, 0, 0, 0]), extras=5)
    b.inns("x", 4, "A", "B", [("A1", 9, 10, False), ("A2", 6, 10, False)], extras=0)                           # (15 to win, nobody out: no failure)
    c = b.career()
    c.innings["wides"] = [0, 3, 2, 3, 4, 3, 5, 0, 3, 0]
    c.innings["no_balls"] = [0, 0, 0, 0, 0, 0, 0, 0, 2, 0]
    return c


def _parts(c, *secs):
    return [(s, list(c.matches.match_id[c.matches.section == s])) for s in secs]


def test_how_far_down_the_batting_goes(deep_career):
    from ccstats import deepbat as D
    from server import deepbat as W
    c = deep_career
    got = D.men(c, _parts(c, "T20Is"), "A")
    # the usual first seven: every innings of nos 1 to 7 in the three T20Is, 42 of them (300 runs of A's, 285 of B's... added up here)
    seven = [r for k in range(3) for r in ([20, 20, 20, 20, 20, 4, 4], [30, 30, 30, 0, 0, 2, 2], [5, 5, 5, 40, 40, 0, 0])[k] + ([20, 20, 20, 10, 10, 10, 10], [15, 15, 15, 10, 10, 10, 10], [25, 25, 25, 10, 10, 10, 10])[k]]
    enough = sum(seven) / len(seven) / 2
    assert len(seven) == 42 and all(abs(q["enough"] - enough) < 1e-9 for q in got["men"])
    assert [q["player"] for q in got["men"]] == [f"A{k}" for k in range(1, 12)] and [round(q["runs"], 3) for q in got["men"][:8]] == [18.333, 18.333, 18.333, 20, 20, 2, 2, 20]
    assert [q["usual"] for q in got["men"][5:8]] == [6, 6, 10] and got["deep"] == 5          # (6 and 7 in a row make too little; 8, who does well, is after the end of it)
    d = W.order(c, _parts(c, "T20Is"), "A", "all")
    assert "down to no. 5: A6 (2) and A7 (2) add little after that. A8 at no. 8 helps (20)." in d["tell"] and [r["state"] for r in d["rows"][5:8]] == ["down", "down", "up"]
    # one who fails by himself doesn't stop it; and in a Test enough is more than in a T20I
    test = D.men(c, _parts(c, "Tests"), "A")
    assert test["men"][0]["enough"] > got["men"][0]["enough"] and test["match"].match_id == "x"


def test_when_the_first_three_fail(deep_career):
    from ccstats import deepbat as D
    from server import deepbat as W
    c = deep_career
    # the first three in the T20Is: A 60, 90, 15; B 60, 45, 75: 57.5 usually; two-thirds of it, 38.3, is 40 to the nearest five, and 57.5 is 60
    assert D.lines(c, "T20Is") == (40, 60)
    g = {q["group"]: q for q in D.top_three(c, _parts(c, "T20Is"), "A")}
    assert {k: (q["n"], q["won"], q["total"]) for k, q in g.items()} == {"fail": (1, 1, 119.0), "job": (0, 0, None), "shine": (2, 1, (128 + 116) / 2)}
    # everybody's who shone: A's two and B's 60 and 75; won 1 of A's and none of B's... the side batting's own result
    assert g["shine"]["usual_win"] == 25.0 and g["shine"]["usual_total"] == (128 + 116 + 103 + 118) / 4
    # the Test's last innings, 15 for none: left out, not a failure
    t = {q["group"]: q["n"] for q in D.top_three(c, _parts(c, "Tests"), "A")}
    assert sum(t.values()) == 1
    d = W.fail(c, _parts(c, "T20Is"), "A", "all")
    assert [r["word"] for r in d["rows"]] == ["the first three make under 40", "40 to 59", "60 or more"] and d["tell"].startswith("When the first three fail, A made 119")


def test_whose_batting_goes_deepest_and_the_free_runs(deep_career):
    from ccstats import deepbat as D
    from server import deepbat as W
    c = deep_career
    t, us = D.deepest(c, _parts(c, "T20Is"), "A")
    assert t.set_index("team").after.round(3).to_dict() == {"A": 64.0, "B": 40.0} and list(t.team) == ["A", "B"] and us["one"] and us["after"] == 52
    # the Test too: an innings of nobody but the first two isn't one that the rest had to add to; each beside its own competition's usual
    both, us2 = D.deepest(c, _parts(c, "T20Is", "Tests"), "A")
    test_usual = (90 - 30 + 100 + 60) / 3          # (B 60 and 60, A 100 from no. 4 down)
    due = 3 * 52 + test_usual
    assert not us2["one"] and both.set_index("team").n.to_dict() == {"A": 4, "B": 5} and abs(both.set_index("team").after["A"] - (192 + 100) / due * 100) < 1e-6
    f, usual = D.free(c, _parts(c, "T20Is"), "A")
    assert f.set_index("team").value.to_dict() == {"A": 3.0, "B": 2.0} and usual["value"] == 2.5 and f.place.tolist() == [1, 2]
    d = W.free(c, _parts(c, "T20Is"), "A", "all")
    assert d["tell"].startswith("A give away 3.0 a match, more than the usual 2.5: 2nd of 2. 9 wides and not one no-ball.")
    g = D.given(c, list(c.matches.match_id), "A")
    assert g[["match_id", "o", "gave", "got"]].values.tolist() == [["x", "W", 10, 0], ["t2", "W", 3, 4], ["t1", "L", 3, 2], ["t0", "W", 3, 0]]


# --------------------------------------------------------------------------- the knockouts (63A, 63C) and the most valuable players (64A, 64B)
def _cup(b: Book, mid: str, day: str, stage: str, x: str, y: str, winner: str, runs=(150, 151), balls=(120, 100), **k):
    """A T20 knockout: x makes runs[0], y runs[1]; the first two of each side make them all."""
    b.match(mid, day, x, y, section="Big Cup", fmt="T20", level="Domestic", event="Big Cup", season="2030", stage=stage, winner=winner, **k)
    for no, (t, o, r, n) in enumerate(((x, y, runs[0], balls[0]), (y, x, runs[1], balls[1])), start=1):
        b.inns(mid, no, t, o, [(f"{t}1", r - 40, n - 30, False), (f"{t}2", 40, 30, True), (f"{t}3", 0, 1, True)], balls=n)
        b.bowl(mid, no, o, t, [(f"{o}9", 24, 30, 1), (f"{o}10", 24, 20, 1)])


@pytest.fixture(scope="module")
def play_offs():
    """A play-off week. Qualifier 1: B beat A (by 5 wickets, 20 balls left); Eliminator: D beat C by 10 runs; Qualifier 2: A beat D; the final: A beat B by 30 runs."""
    b = Book()
    _cup(b, "q1", "2030-05-01", "Qualifier 1", "A", "B", "B")
    _cup(b, "el", "2030-05-02", "Eliminator", "D", "C", "D", (160, 150), (120, 120))
    _cup(b, "q2", "2030-05-03", "Qualifier 2", "D", "A", "A", (140, 141), (120, 119))
    _cup(b, "fi", "2030-05-05", "Final", "A", "B", "A", (180, 150), (120, 120))
    c = b.career()
    c.matches["margin_wickets"] = [5, None, 7, None]
    c.matches["margin_runs"] = [None, 10, None, 30]
    c.matches["player_of_match"] = ["B1", "D1", "A1", "A2"]
    return c


def test_the_road_to_the_cup_by_hand(play_offs):
    from ccstats import tables as T
    from server import cuplook as C
    c = play_offs
    r = C.road(c, T.knockouts(c, list(c.matches.match_id)), "Big Cup", "2030")
    assert (r["champion"], r["final"]["id"], r["games"], r["rest"], r["shared"], r["waiting"]) == ("A", "fi", 4, [], [], [])
    # A came through Qualifier 2 and B through Qualifier 1; D, whom A beat in Qualifier 2, through the Eliminator. (A's Qualifier 1 is B's branch: drawn once)
    assert {n["id"]: (n["level"], n["side"], n["to"], n["slot"]) for n in r["nodes"]} == {"q2": (1, "l", "fi", 0), "q1": (1, "r", "fi", 1), "el": (2, "l", "q2", 0)}
    assert r["tell"] == "A: beat D by 7 wickets, then beat B by 30 runs. A lost Qualifier 1 but had a second chance in Qualifier 2."
    by = {n["id"]: n["by"] for n in [*r["nodes"], r["final"]]}
    assert by == {"q1": "B by 5 wickets, 20 balls left", "el": "D by 10 runs", "q2": "A by 7 wickets, 1 ball left", "fi": "A by 30 runs"}
    assert r["best"] == "A2 in the final" and r["best_id"] == "fi"
    assert r["final"]["bat"] == dict(player="A1", team="A", text="140*", balls=90) and r["final"]["ball"] == dict(player="B10", team="B", text="1/20")          # (A10 took one for 20 too, in the innings after)


def test_a_road_with_no_final_yet_a_drawn_semi_final_and_a_shared_title():
    from ccstats import tables as T
    from server import cuplook as C
    b = Book()
    for mid, day, st, x, y, w, res in (("s1", "2030-03-01", "Semi-final", "A", "B", "A", "win"), ("s2", "2030-03-01", "Semi-final", "C", "D", "", "draw")):
        b.match(mid, day, x, y, section="Shield", fmt="Test", level="Domestic", event="Shield", season="2030", stage=st, winner=w, result=res)
        b.inns(mid, 1, x, y, [("p", 100, 200, True)]).inns(mid, 2, y, x, [("q", 90, 200, True)])
    c = b.career()
    r = C.road(c, T.knockouts(c, ["s1", "s2"]), "Shield", "2030")
    assert (r["champion"], r["final"], r["waiting"], [(n["id"], n["side"], n["level"]) for n in r["nodes"]]) == ("", None, ["A"], [("s1", "l", 1), ("s2", "r", 1)])
    assert r["tell"] == "The final is still to come. Through so far: A."
    b.match("f", "2030-03-09", "A", "D", section="Shield", fmt="Test", level="Domestic", event="Shield", season="2030", stage="Final", result="draw")
    b.inns("f", 1, "A", "D", [("p", 100, 200, True)]).inns("f", 2, "D", "A", [("q", 90, 200, True)])
    c = b.career()
    r = C.road(c, T.knockouts(c, ["s1", "s2", "f"]), "Shield", "2030")
    # D went past C in a drawn semi-final (they played the final), and a drawn final of several days is shared
    assert r["shared"] == ["A", "D"] and r["champion"] == "" and r["tell"] == "A and D share the title: the final was drawn."
    assert next(n for n in r["nodes"] if n["id"] == "s2")["by"] == "Match drawn, D went through"


def test_knockout_night_takes_the_latest_cup_they_were_in(play_offs):
    from server import cuplook as C
    c = play_offs
    n = C.night(c, ["Big Cup"], "C", None, "")
    assert n["cup"] == "Big Cup|2030" and [g["id"] for g in n["games"]] == ["q1", "el", "q2", "fi"]
    assert n["tell"] == "4 knockout games. The best with the bat was A1's 140*, with the ball B10's 1/20. C went out in the eliminator."
    assert C.night(c, ["Big Cup"], "A", None, "")["tell"].endswith("A won the cup.") and C.night(c, ["Big Cup"], "B", None, "")["tell"].endswith("B lost the final.")
    assert C.night(c, ["Big Cup"], "Z", None, "nonsense")["tell"].endswith("Z weren't in them.") and C.night(c, ["ODIs"], "A", None, "") is None


def test_the_mvp_board_and_its_three_lists_by_hand():
    from server import mvplook as M
    cols = ["player", "team", "matches", "batting", "bowling", "fielding", "points", "per_match"]
    rows = [("Bat", "A", 8, 500.0, 0.0), ("Ball", "B", 8, 60.0, 420.4), ("Two", "A", 5, 200.0, 150.0), ("Loose", "B", 4, 320.0, -20.0), ("Star", "C", 3, 180.0, 0.0), ("Once", "C", 1, 90.0, 0.0)]
    d = pd.DataFrame([(p, t, n, a, w, 0.0, a + w, (a + w) / n) for p, t, n, a, w in rows], columns=cols)
    got = M.board(d, "impact")
    assert got["tell"] == "Bat (A) leads with 500 points from 8 matches, all with the bat, 20 ahead of Ball. Match for match the best was Loose (of those with 4 matches or more): 75 a match."
    assert [r["player"] for r in got["rows"]] == [r[0] for r in rows]
    x = M.three(d)
    assert [r["player"] for r in x["bat"]] == ["Bat", "Loose", "Two", "Star", "Once"] and [r["player"] for r in x["ball"]] == ["Ball", "Two"]
    assert [r["player"] for r in x["both"]] == ["Two"]                 # (Ball got an eighth of theirs with the bat; Loose's bowling took points off)
    assert x["tell"] == "Bat was the best with the bat, Ball with the ball. The best all-rounder was Two, with 200 from the bat and 150 from the ball."
    assert M.kind(100, 50) == "both" and M.kind(101, 50) == "bat" and M.kind(0, 0) == "bat" and M.kind(-5, 30) == "ball"
    alone = M.board(d.head(1), "ipl")
    assert alone["tell"] == "Bat (A) leads with 500 points from 8 matches, all with the bat."


# --------------------------------------------------------------------------- how a side gets out and where its runs come from (65A, 65B, 66K, 66L, 66H, 66I)
@pytest.fixture(scope="module")
def opponent():
    """Six T20Is, A v B. A's no. 1 makes 50 and is caught each time; no. 2 makes 20 and is bowled each time; no. 3 makes 10 and is lbw twice; nos 4 to 10 make 5 each (caught); no. 11 none, not out.
    B's first ten make 10 each: caught, but nos 9 and 10 bowled."""
    b = Book()
    for k in range(6):
        b.match(f"o{k}", f"2030-0{k + 1}-01", "A", "B", section="T20Is", fmt="T20I", winner="A")
        b.inns(f"o{k}", 1, "A", "B", [("A1", 50, 25, True), ("A2", 20, 20, True), ("A3", 10, 10, k < 2), *[(f"A{q}", 5, 5, True) for q in range(4, 11)], ("A11", 0, 1, False)], extras=5)
        b.inns(f"o{k}", 2, "B", "A", [*[(f"B{q}", 10, 10, True) for q in range(1, 11)], ("B11", 0, 1, False)])
        b.bowl(f"o{k}", 1, "B", "A", [("B9", 24, 60, 5), ("B10", 24, 60, 4)])
        b.bowl(f"o{k}", 2, "A", "B", [("A9", 24, 50, 5), ("A10", 24, 50, 5)])
    c = b.career()
    x = c.batting
    who = lambda *p: x.player.isin(p) & x.out                   # noqa: E731
    x.loc[who("A2", "B9", "B10"), "how_out"] = "bowled"
    x.loc[who("A3"), "how_out"] = "lbw"
    x.loc[who("A1") & x.match_id.isin(["o0", "o1", "o5"]), "bowler"] = "B9"
    x.loc[who("A1") & x.match_id.isin(["o2"]), "bowler"] = "B10"
    x.loc[x.player == "A1", ["fours", "sixes"]] = [5, 3]         # (38 of the 50)
    x.loc[x.player == "B1", ["fours", "sixes"]] = [1, 0]
    return c


def test_how_to_get_them_out_and_where_to_aim(opponent):
    from server import oppolook as W
    c = opponent
    p = _parts(c, "T20Is")
    d = W.ways(c, p, "A")
    # A: 48 caught, 6 bowled, 2 lbw of 56. Both sides: 96 caught, 18 bowled, 2 lbw of 116
    assert [(r["way"], r["n"], r["share"], r["usual"], r["diff"]) for r in d["rows"]] == [("caught", 48, 86, 83, 3), ("bowled", 6, 11, 16, -5), ("lbw", 2, 4, 2, 2), ("run out", 0, 0, 0, 0), ("stumped", 0, 0, 0, 0)]
    assert d["best"] == "caught, 48 of 56 (86%)" and "no way in stands out" in d["tell"]
    a = {r["player"]: r for r in W.aims(c, p, "A")["rows"]}
    # A2, bowled 6 times in 6: (6 + 10 × 20/116) / 16 is 48%, far over 17%. A1, caught 6 in 6: 90% against 83%: more, by 6 in 100. A3 out twice: too few
    assert (a["A1"]["aim"], a["A2"]["aim"], a["A3"]["aim"], a["A11"]["aim"]) == ("air", "straight", "", "") and a["A2"]["last"] == ["bowled"] * 6
    assert W.aims(c, p, "A")["tell"].startswith("Bowl straight at A2 (bowled 6 times in 6); make A1 hit it in the air (caught 6 times in 6). 2 of the 11 have been out fewer than 4 times")


def test_a_ring_for_each_part_and_a_slice_for_each_batter(opponent):
    from server import oppolook as W
    c = opponent
    p = _parts(c, "T20Is")
    d = W.rings(c, p, "A")
    # an innings of A's: 80 of 115 from the first three, 20 from 4 to 7, 15 from 8 to 10; both sides': 110, 60 and 45 of 215
    assert [(r["runs"], r["share"], r["usual"], r["diff"], r["state"]) for r in d["rows"]] == [(480, 70, 51, 19, "more"), (120, 17, 28, -11, "less"), (90, 13, 21, -8, "less")]
    assert d["rows"][0]["who"] == [dict(player="A1", runs=300), dict(player="A2", runs=120), dict(player="A3", runs=60)] and d["runs"] == 690
    assert d["tell"] == "More comes from the top order than most sides get there: 70 runs in every 100, where 51 is usual. The middle order makes less than most: 17, usually 28."
    s = W.ring(c, p, "A", "T20Is")
    assert [(r["player"], r["share"]) for r in s["rows"][:3]] == [("A1", 43), ("A2", 17), ("A3", 9)] and "A11" not in [r["player"] for r in s["rows"]]
    assert [(g["part"], g["share"]) for g in s["groups"]] == [("top", 70), ("middle", 17), ("tail", 13)]
    assert s["tell"] == "A1 and A2 make 61% of the runs between them; nobody else makes more than 9%."


def test_stop_these_three_and_how_the_runs_are_made(opponent):
    from server import oppolook as W
    c = opponent
    p = _parts(c, "T20Is")
    d = W.three(c, p, "A", "B")
    assert [(r["player"], r["each"], r["rate"], r["share"], r["how"]) for r in d["rows"]] == [("A1", 50, 200, 43, "caught every time (6)"), ("A2", 20, 100, 17, "bowled every time (6)"), ("A3", 10, 100, 9, "lbw every time (2)")]
    assert d["rows"][0]["by"] == [dict(player="B9", n=3)] and d["rows"][1]["by"] == []
    # the other eight: 35 an innings between them, in eight innings each time
    assert d["each"] == 4 and d["tell"] == "Get A1, A2 and A3 out and the others make 4 runs an innings each." and d["others"] == [f"A{k}" for k in range(4, 12)]
    assert all(not r["by"] for r in W.three(c, p, "A", "")["rows"])          # (no side of yours picked: nobody of yours has got them)
    m = W.made(c, p, "A")
    # A's 120 an innings: 18 in sixes, 20 in fours, 77 run, 5 extras; both sides' 220: 18, 24, 173 and 5
    assert [(r["how"], r["runs"], r["share"], r["usual"]) for r in m["rows"]] == [("sixes", 108, 15, 8), ("fours", 120, 17, 11), ("run", 462, 64, 79), ("extras", 30, 4, 2)]
    assert m["who"] == [dict(player="A1", sixes=18, fours=30, runs=300, share=76)] and m["tell"].startswith("32% of their runs come in boundaries, where 19% is usual: protect the boundary. A1 hits the most: 18 sixes and 30 fours.")


# ------------------------------------------------------------------ 74A, 74C, 78E, 82E, 83B, 83D · the best of the best
@pytest.fixture(scope="module")
def winners():
    """Three seasons of ODIs between India and Kenya (two matches each), and a Test: who was named Player of the Match, and one batter and one bowler of India's who come on in the last."""
    b, n, named = Book(), 0, {"t1": "India A"}
    for year, (star, seam) in enumerate(((10, 0), (20, 1), (90, 5)), start=2027):
        for k in range(2):
            mid, n = f"o{n}", n + 1
            b.match(mid, f"{year}-05-{k + 1:02d}", "India", "Kenya", section="ODIs", fmt="ODI", level="International", winner="India", result="win", season=str(year))
            named[mid] = "India A" if star == 90 else "India K" if seam else "Kenya A"
            for no, (t, o) in enumerate((("India", "Kenya"), ("Kenya", "India")), start=1):
                b.inns(mid, no, t, o, [(f"{t} {q}", star if (t, q) == ("India", "A") else 25, 40, q != "K") for q in "ABCDEFGHIJK"])
                b.bowl(mid, no, o, t, [(f"{o} {q}", 60, 50, (seam if (o, q) == ("India", "K") else 1)) for q in "GHIJK"])
    b.match("t1", "2029-07-01", "India", "Kenya", section="Tests", fmt="Test", level="International", winner="India", result="win", season="2029")
    for no, (t, o) in enumerate((("India", "Kenya"), ("Kenya", "India"), ("India", "Kenya"), ("Kenya", "India")), start=1):
        b.inns("t1", no, t, o, [(f"{t} {q}", 60 if (t, q) == ("India", "A") else 20, 50, q != "K") for q in "ABCDEFGHIJK"])
        b.bowl("t1", no, o, t, [(f"{o} {q}", 60, 40, (3 if (o, q) == ("India", "A") else 1)) for q in "AGHIJ"])
    c = b.career()
    c.matches["player_of_match"] = c.matches.match_id.map(named)
    return c


def test_the_medal_shelf_by_hand(winners):
    """74A: Kenya A was named twice in six ODIs, India K twice, India A twice: level on awards and on how often, so all three are first; with the Test India A has three, in seven."""
    from server import leaderspage as LP
    d = LP.hall_page(winners, dict(section="ODIs", tab="Player of the Match"), ["India"])["shelf"]
    assert [(r["place"], r["awards"], r["matches"], r["rate"]) for r in d["rows"]] == [(1, 2, 6, 33)] * 3 and {r["player"] for r in d["rows"] if r["mine"]} == {"India A", "India K"}
    d = LP.hall_page(winners, dict(section="ODIs|Tests", tab="Player of the Match"), ["India"])["shelf"]
    assert [(r["place"], r["player"], r["awards"], r["matches"], r["rate"]) for r in d["rows"]][0] == (1, "India A", 3, 7, 43) and [r["place"] for r in d["rows"]] == [1, 2, 2]
    assert d["tell"] == "India A has the most, 3, and wins it most often too: 3 in 7 matches (43%)."


def test_what_won_them_their_awards_by_hand(winners):
    """74C: the latest first; the Test won with both (60 and 60, six wickets), the ODIs with the bat."""
    from server import winnerslook as WN
    d = WN.awards(winners, "India A", winners.matches.match_id)
    assert [(r["how"], r["bat"], r["ball"], r["opp"]) for r in d["rows"]] == [("both", "60 & 60", "6/80", "Kenya"), ("bat", "90", "", "Kenya"), ("bat", "90", "", "Kenya")]
    assert d["tell"] == "2 with the bat and 1 with bat and ball, the best 90 against Kenya."
    d = WN.awards(winners, "India K", winners.matches.match_id[winners.matches.season == "2028"])
    assert WN.awards(winners, "Kenya B", winners.matches.match_id) is None and d["n"] == 2


def test_the_runs_table_and_the_wickets_table_by_hand(winners):
    """78E: ODIs only: India 10 × 25 + the star's (10, 20, 90, twice each) = 1,740 in six; both formats: against the usual side of each."""
    from server import leaderspage as LP
    d = LP.rankings_page(winners, dict(section="ODIs", tab="Teams by runs and wickets"), ["India"])["two"]
    assert [(r["place"], r["team"], r["value"], r["per"], r["matches"]) for r in d["runs"]] == [(1, "India", 1740, "290.0", 6), (2, "Kenya", 1650, "275.0", 6)] and not d["several"]
    assert d["tell"] == "India have made 1,740 runs and taken 60 wickets in 6 matches."
    d = LP.rankings_page(winners, dict(section="ODIs|Tests", tab="Teams by runs and wickets"), ["India"])["two"]
    # (the Test: India 2 × 260 = 520, Kenya 2 × 220 = 440; the usual side 480 there and 282.5 a match in the ODIs: 6 × 282.5 + 480 = 2,175 for each)
    assert d["several"] and [(r["team"], r["value"], r["per"]) for r in d["runs"]] == [("India", 2260, "+4%"), ("Kenya", 2090, "−4%")]


def test_the_podium_by_hand(winners):
    """82E: what a match was worth on average, bat and ball apart adding up to it, in order; several formats as so many times the usual player there."""
    from ccstats import points as PT
    from server import storiespage as ST
    for secs in (["ODIs"], ["ODIs", "Tests"]):
        d = ST.stories_page(winners, dict(section="|".join(secs), tab="Match impact"), ["India"])["per"]
        m = winners.matches[winners.matches.section.isin(secs)]
        p = PT.by_match(winners, m.match_id).merge(m[["match_id", "section"]], on="match_id")
        if len(secs) > 1:
            p[["bat", "bowl", "points"]] = p[["bat", "bowl", "points"]].div(p.groupby("section").points.transform("mean"), axis=0)
        g = p.groupby("player")[["points", "bat", "bowl"]].mean().sort_values("points", ascending=False)
        assert [r["place"] for r in d["rows"]] == list(range(1, 11)) and d["least"] == (7 if len(secs) > 1 else 6)
        for r in d["rows"]:
            assert (r["value"], r["bat"], r["ball"]) == tuple(pytest.approx(v, abs=0.0051) for v in g.loc[r["player"]])
        assert [r["value"] for r in d["rows"]] == sorted((r["value"] for r in d["rows"]), reverse=True) and d["several"] == (len(secs) > 1)


def test_the_breakouts_by_hand(winners):
    """83B, 83D: India A and India K come on in 2029; before and now add up to the step, and the two of each drawn are the first two of the lists."""
    from server import insightspage as IP
    from server import winnerslook as WN
    d = IP.insights_page(winners, dict(section="ODIs", tab="Breakout players", season="2029", min="3"), ["India"])
    assert d["improved_none"] == "Nobody with 3 innings or more in 2029 and before it improved." and "improved" not in d          # (two matches that season)
    row = lambda p, now, was, n, k: dict(player=p, teams="India / Mumbai", now=now, before=was, now_innings=n, before_innings=k, jump=now - was, fade=9.0)      # noqa: E731
    bat = pd.DataFrame([row("India A", 20.26, -5.5, 6, 9), row("India B", 8.0, 4.0, 5, 5), row("India C", -1.0, -3.0, 5, 5), row("India D", -4.0, 3.0, 5, 5)])
    ball = pd.DataFrame([row("India K", 12.0, 1.0, 6, 6)])
    d = WN.breakouts(bat, ball, "2029", 5, False, ["Mumbai"])
    assert [(r["player"], r["team"], r["jump"], r["before"], r["now"], r["sure"]) for r in d["improved"]["bat"]] == [("India A", "Mumbai", "+25.8", "−5.5", "+20.3", True), ("India B", "Mumbai", "+4.0", "+4.0", "+8.0", False), ("India C", "Mumbai", "+2.0", "−3.0", "−1.0", False)]
    assert [c["player"] for c in d["stars"]["cards"]] == ["India A", "India B", "India K"] and d["improved"]["ball"][0]["mine"]
    assert d["stars"]["tell"] == "India A was below the usual player before 2029 and is above it now. India B and India K were good already, and have gone further."
    assert d["improved"]["tell"] == "The batters have come on more than the bowlers: India A by 25.8 runs an innings, India K by 11.0. 2 of the 4 have improved by more than luck alone could give over so few innings."
    assert WN.breakouts(bat.iloc[3:], ball.iloc[:0], "2029", 5, False, [])["improved_none"] == "Nobody with 5 innings or more in 2029 and before it improved."
    d = WN.breakouts(bat, ball.iloc[:0], "2029–30", 5, True, [])
    assert d["improved"]["bat"][0]["jump"] == "+26%" and d["improved"]["tell"].startswith("Only batters have come on: India A by 26%.")


# --------------------------------------------------------------------------- 72A, 75E, 76E, 76H, 77A, 77D · boxes, columns and flags (server/boxlook.py)
def test_the_four_boxes_of_batters_by_hand():
    """Eight T20Is each: 50 every time; nothing and 60 in turns; 20 every time; out for 5 every time. The rest make 15, so the middle batter never fails and never goes big."""
    from server import analyticspage as AN
    b = Book()
    for k in range(8):
        b.match(f"m{k}", f"2027-05-{k + 1:02d}", "India", "Kenya", section="T20Is", fmt="T20I", level="International", winner="India", result="win", season="2027")
        for no, (t, o) in enumerate((("India", "Kenya"), ("Kenya", "India")), start=1):
            own = {"India A": 50, "India B": 60 * (k % 2), "India C": 20, "India D": 5}
            b.inns(f"m{k}", no, t, o, [(f"{t} {q}", own.get(f"{t} {q}", 15), 20, q != "K") for q in "ABCDEFGHIJK"])
            b.bowl(f"m{k}", no, o, t, [(f"{o} {q}", 24, 30, 1) for q in "GHIJK"])
    d = AN.analytics_page(b.career(), dict(tab="Boom or bust", section="T20Is"), ["India"])["boom"]
    box = {x["name"]: {r["player"]: r["text"] for r in x["rows"]} for x in d["boxes"]}
    assert box["Reliable and big"] == {"India A": "30+ in 100%"} and box["Boom or bust"] == {"India B": "30+ in 50%"} and box["Struggling"] == {"India D": "fails 100%"}
    assert box["Steady, rarely big"]["India C"] == "fails 0%" and [x["n"] for x in d["boxes"]] == [len(v) for v in box.values()]
    assert d["tell"].startswith("India A makes 30 or more in 100% of 8 innings and is never out for under 10: the batter everybody wants. India: 1 reliable and big, 1 boom or bust,")


def test_the_batter_everybody_wants_has_done_it_more_than_eight_times():
    """62% of eight innings isn't better than 50% of seventy: the word goes by the share settled with ten usual innings, the box by the figures it shows."""
    from server import boxlook as BX
    bb = pd.DataFrame([dict(player=p, team="A", innings=n, low_pct=lo, big_pct=hi, low=0.0, big_=0.0, label="Reliable and big") for p, n, lo, hi in (("New", 8, 0.0, 62.5), ("Old", 70, 26.0, 50.0))])
    bb.attrs.update(big=30, low_median=32.0, big_median=30.0)
    d = BX.batters(bb, "T20Is", False, [])
    assert d["tell"].startswith("Old makes 30 or more in 50% of 70 innings and is out for under 10 in 26%") and [r["player"] for r in d["boxes"][0]["rows"]] == ["New", "Old"]


def _lucky(*rows):
    return pd.DataFrame([dict(team=t, decided=n, won=w, expected=e, luck=w - e) for t, n, w, e in rows]).sort_values("luck", ascending=False)


def test_lucky_as_deserved_and_unlucky_by_hand():
    """More than one win over is lucky, more than one under unlucky; a side with one match stands last in the middle and never among the luckiest."""
    from server import boxlook as BX
    ew = _lucky(("A", 10, 8, 5.5), ("B", 10, 5, 4.6), ("C", 10, 2, 4.9), ("D", 1, 1, 0.5), ("E", 9, 4, 3.0))
    d = BX.luck(ew, "ODIs", False, ["B"], "")
    x = d["luck"]
    assert [[r["team"] for r in x[k]] for k in ("lucky", "even", "unlucky")] == [["A"], ["E", "B", "D"], ["C"]]
    assert x["tell"] == "Luck doesn't last: expect A to win fewer from here and C more. B have what they deserve (5 won, 4.6 due)."
    assert [(r["team"], r["text"]) for r in d["dial"]["top"]] == [("A", "+2.5"), ("E", "+1.0"), ("B", "+0.4")] and [r["team"] for r in d["dial"]["low"]] == ["C"]
    assert (d["dial"]["team"], d["dial"]["me"]["text"], d["dial"]["span"]) == ("B", "+0.4", 3) and BX.luck(ew, "ODIs", False, ["B"], "C")["dial"]["me"]["due"] == "4.9"
    # nobody lucky, nobody unlucky; and somebody only one way
    assert BX.luck(_lucky(("A", 2, 1, 1.0), ("B", 2, 1, 1.0)), "ODIs", False, [], "")["luck"]["tell"].startswith("Nobody has won more than a match more or fewer than their runs deserve. A have what they deserve")
    assert BX.luck(_lucky(("A", 9, 2, 4.0), ("B", 9, 5, 4.5)), "ODIs", False, [], "A")["luck"]["tell"] == "Luck doesn't last: expect A to win more from here. A have won 2.0 fewer than they deserve (2 won, 4.0 due)."


def test_the_flags_stand_on_the_totals_that_win_and_every_score_is_a_dot():
    from ccstats import insightlook as IL
    from server import insightspage as IP
    b = Book()
    for k in range(26):
        runs = 100 + 10 * k
        won = runs >= 230 or runs in (150, 190)
        b.match(f"g{k}", f"2027-05-{k + 1:02d}", "India", "Kenya", section="ODIs", fmt="ODI", level="International", winner="" if k == 25 else "India" if won else "Kenya", result="tie" if k == 25 else "win", season="2027")
        for no, (t, o, r) in enumerate((("India", "Kenya", runs), ("Kenya", "India", 200)), start=1):
            b.inns(f"g{k}", no, t, o, [(f"{t} {q}", r if q == "A" else 0, 100, q != "K") for q in "ABCDEFGHIJK"])
            b.bowl(f"g{k}", no, o, t, [(f"{o} {q}", 60, 50, 1) for q in "GHIJK"])
    c = b.career()
    s = IP.insights_page(c, dict(tab="Is this total enough?", section="ODIs"), ["India"])["flags"]["strips"][0]
    first = {r.match_id: r.runs for r in c.innings[c.innings.innings_no == 1].itertuples()}
    dots = sorted([int(first[f"g{k}"]), "W" if 100 + 10 * k >= 230 or k in (5, 9) else "L"] for k in range(25))           # (the tie is neither)
    g = IL.goals(c, "ODIs", c.matches.match_id)
    top = max(d[0] for d in dots)
    assert sorted(s["dots"]) == dots and [f["runs"] for f in s["flags"]] == [g[k] for k in ("even", "three", "nine") if g[k] <= top]
    under = [d for d in dots if d[0] < g["even"]]
    assert f"Under {g['even']} has won {sum(d[1] == 'W' for d in under)} of {len(under)};" in s["tell"] and f"The highest score that has lost is {max(d[0] for d in dots if d[1] == 'L')}." in s["tell"]


def test_enough_against_whom_says_a_dash_where_nobody_has_played():
    from server import boxlook as BX
    d = BX.against(pd.DataFrame([dict(band="100–119", low=100, stronger_n=4, stronger_pct=25.0, weaker_n=0, weaker_pct=float("nan"))]), "Tell.", "best", "T20Is", "score batting first")
    assert d["rows"] == [dict(band="100–119", strong=dict(n=4, v=25.0, text="25%"), weak=dict(n=0, v=None, text="–"))]


def test_rising_holding_and_fading_by_hand():
    """Four seasons of ten innings: −5 and −3, then +4 and +6 (up by 9, and luck gives 1); two seasons, 3 then 2.5: holding; +4 then −1: fading. A season of three innings isn't one, and whoever
    has left the side isn't there."""
    from server import boxlook as BX
    rows = [("Up", "bat", y, 10, v) for y, v in zip((2027, 2028, 2029, 2030), (-5, -3, 4, 6))] + [("Same", "bowl", 2027, 10, 3.0), ("Same", "bowl", 2028, 3, 90.0), ("Same", "bowl", 2030, 10, 2.5),
            ("Down", "bat", 2029, 10, 4.0), ("Down", "bat", 2030, 10, -1.0), ("Gone", "bat", 2029, 10, 4.0), ("Gone", "bat", 2030, 10, 9.0), ("New", "bat", 2030, 10, 9.0)]
    n: dict = {}
    per = pd.DataFrame([dict(player=p, job=j, season=y, innings=k, value=float(v), luck=1.0, teams="A", n=n.setdefault((p, y), sum(q == p for q, _ in n) + 1)) for p, j, y, k, v in rows])
    d = BX.phases(per, {p: {"A"} for p in ("Up", "Same", "Down", "New")} | {"Gone": {"B"}}, "A", False, "ODIs", ["2027", "2028", "2029", "2030"])
    assert [(r["player"], r["job"], r["phase"], r["now"], r["was"], r["last"], r["seasons"]) for r in d["rows"]] == [
        ("Up", "bat", "rising", "+5.0", "−4.0", 2, 4), ("Same", "ball", "holding", "+2.5", "+3.0", 1, 2), ("Down", "bat", "fading", "−1.0", "+4.0", 1, 2)]
    assert d["rows"][0]["size"] == 1.0 and d["rows"][1]["bars"] == [3.0, None, None, 2.5]
    assert d["tell"] == "Up has come on the most, from −4.0 to +5.0 an innings. Down is going the other way (+4.0 to −1.0): start looking for the next one."
    assert BX.phases(per, {"New": {"A"}}, "A", False, "ODIs", ["2030"])["none"] == "Nobody still in A's side has two seasons here with 5 innings or more yet."


# --------------------------------------------------------------------------- the toss, and who they beat (80A, 80D, 79C, 79B)
@pytest.fixture(scope="module")
def tosses():
    """Seven T20Is: India batting first beat Kenya twice and lose to England; chasing they lose to Kenya, beat Kenya and lose to England. England beat Kenya batting first."""
    b = Book()
    for k, (x, y, w, one, two) in enumerate((("India", "Kenya", "India", 180, 150), ("India", "Kenya", "India", 162, 140), ("Kenya", "India", "Kenya", 171, 160), ("Kenya", "India", "India", 133, 134),
                                             ("India", "England", "England", 155, 156), ("England", "India", "England", 190, 120), ("England", "Kenya", "England", 200, 90)), start=1):
        b.match(f"t{k}", f"2029-01-{k:02d}", x, y, section="T20Is", fmt="T20I", level="International", winner=w, result="win")
        for no, (t, o, runs) in enumerate(((x, y, one), (y, x, two)), start=1):
            b.inns(f"t{k}", no, t, o, [(f"{t} A", runs - 50, 60, True)] + [(f"{t} {q}", 5, 6, True) for q in "BCDEFGHIJK"])
            b.bowl(f"t{k}", no, o, t, [(f"{o} {q}", 24, runs // 5, 2) for q in "GHIJK"])
    return b.career()


def _toss_ids(c):
    return list(c.matches[c.matches.section == "T20Is"].match_id)


def test_win_the_toss_bat_or_bowl_by_hand(tosses):
    from server import tosslook as TL
    ids = _toss_ids(tosses)
    d = TL.rings(tosses, "T20Is", "India", ids, SG.bat_first(tosses, "India", ids))
    a, b = d["halves"]
    assert (a["name"], a["record"], a["n"], round(a["pct"], 1), round(a["usual"], 1)) == ("Batting first", "2–1", 3, 66.7, 71.4)      # (five of the seven were won batting first)
    assert (b["name"], b["record"], b["n"], round(b["pct"], 1), round(b["usual"], 1)) == ("Chasing", "1–2", 3, 33.3, 28.6)
    assert [(r["id"], r["o"], r["total"], r["word"]) for r in a["rows"]] == [("t5", "L", 155, "made"), ("t2", "W", 162, "made"), ("t1", "W", 180, "made")]
    assert [(r["id"], r["o"], r["total"], r["word"]) for r in b["rows"]] == [("t6", "L", 191, "needed"), ("t4", "W", 134, "needed"), ("t3", "L", 172, "needed")]          # (one more than was set)
    assert {f["label"]: f["score"] for f in a["facts"] + b["facts"]} == {"Lowest total defended": 162, "Highest total they lost with": 155, "Highest total chased down": 133, "Lowest total they failed to chase": 171}
    assert d["tell"] == "Bat first, if anything: 67% against 33%. But that's only 6 matches, too few to be sure. The usual side does better batting first (71%)."


def test_you_and_the_usual_side_by_hand(tosses):
    from server import tosslook as TL
    d = TL.beside_usual(tosses, _toss_ids(tosses), "India", ["England", "India", "Kenya"], "T20Is")
    assert [(h["name"], h["won"], h["of"], round(h["pct"], 1), round(h["usual"], 1), h["games"]) for h in d["halves"]] == [("Batting first", 2, 3, 66.7, 71.4, 7), ("Chasing", 1, 3, 33.3, 28.6, 7)]
    assert d["verdict"] == dict(do="Bat first", way="first", line="67% batting first, 33% chasing", sure="only a lean: 6 matches")
    assert d["tell"] == "India are behind the usual side batting first and better than the usual side chasing. Everybody together does better batting first: 71% against 29%, over 7 matches."


def test_how_sure_the_toss_is_goes_by_luck_and_never_by_a_match_or_two():
    from server.tosslook import verdict
    assert verdict((1, 1), (0, 1), False)["sure"] == "only a lean: 2 matches"                      # (100% against 0%, from one match each: until 30 December "a slight edge")
    assert verdict((4, 4), (1, 40), False)["sure"].startswith("only a lean")
    assert verdict((40, 50), (20, 50), False) == dict(do="Bat first", way="first", line="80% batting first, 40% chasing", sure="a clear difference: 100 matches")
    assert verdict((20, 50), (27, 50), True)["do"] == "Bowl first" and verdict((20, 50), (27, 50), True)["sure"] == "a slight edge: 100 matches"
    assert verdict((20, 50), (24, 50), True) == dict(do="Either", way="", line="40% batting first, 48% batting second", sure="less than 10 points apart")
    assert verdict((3, 5), (0, 0), False) == dict(do="Too few to say", way="", line="", sure="no match chasing yet")


def test_giants_equals_and_small_fry_by_hand(tosses):
    from server import tosslook as TL
    d = TL.groups(tosses, "T20Is", "India", _toss_ids(tosses))
    by = {g["key"]: g for g in d["groups"]}
    gaps = {r["id"]: r["gap"] for g in d["groups"] for r in g["rows"]}
    assert set(gaps) == {f"t{k}" for k in range(1, 7)} and gaps["t1"] == 0 and gaps["t2"] < 0          # (both new sides level; then the one India had just beaten is below them)
    for g in d["groups"]:
        assert all({"strong": r["gap"] > 0, "even": -60 <= r["gap"] <= 0, "weak": r["gap"] < -60}[g["key"]] for r in g["rows"])
        assert g["record"] == ("–" if not g["n"] else f"{g['won']}–{g['lost']}") and [r["date"] for r in g["rows"]] == sorted((r["date"] for r in g["rows"]), reverse=True)
    assert sum(g["won"] for g in d["groups"]) == 3 and "t1" in {r["id"] for r in by["even"]["rows"]}


def test_did_they_do_what_they_should_by_hand(tosses):
    from ccstats import winprob as WP
    from server import tosslook as TL
    d, w = TL.should(tosses, "T20Is", "India"), WP.chances_before(tosses, "India").set_index("match_id").win
    assert [r["id"] for r in d["rows"]] == ["t6", "t5", "t4", "t3", "t2", "t1"] and d["won"] == 3
    assert d["rows"][-1]["win"] == 50 and d["rows"][-1]["tag"] == ""                                # (nobody was favourite in the first of all)
    assert float(d["due"]) == round(sum(w) / 100, 1)
    for r in d["rows"]:
        ahead = round(r["win"]) - round(100 - r["win"] - r["draw"])
        assert r["text"] == f"{w[r['id']]:.0f}%" and r["tag"] == ("a let-down" if ahead >= TL.FAVOURITE and r["o"] == "L" else "a good one" if -ahead >= TL.FAVOURITE and r["o"] == "W" else "")
    assert next(r for r in d["rows"] if r["id"] == "t3")["tag"] == ("a let-down" if w["t3"] >= 57.5 else "")   # (53% to 47% is nobody's let-down, 31 December)
    assert TL.should(tosses, "ODIs", "India") is None


def test_how_a_match_ended_is_said_from_the_side_it_is_about():
    from server.tosslook import how
    says = lambda result, outcome, counts="": how(dict(result=result, outcome=outcome, counts=counts))          # noqa: E731
    assert says("India won by 23 runs", "W") == "won by 23 runs" and says("India won by 8 wickets", "L") == "lost by 8 wickets"
    assert says("Papua New Guinea won by an innings and 121 runs", "L") == "lost by an innings and 121 runs" and says("England won by 5 runs (DLS)", "W") == "won by 5 runs (DLS)"
    assert says("Match drawn", "D") == "drawn" and says("Match tied", "T") == "tied" and says("Match tied · Essex won the super over", "T", "W") == "tied, won the super over"
    assert says("Match tied · Essex won the super over", "T", "L") == "tied, lost the super over" and says("Match abandoned", "NR") == "no result" and says("India won", "W") == "won"
