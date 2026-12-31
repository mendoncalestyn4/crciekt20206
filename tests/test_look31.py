"""What the pictures of a long career showed on 31 December, each with a test of its own: small things that were wrong in words, sums and lists, never in a total."""
import itertools
import random

import numpy as np
import pandas as pd
import pytest

from fakecareer import Book
from serverkit import FIXTURES


@pytest.fixture(scope="module")
def career():
    from ccstats.loader import Career
    return Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])


SPOTS = ["Openers (1–2)", "Openers (1–2)", "No. 3", "4 and 5", "4 and 5", "6 and 7", "6 and 7"]


def test_the_suggested_order_is_the_best_of_every_order():
    """Each place took the best one left for it, from the top down: a batter 13 above the average at 4 and 5 went in at 3 for one more there. Now no order of the same players
    adds up to more, whatever anybody tries (forty sides, every order of each weighed)."""
    from ccstats.players import suggested_order
    dice = random.Random(31)
    for _ in range(40):
        rows = [dict(player=f"P{i}", group=g, innings=dice.randint(5, 60), vs_avg=round(dice.gauss(0, 15), 1)) for i in range(dice.randint(3, 8)) for g in dict.fromkeys(SPOTS) if dice.random() < .6]
        if not rows:
            continue
        got, worth = suggested_order(pd.DataFrame(rows)), {(r["player"], r["group"]): r["vs_avg"] for r in rows}
        assert got.player.is_unique and got.slot.tolist() == sorted(got.slot.tolist())
        at_home = [r for r in got.itertuples() if r.group == SPOTS[int(r.slot) - 1]]
        who = sorted({r["player"] for r in rows}) + [None] * 7
        best = max(((sum((p, g) in worth for p, g in zip(o, SPOTS)), round(sum(worth.get((p, g), 0) for p, g in zip(o, SPOTS)), 6)) for o in
                    itertools.permutations(who[:max(7, len(who) - 7)], 7)), default=(0, 0)) if len(who) - 7 <= 8 else None
        assert (len(at_home), round(sum(r.vs_avg for r in at_home), 6)) == best, rows


def test_a_pair_has_one_usual_wherever_its_said(career):
    """"Usual 4.0" on one tab of the preview, 4.3 for the same 23 meetings on the next: what's usual comes from every match here, only the meetings asked about are counted. So two parts of
    the matches add up to the whole, pair by pair."""
    from ccstats import realluck as RL
    ids = career.matches[career.matches.section == "ODIs"].sort_values("date").match_id.tolist()
    whole, parts = RL.duels(career, ids)["rows"], [RL.duels(career, x, among=ids)["rows"] for x in (ids[::2], ids[1::2])]
    assert whole and set(whole) == set(parts[0]) | set(parts[1])
    for k, (met, times, due) in whole.items():
        got = [p.get(k, (0, 0, 0.0)) for p in parts]
        assert (sum(g[0] for g in got), sum(g[1] for g in got)) == (met, times) and sum(g[2] for g in got) == pytest.approx(due)


def test_the_highest_not_out_has_its_star():
    """"109" in the series' leaders over "109*" in the table under it."""
    from ccstats.tables import series_leaders
    b = Book()
    for i in (1, 2):
        b.match(f"m{i}", f"2026-05-0{i}", "Kent", "Essex", section="One-Day Cup", fmt="List A", level="Domestic", winner="Kent")
    b.inns("m1", 1, "Kent", "Essex", [("Star", 109, 100, False), ("Both", 40, 30, True), ("Out", 70, 60, True)])
    b.inns("m2", 1, "Kent", "Essex", [("Star", 30, 40, True), ("Both", 40, 30, False), ("Out", 12, 9, False)])
    c = b.career()
    bat = series_leaders(c, c.matches.match_id)[0].set_index("player")
    assert bat.hs.to_dict() == {"Star": 109, "Both": 40, "Out": 70} and bat.hs_no.to_dict() == {"Star": True, "Both": True, "Out": False}


def test_what_a_player_added_is_the_sum_of_the_two_as_they_are_read(career):
    from server import versuslook as VS
    m = career.matches[career.matches.section == "ODIs"]
    a, b = m.home.iloc[0], m.away.iloc[0]
    mine = lambda t: set(m.match_id[(m.home == t) | (m.away == t)])      # noqa: E731
    d = VS.added(career, a, b, {t: [(set(m.match_id), mine(t))] for t in (a, b)}, ["ODIs"], "in ODIs")["together"]
    both = [r for r in d if r["bat"] is not None and r["ball"] is not None]
    assert both and all(r["both"] == round(r["bat"]) + round(r["ball"]) for r in both)
    assert [r["both"] for r in d] == sorted((r["both"] for r in d), reverse=True)


def test_a_sum_and_a_difference_are_those_of_the_figures_shown():
    from ccstats.stats import between
    assert (between(80.6, 35.6), between(69.4, 68.4), between(8.571, 8.128, 2), between(50.5, 49.5)) == (45, 1, 0.44, 0)
    assert np.isnan(between(np.nan, 3))


def test_the_planner_shows_a_player_under_the_side_it_plans_for(career):
    """One of Canada's has the same printed name as an India bowler, and played later: Canada's logo stood in India's bowling plan."""
    from server import whoteams as WT
    m = career.matches.sort_values(["date", "match_id"], kind="stable")
    b = career.batting.merge(m[["match_id", "date", "section"]], on="match_id").sort_values(["date", "match_id"], kind="stable")
    two = [(p, s, g.team.unique()) for (p, s), g in b.groupby(["player", "section"]) if g.team.nunique() > 1]
    if not two:
        b2 = Book()
        for i, (h, a) in enumerate((("India", "England"), ("Canada", "England")), start=1):
            b2.match(f"m{i}", f"2026-05-0{i}", h, a, section="ODIs", fmt="ODI", winner=h).inns(f"m{i}", 1, h, a, [("A Patel", 20, 20, True)])
        career, two = b2.career(), [("A Patel", "ODIs", ["India", "Canada"])]
    p, s, teams = two[0]
    page = lambda t: dict(team=t, section=s, body=dict(plan=dict(cols=["Bowler", "Wkts"], rows=[[p, 3], ["Nobody", 1]], num=[1])))      # noqa: E731
    for t in teams:
        assert WT.annotate(page(t), career, "/api/planner?tab=Bowling plan")["body"]["plan"]["who_teams"][0] == t
    assert WT.annotate(page(teams[0]), career, "/api/stories")["body"]["plan"]["who_teams"][0] == teams[-1], "anywhere else, the side they play for now"


def test_your_squad_against_them_is_listed_by_what_each_is_in_the_side_for(career):
    from ccstats import seasonal as SN
    from ccstats import whatfor as WF
    m = career.matches[career.matches.section == "ODIs"]
    seen = 0
    for t, o in {(x, y) for x, y in zip(m.home, m.away)}:
        bat, bowl = SN.picks_against(career, set(m.match_id), t, o)
        assert set(bat.player) <= WF.who(career, ["ODIs"], "bat") and set(bowl.player) <= WF.who(career, ["ODIs"], "bowl")
        seen += len(bat) + len(bowl)
    assert seen


def test_the_three_columns_say_when_they_do_not_add_up():
    """Two of a side with one surname: the card says "b Sharma", so the wicket is in the bowler's figures and not where it came from."""
    from server import plannerpage as PG
    b = Book()
    for i in range(6):
        b.match(f"m{i}", f"2026-05-0{i + 1}", "Kent", "Essex", section="One-Day Cup", fmt="List A", level="Domestic", winner="Kent")
        b.inns(f"m{i}", 1, "Kent", "Essex", [(f"K{q}", 10, 10, True) for q in range(11)])
        b.inns(f"m{i}", 2, "Essex", "Kent", [(f"E{q}", 10, 10, True) for q in range(11)])
        b.bowl(f"m{i}", 1, "Essex", "Kent", [(f"E{q}", 60, 40, 2) for q in range(6, 11)])
        b.bowl(f"m{i}", 2, "Kent", "Essex", [(f"K{q}", 60, 40, 2) for q in range(6, 11)])
    c = b.career()
    t = PG._bowling(c, set(c.matches.match_id), "Kent", "One-Day Cup", False)["plan"]
    assert t["rows"] and all(r[3] + r[4] + r[5] < r[2] for r in t["rows"]) and "can add up to fewer than Wkts" in t["note"]


# ---- the rules of that day that had no test of their own yet, each worked out by hand

def test_how_far_apart_in_lucks_own_size():
    """5 of 5 against 3 of 5: 0.4 over the root of 0.25/5 + 0.25/5 (0.3162) is 1.26, luck's own; against 2 of 5 it's 1.90, a slight edge; 10 of 10 against 3 of 10 it's 3.13, a clear one."""
    from ccstats.stats import CLEARLY, SLIGHT, luck_size
    assert luck_size(5, 5, 3, 5) == pytest.approx(1.2649, abs=1e-4) and luck_size(5, 5, 3, 5) < SLIGHT
    assert SLIGHT < luck_size(5, 5, 2, 5) == pytest.approx(1.8974, abs=1e-4) and luck_size(5, 5, 2, 5) < CLEARLY
    assert CLEARLY < luck_size(10, 10, 3, 10) == pytest.approx(3.1305, abs=1e-4) and luck_size(3, 10, 10, 10) == luck_size(10, 10, 3, 10)
    assert luck_size(4, 8, 5, 10) == 0 and luck_size(0, 0, 3, 5) == luck_size(3, 5, 0, 0) == 0


def test_the_runs_it_takes_to_see_a_chase_home_in_words():
    from ccstats.stats import finish_words
    assert finish_words({"t20"}) == "20 or more" and finish_words({"one"}) == "30 or more" and finish_words({"multi", "one"}) == "30 or more"
    assert finish_words({"one", "t20"}) == "20 or more in a T20 and 30 or more in a one-day game" and finish_words({"multi"}) == ""


def test_nothing_isnt_something_they_did():
    """"350 runs, 0 wkts" of somebody who does both."""
    from ccstats import whatfor as WF
    assert WF.did(None, 350, 0, "year") == "350 runs" and WF.did(None, 0, 12, "year") == "12 wickets" and WF.did("both", 350, 12, "year") == "350 runs, 12 wickets"
    assert WF.did("bat", 41, 0) == "41 runs" and WF.did("bowl", 0, 1) == "1 wicket" and WF.did("bat", 1, 0) == "1 run"


def test_the_arrow_beside_five_innings_is_about_those_five():
    """Ten ODIs of 20 and then five T20Is of 50, the only ones: no arrow beside those five (there is nothing to set them beside); the way of old it was about the five ODIs before them.
    With three of the last five in ODIs, it's about those three; with two, it's too early."""
    from ccstats.form import against_own
    spread = {"ODIs": 1.0, "T20Is": 1.0}
    told = lambda secs, runs, **k: against_own(np.array(secs), np.array(runs, dtype=float), 5, 6, spread, 2.0, **k)  # noqa: E731
    secs, runs = ["ODIs"] * 10 + ["T20Is"] * 5, [20, 22, 18, 20, 21, 19, 20, 20, 22, 18] + [50] * 5
    assert told(secs, runs, these=True) is None and told(secs, runs)["recent"] == pytest.approx(np.mean(runs[5:10]))
    three = told(["ODIs"] * 10 + ["T20Is", "ODIs", "T20Is", "ODIs", "ODIs"], runs, these=True)
    assert three["recent"] == 50 and three["due"] == pytest.approx(20) and three["z"] > 1
    assert told(["ODIs"] * 10 + ["T20Is", "ODIs", "T20Is", "T20Is", "ODIs"], runs, these=True) is None
    assert told(["ODIs"] * 4, [20, 22, 18, 20], these=True) is None


def test_an_arrow_never_says_the_other_thing_than_the_figures_beside_it():
    from ccstats.players import _agrees
    z, now, was = (pd.Series(x, dtype=float) for x in ([1.4, 1.4, -1.2, -1.2, 0.9, np.nan], [19.3, 40.0, 12.0, 30.0, 25.04, 10.0], [36.3, 20.0, 30.0, 12.0, 25.01, 9.0]))
    got = _agrees(z, now, was)
    assert got.tolist()[:5] == [0.0, 1.4, -1.2, 0.0, 0.0], "25.04 and 25.01 are both read as 25.0: no arrow"


def test_the_usual_in_the_form_guide_is_from_before_the_last_five():
    """Six innings of 10, out each time, then five of 40: 40 against 10, not against the 23.6 they themselves had made it."""
    from ccstats.players import form_guide
    b = Book()
    for i in range(11):
        b.match(f"m{i:02}", f"2026-05-{i + 1:02}", "India", "Kenya", section="ODIs", fmt="ODI", winner="India")
        b.inns(f"m{i:02}", 1, "India", "Kenya", [("A Batter", 10 if i < 6 else 40, 30, True), ("B Other", 5, 10, True)])
        b.bowl(f"m{i:02}", 1, "Kenya", "India", [("K Bowler", 60, 30, 1 if i < 6 else 3)])
    c = b.career()
    bat, bowl = form_guide(c, c.matches.match_id)
    me = bat.set_index("player").loc["A Batter"]
    assert (me.recent_avg, me.career_avg, me.trend) == (40, 10, 30) and me["last"] == "40 40 40 40 40"
    assert bowl.set_index("player").loc["K Bowler"].trend == 2


def test_a_test_sets_no_mark_for_a_chase():
    """625/5 in the second innings of a Test was "the highest winning chase" beside one-day games."""
    from ccstats.preview import chase_extremes
    b = Book()
    b.match("t", "2026-01-01", "Kenya", "India", winner="India")
    b.inns("t", 1, "Kenya", "India", [("K1", 200, 300, True)]).inns("t", 2, "India", "Kenya", [("I1", 625, 700, False)]).inns("t", 3, "Kenya", "India", [("K1", 100, 300, True)])
    for i, (a, z, won) in enumerate(((240, 241, "India"), (260, 263, "India"), (300, 280, "Kenya"))):
        b.match(f"o{i}", f"2026-02-0{i + 1}", "Kenya", "India", section="ODIs", fmt="ODI", winner=won)
        b.inns(f"o{i}", 1, "Kenya", "India", [("K1", a, 280, False)]).inns(f"o{i}", 2, "India", "Kenya", [("I1", z, 280, False)])
    c = b.career()
    got = chase_extremes(c, c.matches.match_id, "India")
    assert got["best_chase"][:3] == (263, 0, "o1") and got["low_defend"] is None
    assert chase_extremes(c, c.matches.match_id, "Kenya")["low_defend"][:3] == (300, 0, "o2")


def test_a_sides_scoring_against_what_is_usual_in_each_format():
    """India make 6 an over in ODIs where 5 is usual, 9 in T20Is where 9 is: 100 balls of each. Due: 100 x 5/6 and 100 x 9/6 a ball, 233.3 runs; made 250: 7.1% more. All balls together (the
    side in more T20Is is quicker) isn't it."""
    from ccstats.preview import _on_usual
    b = Book()
    b.match("o", "2026-02-01", "Kenya", "India", section="ODIs", fmt="ODI", winner="India")
    b.inns("o", 1, "India", "Kenya", [("I1", 100, 100, False)]).inns("o", 2, "Kenya", "India", [("K1", 200, 260, False)])           # 300 in 360 balls: 5 an over
    b.match("t", "2026-02-05", "Kenya", "India", section="T20Is", fmt="T20I", winner="India")
    b.inns("t", 1, "India", "Kenya", [("I1", 150, 100, False)]).inns("t", 2, "Kenya", "India", [("K1", 150, 100, False)])           # 300 in 200 balls: 9 an over
    c = b.career()
    got = _on_usual(c, c.matches.match_id, "rpo_for")
    assert got["India"] == pytest.approx((250 / (100 * 300 / 360 + 100 * 300 / 200) - 1) * 100) == pytest.approx(7.142857)
    assert got["Kenya"] == pytest.approx((350 / (260 * 300 / 360 + 150) - 1) * 100)


def test_nothing_is_said_of_a_bowler_from_under_five_innings():
    """"Top-order hunter · Cheap" of somebody seen twice."""
    from ccstats.players import bowling_plan
    b = Book()
    for i in range(5):
        b.match(f"m{i}", f"2026-05-0{i + 1}", "India", "Kenya", section="ODIs", fmt="ODI", winner="India")
        b.inns(f"m{i}", 1, "Kenya", "India", [("K1", 5, 10, True), ("K2", 5, 10, True), ("K3", 90, 100, False)])
        b.b[-3]["bowler"] = b.b[-2]["bowler"] = "Often" if i else "Seldom"
        b.bowl(f"m{i}", 1, "India", "Kenya", [("Often", 60, 30, 2 if i else 0), ("Seldom", 60, 70, 0 if i else 2)] if i < 4 else [("Often", 60, 30, 2), ("Third", 60, 70, 0)])
    c = b.career()
    got = bowling_plan(c, c.matches.match_id, "India").set_index("player").tags
    assert got["Often"].startswith("Top-order hunter · Cheap") and got["Seldom"] == got["Third"] == "Too early to say"


def _five(career_of, scores, target):
    """How a batting-average goal reads after these innings (runs, out)."""
    from ccstats import goals as GL
    b = Book()
    for i, (runs, out) in enumerate(scores):
        b.match(f"m{i}", f"2027-0{5 + i // 4}-{10 + i % 4:02d}", "India", "England", section="ODIs", fmt="ODI", level="International", winner="India")
        b.inns(f"m{i}", 1, "India", "England", [("A Batter", runs, runs, out), ("B Batter", 20, 20, True)], extras=0, balls=300)
        b.inns(f"m{i}", 2, "England", "India", [("C Batter", 10, 20, True)], extras=0, balls=100)
    return GL._average(b.career(), dict(kind="average", player="A Batter", format="ODI", season="2027", what="batting", target=target))


def test_an_average_goal_of_a_batter_never_out():
    """Five innings, never out, 250 runs: the goal of averaging 50 isn't missed for want of an average. As if out once."""
    assert _five(None, [(50, False)] * 5, 50)["status"] in ("done", "on course", "on track")
    assert _five(None, [(5, False)] * 5, 50)["status"] not in ("done", "on course", "on track")
    assert _five(None, [(50, True)] * 5, 50)["status"] in ("done", "on course", "on track")
    assert _five(None, [(49, True)] * 5, 50)["status"] not in ("done", "on course", "on track")


def test_nobody_who_stopped_years_ago_is_near_a_milestone():
    """995 T20I runs made by 2020 and never seen since: they don't "need 5 more"; and nobody who stopped is chasing the record."""
    from ccstats import players as PL
    b = Book()
    days = [f"{y}-0{mo}-10" for y in (2019, 2020) for mo in range(1, 8)] + [f"{y}-0{mo}-10" for y in (2026, 2027) for mo in range(1, 8)]
    for i, day in enumerate(days):
        old = i < 14
        b.match(f"m{i}", day, "India", "England", section="T20Is", fmt="T20I", level="International", winner="India")
        b.inns(f"m{i}", 1, "India", "England", [("Old Hand", 71, 50, True) if old else ("New Hand", 70, 50, True), ("Stand In", 10, 10, True)], extras=0, balls=120)
        b.inns(f"m{i}", 2, "England", "India", [("Other Hand", 72, 50, True), ("Second Hand", 10, 20, True)], extras=0, balls=120)
    c = b.career()
    mw = PL.milestone_watch(c, c.matches.match_id)
    assert "New Hand" in set(mw.player[mw.what == "runs"]) and "Old Hand" not in set(mw.player), mw          # (980 and 994 of 1,000)
    rw = PL.record_watch(c, "T20Is")
    assert "Old Hand" not in set(rw.chaser)


def _tests_there(won_first, won_second, drawn, me="India", every_second=False):
    """India's home Tests against England: how many the side batting first won, the side batting second, and the draws."""
    b, k = Book(), 0
    for what, n in (("first", won_first), ("second", won_second), ("drawn", drawn)):
        for _ in range(n):
            home_first = not every_second
            one, two = ("India", "England") if home_first else ("England", "India")
            w = {"first": one, "second": two, "drawn": ""}[what]
            b.match(f"m{k}", str((pd.Timestamp("2027-01-05") + pd.Timedelta(days=9 * k)).date()), "India", "England", section="Tests", fmt="Test", level="International", winner=w,
                    result="win" if w else "draw")
            for no, (a, z) in enumerate(((one, two), (two, one), (one, two), (two, one)), 1):
                b.inns(f"m{k}", no, a, z, [("A " + a, 100, 200, True), ("B " + a, 90, 200, True)], balls=600)
            k += 1
    return b.career()


def test_the_plans_toss_call_is_out_of_the_games_somebody_won():
    """Ten Tests there, three won by each way and four drawn: no edge. (Every draw was a game batting first hadn't won: "Bowl first".) A side that has batted second in all of its games
    there isn't told to bat first by that alone; and from under five games nothing is said."""
    from ccstats import matchplan as MP
    ids = lambda c: list(c.matches.match_id)      # noqa: E731
    c = _tests_there(3, 3, 14)
    t = MP.toss(c, ids(c), "India", "England")["home"]
    assert t["call"] == "either" and not t["early"] and abs(t["lean"]) < 0.05 and (t["ground"]["first_won"], t["ground"]["second_won"], t["ground"]["played"]) == (3, 3, 20)
    c = _tests_there(5, 5, 10, every_second=True)
    t = MP.toss(c, ids(c), "India", "England")["home"]
    assert t["mine"]["first"]["played"] == 0 and t["mine"]["second"]["played"] == 20 and t["call"] == "either" and abs(t["lean"]) < 0.05
    c = _tests_there(9, 1, 5)
    assert MP.toss(c, ids(c), "India", "England")["home"]["call"] == "bat"
    c = _tests_there(1, 9, 5)
    assert MP.toss(c, ids(c), "India", "England")["home"]["call"] == "bowl"
    c = _tests_there(4, 0, 0)
    t = MP.toss(c, ids(c), "India", "England")["home"]
    assert t["early"] and t["call"] == "either"


def test_a_series_of_years_ago_with_a_card_missing_is_over():
    """The history with an opponent on Fixtures said "under way" of any series one card short, however long ago: only while the side has played nothing else
    in the format since. And no goal is offered for a series already won, or that can't be won any more."""
    from ccstats import planning as P
    b = Book()
    for i, d in enumerate(("2027-01-01", "2027-01-04")):          # (1–1, and the third's card never came)
        b.match(f"A{i}", d, "India", "England", section="ODIs", fmt="ODI", winner=("India", "England")[i], series="S1", no=i + 1, length=3, season="2026/27")
    c = b.career()
    assert P.series_history(c, "India", "England", "ODI")["rows"][0]["result"] == "under way"
    b.match("B0", "2029-01-01", "India", "Pakistan", section="ODIs", fmt="ODI", winner="India", series="S2", no=1, length=3, season="2028/29")
    h = P.series_history(b.career(), "India", "England", "ODI")
    assert h["rows"][0]["result"] == "drawn" and h["drawn"] == 1
    from ccstats import fixtures as F
    won = Book()
    for i in range(2):
        won.match(f"W{i}", f"2027-01-0{i + 1}", "India", "England", section="ODIs", fmt="ODI", winner="India", series="S1", no=i + 1, length=3, season="2026/27")
    c = won.career()
    tr = F.track(c, F.make_series("India", "England", "ODI", 3, "home", month="2027-01"), auto=("India",))
    s = [x for x in F.series_groups(tr, "India") if x["opponent"] == "England"][0]
    assert (s["won"], s["left"], s["state"]) == (2, 1, "under way")
    assert not [g for g in P.suggested_goals(c, tr, "India", []) if g["kind"] == "series"]


def test_the_report_card_after_one_match_and_after_none_with_a_result():
    """My team's grades: won the only match so far was "Form: D" (one win of five); a season of one washout "Results: E, 0% of games with a result"."""
    from ccstats import myteam as MT
    b = Book()
    b.match("A1", "2027-01-01", "India", "England", section="ODIs", fmt="ODI", winner="India", series="S1", no=1, season="2026/27")
    b.inns("A1", 1, "India", "England", [("I One", 90, 80, True)], balls=300)
    b.inns("A1", 2, "England", "India", [("E One", 50, 80, True)], balls=300)
    c = b.career()
    card = {s: (g, why) for s, g, why in MT.report_card(c, "India", "ODIs", "2026/27")}
    assert card["Form"] == ("A", "won the only one so far") and card["Results"][0] == "A"
    assert {s: g for s, g, _ in MT.report_card(c, "England", "ODIs", "2026/27")}["Form"] == "E"
    assert {s: (g, w) for s, g, w in MT.report_card_together(c, "India", ["ODIs"], ["A1"])}["Form"] == ("A", "won the only one so far")
    b.match("A2", "2027-01-03", "India", "England", section="ODIs", fmt="ODI", result="nr", series="S1", no=2, season="2026/27")
    import pandas as pd
    tg = pd.DataFrame(dict(match_id=["A2"], outcome=["NR"], date=[pd.Timestamp("2027-01-03")]))
    assert MT._results_line(b.career(), tg) == ("Results", "–", "0–0 (1 NR), no game with a result yet")
    assert MT._form_line(b.career(), tg) == ("Form", "–", "no game with a result yet")


def test_a_time_keeps_its_nought_and_only_the_day_goes_without():
    """"Since Thu 31 Dec, 9:05": from the 10th of a month on the first nought was the hour's (the daily summary, Settings' backups)."""
    import time
    from ccstats.stats import at_clock
    at = lambda *x: time.mktime((*x, 0, 0, 0, -1))   # noqa: E731
    assert at_clock(at(2026, 12, 31, 9, 5)) == "Thu 31 Dec, 09:05" and at_clock(at(2027, 1, 1, 9, 5)) == "Fri 1 Jan, 09:05"
    assert at_clock(at(2027, 1, 1, 0, 5), year=True) == "Fri 1 Jan 2027, 00:05"


def test_the_inbox_remembers_what_was_read_last(tmp_path):
    """Past 5,000 messages it forgot any old one of them (the names are fingerprints, and it kept the last by the alphabet): the oldest go now, past 20,000."""
    from server import site as ST
    from serverkit import make_pc
    store, _, _ = make_pc(tmp_path, n=4)
    s = ST.Site(store)
    s.set_inbox([f"{i:05x}" for i in range(20_000, 0, -1)], [])
    got = s.set_inbox(["new"], ["gone"])
    assert len(got["read"]) == ST.INBOX_KEPT and "new" in got["read"] and f"{20_000:05x}" not in got["read"] and f"{1:05x}" in got["read"]
    assert got["removed"] == {"gone"} and s.inbox_state()["read"] == got["read"]


def test_winning_a_series_of_the_schedule_is_a_goal_reached():
    """"Goal reached!" was never said of a goal to win a series added on Fixtures: the alerts looked for it among the series made up from the cards alone, which have other names."""
    from ccstats import alerts as AL
    from ccstats import fixtures as F
    b = Book()
    b.match("W0", "2027-01-01", "India", "England", section="ODIs", fmt="ODI", winner="India", series="S1", no=1, length=3, season="2026/27")
    sched = F.make_series("India", "England", "ODI", 3, "home", month="2027-01")
    goal = dict(id="g1", kind="series", team="India", series=sched[0]["series"])
    _, seen = AL.check(b.career(), [], ["India"], [goal], {}, sched)
    b.match("W1", "2027-01-04", "India", "England", section="ODIs", fmt="ODI", winner="India", series="S1", no=2, length=3, season="2026/27")
    c = b.career()
    new = c.matches.source[c.matches.match_id == "W1"].tolist() if "source" in c.matches else ["W1"]
    said, seen = AL.check(c, new, ["India"], [goal], seen, sched)
    assert [x["text"] for x in said if x["kind"] == "goal"] == [f"{F.goal_label(goal)}: 2–0, won it with 1 match to play."]
    assert not [x for x in AL.check(c, new, ["India"], [goal], seen, sched)[0] if x["kind"] == "goal"]          # (once)


def test_a_series_is_said_as_won_once_it_cant_be_lost():
    """2–0 up in five Tests with two drawn: won, whatever happens in the last; and 1–0 up with one to play isn't."""
    from ccstats import alerts as AL
    b, seen, got = Book(), {}, []
    _, seen = AL.check(_one_other(), [], ["India"], [], {})
    for k, w in enumerate(["India", "", "India", "", ""]):
        b.match(f"T{k}", f"2027-01-{1 + 6 * k:02d}", "India", "England", section="Tests", fmt="Test", winner=w, result="" if w else "draw", series="S1", no=k + 1, length=5, season="2026/27")
        c = b.career()
        new = c.matches.source[c.matches.match_id == f"T{k}"].tolist() if "source" in c.matches else [f"T{k}"]
        said, seen = AL.check(c, new, ["India"], [], seen)
        got.append([x["text"] for x in said if x["title"] == "Series won"])
    assert got == [[], [], [], ["India win the Test series against England 2–0."], []]


def _one_other():
    b = Book()
    b.match("Z", "2026-01-01", "India", "Pakistan", section="Tests", fmt="Test", winner="India")
    return b.career()


def test_the_preview_is_set_where_the_next_match_against_them_is():
    """The ground was your very next match's, whoever that was against, and "Neutral" as soon as a tab or a format was clicked (the address names the competition then)."""
    from ccstats import fixtures as F
    from server import previewpage as PP
    b = Book()
    for k, (opp, sec, fmt) in enumerate([("England", "ODIs", "ODI"), ("Australia", "T20Is", "T20I"), ("Pakistan", "ODIs", "ODI"), ("Australia", "ODIs", "ODI")] * 3):
        b.match(f"W{k}", f"2027-01-{1 + 2 * k:02d}", "India" if k % 2 else opp, opp if k % 2 else "India", section=sec, fmt=fmt, winner="India", season="2026/27")
        b.inns(f"W{k}", 1, "India", opp, [("P One", 100, 90, True)])
    c = b.career()
    sched = F.make_series("India", "England", "ODI", 1, "home", month="2027-02") + F.make_series("India", "Australia", "T20I", 1, "away", month="2027-03")
    page = lambda **q: PP.page(c, q, ["India"], ["India"], sched)          # noqa: E731
    first = page()
    assert (first["opp"], first["format"], first["head"]["where_default"]) == ("England", "ODIs", "Home")
    named = {k: first[k] for k in ("section", "format", "mine", "opp")}
    assert page(**named, tab="Side by side")["head"]["where_default"] == "Home"           # (the same match, come to by a click)
    other = page(opp="Australia")                                                          # (My team's "Preview another opponent")
    assert (other["format"], other["head"]["where_default"]) == ("T20Is", "Away")
    assert page(**dict(named, opp="Pakistan"))["head"]["where_default"] == "Neutral"      # (nothing against them in the schedule)
    assert page(**dict(named, opp="Australia"))["head"]["where_default"] == "Neutral"     # (only a T20I against them)


def test_data_check_counts_every_line_its_tabs_list_and_never_gives_a_name_twice():
    """A name of two countries and "one player after all" weren't in the tabs' counts ("Shared names · 0" under "3 names … → the Shared names tab"); and a player could be given the
    name of another."""
    import copy
    import pytest
    from ccstats import datacheck as DC
    b = Book()
    for k in range(4):
        b.match(f"P{k}", f"2027-01-{1 + 3 * k:02d}", "Pakistan", "India", section="ODIs", fmt="ODI", level="International", winner="India", season="2027")
        b.inns(f"P{k}", 1, "Pakistan", "India", [("M Khan", 40, 50, True), ("B Azam", 60, 70, True)])
        b.match(f"B{k}", f"2027-03-{1 + 3 * k:02d}", "Rajshahi", "Dhaka", section="Bangla One-Day", fmt="List A", level="Domestic", winner="Dhaka", season="2027")
        b.inns(f"B{k}", 1, "Rajshahi", "Dhaka", [("M Khan", 20, 30, True)])
    import pandas as pd
    c = b.career()
    c.matches["country"] = ["Bangladesh" if x == "Domestic" else "" for x in c.matches.level]
    c.leftovers, c.report = pd.DataFrame(columns=["match_id", "auto", "reason"]), []
    sm = DC.summary(c)
    assert any("two countries" in x for x in sm["todo"]) and sm["counts"]["Shared names"] == 1 and sm["counts"]["Your changes"] == 0
    f, _ = DC.change(c, "one_player", dict(player="M Khan"))
    c2 = copy.copy(c)
    c2.fixes = f
    sm = DC.summary(c2)
    assert sm["counts"]["Shared names"] == 0 and sm["counts"]["Your changes"] == len(DC.your_changes(c2)) == 1
    with pytest.raises(DC.Refused, match="B Azam is somebody's name already"):
        DC.change(c, "split", dict(player="M Khan", team="Rajshahi", new_name="B Azam"))
    DC.change(c, "split", dict(player="M Khan", team="Rajshahi", new_name="M Khan (Rajshahi)"))


def test_a_season_that_is_over_has_nothing_to_come():
    """"The road ahead · 2027–28: 7 left" of a side the career has moved on from, a year later: the schedule never crossed those matches off."""
    import pandas as pd
    from ccstats import planning as PLN
    d = pd.DataFrame(dict(anchor=pd.to_datetime(["2027-12-30", "2028-05-02", None]), n=[1, 2, 3]))
    of = lambda y, today: PLN.in_season(d, pd.Timestamp(year=y, month=4, day=1), pd.Timestamp(year=y + 1, month=4, day=1), pd.Timestamp(today)).n.tolist()   # noqa: E731
    assert of(2027, "2028-12-20") == [] and of(2027, "2027-11-01") == [1, 3]          # (over; being played, with the one that has no date yet)
    assert of(2028, "2028-12-20") == [2, 3] and of(2028, "2027-11-01") == [2]          # (one that hasn't begun: only what is known to be in it)


def test_a_chase_is_a_last_innings_with_something_to_chase():
    """A Test lost by an innings has three innings, and the last of them was "a chase lost" (the player page's When chasing, 31 December)."""
    from fakecareer import Book
    from ccstats import extras as E
    b = Book()
    xi = lambda t, runs: [(f"{t}{i}", r, 2 * r + 5, True) for i, r in enumerate(runs)]   # noqa: E731
    big, small = [90, 80, 70, 60, 50, 40, 30, 20, 10, 5, 3], [30, 20, 10, 9, 8, 7, 6, 5, 4, 3, 2]
    b.match("t1", "2027-01-05", "India", "England", section="Tests", fmt="Test", winner="India", result="win")
    for no, (t, o, r) in enumerate([("England", "India", small), ("India", "England", big), ("England", "India", small)], 1):
        b.inns("t1", no, t, o, xi(t[0], r))
    b.match("t2", "2027-01-15", "India", "England", section="Tests", fmt="Test", winner="India", result="win")
    for no, (t, o, r) in enumerate([("India", "England", big), ("England", "India", small), ("India", "England", small), ("England", "India", small)], 1):
        b.inns("t2", no, t, o, xi(t[0], r))
    c = b.career()
    ch = E.chasing(c, c.matches.match_id, min_innings=1).set_index("player")
    assert set(ch.index) == {f"E{i}" for i in range(11)} and (ch.lost_innings == 1).all() and ch.runs["E0"] == 30


def test_a_comeback_is_said_from_the_same_point_on_every_page():
    """At the same chance twice, the list of comebacks said the first time and the match's own page the last."""
    import numpy as np
    import pandas as pd
    from types import SimpleNamespace
    from ccstats import winprob as WP
    pts = pd.DataFrame(dict(match_id="m", win=[50.0, 1.0, 1.0 + 1e-12, 60.0], lose=[50.0, 99.0, 99.0, 40.0], result="W", rain=False, innings_no=[1, 2, 2, 2], team="Kent", wickets=[0, 3, 5, 5], score=[0, 7, 76, 140]))
    m = pd.DataFrame(dict(match_id=["m"], winner=["Kent"], loser=["Essex"], date=pd.to_datetime(["2027-06-01"]), result=["Kent won by 1 wicket"]))
    was, WP.WM.model = WP.WM.model, lambda career: dict(points=pts)
    try:
        r = WP.comebacks(SimpleNamespace(matches=m), ["m"]).iloc[0]
    finally:
        WP.WM.model = was
    assert r["at"] == "Kent 76/5" == f"Kent {pts.score[WP.last_low(pts.win)]}/{pts.wickets[WP.last_low(pts.win)]}" and np.isclose(r["low"], 1)


def test_a_fifty_fifty_game_has_no_favourite(monkeypatch):
    """The first game of a competition is 50–50: losing it was one of "the biggest surprises", and winning it "called right"."""
    import pandas as pd
    from ccstats import winprob as WP
    g = pd.DataFrame([dict(match_id=str(i), date=pd.Timestamp("2027-01-01"), format="ODI", section="ODIs", opponent="B", venue="home", win=w, draw=0.0, lose=100 - w, outcome=o)
                      for i, (w, o) in enumerate([(50.0, "L"), (50.0, "W"), (60.0, "W"), (40.0, "W")])])
    monkeypatch.setattr(WP, "chances_before", lambda career, team: g)
    h, r = WP.how_sure(None, "A"), WP.prediction_record(None, "A")
    assert h["games"] == r["total"]["games"] == 2 and h["right"] == r["total"]["right"] == 1 and [w["id"] for w in h["wrong"]] == ["3"]


def test_after_a_poor_game_each_format_has_its_own_usual():
    """After a duck, the next games were all T20s: beside an average of Tests and T20s together they always looked a failure."""
    from fakecareer import Book
    from ccstats import moments as MO
    b = Book()
    def one(mid, date, sec, fmt, runs, out):
        b.match(mid, date, "India", "England", section=sec, fmt=fmt, winner="India", result="win")
        b.inns(mid, 1, "India", "England", [("K Shaw", runs, max(runs, 1), out), ("A Other", 20, 20, True)])
    for i in range(4):
        one(f"t{i}", f"2027-01-{i + 1:02d}", "Tests", "Test", 100, True)
    for i in range(4):
        one(f"p{i}", f"2027-02-{2 * i + 1:02d}", "T20Is", "T20I", 0, True)
        one(f"q{i}", f"2027-02-{2 * i + 2:02d}", "T20Is", "T20I", 40, True)
    c = b.career()
    of = lambda secs: MO.bounce_back(c, set(c.matches.match_id[c.matches.section.isin(secs)]), "K Shaw")["bat"]   # noqa: E731
    assert of(["T20Is"])["usual"]["average"] == 20 and not of(["T20Is"])["usual"]["mixed"]
    x = of(["Tests", "T20Is"])
    assert x["followed"] == 4 and x["after"]["average"] == 40 and x["usual"] == dict(x["usual"], mixed=True, average=20)          # (it was 46.7: (400 + 160) / 12)


def test_a_washed_out_match_is_no_game_a_side_failed_to_win():
    from fakecareer import Book
    from ccstats import analysis as A
    b = Book()
    for i, (w, how) in enumerate([("India", "win"), ("", "no result"), ("", "no result")]):
        b.match(f"m{i}", f"2027-01-{i + 1:02d}", "India", "England", section="ODIs", fmt="ODI", winner=w, result=how)
    c = b.career()
    assert set(c.matches.result_type) == {"win", "no result"}
    assert A.team_strength(c, c.matches.match_id) == {"India": 60.0, "England": 40.0}
