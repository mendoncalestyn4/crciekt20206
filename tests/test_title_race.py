"""The title race's two charts (56F and 56G, the owner's picks of 30 December) and the seasons behind them: the race goes on through the knock-outs, who is out and since when, a final nobody won,
a drawn one won on run rate, and which competitions are over and who won them (what the owner's real career of 5,441 matches showed on 30 December)."""

from __future__ import annotations

import pandas as pd
import pytest

from ccstats import extras as E
from ccstats import odds as OD
from ccstats import planning as PLN
from ccstats import tables as T
from ccstats.competitions import fix_playoff_stages
from server import comppage as CP
from server import racelook as RL
from test_two_stages import Cup

EVENT = "Island League"
SIX = list("ABCDEF")


def league(upto: str = "all", final: str = "B", fmt: str = "T20") -> Cup:
    """Six sides once round, the first in the alphabet always the better one; A beat D and B beat C in the semi-finals, B beat A in the final (`final`: "" for one washed out)."""
    c = Cup(EVENT, fmt, "2030", level="Domestic").groups([SIX])
    if upto == "league":
        return c
    c.play("A", "D", "A", "Semi-final", days=1)
    if upto == "one semi":
        return c
    c.play("B", "C", "B", "Semi-final", days=1)
    return c if upto == "semis" else c.play("A", "B", final, "Final", days=2)


@pytest.fixture(scope="module")
def whole():
    c = league().career()
    c.matches["margin_runs"], c.matches["result"] = 10, c.matches.winner + " won by 10 runs"
    return c


def race(c, **q):
    got = CP._race(c, EVENT, "2030", q, ["B"])
    assert not got["missing"], got["missing"]
    return got["race"]


def test_the_race_goes_on_through_the_knock_outs(whole):
    """Until 30 December it stood still from the last day of the league to the end."""
    m = whole.matches
    h = OD.odds_history(whole, EVENT, "2030")
    days = sorted(h.date.unique())
    assert days == sorted(m.date.unique())                       # every match day of the league and the knock-outs, once
    ko = sorted(m.date[m.knockout].unique())
    at = lambda d: h[h.date == d].set_index("team").title          # noqa: E731
    for d in days:
        assert at(d).sum() == pytest.approx(100, abs=0.5)         # one title in all
    end = max(m.date[~m.knockout])
    out = h[h.date == end].set_index("team").out
    assert out.to_dict() == {t: t in "EF" for t in SIX}         # four go through
    first, last = at(ko[0]), at(days[-1])
    assert first["D"] == 0 and first["A"] > at(end)["A"] and all(first[t] > 0 for t in "ABC")
    assert last.to_dict() == {t: 100.0 if t == "B" else 0.0 for t in SIX}


def test_a_season_cut_short_has_the_same_race_as_the_whole_one(whole):
    """What the race says of a day doesn't change with what came after it, but for the luck of the draw."""
    full = OD.odds_history(whole, EVENT, "2030").set_index(["date", "team"]).title
    for upto in ("league", "one semi", "semis"):
        cut = OD.odds_history(league(upto).career(), EVENT, "2030")
        d = cut.date.max()
        now = cut[cut.date == d].set_index("team").title
        assert (now - full.xs(d)).abs().max() < (12 if upto == "league" else 4), upto          # (before the first semi-final it isn't on the cards yet who meets whom)


def test_nobody_is_out_while_it_can_still_be_done(whole):
    """Out only with more sides ahead of it than go through that it can't catch any more, and from then on without a chance."""
    m = whole.matches[~whole.matches.knockout]
    h = OD.odds_history(whole, EVENT, "2030")
    for d, x in h.groupby("date"):
        if d >= m.date.max():
            continue
        so = m[m.date <= d]
        won = {t: int((so.winner == t).sum()) for t in SIX}
        left = {t: 5 - int(((so.home == t) | (so.away == t)).sum()) for t in SIX}
        for r in x.itertuples():
            gone = sum(won[o] > won[r.team] + left[r.team] for o in SIX) >= 4
            assert bool(r.out) == gone, (d, r.team)
            assert not gone or r.title == 0, (d, r.team)


def test_the_two_charts_by_hand(whole):
    r = race(whole, pick="A")
    t, road = r["title"], r["road"]
    assert t["champions"] == ["B"] and t["what"] == "the title" and not t["never"] and t["tell"].startswith("B won it.")
    by = {s["team"]: s for s in t["sides"]}
    end = [d["date"] for d in t["days"]].index(f"{whole.matches.date[~whole.matches.knockout].max():%Y-%m-%d}")
    assert (by["E"]["out"], by["D"]["out"], by["C"]["out"], by["A"]["out"], by["B"]["out"]) == (end - 1, end + 1, end + 2, end + 3, None)
    assert t["days"][end + 1]["words"]["A"] == ["beat D", "by 10 runs, in the semi-final"] and t["days"][end + 1]["next"] == {"B": "the semi-final next", "C": "the semi-final next"}
    assert t["days"][end + 2]["next"] == {"A": "waiting in the final"} and t["days"][end + 3]["words"]["A"] == ["lost to B", "by 10 runs, in the final"]
    assert road["state"] == "out" and road["head"] == "Runners-up" and road["line"].startswith("6 won, 1 lost") and [s["o"] for s in road["stops"]] == list("WWWWWWL")
    assert road["stops"][-1]["text"] == "0%" and road["stops"][-1]["stage"] == "the final"
    won = race(whole)["road"]                                     # (your own side when none is picked)
    assert won["team"] == "B" and won["head"] == "Champions" and won["stops"][-1]["text"] == "100%"
    for s in won["stops"][1:]:
        assert s["moved"] is not None and abs(s["moved"]) <= 100


def test_how_many_go_through_is_the_cards_word_once_the_knock_outs_are_played(whole):
    """Five "places" in the boxes kept a side in the race that had gone out (found by the reader who clicks at random, 30 December)."""
    own, other = race(whole), race(whole, places="5", games="9")
    assert own["fixed"] and other == own
    now = league("league").career()
    assert not race(now)["fixed"] and race(now, places="2")["places"] == 2


def test_a_final_nobody_won():
    """A washed-out final: nobody has the title, and the race stands as it was before it."""
    c = league(final="").career()
    r = race(c)
    assert r["title"]["champions"] == [] and r["title"]["never"] == "The final between A and B had no winner, so nobody has the title."
    assert r["title"]["days"][-1]["date"] == f"{c.matches.date[c.matches.stage == 'Semi-final'].max():%Y-%m-%d}"
    assert r["road"]["state"] == "none" and r["road"]["head"] == "No winner"
    assert E.honours(c).empty


def test_a_drawn_final_won_on_run_rate():
    """"Knights won on higher run-rate" (a real card of 2036): the draw has its champions."""
    c = league(fmt="First-class").career()
    f = c.matches.index[c.matches.stage == "Final"][0]
    c.matches.loc[f, ["winner", "loser", "result_type", "tiebreak_winner", "result"]] = ["", "", "draw", "B", "B won on higher run-rate"]
    r = race(c, pick="A")
    assert r["title"]["champions"] == ["B"] and r["road"]["head"] == "Runners-up"
    assert r["title"]["days"][-1]["words"] == {"A": ["drew with B", "lost the title on run rate, in the final"], "B": ["drew with A", "took the title on run rate, in the final"]}


def test_a_chance_is_never_a_certainty_it_is_not():
    assert [RL.said(v) for v in (None, 0.0, 0.3, 0.6, 50.0, 99.4, 99.6, 100.0)] == ["–", "<1%", "<1%", "1%", "50%", "99%", ">99%", "100%"] and RL.said(0.0, True) == "0%"


# --------------------------------------------------------------------------- which seasons are over, and who won them
def test_a_division_has_its_own_final():
    """Two games titled "D2 Final" are second against third, then the final; a division's only knock-out, a "Play-Off", decides it (South Africa's second divisions had no champion at all until
    30 December)."""
    day = lambda k: pd.Timestamp("2034-03-01") + pd.Timedelta(days=k)      # noqa: E731
    g = [dict(stage="D2 Final", teams={"A", "B"}, loser="B", date=day(20), division="Division 2", title="CSA One-Day Cup - D2 Final", top=False),
         dict(stage="D2 Final", teams={"A", "C"}, loser="C", date=day(22), division="Division 2", title="CSA One-Day Cup - D2 Final", top=True),
         dict(stage="Eliminator", teams={"X", "Y"}, loser="X", date=day(24), division="Division 1", title="CSA One-Day Cup - Preliminary-Final", top=False),
         dict(stage="Final", teams={"Y", "Z"}, loser="Y", date=day(26), division="Division 1", title="CSA One-Day Cup - Final", top=True)]
    fix_playoff_stages(g)
    assert [x["stage"] for x in g] == ["Eliminator", "Final", "Eliminator", "Final"]
    for top, want in ((True, "Final"), (False, "Eliminator")):          # (only one of them on the cards: the final has the division's best side in it)
        one = [dict(stage="D2 Final", teams={"A", "B"}, loser="B", date=day(20), division="Division 2", title="CSA One-Day Cup - D2 Final", top=top)]
        fix_playoff_stages(one)
        assert one[0]["stage"] == want
    four = [dict(stage="Eliminator", teams={"A", "B"}, loser="B", date=day(2), division="Division 2", title="CSA 4-Day Series - Play-Off", top=True),
            dict(stage="Final", teams={"Y", "Z"}, loser="Y", date=day(9), division="Division 1", title="CSA 4-Day Series - Final", top=True)]
    fix_playoff_stages(four)
    assert [x["stage"] for x in four] == ["Final", "Final"]
    other = [dict(stage="Eliminator", teams={"A", "B"}, loser="B", date=day(2), division="", title="Island League - Play-Off", top=False)]
    fix_playoff_stages(other)
    assert other[0]["stage"] == "Eliminator"                    # (no divisions: it may lead to a final still to come)


def test_the_division_s_final_off_the_cards():
    """The same from scorecards as the game writes them, read by the site."""
    from pathlib import Path

    from ccstats.loader import Career
    text = (Path(__file__).parent / "fixtures" / "1_aug_2026-brm_v_cdf_hundred.txt").read_text().splitlines()

    def card(a, b, stage, day, won):
        t = "\n".join([text[0], f"{a} v {b}", f"CSA One-Day Cup - {stage} - {day} Mar 2034", *text[3:]])
        for old, new in zip(names, (a, b)):
            t = t.replace(old, new)
        return t
    names = [x.strip() for x in text[1].split(" v ")]
    m = {}
    for k, (a, b, stage, day) in enumerate([("Tuskers", "Boland", "D2", 1), ("Boland", "Border", "D2", 3), ("Border", "Tuskers", "D2", 5), ("Tuskers", "Boland", "D2 Final", 20),
                                            ("Tuskers", "Border", "D2 Final", 22)]):
        m[f"{k}.txt"] = card(a, b, stage, day, a).encode()
    c = Career.build("sa", list(m.items()))
    got = c.matches.sort_values("date")
    assert list(got.stage) == ["Division 2"] * 3 + ["Eliminator", "Final"] and set(got.event) == {"CSA One-Day Cup · Division 2"}
    h = E.honours(c)
    assert list(h.section) == ["CSA One-Day Cup · Division 2"] and h.how.iloc[0] == "won the final" and h.champions.iloc[0] == got.winner.iloc[-1]


def lone(event: str, sides: list[str], rounds: int, season: str = "2036", later: str = "") -> Cup:
    c = Cup(event, "First-class", season, level="Domestic")
    for _ in range(rounds):
        c.groups([sides])
    if later:                                                    # (somebody else's match long after it)
        c.b.match("late", later, "X", "Y", section="Tests", event="Tests (bilateral series)", competition="Test", winner="X")
    return c


def test_a_league_without_a_final_is_won_when_everybody_has_played():
    """A Logan Cup won two years before was "leading so far (season in progress)": only the County Championship's season was known by its length."""
    five = list("ABCDE")
    assert E.honours(lone("Logan Cup", five, 2).career()).how.tolist() == ["top of the table"]
    assert E.honours(lone("Logan Cup", five, 1).career()).how.tolist() == ["leading so far (season in progress)"]
    # half of it on the cards: over all the same once the career has gone on long past it
    c = lone("Logan Cup", five, 1, later="2036-12-01").career()
    assert E.honours(c).how.tolist() == ["top of the table on your scorecards"] and T.long_over(c, c.matches[c.matches.event == "Logan Cup"])
    assert not T.long_over(c, c.matches[c.matches.section == "Tests"])
    soon = lone("Logan Cup", five, 1, later="2036-05-01").career()
    assert E.honours(soon).how.tolist() == ["leading so far (season in progress)"]


def test_the_season_page_says_who_won_each():
    """How far each competition has got: a league without a final and a drawn final stayed "League stage" and "Knockouts (Final)" for good."""
    from server import seasonpage as SP
    c = lone("Logan Cup", list("ABCDE"), 2, later="2036-12-01").career()
    rows = SP._progress(c, SP.ALL)["rows"]
    assert [r["stage"] for r in rows] == ["Finished: A won"]
    c = league("semis").career()
    c.matches.loc[len(c.matches)] = {**c.matches.iloc[-1].to_dict(), "match_id": "z", "date": pd.Timestamp("2031-06-01"), "section": "Tests", "event": "Tests (bilateral series)", "competition": "Test",
                                     "season": "2031", "knockout": False, "stage": "", "level": "International"}
    assert [r["stage"] for r in SP._progress(c, SP.ALL)["rows"]] == ["Over: its end isn't on your scorecards"]


def test_exactly_sixty_in_a_hundred_is_easy():
    """Three won for every two lost: the computer's own arithmetic made it "even" one time and "easy" another."""
    a, b = 300 / 7, 200 / 7
    assert {PLN.level_of(a, b), PLN.level_of(sum([a] * 5) / 5, sum([b] * 5) / 5), PLN.level_of(60 - 1e-12, 40)} == {"easy"}
    assert PLN.level_of(b, a) == "hard" and PLN.level_of(50, 50) == "even" and PLN.level_of(59.9, 40.1) == "even"


def test_the_unluckiest_first_by_what_it_really_is():
    from server import boxlook as BL
    ew = pd.DataFrame([dict(team=t, won=5, decided=10, expected=5 - v, luck=v) for t, v in (("Up", 1.4), ("B", -0.36), ("A", -0.44), ("D", -0.35))])
    assert [r["team"] for r in BL.luck(ew, "Tests", False, ["Up"], "Up")["dial"]["low"]] == ["A", "B", "D"]


def test_nought_in_every_win_and_defeat_and_nineteen_in_the_draw():
    """"No runs yet" of somebody with 19 in their only draw."""
    from server import playerpage as PP
    t = pd.DataFrame(dict(s=["Won", "Lost", "Drawn"], average=[0.0, 0.0, 19.0], innings=[2, 2, 1]))
    assert PP.split_best(t, "s", "average").startswith("Not enough yet") and PP.split_shows(t, "s", "average", 3.8, "innings").startswith("Too few innings")
    none = t.assign(average=0.0)
    assert PP.split_best(none, "s", "average") == PP.NO_RUNS == PP.split_shows(none, "s", "average", 0.0, "innings")
